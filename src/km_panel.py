"""Keyboard mode lifecycle and a read-only check against the game's saved controls."""

from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import km_bindings
import km_config
import km_settings
import lang
from km_driver import Driver
from presets import complete, read_json, save_json


def t(zh, en):
    return en if lang.English else zh


def load_mode(folder):
    try:
        return read_json(folder / "device_mode.json").get("mode") == "keyboard"
    except (ValueError, OSError):
        return False


def check_rows(config):
    try:
        return km_bindings.scan(config)
    except (OSError, ValueError, UnicodeError):
        return [
            (key, "unknown", "无法读取游戏设置", "Game settings unavailable")
            for key in (*config.slots, config.reinforce, config.hold, *config.directions)
        ]


def recommended():
    """Offer a less busy trigger set, without changing game files."""
    cfg = km_config.Config()
    rows = check_rows(cfg)
    if any(level == "bound" for _, level, _, _ in rows[:5]):
        function = km_config.FUNCTION_PRESET
        alt = replace(cfg, slots=function[:4], reinforce=function[4])
        if not any(level == "bound" for _, level, _, _ in check_rows(alt)[:5]):
            cfg = alt
    if any(level == "mismatch" and key in cfg.directions for key, level, _, _ in rows):
        alt = replace(cfg, directions=km_config.WASD)
        if not any(level == "mismatch" and key in alt.directions for key, level, _, _ in check_rows(alt)):
            cfg = alt
    return cfg


class BindingReview(QDialog):
    """Re-read the game's config before each activation. Never write to it."""

    def __init__(self, parent, config, enabling=False):
        super().__init__(parent)
        self.setWindowTitle(t("检查游戏键位", "Check game bindings"))
        self.resize(642, 480 if enabling else 562)
        main = QVBoxLayout(self)
        main.setContentsMargins(20, 18, 20, 18)
        main.setSpacing(11)
        rows = check_rows(config)
        self.rows = rows
        self.mismatch = any(state == "mismatch" for _, state, _, _ in rows)
        used = sum(state == "bound" for _, state, _, _ in rows)
        unknown = sum(state == "unknown" for _, state, _, _ in rows)
        heading = QLabel(
            t("请先对齐游戏内的呼叫键和方向键", "Match the menu and direction keys first")
            if self.mismatch
            else t(
                f"所选键位  ·  {used} 项已占用，{unknown} 项待核对",
                f"Selected keys  ·  {used} assigned, {unknown} unverified",
            )
        )
        heading.setStyleSheet("QLabel {font-size:18px;font-weight:bold;}")
        main.addWidget(heading)
        keys = (
            "↑  →  ↓  ←"
            if config.directions == km_config.ARROWS
            else "   ".join(a + " " + km_settings.title(k) for a, k in zip("↑→↓←", config.directions))
        )
        mode = QLabel(t("按住 ", "Hold ") + km_settings.title(config.hold) + "     /     " + keys)
        mode.setStyleSheet("QLabel {font-size:14px;color:#ffdc5c;}")
        main.addWidget(mode)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        body = QWidget()
        stack = QVBoxLayout(body)
        stack.setSpacing(4)
        stack.setContentsMargins(0, 0, 5, 0)
        states = {
            "bound": (t("已占用", "Assigned"), "#ffa978"),
            "mismatch": (t("不匹配", "Mismatch"), "#ff9786"),
            "unknown": (t("待核对", "Unverified"), "#ffda75"),
            "free": (t("未绑定", "Unbound"), "#91deba"),
        }

        def add_row(key, state, zh, en):
            frame = QFrame()
            frame.setObjectName("card")
            line = QHBoxLayout(frame)
            line.setContentsMargins(10, 7, 10, 7)
            name = QLabel(km_settings.title(key))
            name.setFixedWidth(98)
            name.setStyleSheet("QLabel {font-size:13px; font-weight:bold;}")
            line.addWidget(name)
            which, color = states[state]
            label = QLabel(which)
            label.setFixedWidth(80)
            label.setStyleSheet(f"QLabel {{font-size:12px;color:{color};}}")
            line.addWidget(label)
            detail = QLabel(t(zh, en))
            detail.setTextFormat(Qt.TextFormat.PlainText)
            detail.setWordWrap(True)
            detail.setStyleSheet("QLabel {font-size:13px;}")
            line.addWidget(detail, 1)
            stack.addWidget(frame)

        for row in sorted(rows, key=lambda r: r[1] != "mismatch"):
            add_row(*row)
        if not enabling:
            remaining = [
                r for r in check_rows(km_config.Config())[:5] if r[0] not in {item[0] for item in rows}
            ]
            if remaining:
                stack.addWidget(QLabel(t("未选作快捷键的鼠标按键", "Other mouse bindings")))
                for row in remaining:
                    add_row(*row)
        stack.addStretch()
        scroll.setWidget(body)
        main.addWidget(scroll, 1)
        hint = QLabel(
            t(
                "仅检查已保存的配置。未列出的键可能沿用默认值。游戏仍可能响应鼠标原动作，请到游戏键位设置核对。",
                "Only saved bindings are visible. Unlisted controls may use defaults. The game may still act on mouse input. Check the in-game settings.",
            )
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("QLabel {font-size:12px;color:#b1bfcd;}")
        main.addWidget(hint)
        foot = QHBoxLayout()
        self.proceed = None
        if enabling and not self.mismatch:
            warning = QLabel(
                t(
                    "启用后仅在游戏前台输入方向。游戏对软件宏的兼容性和账号风险尚未确认。",
                    "Direction input runs only in the foreground game. Software macro compatibility and account risk are unverified.",
                )
            )
            warning.setWordWrap(True)
            warning.setStyleSheet("QLabel {font-size:12px;color:#ffcf77;}")
            main.addWidget(warning)
        foot.addStretch()
        back = QPushButton(t("返回", "Back"))
        back.clicked.connect(self.reject)
        back.setDefault(True)
        foot.addWidget(back)
        if enabling and not self.mismatch:
            self.proceed = QPushButton(t("已核对，启用快捷键", "I checked the keys, enable hotkeys"))
            self.proceed.setObjectName("apply")
            self.proceed.setAutoDefault(False)

            def confirm():
                # The player may have changed bindings while this dialog was open.
                if check_rows(config) != self.rows:
                    self.done(3)
                    return
                self.accept()

            self.proceed.clicked.connect(confirm)
            foot.addWidget(self.proceed)
        elif enabling:
            adjust = QPushButton(t("调整键位", "Edit keys"))
            adjust.setObjectName("apply")
            adjust.clicked.connect(lambda: self.done(2))
            foot.addWidget(adjust)
        main.addLayout(foot)


def review(parent, config, enabling=False):
    dialog = BindingReview(parent, config, enabling)
    result = dialog.exec()
    dialog.deleteLater()
    return result


class Keyboard(QObject):
    event = Signal(int, str, str)

    def __init__(self, win, folder):
        super().__init__(win)
        self.win = win
        self.folder = Path(folder)
        self.path = self.folder / "keyboard_slots.json"
        self.config = km_config.Config()
        self.invalid = False
        self.seqs = ("",) * 4
        self.armed = False
        self.waiting = False
        self.driver = None
        self.generation = 0
        self.event.connect(self.receive, Qt.ConnectionType.QueuedConnection)

    def load(self):
        self.stop()
        try:
            self.config = (
                km_config.load(self.folder) if (self.folder / km_config.FILE).exists() else recommended()
            )
            self.invalid = False
        except (OSError, ValueError):
            self.config = km_config.Config()
            self.invalid = True
        self.seqs = ("",) * 4
        try:
            items = read_json(self.path).get("seqs")
            if isinstance(items, list) and len(items) == 4 and all(isinstance(s, str) for s in items):
                self.seqs = tuple(items)
        except (OSError, ValueError):
            pass

    def names(self):
        return tuple(km_settings.title(key) for key in self.config.slots)

    def settings(self, index=None):
        self.disable()
        if index is None:
            result = km_settings.edit(
                self.win,
                self.config,
                check=lambda cfg: review(QApplication.activeModalWidget() or self.win, cfg),
            )
        else:
            result = km_settings.rebind(self.win, self.config, index)
        if result is not None:
            self.save_config(result)

    def save_config(self, config):
        try:
            km_config.save(self.folder, config)
        except (ValueError, OSError) as exc:
            self.win.status("操作未完成", str(exc))
            return
        self.config = config
        self.invalid = False
        self.win.refresh_labels()
        self.win.status("键鼠设置已保存", "启用前会检查游戏按键是否冲突。")

    def stop(self):
        self.generation += 1
        self.armed = False
        self.waiting = False
        driver, self.driver = self.driver, None
        if driver is not None:
            driver.stop()

    def disable(self):
        if self.armed:
            self.stop()
            self.win.draw_cards()
            self.win.status("快捷键已关闭", "自动识别和快捷键可以分开使用。")

    def toggle(self):
        if self.armed:
            self.disable()
            return
        win = self.win
        if self.invalid:
            self.settings()
            return
        if win.pending or win.quitting or not win.keyboard or win.preview_result is not None:
            return
        if not complete(win.selection, win.lib) and not win.enabled:
            return
        cfg = self.config
        choice = review(win, cfg, True)
        if choice == 2:
            win.configure_keyboard()
            return
        if choice == 3:
            win.status("游戏键位已变化", "请重新检查游戏键位后启用。")
            return
        if choice != 1 or win.quitting or not win.keyboard or self.config != cfg or win.pending:
            return
        self.armed = True
        if complete(win.selection, win.lib):
            self.activate(win.selection)
        elif win.enabled:
            self.activate(None)
        else:
            self.stop()
        win.draw_cards()

    def remember(self, seqs):
        if tuple(seqs) != self.seqs:
            self.seqs = tuple(seqs)
            try:
                save_json(self.path, {"seqs": self.seqs})
            except OSError:
                self.win.status("快捷键配备未保存", "请检查本地目录的写入权限。")

    def activate(self, seqs):
        if seqs is not None:
            if not complete(seqs, self.win.lib):
                self.disable()
                return
            self.remember(seqs)
        if not self.armed:
            return
        try:
            starting = self.driver is None or self.waiting
            self.waiting = seqs is None
            if self.driver is None:
                self.generation += 1
                gen = self.generation
                self.driver = Driver()
                self.driver.start(self.config, seqs, lambda ev, detail: self.event.emit(gen, ev, detail))
            else:
                self.driver.update(self.seqs)
            if self.waiting:
                self.win.status("等待匹配四格配备", "识别成功后才会响应快捷键。")
            elif starting:
                self.win.status("快捷键已启用", "按住呼叫键再按槽位键，松开呼叫键即停止。")
        except Exception as exc:
            self.stop()
            self.win.status("快捷键启用失败", str(exc))

    def receive(self, gen, event, detail):
        if gen != self.generation or not self.armed or self.win.quitting:
            return
        if event in ("paused", "error"):
            self.disable()
            if event == "error":
                self.win.status("快捷键已关闭", detail)
            self.win.notify("快捷键已关闭")
        elif event == "blocked":
            self.win.status(
                "本次输入已跳过",
                "请先松开其他 Ctrl、Alt 或 Win 键。"
                if detail == "modifier"
                else "请松开移动键或将战略配备方向改为独立方向键。",
            )
        elif event == "fired" and detail in ("0", "1", "2", "3", "4"):
            label = (
                lang.text("增援") if detail == "4" else lang.title(self.win.lib[self.seqs[int(detail)]])
            )
            self.win.status("已输入方向", label)
