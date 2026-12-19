"""Opt-in, foreground-only Windows shortcuts for the four selected stratagems.

A single message-pump thread owns the shortcuts and the key it has pressed. The
callbacks only match configured controls. No input history is kept or emitted.
"""

import ctypes as c
import threading
import time
from contextlib import contextmanager
from ctypes import wintypes as w

from capture import game
from macrolib import REINFORCE

_VK = {
    **{k: ord(k) for k in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"},
    **{f"F{i}": 0x6F + i for i in range(1, 13)},
    **{f"Num{i}": 0x60 + i for i in range(10)},
    "CtrlLeft": 0xA2,
    "CtrlRight": 0xA3,
    "ShiftLeft": 0xA0,
    "ShiftRight": 0xA1,
    "AltLeft": 0xA4,
    "AltRight": 0xA5,
    "Middle": 4,
    "Mouse4": 5,
    "Mouse5": 6,
    "Backspace": 8,
    "Tab": 9,
    "Enter": 13,
    "CapsLock": 20,
    "Space": 32,
    "PageUp": 33,
    "PageDown": 34,
    "End": 35,
    "Home": 36,
    "Left": 37,
    "Up": 38,
    "Right": 39,
    "Down": 40,
    "Insert": 45,
    "Delete": 46,
    # Internal IDs. Never sent to Windows as virtual keys.
    "WheelUp": -1,
    "WheelDown": -2,
}
_WHEEL_QUIET = 0.25


def _selection(seqs):
    codes = tuple(seqs)
    if (
        len(codes) != 4
        or any(not isinstance(s, str) or not 3 <= len(s) <= 16 or set(s) - set("0123") for s in codes)
        or len(set(codes) | {REINFORCE}) != 5
    ):
        raise ValueError("Expected four different stratagem codes")
    return (*codes, REINFORCE)


class _Shortcuts:
    """Fresh per foreground session. A trigger snapshots its entire sequence."""

    def __init__(self, cfg, snapshot, is_down):
        self.hold = _VK[cfg.hold]
        self.pause = _VK[cfg.pause]
        self.triggers = {_VK[k]: i for i, k in enumerate((*cfg.slots, cfg.reinforce))}
        self.directions = tuple(_VK[k] for k in cfg.directions)
        self.duration = cfg.press_ms / 1000
        self.gap = cfg.gap_ms / 1000
        self.snapshot = snapshot
        self.is_down = is_down
        self.controls = set(self.triggers) | {self.pause, self.hold}
        # Do not output an OS shortcut with additional Ctrl, Alt or Windows
        # keys. Shift remains available for sprinting.
        self.modifiers = {0xA2, 0xA3, 0xA4, 0xA5, 0x5B, 0x5C} - {self.hold}
        # Do not inherit a call key or repeat already held while tabbing into the game.
        self.pressed = {k for k in self.controls if k > 0 and is_down(k)}
        self.consumed = set()
        self.held = self.paused = False
        self.interrupted = False
        self.blocked = ""
        self.wheel_until = self.deadline = 0
        self.remaining = ""
        self.index = None
        self.owned = None

    def handle(self, key, down, now):
        """Return True only for a shortcut this application consumes."""
        if key in self.directions:
            if down and self.index is not None:
                # A real direction press takes ownership of that key. Never
                # send a release on top of it, including while tabbing away.
                if key == self.owned:
                    self.owned = None
                self.blocked = "direction"
            return False
        if key not in self.controls or self.paused:
            return False
        bindings = self.snapshot()
        if not bindings and key != self.pause:
            # While waiting for recognition only the emergency stop is active.
            # Remember pre-held keys so auto-repeat cannot arm a new combination.
            if key > 0:
                (self.pressed.add if down else self.pressed.discard)(key)
            return False
        if key < 0:
            if not self.held:
                return False
            repeat = now < self.wheel_until
            self.wheel_until = now + _WHEEL_QUIET
            if repeat:
                return True
        elif not down:
            self.pressed.discard(key)
            if key == self.hold:
                self.held = False
                self.interrupted = self.index is not None
            consumed = key in self.consumed
            self.consumed.discard(key)
            return consumed
        else:
            if key in self.pressed:
                return key in self.consumed
            self.pressed.add(key)
            if key == self.pause:
                self.paused = True
                return True
            if key == self.hold:
                self.held = True
                self.wheel_until = 0
                return False  # the game must see its own call button
            if not self.held:
                return False
            self.consumed.add(key)
        if self.index is None:
            self.index = self.triggers[key]
            self.remaining = bindings[self.index]
            self.interrupted = False
            self.deadline = now
        return True

    def cancel(self, send):
        self.remaining = ""
        self.index = None
        if self.owned is not None:
            send(self.owned, False)
            self.owned = None

    def step(self, now, send, allowed, can_press=None):
        """One timed transition at most. Never queue a second action while busy."""
        if self.index is None:
            return
        if self.interrupted or self.blocked or self.paused or not self.held or not allowed():
            self.cancel(send)
            return
        if not self.is_down(self.hold):
            self.held = False
            self.cancel(send)
            return
        if any(self.is_down(k) for k in self.modifiers):
            self.blocked = "modifier"
            self.cancel(send)
            return
        if now < self.deadline:
            return
        if self.owned is not None:
            send(self.owned, False)
            self.owned = None
            self.deadline = now + self.gap
            if not self.remaining:
                finished, self.index = self.index, None
                return finished
        elif self.remaining:
            if can_press and not can_press():
                self.cancel(send)
                return
            # Never release an arrow that was already held by the player.
            if any(self.is_down(k) for k in self.directions):
                self.blocked = "direction"
                self.cancel(send)
                return
            if not allowed():
                self.cancel(send)
                return
            vk = self.directions[int(self.remaining[0])]
            send(vk, True)
            self.owned = vk
            self.remaining = self.remaining[1:]
            self.deadline = now + self.duration
        else:
            self.cancel(send)


# Win32 declarations. INPUT must have the size of the full native union on x64.
class _Keyboard(c.Structure):
    _fields_ = [
        ("vk", w.WORD),
        ("scan", w.WORD),
        ("flags", w.DWORD),
        ("time", w.DWORD),
        ("extra", c.c_size_t),
    ]


class _Payload(c.Union):
    _fields_ = [("key", _Keyboard), ("mouse", c.c_byte * 32)]


class _Input(c.Structure):
    _fields_ = [("kind", w.DWORD), ("payload", _Payload)]


class _Mouse(c.Structure):
    _fields_ = [("point", w.POINT), ("data", w.DWORD), ("flags", w.DWORD)]


class _Key(c.Structure):
    _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD)]


_Callback = c.WINFUNCTYPE(c.c_ssize_t, c.c_int, w.WPARAM, w.LPARAM)
_user = c.WinDLL("user32", use_last_error=True)
_kernel = c.WinDLL("kernel32", use_last_error=True)


def _function(dll, name, result, *args):
    fn = getattr(dll, name)
    fn.restype, fn.argtypes = result, args
    return fn


_module = _function(_kernel, "GetModuleHandleW", w.HMODULE, w.LPCWSTR)
_install = _function(_user, "SetWindowsHookExW", w.HHOOK, c.c_int, _Callback, w.HINSTANCE, w.DWORD)
_uninstall = _function(_user, "UnhookWindowsHookEx", w.BOOL, w.HHOOK)
_forward = _function(_user, "CallNextHookEx", c.c_ssize_t, w.HHOOK, c.c_int, w.WPARAM, w.LPARAM)
_foreground = _function(_user, "GetForegroundWindow", w.HWND)
_key_state = _function(_user, "GetAsyncKeyState", w.SHORT, c.c_int)
_scan_code = _function(_user, "MapVirtualKeyW", w.UINT, w.UINT, w.UINT)
_send_input = _function(_user, "SendInput", w.UINT, w.UINT, c.POINTER(_Input), c.c_int)
_peek = _function(_user, "PeekMessageW", w.BOOL, c.POINTER(w.MSG), w.HWND, w.UINT, w.UINT, w.UINT)
_wait = _function(
    _user, "MsgWaitForMultipleObjects", w.DWORD, w.DWORD, c.c_void_p, w.BOOL, w.DWORD, w.DWORD
)


def _is_down(vk):
    return bool(_key_state(vk) & 0x8000)


def _send(vk, down):
    scan = _scan_code(vk, 4)  # MAPVK_VK_TO_VSC_EX
    if not scan:
        raise RuntimeError("Unsupported direction key")
    # KEYEVENTF_SCANCODE, KEYEVENTF_EXTENDEDKEY for e.g. arrows, KEYEVENTF_KEYUP.
    flags = 8 | int(scan >> 8 == 0xE0) | (0 if down else 2)
    packet = _Input(1, _Payload(key=_Keyboard(0, scan & 255, flags, 0, 0)))
    if _send_input(1, c.byref(packet), c.sizeof(packet)) != 1:
        raise RuntimeError("Windows rejected key input")


def _keyboard(msg, ptr):
    event = _Key.from_address(ptr)
    if event.flags & 0x10:  # LLKHF_INJECTED, including our own direction events
        return
    return event.vk, msg in (0x100, 0x104)  # KEYDOWN, SYSKEYDOWN


def _mouse(msg, ptr):
    if msg not in (0x207, 0x208, 0x20A, 0x20B, 0x20C):
        return
    event = _Mouse.from_address(ptr)
    if event.flags & 1:  # LLMHF_INJECTED
        return
    high = c.c_short(event.data >> 16).value
    if msg == 0x20A:  # WM_MOUSEWHEEL
        if high:
            return (-1 if high > 0 else -2), True
    elif msg in (0x207, 0x208):  # middle button
        return 4, msg == 0x207
    elif high in (1, 2):  # XBUTTON1 or XBUTTON2
        return 4 + high, msg == 0x20B


@contextmanager
def _listen(keys, allowed):
    # Callbacks run on this thread's own queue. No code runs in the game.
    callbacks = []
    handles = []

    def attach(kind, decode):
        @_Callback
        def callback(code, msg, ptr):
            if code == 0:
                event = decode(msg, ptr)
                if event and (event[0] in keys.controls or event[0] in keys.directions) and allowed():
                    if keys.handle(*event, time.monotonic()):
                        return 1
            return _forward(None, code, msg, ptr)

        callbacks.append(callback)
        hook = _install(kind, callback, _module(None), 0)
        if not hook:
            raise RuntimeError("Windows could not enable the selected shortcuts")
        handles.append(hook)

    try:
        attach(13, _keyboard)  # WH_KEYBOARD_LL
        if any(k <= 6 for k in keys.controls):
            attach(14, _mouse)  # WH_MOUSE_LL
        yield
    finally:
        for hook in reversed(handles):
            _uninstall(hook)


def _pump(wait_ms):
    # Wake on input without polling the keyboard. No windows live on this thread.
    if _wait(0, None, False, wait_ms, 0x04FF) == 0xFFFFFFFF:  # QS_ALLINPUT
        raise RuntimeError("Windows message wait failed")
    msg = w.MSG()
    while _peek(c.byref(msg), None, 0, 0, 1):
        if msg.message == 0x12:
            raise RuntimeError("Windows stopped the shortcut service")


class Driver:
    """Start only on explicit opt-in. Stop before changing mode or exiting."""

    def __init__(self):
        self._thread = None
        self._stop = threading.Event()
        self._bindings = ()

    def start(self, config, seqs, notify):
        self.stop()
        config.validate()
        self._bindings = () if seqs is None else _selection(seqs)
        self._stop = threading.Event()
        self._thread = threading.Thread(
            target=self._run, args=(config, notify, self._stop), daemon=True, name="HD2 shortcuts"
        )
        self._thread.start()

    def update(self, seqs):
        self._bindings = _selection(seqs)

    def stop(self):
        self._stop.set()
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join()
            self._thread = None

    def _run(self, config, notify, stop):
        try:
            while not stop.is_set():
                state = game()
                if not state:
                    stop.wait(0.08)
                    continue
                hwnd = state[0]

                lost = False

                def allowed():
                    nonlocal lost
                    lost = lost or stop.is_set() or _foreground() != hwnd
                    return not lost

                def can_press():
                    # Revalidate the executable as well as HWND before every
                    # new input. On loss of focus, only release a key we own.
                    nonlocal lost
                    current = game()
                    if not current or current[0] != hwnd:
                        lost = True
                    return allowed()

                keys = _Shortcuts(config, lambda: self._bindings, _is_down)
                with _listen(keys, allowed):
                    try:
                        while allowed() and not keys.paused:
                            _pump(5 if keys.index is not None else 30)
                            if not allowed() or keys.paused:
                                break
                            completed = keys.step(time.monotonic(), _send, allowed, can_press)
                            if keys.blocked:
                                notify("blocked", keys.blocked)
                                keys.blocked = ""
                            elif completed is not None:
                                notify("fired", str(completed))
                    finally:
                        keys.cancel(_send)
                if keys.paused:
                    notify("paused", "")
                    return
        except Exception as exc:
            if not stop.is_set():
                notify("error", str(exc))
