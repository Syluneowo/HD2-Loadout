"""Program updates are independent of the Wiki, recognition and input services."""

from queue import Empty, SimpleQueue
from threading import Thread

from PySide6.QtCore import QObject, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

import lang
import project
from presets import read_json, save_json

DAY = 24 * 60 * 60 * 1000


def t(zh, en):
    return en if lang.English else zh


def _fetch(queue):
    # No window reference on the worker thread. Closing the app never waits on DNS.
    try:
        queue.put(project.latest())
    except Exception:
        queue.put(None)


class SoftwareUpdates(QObject):
    def __init__(self, parent, folder):
        super().__init__(parent)
        self.path = folder / "software_updates.json"
        try:
            self.auto = read_json(self.path).get("automatic", True) is True
        except (ValueError, OSError, RecursionError):
            self.auto = False
        self.button = QPushButton(parent)
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(self.open)
        self.dialog = None
        self.tag = None
        self.failed = False
        self.results = SimpleQueue()
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.collect)
        self.daily = QTimer(self)
        self.daily.setTimerType(Qt.TimerType.PreciseTimer)
        self.daily.timeout.connect(self.check)
        self.refresh()

    @property
    def newer(self):
        return self.tag is not None and project.version(self.tag) > project.version(project.TAG)

    def start(self):
        if self.auto:
            self.daily.start(DAY)
            self.check()

    def check(self):
        if self.poll.isActive():
            return
        self.poll.start(120)
        self.refresh()
        Thread(target=_fetch, args=(self.results,), daemon=True, name="Check HD2-Loadout").start()

    def collect(self):
        try:
            tag = self.results.get_nowait()
        except Empty:
            return
        self.poll.stop()
        self.failed = tag is None
        if tag:
            self.tag = tag
        self.refresh()

    def refresh(self):
        action = t("新版 ", "Update ") + self.tag if self.newer else t("检查更新", "Check for updates")
        self.button.setText(f"{project.TAG}   ·   {project.AUTHOR}   ·   {action}")
        color = "#ffda47" if self.newer else "#bac5cd"
        self.button.setStyleSheet(
            "QPushButton {background:transparent; border:none; padding:2px 6px; font-size:12px;"
            "color:" + color + ";} QPushButton:hover {color:#ffda47; background:#22282e;}"
            "QPushButton:focus {color:#ffda47;}"
        )
        self.button.setToolTip(t("关于与更新", "About & updates"))
        if self.dialog:
            self.dialog.refresh()

    def open(self):
        if self.dialog:
            self.dialog.raise_()
            return
        self.dialog = About(self)
        self.dialog.finished.connect(self.closed)
        self.dialog.open()
        self.check()

    def closed(self, _result):
        self.dialog.deleteLater()
        self.dialog = None


class About(QDialog):
    def __init__(self, updates):
        super().__init__(updates.parent())
        self.updates = updates
        self.setWindowIcon(self.parent().windowIcon())
        self.setFixedWidth(506)
        self.setMinimumHeight(318)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 21, 22, 18)
        layout.setSpacing(13)
        top = QHBoxLayout()
        icon = QLabel()
        icon.setPixmap(self.windowIcon().pixmap(44, 44))
        top.addWidget(icon)
        top.addSpacing(5)
        heading = QVBoxLayout()
        heading.setSpacing(3)
        title = QLabel("HD2-Loadout")
        title.setStyleSheet("font-size:21px;font-weight:bold;")
        heading.addWidget(title)
        author = QLabel(f"by {project.AUTHOR}    ·    MIT")
        author.setStyleSheet("font-size:13px;color:#bac5cd;")
        heading.addWidget(author)
        top.addLayout(heading)
        top.addStretch()
        tag = QLabel(project.TAG)
        tag.setObjectName("tag")
        top.addWidget(tag, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(top)

        self.project_link = QPushButton(project.PROJECT + "   ↗")
        self.project_link.setObjectName("muted")
        self.project_link.setStyleSheet(
            "QPushButton#muted {text-align:left; padding:2px 0; color:#a7cdf4;}"
            "QPushButton#muted:hover {color:#ffda47;}"
        )
        self.project_link.setCursor(Qt.CursorShape.PointingHandCursor)
        self.project_link.clicked.connect(lambda: self.browse(project.PROJECT))
        layout.addWidget(self.project_link)
        card = QFrame()
        card.setObjectName("card")
        panel = QVBoxLayout(card)
        panel.setContentsMargins(14, 14, 14, 14)
        panel.setSpacing(8)
        self.status = QLabel()
        self.status.setWordWrap(True)
        panel.addWidget(self.status)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setStyleSheet("font-size:13px;color:#c3cfd7;")
        panel.addWidget(self.info)
        layout.addWidget(card)
        self.auto = QCheckBox()
        self.auto.setStyleSheet("QCheckBox {spacing:7px; font-size:13px; color:#cbd4db;}")
        self.auto.setChecked(updates.auto)
        self.auto.toggled.connect(self.set_auto)
        layout.addWidget(self.auto)
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.setStyleSheet("font-size:12px;color:#ffae8b;")
        self.error.hide()
        layout.addWidget(self.error)
        actions = QHBoxLayout()
        self.check = QPushButton()
        self.check.clicked.connect(updates.check)
        actions.addWidget(self.check)
        actions.addStretch()
        self.releases = QPushButton()
        self.releases.setObjectName("apply")
        self.releases.clicked.connect(self.visit_release)
        actions.addWidget(self.releases)
        self.back = QPushButton()
        self.back.clicked.connect(self.accept)
        self.back.setDefault(True)
        actions.addWidget(self.back)
        layout.addLayout(actions)
        self.refresh()

    def refresh(self):
        up = self.updates
        self.setWindowTitle(t("关于与更新", "About & updates"))
        self.auto.setText(t("启动时及运行期间每 24 小时检查一次", "Check at startup and every 24 hours"))
        self.back.setText(t("关闭", "Close"))
        busy = up.poll.isActive()
        self.check.setEnabled(not busy)
        self.check.setText(t("检查中…", "Checking…") if busy else t("检查更新", "Check for updates"))
        self.releases.setText(
            t("查看新版 ↗", "View update ↗") if up.newer else t("发行页面 ↗", "Releases ↗")
        )
        if busy:
            status = t("正在检查 GitHub 发行版…", "Checking GitHub Releases…")
        elif up.failed:
            status = t("暂时无法确认最新版本", "Could not verify the latest version")
        elif up.newer:
            status = t("发现新版本 ", "Update available  ") + up.tag
        else:
            status = t("当前没有可用更新", "No newer version available")
        self.status.setText(status)
        color = "#c3cfd7" if busy else "#ffa978" if up.failed else "#ffda47" if up.newer else "#91deba"
        self.status.setStyleSheet(f"font-weight:bold;font-size:16px;color:{color};")
        if up.failed and not busy:
            info = t(
                "请稍后重试，或打开 GitHub 发行页面核对。现有功能可继续使用。",
                "Retry later or check GitHub Releases in your browser. You can keep using the app.",
            )
        elif up.newer:
            info = t(
                "在发行页面下载 Windows x64 包，解压到新目录。请先备份个人配置和识别样本。",
                "Download the Windows x64 ZIP from the release page. Back up your settings and templates, then extract into a new folder.",
            )
        else:
            info = t(
                "只检查程序版本，下载和安装由你决定。配备数据请在「配备库」中更新。",
                "You choose when to download and install. Use Library to update stratagems separately.",
            )
        self.info.setText(info)
        self.adjustSize()

    def set_auto(self, enabled):
        up = self.updates
        try:
            save_json(up.path, {"automatic": enabled})
        except OSError:
            self.auto.blockSignals(True)
            self.auto.setChecked(up.auto)
            self.auto.blockSignals(False)
            self.error.setText(
                t("无法保存设置，请检查目录权限。", "Could not save. Check folder permissions.")
            )
            self.error.show()
            return
        up.auto = enabled
        if enabled:
            up.daily.start(DAY)
        else:
            up.daily.stop()
        self.error.hide()

    def visit_release(self):
        up = self.updates
        self.browse(project.release_page(up.tag) if up.newer and not up.failed else project.RELEASES)

    def browse(self, url):
        if not QDesktopServices.openUrl(QUrl(url)):
            self.error.setText(
                t("无法打开浏览器，请复制链接。", "Copy this link into your browser.") + "\n" + url
            )
            self.error.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            self.error.show()
