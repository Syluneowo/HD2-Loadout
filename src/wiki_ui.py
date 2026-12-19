"""Non-blocking checks and an explicit opt-in for each new stratagem."""

import logging
import time
from datetime import datetime
from queue import Empty, SimpleQueue
from threading import Thread

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

import lang
import wiki_library as wiki
from macrolib import WIKI_ZH, catalog, directional

DAY_MS = 24 * 60 * 60 * 1000


def t(zh, en):
    return en if lang.English else zh


def note(text):
    label = QLabel(text)
    label.setStyleSheet("QLabel {color:#aebbc6; font-size:12px;}")
    return label


def _work(queue, folder, base, selected):
    # Do not hold any reference to the window or the Qt event loop here.
    try:
        if selected:
            missing, delay = wiki.approve(folder, base, selected)
            queue.put(("approved", missing, delay))
        else:
            wiki.check(folder, base)
            queue.put(("checked", 0, 0))
    except Exception as exc:
        logging.warning("Wiki operation failed (%s)", type(exc).__name__)
        if isinstance(exc, wiki.Backoff):
            queue.put(("limit", 0, exc.seconds))
        else:
            queue.put(
                ("save" if selected else "invalid" if isinstance(exc, ValueError) else "offline", 0, 0)
            )


class Updates(QObject):
    def __init__(self, win, folder):
        super().__init__(win)
        self.win = win
        self.folder = folder
        self.base = catalog()
        self.button = QPushButton()
        self.button.clicked.connect(self.open)
        self.dialog = None
        self.state = ""
        self.needs_refresh = False
        self.busy = False
        self.missing = 0
        self.next_allowed = 0
        self.results = SimpleQueue()
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.collect)
        self.daily = QTimer(self)
        self.daily.setTimerType(Qt.TimerType.PreciseTimer)
        self.daily.timeout.connect(self.check)
        self.checked, self.rows, self.count = 0, [], 0
        self.read()

    def start(self):
        self.daily.start(DAY_MS)
        self.check()

    def read(self):
        try:
            self.checked, self.rows, self.count = wiki.cached(self.folder, self.base)
        except (ValueError, OSError, RecursionError):
            self.state = "invalid"
        self.refresh()

    def refresh(self):
        text = t("配备库", "Library")
        if self.rows:
            text += f"  +{len(self.rows)}"
        self.button.setText(text)
        self.button.setObjectName("apply" if self.rows else "")
        self.button.style().unpolish(self.button)
        self.button.style().polish(self.button)
        if self.dialog:
            self.dialog.update_view()

    def open(self):
        if self.dialog is None:
            self.dialog = Review(self)
            self.dialog.finished.connect(self.closed)
        self.dialog.open()

    def closed(self):
        self.dialog.deleteLater()
        self.dialog = None

    def check(self):
        self.begin([])

    def begin(self, selected):
        if self.busy or self.win.quitting:
            return
        software = getattr(self.win, "software", None)
        if software and software.dialog and software.dialog.installing:
            return
        if not selected and time.monotonic() < self.next_allowed:
            self.state = "limit"
            self.refresh()
            return
        self.busy = True
        self.state = "adding" if selected else "checking"
        self.refresh()
        Thread(target=_work, args=(self.results, self.folder, self.base, selected), daemon=True).start()
        self.poll.start(120)

    def collect(self):
        try:
            status, self.missing, delay = self.results.get_nowait()
        except Empty:
            return
        self.poll.stop()
        self.busy = False
        self.state = status
        if delay or status != "approved":
            self.next_allowed = time.monotonic() + max(10, delay)
        old = {r["seq"] for r in self.rows}
        self.read()
        if status == "approved":
            self.needs_refresh = True
            self.refresh_if_idle()
        elif (
            status == "checked"
            and not self.dialog
            and self.win.tray.isVisible()
            and any(r["seq"] not in old for r in self.rows)
        ):
            self.win.tray.showMessage(
                t("有新配备待确认", "New stratagems available"),
                t("打开「配备库」查看，确认后加入。", "Review them in Library before adding."),
            )

    def refresh_if_idle(self):
        win = self.win
        if self.needs_refresh and not (win.pending or win.enabled or win.transferring or win.quitting):
            self.needs_refresh = False
            win.send("refresh")

    def message(self):
        messages = {
            "checking": ("正在检查 Wiki…", "Checking the Wiki…"),
            "adding": (
                "正在加入所选配备并读取可用图标…",
                "Adding your selection and fetching available icons…",
            ),
            "limit": ("请稍后再检查。", "Please wait before checking again."),
            "offline": ("暂时无法连接，沿用本地库。", "Could not connect. Using the local library."),
            "invalid": (
                "数据不完整或指令冲突，已保留本地库。",
                "Invalid data or conflicting codes. Local library retained.",
            ),
            "save": (
                "未能保存，请检查本地文件并重新检查更新。",
                "Could not save. Check local files and refresh.",
            ),
            "approved": ("已加入，可在配备列表中选择。", "Added to your picker."),
        }
        if self.state == "approved" and self.missing:
            return t(
                f"已加入。{self.missing} 项缺少图标，可手选或校准。",
                f"Added. {self.missing} missing icons. Pick manually or calibrate.",
            )
        if self.state in messages:
            return t(*messages[self.state])
        if self.rows:
            return t(
                "勾选要加入的配备。关闭窗口可稍后处理。", "Select items to add. Close to review later."
            )
        return t("没有待确认的配备。", "No stratagems pending review.")


class ItemCheck(QCheckBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        if self.isChecked():
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(QPen(QColor("#101316"), 2))
            y = self.height() // 2
            painter.drawLine(3, y, 6, y + 3)
            painter.drawLine(6, y + 3, 12, y - 4)
            painter.end()


class Review(QDialog):
    def __init__(self, updates):
        super().__init__(updates.win)
        self.updates = updates
        self.setWindowTitle(t("配备库", "Library"))
        self.resize(574, 464)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)
        header = QHBoxLayout()
        self.title = QLabel()
        self.title.setStyleSheet("QLabel {font-size:18px;font-weight:bold;}")
        header.addWidget(self.title, 1)
        self.now = QPushButton(t("立即检查", "Check now"))
        self.now.clicked.connect(updates.check)
        header.addWidget(self.now)
        layout.addLayout(header)
        self.history = note("")
        layout.addWidget(self.history)
        self.scroll = QScrollArea()
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.scroll, 1)
        self.status = QLabel()
        self.status.setStyleSheet("QLabel {color:#ffde72; font-size:13px;}")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        tip = note(
            t(
                "加入后按需下载图标。缺图可手选或校准，现有绑定保持不变。",
                "Adds available icons. Calibrate missing icons or pick manually. Bindings stay unchanged.",
            )
        )
        tip.setWordWrap(True)
        layout.addWidget(tip)
        foot = QHBoxLayout()
        source = note(
            f'<a style="color:#a7bfce" href="{wiki.SOURCE}">Helldivers Wiki</a> · '
            f'<a style="color:#a7bfce" href="{wiki.LICENSE}">CC BY-NC-SA 4.0</a>'
        )
        source.setOpenExternalLinks(True)
        foot.addWidget(source, 1)
        close = QPushButton(t("关闭", "Close"))
        close.clicked.connect(self.reject)
        foot.addWidget(close)
        self.confirm = QPushButton(t("确认加入所选", "Add selected"))
        self.confirm.setObjectName("apply")
        self.confirm.setAutoDefault(False)
        self.confirm.clicked.connect(self.submit)
        foot.addWidget(self.confirm)
        layout.addLayout(foot)
        self.items = None
        self.update_view()

    def render_rows(self, rows):
        self.items = rows
        self.boxes = []
        panel = QWidget()
        group = QVBoxLayout(panel)
        group.setSpacing(6)
        group.setContentsMargins(0, 0, 0, 0)
        for row in rows:
            frame = QFrame()
            frame.setObjectName("card")
            line = QHBoxLayout(frame)
            line.setContentsMargins(12, 7, 12, 7)
            name = row["name"]
            label = t(WIKI_ZH.get(name, name), name)
            button = ItemCheck()
            button.setAccessibleName(label)
            button.toggled.connect(self.sync)
            self.boxes.append((row, button))
            column = QVBoxLayout()
            column.setSpacing(2)
            button.setStyleSheet(
                "QCheckBox {background:transparent;spacing:10px;font-weight:bold;}"
                "QCheckBox:checked{color:#ffda47;}"
                "QCheckBox::indicator {width:13px;height:13px;border-radius:3px;"
                "border:1px solid #7f909d;background:#101316;}"
                "QCheckBox::indicator:hover {border-color:#ffda47;}"
                "QCheckBox::indicator:checked {border-color:#ffda47;background:#ffda47;}"
            )
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setText(
                button.fontMetrics()
                .elidedText(label, Qt.TextElideMode.ElideRight, 284)
                .replace("&", "&&")
            )
            button.setToolTip(name)
            column.addWidget(button)
            tag = (
                t("限时活动", "Limited event")
                if row["event"]
                else {
                    "支": t("支援", "Supply"),
                    "防": t("防御", "Defense"),
                    "轨": t("轨道", "Orbital"),
                    "鹰": t("飞鹰", "Eagle"),
                }[row["group"]]
            )
            sub = note("")
            sub.setIndent(25)
            sub.setText(
                sub.fontMetrics().elidedText(
                    tag + "  ·  " + row["source"], Qt.TextElideMode.ElideRight, 272
                )
            )
            column.addWidget(sub)
            line.addLayout(column, 1)
            arrows = QLabel(directional(row["seq"], name).arrows.replace(" ", ""))
            arrows.setStyleSheet('QLabel {font:bold 16px "Segoe UI Symbol";color:#c1d2de;}')
            line.addWidget(arrows)
            group.addWidget(frame)
        if not rows:
            empty = note(t("暂无新配备", "No new stratagems"))
            empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            group.addWidget(empty, 1)
        group.addStretch()
        self.scroll.setWidget(panel)

    def update_view(self):
        up = self.updates
        if self.items != up.rows:
            self.render_rows(up.rows)
        self.title.setText(
            t(f"配备库  ·  {len(up.base) + up.count} 项", f"Library  ·  {len(up.base) + up.count} items")
        )
        when = datetime.fromtimestamp(up.checked).strftime("%m-%d %H:%M") if up.checked else "—"
        self.history.setText(
            t(
                f"上次检查成功  {when}    /    启动时及运行中每 24 小时检查",
                f"Last checked  {when}    /    On launch and every 24 hours while running",
            )
        )
        self.now.setEnabled(not up.busy)
        self.sync()

    def selected(self):
        return [row for row, box in self.boxes if box.isChecked()]

    def sync(self):
        up = self.updates
        win = up.win
        idle = not (win.enabled or win.pending or win.transferring or win.quitting)
        self.scroll.setEnabled(not up.busy)
        self.confirm.setEnabled(idle and not up.busy and bool(self.selected()))
        self.status.setText(
            t("请先暂停自动切换再加入配备。", "Pause auto mode before adding items.")
            if win.enabled and self.items
            else up.message()
        )

    def submit(self):
        self.sync()
        if self.confirm.isEnabled():
            self.updates.begin(self.selected())
