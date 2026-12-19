"""Synthetic shortcut, timing and cancellation checks. Never install live listeners or send input."""

import ctypes as c
import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import km_driver as km  # noqa: E402
from km_config import HOLD, TRIGGERS, WASD, Config  # noqa: E402

CODES = ("011", "1121", "233023", "2013")
VK = km._VK


class ShortcutsTest(unittest.TestCase):
    def setUp(self):
        self.physical = set()
        self.sent = []
        self.driver = km.Driver()
        self.driver.update(CODES)
        self.bind(Config())

    def bind(self, config):
        config.validate()
        self.keys = km._Shortcuts(config, lambda: self.driver._bindings, self.physical.__contains__)
        self.hold = config.hold

    def event(self, label, down=True, now=0):
        key = VK[label]
        if key > 0:
            (self.physical.add if down else self.physical.discard)(key)
        return self.keys.handle(key, down, now)

    def tick(self, now, focus=True):
        return self.keys.step(now, lambda k, d: self.sent.append((k, d)), lambda: focus)

    def test_off_layer_and_preheld_keys(self):
        self.assertEqual(HOLD | TRIGGERS, set(VK))
        self.assertFalse(self.event("Mouse4"))
        self.assertFalse(self.event("Up"))
        self.assertFalse(self.event("A"))
        self.assertFalse(self.event(self.hold))
        self.assertFalse(self.event("Mouse4"))  # already pressed before hold
        self.assertFalse(self.event("Mouse4", False))
        self.bind(Config())
        self.assertFalse(self.event(self.hold))  # held when focus returned
        self.assertFalse(self.event("WheelUp"))
        self.tick(1)
        self.assertEqual(self.sent, [])

    def test_only_pause_is_active_while_waiting(self):
        self.driver._bindings = ()
        self.assertFalse(self.event(self.hold))
        self.assertFalse(self.event("Mouse4"))
        self.assertFalse(self.event("WheelUp"))
        self.driver.update(CODES)
        self.assertFalse(self.event(self.hold))
        self.assertFalse(self.event("Mouse5"))
        self.assertIsNone(self.keys.index)
        self.driver._bindings = ()
        self.assertTrue(self.event("F10"))
        self.assertTrue(self.keys.paused)
        self.assertEqual(self.sent, [])

    def test_timing_repeat_and_atomic_update(self):
        self.assertFalse(self.event(self.hold))
        self.assertTrue(self.event("Mouse4"))
        self.tick(0)
        self.assertEqual(self.sent, [(VK["Up"], True)])
        self.assertTrue(self.event("Mouse4"))
        self.assertTrue(self.event("Mouse5"))  # busy
        self.assertTrue(self.event("Mouse5", False))
        self.driver.update(CODES[::-1])
        self.tick(0.039)
        self.assertEqual(len(self.sent), 1)
        self.tick(0.04)
        self.tick(0.079)
        self.assertEqual(len(self.sent), 2)
        for t in (0.081, 0.122, 0.164):
            self.tick(t)
        self.assertEqual(self.tick(0.205), 0)
        self.assertEqual(self.sent, [(VK[k], d) for k in ("Up", "Right", "Right") for d in (True, False)])
        self.assertTrue(self.event("Mouse4"))
        self.assertIsNone(self.keys.index)
        self.assertTrue(self.event("Mouse4", False))
        self.assertTrue(self.event("Mouse4"))
        self.assertEqual(self.keys.remaining, CODES[3])
        for bad in [CODES[:3], (*CODES[:3], "004"), (*CODES[:3], "02130"), (*CODES[:3], "011")]:
            with self.assertRaises(ValueError):
                self.driver.update(bad)
        self.assertEqual(self.driver._bindings[:4], CODES[::-1])

    def test_cancel_on_focus_loss_pause_or_release(self):
        for cause in ("focus", "release", "pause", "missing", "fast toggle"):
            with self.subTest(cause=cause):
                self.setUp()
                self.event(self.hold)
                self.event("WheelDown")
                self.tick(0)
                if cause in ("release", "fast toggle"):
                    self.event(self.hold, False)
                    if cause == "fast toggle":
                        self.event(self.hold)
                elif cause == "pause":
                    self.assertTrue(self.event("F10"))
                elif cause == "missing":
                    self.physical.clear()
                self.assertIsNone(self.tick(0.002, cause != "focus"))
                self.assertIsNone(self.tick(2))
                self.assertEqual(self.sent, [(VK["Down"], True), (VK["Down"], False)])
                self.assertIsNone(self.keys.index)

    def test_wheel_burst_and_reinforce(self):
        self.event(self.hold)
        self.assertTrue(self.event("WheelUp"))
        self.assertEqual(self.keys.index, 2)
        for i in range(12):
            self.tick(i * 0.045)
            self.event("WheelUp", now=i * 0.045)
        self.assertIsNone(self.keys.index)
        self.assertTrue(self.event("WheelDown", now=0.55))
        self.assertIsNone(self.keys.index)
        self.assertTrue(self.event("Middle", now=0.99))
        self.assertEqual((self.keys.index, self.keys.remaining), (4, "02130"))

    def test_hardware_key_takes_priority(self):
        self.bind(Config(hold="Mouse4", slots=("1", "2", "3", "4"), directions=WASD))
        self.event("W")
        self.assertFalse(self.event("Mouse4"))
        self.assertTrue(self.event("1"))
        self.tick(0)
        self.assertEqual(self.sent, [])
        self.assertTrue(self.keys.blocked)
        self.assertIn(VK["W"], self.physical)
        self.keys.blocked = ""
        self.event("1", False)
        self.event("W", False)
        self.event("1")
        self.tick(1)
        self.assertFalse(self.event("W"))  # actual key pressed during the sequence
        self.tick(1.01)
        self.assertEqual(self.sent, [(VK["W"], True)])
        self.assertTrue(self.keys.blocked)

    def test_keyboard_preset_uses_wasd_for_all_slots_and_reinforce(self):
        cfg = Config(slots=("F1", "F2", "F3", "F4"), reinforce="F5", directions=WASD)
        for trigger, code in zip((*cfg.slots, cfg.reinforce), (*CODES, "02130")):
            with self.subTest(trigger=trigger):
                self.sent.clear()
                self.bind(cfg)
                self.assertFalse(self.event(trigger))
                self.assertFalse(self.event(trigger, False))
                self.assertFalse(self.event(cfg.hold))
                self.assertTrue(self.event(trigger))
                self.assertTrue(self.event(trigger, False))
                for i in range(2 * len(code)):
                    self.tick(i * 0.045)
                self.assertFalse(self.event(cfg.hold, False))
                expected = [(VK[WASD[int(ch)]], down) for ch in code for down in (True, False)]
                self.assertEqual(self.sent, expected)
                self.assertIsNone(self.keys.index)

    def test_extra_modifiers_do_not_turn_directions_into_os_shortcuts(self):
        cfg = Config(slots=("F1", "F2", "F3", "F4"), reinforce="F5")
        self.bind(cfg)
        self.event("CtrlLeft")
        for extra in (VK["AltLeft"], VK["AltRight"], VK["CtrlRight"], 0x5B, 0x5C):
            with self.subTest(extra=extra):
                self.physical.add(extra)
                self.assertTrue(self.event("F4"))
                self.tick(0)
                self.assertIsNone(self.keys.index)
                self.assertEqual(self.keys.blocked, "modifier")
                self.assertTrue(self.event("F4", False))
                self.assertEqual(self.sent, [])
                self.physical.remove(extra)
                self.keys.blocked = ""
        self.event("ShiftLeft")  # sprint
        self.event("F1")
        self.tick(1)
        self.physical.add(0x5B)
        self.tick(1.01)
        self.assertEqual(self.keys.blocked, "modifier")
        self.assertEqual(self.sent, [(VK["Up"], True), (VK["Up"], False)])


class WindowsAdapterTest(unittest.TestCase):
    def setUp(self):
        self.listeners = {}
        self.active = True
        self.sent = []
        self.notes = []
        self.stopped = threading.Event()
        self.physical = set()

        def attach(kind, callback, mod, thread):
            self.listeners[kind] = callback
            return kind + 100

        def send(count, ptr, size):
            packet = c.cast(ptr, c.POINTER(km._Input)).contents
            self.sent.append(
                (count, size, packet.kind, packet.payload.key.scan, packet.payload.key.flags)
            )
            return 1

        self.game = self.enterContext(patch("km_driver.game", return_value=(77, 0, 0, 2560, 1440)))
        self.enterContext(patch("km_driver._foreground", side_effect=lambda: 77 if self.active else 88))
        self.install = self.enterContext(patch("km_driver._install", side_effect=attach))
        self.uninstall = self.enterContext(patch("km_driver._uninstall"))
        self.enterContext(patch("km_driver._forward", return_value=0))
        self.enterContext(patch("km_driver._is_down", side_effect=self.physical.__contains__))
        self.enterContext(patch("km_driver._module", return_value=1))
        self.enterContext(patch("km_driver._scan_code", return_value=0xE048))
        self.request = self.enterContext(patch("km_driver._send_input", side_effect=send))
        self.pump = self.enterContext(patch("km_driver._pump"))
        self.driver = km.Driver()
        self.addCleanup(self.driver.stop)

    def notify(self, event, detail):
        self.notes.append((event, detail))
        self.stopped.set()

    def key(self, name, flags=0):
        if not flags:
            self.physical.add(VK[name])
        data = km._Key(VK[name], 0, flags)
        return self.listeners[13](0, 0x100, c.addressof(data))

    def mouse(self, message, high=0, flags=0):
        data = km._Mouse()
        data.data = high << 16
        data.flags = flags
        return self.listeners[14](0, message, c.addressof(data))

    def test_foreground_filters_and_synthetic_events(self):
        keys = km._Shortcuts(Config(), lambda: km._selection(CODES), self.physical.__contains__)
        with km._listen(keys, lambda: self.active):
            self.assertEqual(self.key("CtrlLeft", 0x10), 0)
            self.assertEqual(self.mouse(0x20A, 120), 0)
            self.assertFalse(keys.held)
            self.assertEqual(self.key("CtrlLeft"), 0)
            self.assertEqual(self.mouse(0x20B, 1, 1), 0)
            self.assertIsNone(keys.index)
            self.active = False
            self.assertEqual(self.mouse(0x20A, 120), 0)
            self.active = True
            self.assertEqual(self.mouse(0x20A, -120), 1)
            self.assertEqual(keys.index, 3)
        self.assertEqual(self.uninstall.call_count, 2)

    def test_function_preset_does_not_listen_to_mouse(self):
        cfg = Config(slots=("F1", "F2", "F3", "F4"), reinforce="F5", directions=WASD)
        keys = km._Shortcuts(cfg, lambda: km._selection(CODES), self.physical.__contains__)
        with km._listen(keys, lambda: True):
            self.assertEqual(set(self.listeners), {13})
        self.uninstall.assert_called_once_with(113)
        self.request.assert_not_called()

    def test_stop_joins_and_releases_only_owned_key(self):
        started = threading.Event()

        def pump(wait):
            if not self.sent:
                self.key("CtrlLeft")
                self.mouse(0x20B, 1)
            else:
                started.set()
                self.driver._stop.wait(0.5)

        self.pump.side_effect = pump
        self.driver.start(Config(), CODES, self.notify)
        self.assertTrue(started.wait(2))
        self.driver.stop()
        self.driver.stop()
        self.assertEqual(self.sent, [(1, 40, 1, 0x48, 9), (1, 40, 1, 0x48, 11)])
        self.assertEqual(self.notes, [])
        self.assertEqual(self.uninstall.call_count, 2)

    def test_pause_and_native_errors(self):
        self.pump.side_effect = lambda wait: self.key("F10")
        self.driver.start(Config(), CODES, self.notify)
        self.assertTrue(self.stopped.wait(2))
        self.driver.stop()
        self.assertEqual(self.notes, [("paused", "")])
        self.stopped.clear()
        self.install.side_effect = [123, 0]
        self.driver.start(Config(), CODES, self.notify)
        self.assertTrue(self.stopped.wait(2))
        self.driver.stop()
        self.assertEqual(self.notes[-1][0], "error")
        self.uninstall.assert_called_with(123)
        self.request.assert_not_called()
        self.request.side_effect = None
        self.request.return_value = 0
        with self.assertRaises(RuntimeError):
            km._send(VK["Up"], True)

    def test_no_listeners_until_game_foreground(self):
        self.game.side_effect = lambda: self.stopped.set()
        self.driver.start(Config(), CODES, Mock())
        self.assertTrue(self.stopped.wait(2))
        self.driver.stop()
        self.install.assert_not_called()
        self.request.assert_not_called()

    def test_focus_changes_at_last_check_no_unowned_release(self):
        # Keep HWND unchanged but invalidate the game identity immediately
        # before the first direction would have been submitted.
        stop = threading.Event()
        self.game.side_effect = [(77, 0, 0, 2560, 1440), None]

        def pump(wait):
            if self.game.call_count != 1 or self.physical:
                stop.set()
                return
            self.key("CtrlLeft")
            self.mouse(0x20B, 1)

        self.pump.side_effect = pump

        def leave(handle):
            stop.set()

        self.uninstall.side_effect = leave
        self.driver.update(CODES)
        self.driver._run(Config(), self.notify, stop)
        self.assertEqual(self.game.call_count, 2)
        self.request.assert_not_called()
        self.assertEqual(self.notes, [])
        self.assertEqual(self.uninstall.call_count, 2)
