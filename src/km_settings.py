"""Dialog-local binding capture. Testing here never starts the game input driver."""

from dataclasses import replace

from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

import km_config as km
import lang
from km_config import Config

_GOLD = "#ffda47"
_DIM = "#aab8c3"
_MODIFIERS = {
    Qt.Key.Key_Control: ("Ctrl", 0xA3, 0x11D),
    Qt.Key.Key_Shift: ("Shift", 0xA1, 0x36),
    Qt.Key.Key_Alt: ("Alt", 0xA5, 0x138),
}
_KEYS = {getattr(Qt.Key, "Key_" + name): name for name in km.KEYBOARD if not name.startswith("Num")}
_KEYS.update({Qt.Key.Key_Return: "Enter", Qt.Key.Key_Backtab: "Tab", Qt.Key.Key_AltGr: "AltRight"})
_MOUSE = {
    Qt.MouseButton.BackButton: "Mouse4",
    Qt.MouseButton.ForwardButton: "Mouse5",
    Qt.MouseButton.MiddleButton: "Middle",
}
_LABELS = {
    "Mouse4": ("侧键 4", "Mouse 4"),
    "Mouse5": ("侧键 5", "Mouse 5"),
    "Middle": ("中键", "Middle"),
    "WheelUp": ("滚轮 ↑", "Wheel ↑"),
    "WheelDown": ("滚轮 ↓", "Wheel ↓"),
    "Up": ("↑", "↑"),
    "Right": ("→", "→"),
    "Down": ("↓", "↓"),
    "Left": ("←", "←"),
    "CtrlLeft": ("左 Ctrl", "Left Ctrl"),
    "CtrlRight": ("右 Ctrl", "Right Ctrl"),
    "ShiftLeft": ("左 Shift", "Left Shift"),
    "ShiftRight": ("右 Shift", "Right Shift"),
    "AltLeft": ("左 Alt", "Left Alt"),
    "AltRight": ("右 Alt", "Right Alt"),
    "Space": ("空格", "Space"),
    "Backspace": ("退格", "Backspace"),
    "Enter": ("回车", "Enter"),
    "CapsLock": ("大写锁定", "Caps Lock"),
    "PageUp": ("上翻页", "Page Up"),
    "PageDown": ("下翻页", "Page Down"),
}
_ERRORS = {
    "duplicate": ("与其他键位重复，请换一个键。", "Already assigned. Choose another key."),
    "reserved": (
        "此组合可能触发系统快捷键，请换一个键。",
        "This combination is reserved. Try another key.",
    ),
    "direction": ("方向输入仅支持方向键、字母和数字。", "Use an arrow, letter or number for directions."),
    "pause": ("紧急暂停仅支持 F1～F12。", "Use F1–F12 for emergency pause."),
    "key": ("此处不支持该按键。", "This key cannot be assigned here."),
}


def _t(zh, en):
    return en if lang.English else zh


def title(key: str) -> str:
    return _t(*_LABELS.get(key, (key, key)))


def _error(exc):
    return _t(*_ERRORS.get(str(exc), _ERRORS["key"]))


def _keyboard(event):
    qtkey, vk = event.key(), event.nativeVirtualKey()
    if qtkey in _MODIFIERS:
        name, right, scan = _MODIFIERS[qtkey]
        code = event.nativeScanCode()
        return name + (
            "Right"
            if vk == right or code == scan or (code & 0xFF00 == 0xE000 and code & 255 == scan & 255)
            else "Left"
        )
    if 0x60 <= vk <= 0x69:
        return f"Num{vk - 0x60}"
    # Windows can report the shifted symbol instead of the physical digit.
    if ord("0") <= vk <= ord("9") or ord("A") <= vk <= ord("Z"):
        return chr(vk)
    if event.modifiers() & Qt.KeyboardModifier.KeypadModifier and ord("0") <= qtkey <= ord("9"):
        return "Num" + chr(qtkey)
    return _KEYS.get(qtkey)


def _slot(index):
    return _t(f"第 {index + 1} 格", f"Slot {index + 1}") if index < 4 else _t("增援", "Reinforce")


def _set(config, role, key, *, editor):
    if isinstance(role, int):
        keys = [*config.slots, config.reinforce]
        swap_pool = keys if editor else keys[:4]
        if key in swap_pool:
            keys[swap_pool.index(key)] = keys[role]
        keys[role] = key
        result = replace(config, slots=tuple(keys[:4]), reinforce=keys[4])
    elif role in km.ARROWS:
        keys = list(config.directions)
        i = km.ARROWS.index(role)
        if key in keys:
            keys[keys.index(key)] = keys[i]
        keys[i] = key
        result = replace(config, directions=tuple(keys))
    else:
        result = replace(config, **{role: key})
    result.validate()
    return result


def _button(text, callback, style=""):
    b = QPushButton(text)
    b.setObjectName(style)
    b.setAutoDefault(False)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(callback)
    return b


def _label(text, size=13, color=_DIM):
    label = QLabel(text)
    label.setStyleSheet(f"QLabel {{font-size:{size}px;color:{color};}}")
    return label


class _Capture(QDialog):
    """Handle Qt events only from this dialog and its children."""

    def __init__(self, parent, config, role=None, editor=False):
        super().__init__(parent)
        self.config = config
        self.role = role
        self.editor = editor
        self.held = False
        self.value = None
        self.setWindowTitle(
            _t("测试按键", "Test controls") if role is None else _t("录入按键", "Assign key")
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        if role is None:
            caption = _t(
                f"按住 {title(config.hold)}，再按一个配备快捷键",
                f"Hold {title(config.hold)} and press a slot shortcut",
            )
            hint = _t(
                "仅在本窗口预览，不向游戏发送按键。",
                "Tests stay in this window. No input is sent to the game.",
            )
        else:
            caption = (
                _slot(role)
                if isinstance(role, int)
                else {"hold": _t("呼叫键", "Menu key"), "pause": _t("紧急暂停", "Emergency pause")}.get(
                    role, title(role)
                )
            )
            hint = (
                _t("请按 F1～F12 中的一个键。", "Press a function key from F1 to F12.")
                if role == "pause"
                else _t("按方向键、字母或数字。", "Press an arrow, letter or number.")
                if role in km.ARROWS
                else _t(
                    "按住一个键盘键、鼠标侧键或中键。",
                    "Press a keyboard key, mouse side button or middle button.",
                )
                if role == "hold"
                else _t(
                    "按键盘键、鼠标侧键、中键，或滚动滚轮。",
                    "Press a key, a mouse side or middle button, or scroll.",
                )
            )
        layout.addWidget(_label(caption, 16, "#edf1f4"))
        layout.addWidget(_label(hint))
        self.status = _label(_t("等待输入…", "Waiting for input…"), 14, _GOLD)
        self.status.setWordWrap(True)
        self.status.setMinimumHeight(40)
        layout.addWidget(self.status)
        layout.addWidget(
            _button(_t("关闭  Esc", "Close  Esc"), self.reject), 0, Qt.AlignmentFlag.AlignRight
        )
        self.setMinimumWidth(420)
        for widget in [self, *self.findChildren(QWidget)]:
            widget.installEventFilter(self)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()
            return True
        if kind == QEvent.Type.WindowDeactivate:
            self.held = False
        if kind in (QEvent.Type.KeyPress, QEvent.Type.KeyRelease):
            if event.isAutoRepeat():
                return True
            if event.key() == Qt.Key.Key_Escape:
                if kind == QEvent.Type.KeyPress:
                    self.reject()
                return True
            key = _keyboard(event)
        elif kind in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
            QEvent.Type.MouseButtonDblClick,
        ):
            key = _MOUSE.get(event.button())
            if not key:
                return False
        elif kind == QEvent.Type.Wheel and event.angleDelta().y():
            key = "WheelUp" if event.angleDelta().y() > 0 else "WheelDown"
        else:
            return False
        if kind in (QEvent.Type.MouseButtonRelease, QEvent.Type.KeyRelease):
            if key == self.config.hold:
                self.held = False
            return True
        if not key:
            self.status.setText(_error("key"))
        elif self.role is None:
            self.preview(key)
        else:
            try:
                self.value = _set(self.config, self.role, key, editor=self.editor)
            except ValueError as exc:
                self.status.setText(_error(exc))
            else:
                self.accept()
        return True

    def preview(self, key):
        cfg = self.config
        shortcuts = (*cfg.slots, cfg.reinforce)
        if key == cfg.hold:
            self.held = True
            result = _t("已按住呼叫键", "Menu key held")
        elif key == cfg.pause:
            result = _t("紧急暂停", "Emergency pause")
        elif not self.held:
            result = _t("请先按住呼叫键", "Hold the menu key first")
        elif key in shortcuts:
            result = _slot(shortcuts.index(key))
        else:
            result = _t("未绑定配备", "No slot assigned")
        self.status.setText(title(key) + "  ·  " + result)


def rebind(parent, config: Config, index: int) -> Config | None:
    if index not in range(4):
        raise ValueError("slot")
    dlg = _Capture(parent, config, index)
    try:
        return dlg.value if dlg.exec() else None
    finally:
        dlg.deleteLater()


class _Settings(QDialog):
    def __init__(self, parent, config, check=None):
        super().__init__(parent)
        self.setWindowTitle(_t("键鼠设置", "Keyboard & mouse"))
        self.config = config
        self.custom = (*config.slots, config.reinforce)
        self.bindings = {}
        self.presets = []
        self.setMinimumWidth(590)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)
        top = QHBoxLayout()
        top.addWidget(_label(_t("按键方案", "Shortcuts"), 17, "#edf1f4"))
        top.addStretch()
        if check:
            top.addWidget(
                _button(_t("检查游戏键位", "Check game bindings"), lambda: check(self.current()))
            )
        layout.addLayout(top)

        row = QHBoxLayout()
        for label, keys in (
            (_t("鼠标优先", "Mouse"), km.MOUSE_PRESET),
            (_t("数字 1–5", "Digits 1–5"), km.NUMBER_PRESET),
            ("F1–F5", km.FUNCTION_PRESET),
            (_t("自定义", "Custom"), None),
        ):
            b = _button(label, lambda _, k=keys: self.preset(k), "cat")
            b.setCheckable(True)
            self.presets.append((b, keys))
            row.addWidget(b, 1)
        layout.addLayout(row)
        group = QFrame()
        group.setObjectName("card")
        panel = QGridLayout(group)
        panel.setContentsMargins(12, 12, 12, 12)
        panel.setSpacing(8)
        for i in range(5):
            panel.addWidget(_label(_slot(i)), 0, i, Qt.AlignmentFlag.AlignHCenter)
            panel.addWidget(self._binding(i), 1, i)
            panel.setColumnStretch(i, 1)
        layout.addWidget(group)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)
        grid.addWidget(_label(_t("呼叫键", "Menu key")), 0, 0)
        grid.addWidget(self._binding("hold"), 0, 1)
        grid.addWidget(_label(_t("紧急暂停", "Emergency pause")), 0, 2)
        grid.addWidget(self._binding("pause"), 0, 3)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        self.press, self.gap = QSpinBox(), QSpinBox()
        for n, (name, box, v) in enumerate(
            (
                (_t("按下时长", "Key duration"), self.press, config.press_ms),
                (_t("按键间隔", "Key gap"), self.gap, config.gap_ms),
            )
        ):
            box.setRange(km.MIN_MS, km.MAX_MS)
            box.setSingleStep(5)
            box.setSuffix(" ms")
            box.setValue(v)
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
            box.setAccessibleName(name)
            box.setStyleSheet(
                "QSpinBox{padding:6px;background:#191e23;border:1px solid #414a51;border-radius:6px;}"
            )
            grid.addWidget(_label(name), 1, n * 2)
            line = QHBoxLayout()
            line.setSpacing(4)
            minus = _button("−", box.stepDown)
            plus = _button("+", box.stepUp)
            for b in (minus, plus):
                b.setFixedWidth(30)
                b.setStyleSheet("QPushButton{padding:8px 2px;}")
                b.setAccessibleName(name + " " + b.text())
                b.setAutoRepeat(True)
            line.addWidget(minus)
            line.addWidget(box, 1)
            line.addWidget(plus)
            grid.addLayout(line, 1, n * 2 + 1)
        layout.addLayout(grid)

        direction = QHBoxLayout()
        direction.addWidget(_label(_t("游戏内方向输入", "In-game direction keys"), 15, "#edf1f4"))
        direction.addStretch()
        self.direction_buttons = []
        for label, keys in ((_t("方向键", "Arrows"), km.ARROWS), ("WASD", km.WASD)):
            b = _button(label, lambda _, k=keys: self.directions(k), "cat")
            b.setCheckable(True)
            self.direction_buttons.append((b, keys))
            direction.addWidget(b)
        layout.addLayout(direction)
        binds = QGridLayout()
        for i, role in enumerate(km.ARROWS):
            binds.addWidget(
                _label(_t(("上", "右", "下", "左")[i], role)), 0, i, Qt.AlignmentFlag.AlignHCenter
            )
            binds.addWidget(self._binding(role), 1, i)
            binds.setColumnStretch(i, 1)
        layout.addLayout(binds)
        self.message = _label("")
        self.message.setWordWrap(True)
        self.message.setMinimumHeight(38)
        layout.addWidget(self.message)
        footer = QHBoxLayout()
        footer.addWidget(_button(_t("测试按键", "Test controls"), self.test))
        footer.addStretch()
        footer.addWidget(_button(_t("取消", "Cancel"), self.reject))
        footer.addWidget(_button(_t("保存设置", "Save settings"), self.accept, "apply"))
        layout.addLayout(footer)
        self.update_controls()

    def _binding(self, role):
        b = _button("", lambda _, r=role: self.capture(r))
        b.setStyleSheet("QPushButton{padding:8px 5px;font-size:13px;}")
        self.bindings[role] = b
        return b

    def update_controls(self, custom=False):
        cfg = self.config
        buttons = (*cfg.slots, cfg.reinforce)
        for key, value in {
            **dict(enumerate(buttons)),
            **dict(zip(km.ARROWS, cfg.directions)),
            "hold": cfg.hold,
            "pause": cfg.pause,
        }.items():
            self.bindings[key].setText(title(value))
        use_custom = custom or buttons not in (km.MOUSE_PRESET, km.NUMBER_PRESET, km.FUNCTION_PRESET)
        for b, keys in self.presets:
            b.setChecked(keys is None if use_custom else keys == buttons)
        for b, keys in self.direction_buttons:
            b.setChecked(cfg.directions == keys)
        self.message.setStyleSheet(f"QLabel{{color:{_DIM};font-size:13px;}}")
        self.message.setText(
            _t(
                "点击键名可重新绑定。仅在游戏前台且按住呼叫键时生效，松开即停止。",
                "Click any key to rebind it. Shortcuts work only while the game is focused and the menu key is held. Release to stop.",
            )
        )

    def apply_config(self, value, custom=False):
        try:
            value.validate()
        except ValueError as exc:
            self.update_controls()
            self.message.setStyleSheet(f"QLabel{{color:{_GOLD};font-size:13px;}}")
            self.message.setText(_error(exc))
            return
        self.config = value
        self.update_controls(custom)

    def preset(self, keys):
        keys_to_use = keys or self.custom
        self.apply_config(
            replace(self.config, slots=keys_to_use[:4], reinforce=keys_to_use[4]), custom=keys is None
        )

    def directions(self, keys):
        self.apply_config(replace(self.config, directions=keys))

    def current(self):
        return replace(self.config, press_ms=self.press.value(), gap_ms=self.gap.value())

    def capture(self, role):
        dlg = _Capture(self, self.current(), role, editor=True)
        if dlg.exec():
            custom = isinstance(role, int)
            if custom:
                self.custom = (*dlg.value.slots, dlg.value.reinforce)
            self.apply_config(dlg.value, custom)
        dlg.deleteLater()

    def test(self):
        dlg = _Capture(self, self.current())
        dlg.exec()
        dlg.deleteLater()


def edit(parent, config: Config, check=None) -> Config | None:
    dlg = _Settings(parent, config, check)
    try:
        return dlg.current() if dlg.exec() else None
    finally:
        dlg.deleteLater()
