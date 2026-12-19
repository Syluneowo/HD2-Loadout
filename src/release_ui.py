"""Program updates are independent of the Wiki, recognition and input services."""

from queue import Empty, SimpleQueue
from threading import Event, Thread

from PySide6.QtCore import QObject, Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
)

import installer
import lang
import project
from link_view import LinkBar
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


def _prepare(queue, tag, cancel):
    def report(value):
        if cancel.is_set():
            raise installer.Cancelled
        queue.put(("progress", value))

    try:
        work = installer.stage(installer.ROOT, tag, report)
        queue.put(("ready", work))
    except installer.Cancelled:
        queue.put(("cancelled", None))
    except Exception:
        queue.put(("error", None))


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
        if self.poll.isActive() or (self.dialog and self.dialog.installing):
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
        self.installing = False
        self.cancel = Event()
        self.transfer = QTimer(self)
        self.transfer.timeout.connect(self.poll)
        self.queue = SimpleQueue()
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
        destinations = QHBoxLayout()
        destinations.addWidget(self.project_link, 1)
        self.releases = QPushButton()
        self.releases.setObjectName("apply")
        self.releases.setStyleSheet("QPushButton#apply {padding:5px 10px;font-size:13px;}")
        self.releases.setCursor(Qt.CursorShape.PointingHandCursor)
        self.releases.setAutoDefault(False)
        self.releases.clicked.connect(self.visit_release)
        destinations.addWidget(self.releases)
        layout.addLayout(destinations)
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
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setStyleSheet(
            "QProgressBar{border:1px solid #454d56;border-radius:4px;text-align:center;} QProgressBar::chunk{background:#347c68;}"
        )
        self.bar.hide()
        layout.addWidget(self.bar)
        self.auto = QCheckBox()
        self.auto.setStyleSheet("QCheckBox {spacing:7px; font-size:13px; color:#cbd4db;}")
        self.auto.setChecked(updates.auto)
        self.auto.toggled.connect(self.set_auto)
        layout.addWidget(self.auto)
        self.links = LinkBar(self)
        layout.addWidget(self.links)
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
        self.install = QPushButton(t("下载并更新", "Update now"))
        self.install.setObjectName("apply")
        self.install.setAutoDefault(False)
        self.install.clicked.connect(self.update_now)
        actions.addWidget(self.install)
        self.back = QPushButton()
        self.back.clicked.connect(self.reject)
        self.back.setDefault(True)
        actions.addWidget(self.back)
        layout.addLayout(actions)
        self.refresh()

    def refresh(self):
        if self.installing:
            return
        up = self.updates
        self.setWindowTitle(t("关于与更新", "About & updates"))
        self.auto.setText(t("启动时及运行期间每 24 小时检查一次", "Check at startup and every 24 hours"))
        self.back.setText(t("关闭", "Close"))
        busy = up.poll.isActive()
        self.check.setEnabled(not busy)
        available = up.newer and not busy and not up.failed and installer.portable(installer.ROOT)
        self.install.setVisible(available)
        self.auto.setEnabled(True)
        self.bar.hide()
        self.back.setEnabled(True)
        self.check.setText(t("检查中…", "Checking…") if busy else t("检查更新", "Check for updates"))
        self.releases.setText(
            t("查看新版 ↗", "View release ↗")
            if up.newer and not up.failed
            else t("发行页面 ↗", "Releases ↗")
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
        elif available:
            info = t(
                "下载并核验后，助手将自动关闭、更新并重启。保留方案、按键和识别样本。请先暂停自动模式并关闭快捷键。",
                "Pause detection and disable hotkeys. The app verifies the ZIP, keeps your data and restarts.",
            )
        elif up.newer:
            info = t(
                "在发行页面下载 Windows x64 包，解压到新目录。请先备份个人配置和识别样本。",
                "Download the Windows x64 ZIP from the release page. Back up your settings and templates, then extract into a new folder.",
            )
        else:
            info = t(
                "新版本可在这里下载并安装。更新后助手自动重启。配备数据请在「配备库」中更新。",
                "Install new releases here. The app restarts after an update. Use Library for stratagem updates.",
            )
        self.info.setText(info)
        self.info.setMinimumHeight(self.info.heightForWidth(self.width() - 76))
        self.adjustSize()

    def idle(self):
        win = self.parent()
        return not (
            win.pending
            or win.enabled
            or win.transferring
            or win.quitting
            or win.km.armed
            or win.updates.busy
            or win.updates.dialog
        )

    def warn(self, text):
        self.error.setText(text)
        self.error.show()
        self.adjustSize()

    def update_now(self):
        up = self.updates
        if self.installing or not up.newer or up.failed or up.poll.isActive():
            return
        if not self.idle():
            self.warn(
                t(
                    "请先暂停自动模式、关闭快捷键和配备库，等待后台任务完成再更新。",
                    "Pause detection, disable hotkeys, close Library and wait for background tasks.",
                )
            )
            return
        self.installing = True
        self.links.task.stop()
        self.links.hide()
        self.project_link.setEnabled(False)
        self.releases.setEnabled(False)
        self.error.hide()
        self.check.setEnabled(False)
        self.install.hide()
        self.auto.setEnabled(False)
        self.back.setText(t("取消更新", "Cancel update"))
        self.status.setText(t("正在下载 ", "Downloading ") + up.tag)
        self.info.setText(
            t(
                "下载完成后会核对 GitHub 提供的 SHA-256 校验值，再重启安装。",
                "The ZIP is checked against GitHub’s SHA-256 digest before restart.",
            )
        )
        self.bar.setValue(0)
        self.bar.show()
        self.cancel.clear()
        self.transfer.start(120)
        Thread(
            target=_prepare,
            args=(self.queue, up.tag, self.cancel),
            daemon=True,
            name="Download HD2-Loadout",
        ).start()

    def reject(self):
        if self.installing:
            self.cancel.set()
            self.back.setEnabled(False)
            self.status.setText(t("正在取消更新…", "Cancelling update…"))
            return
        super().reject()

    def poll(self):
        while True:
            try:
                outcome, value = self.queue.get_nowait()
            except Empty:
                return
            if outcome == "progress":
                self.bar.setValue(value)
                if value > 85 and not self.cancel.is_set():
                    self.status.setText(t("正在准备安装…", "Preparing update…"))
                continue
            self.transfer.stop()
            self.installing = False
            self.project_link.setEnabled(True)
            self.releases.setEnabled(True)
            if outcome == "ready":
                if not self.cancel.is_set() and self.idle():
                    try:
                        installer.start(value, self.parent().keyboard)
                    except (OSError, ValueError):
                        pass
                    else:
                        win = self.parent()
                        self.accept()
                        win.finish()
                        return
                installer.discard(value)
            self.refresh()
            if self.cancel.is_set():
                self.warn(t("已取消，原版本保持不变。", "Cancelled. Your current version is unchanged."))
            else:
                self.warn(
                    t(
                        "更新未完成，已保留当前版本。请检查网络、剩余空间和文件夹权限后重试。",
                        "The current version is unchanged. Check your connection, free space and folder permissions, then retry.",
                    )
                )
            return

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
        if not self.installing:
            self.links.open(url)
