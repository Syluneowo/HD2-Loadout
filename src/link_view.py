"""Open the two public GitHub destinations and keep them readable if the browser exits."""

import ctypes as c
import re
from ctypes import wintypes as w
from queue import Empty, SimpleQueue
from threading import Thread
from urllib.parse import urljoin

from PySide6.QtCore import QByteArray, Qt, QTimer
from PySide6.QtGui import QColor, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

import lang
import link_content
import project


def t(zh, en):
    return en if lang.English else zh


class _ExecuteInfo(c.Structure):
    _fields_ = [
        ("size", w.DWORD),
        ("mask", w.ULONG),
        ("window", w.HWND),
        ("verb", w.LPCWSTR),
        ("file", w.LPCWSTR),
        ("parameters", w.LPCWSTR),
        ("directory", w.LPCWSTR),
        ("show", c.c_int),
        ("instance", w.HINSTANCE),
        ("id_list", c.c_void_p),
        ("class_name", w.LPCWSTR),
        ("key", w.HKEY),
        ("hotkey", w.DWORD),
        ("icon", w.HANDLE),
        ("process", w.HANDLE),
    ]


def _started(kernel, handle):
    # Existing browser instances may receive the URL without a new process.
    if not handle:
        return True
    try:
        result = kernel.WaitForSingleObject(handle, 1500)
        if result == 258:  # WAIT_TIMEOUT, still running
            return True
        code = w.DWORD()
        return bool(result == 0 and kernel.GetExitCodeProcess(handle, c.byref(code)) and code.value == 0)
    finally:
        kernel.CloseHandle(handle)


def launch(url, edge=False):
    """Wait briefly for an early crash on a worker thread, never on the GUI thread."""
    url = link_content.validate(url)
    shell = c.WinDLL("shell32").ShellExecuteExW
    shell.argtypes = [c.POINTER(_ExecuteInfo)]
    shell.restype = w.BOOL
    kernel = c.WinDLL("kernel32")
    kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    kernel.WaitForSingleObject.restype = w.DWORD
    kernel.GetExitCodeProcess.argtypes = [w.HANDLE, c.POINTER(w.DWORD)]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    ole = c.OleDLL("ole32")
    ole.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    try:
        info = _ExecuteInfo()
        info.size = c.sizeof(info)
        info.mask = 0x40 | 0x100  # SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC
        info.verb = "open"
        info.file = ("microsoft-edge:" if edge else "") + url
        info.show = 1
        return bool(shell(c.byref(info))) and _started(kernel, info.process)
    finally:
        ole.CoUninitialize.restype = None
        ole.CoUninitialize()


def _worker(queue, func, args):
    try:
        queue.put(func(*args))
    except Exception:
        queue.put(None)


class Task(QTimer):
    """Ignore late results after a new request or a dialog close."""

    def __init__(self, owner, done):
        super().__init__(owner)
        self.done = done
        self.timeout.connect(self.collect)

    def run(self, func, *args):
        self.results = SimpleQueue()
        self.start(80)
        Thread(target=_worker, args=(self.results, func, args), daemon=True).start()

    def collect(self):
        try:
            result = self.results.get_nowait()
        except Empty:
            return
        self.stop()
        self.done(result)


def _button(text, callback):
    btn = QPushButton(text)
    btn.setAutoDefault(False)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(callback)
    return btn


def _copy(button, url):
    QApplication.clipboard().setText(url)
    button.setText(
        t("已复制", "Copied") if QApplication.clipboard().text() == url else t("复制失败", "Copy failed")
    )


class Article(QTextBrowser):
    def loadResource(self, kind, url):
        # Do not fetch images or load local resources referenced by remote Markdown.
        return QByteArray()

    def render(self, text):
        doc = self.document()
        feature = QTextDocument.MarkdownFeature
        # Surround CJK emphasis with whitespace so Qt recognizes both delimiters.
        text = re.sub(r"\*\*([^*\n]+)\*\*", r" **\1** ", text)
        doc.setMarkdown(text, feature.MarkdownDialectGitHub | feature.MarkdownNoHTML)
        cursor = QTextCursor(doc)
        cursor.beginEditBlock()
        block = doc.begin()
        links = []
        while block.isValid():
            cursor.setPosition(block.position())
            heading = block.blockFormat().headingLevel()
            fmt = QTextBlockFormat()
            fmt.setTopMargin(12 if heading else 4)
            fmt.setBottomMargin(6)
            fmt.setLineHeight(134, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
            cursor.mergeBlockFormat(fmt)
            iterator = block.begin()
            while not iterator.atEnd():
                part = iterator.fragment()
                if part.isValid() and part.charFormat().isAnchor():
                    links.append((part.position(), part.length()))
                iterator += 1
            block = block.next()
        style = QTextCharFormat()
        style.setForeground(QColor("#94d4ff"))
        for start, length in links:
            cursor.setPosition(start)
            cursor.setPosition(start + length, QTextCursor.MoveMode.KeepAnchor)
            cursor.mergeCharFormat(style)
        cursor.endEditBlock()
        self.verticalScrollBar().setValue(0)


class Reader(QDialog):
    def __init__(self, parent, url, failed):
        super().__init__(parent)
        self.url = link_content.validate(url)
        self.failed = failed
        self.setWindowTitle(
            t("项目主页", "Project") if url == project.PROJECT else t("发行记录", "Releases")
        )
        self.resize(752, 552)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 16)
        layout.setSpacing(12)
        self.status = QLabel()
        self.status.setStyleSheet("font-size:13px;color:#ffda47;")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        address = QLabel(url)
        address.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        address.setStyleSheet("color:#a7cdf4;font-size:13px;")
        layout.addWidget(address)
        self.article = Article()
        self.article.setOpenExternalLinks(False)
        self.article.setOpenLinks(False)
        self.article.setStyleSheet(
            "QTextBrowser {background:#181d21;border:1px solid #343b40;border-radius:8px;padding:10px;}"
        )
        self.article.anchorClicked.connect(self.link)
        layout.addWidget(self.article, 1)
        row = QHBoxLayout()
        self.copy = _button(t("复制链接", "Copy link"), lambda: _copy(self.copy, self.url))
        self.edge = _button(t("用 Edge 打开 ↗", "Open in Edge ↗"), self.open_edge)
        row.addWidget(self.copy)
        row.addWidget(self.edge)
        row.addStretch()
        row.addWidget(_button(t("关闭", "Close"), self.accept))
        layout.addLayout(row)
        self.task = Task(self, self.loaded)
        self.browser = Task(self, self.launched)
        try:
            self.local = link_content.content_local(url, lang.English)
        except (OSError, ValueError):
            self.local = ""
        self.article.render(self.local)
        self.message(t("正在读取 GitHub…", "Loading GitHub…"))
        self.task.run(link_content.content_live, url, lang.English)

    def link(self, url):
        # Only the approved project and release URLs can be sent to the shell.
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        target = urljoin(project.PROJECT + "/blob/main/", url.toString())
        self.status.setText(t("正文链接（选中可复制） ", "Select to copy  ") + target)

    def message(self, msg):
        prefix = (
            t("浏览器未能启动，已在助手内打开。", "Browser launch failed. Viewing in the app. ")
            if self.failed
            else ""
        )
        self.status.setText(prefix + msg)

    def loaded(self, text):
        if text:
            self.article.render(text)
            self.message(t("内容来自 GitHub。", "Source  GitHub"))
        elif self.local:
            self.message(
                t("GitHub 暂不可用，显示随包文档。", "GitHub unavailable. Showing bundled documentation.")
            )
        else:
            self.message(
                t(
                    "暂时无法读取内容，请复制链接。",
                    "Unable to load this page. Copy the link to try later.",
                )
            )

    def open_edge(self):
        self.edge.setEnabled(False)
        self.browser.run(launch, self.url, True)

    def launched(self, ok):
        self.edge.setEnabled(True)
        self.status.setText(
            t("已请求 Edge 打开链接。", "Sent to Edge.")
            if ok
            else t("Edge 未能启动，可复制上方链接。", "Could not launch Edge. Copy the link above.")
        )


class LinkBar(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.task = Task(self, self.complete)
        self.reader = None
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.status = QLabel()
        self.status.setStyleSheet("font-size:13px;color:#bac5cd;")
        self.view = _button(t("助手内查看", "View in app"), lambda: self.read(False))
        self.copy = _button(t("复制链接", "Copy link"), lambda: _copy(self.copy, self.url))
        layout.addWidget(self.status, 1)
        layout.addWidget(self.view)
        layout.addWidget(self.copy)
        self.hide()

    def open(self, url):
        url = link_content.validate(url)
        if self.task.isActive() and self.url == url:
            return
        self.url = url
        self.copy.setText(t("复制链接", "Copy link"))
        self.copy.setToolTip(url)
        self.status.setText(t("正在打开浏览器…", "Opening browser…"))
        self.show()
        self.window().adjustSize()
        self.task.run(launch, url)

    def complete(self, ok):
        self.status.setText(
            t("页面没有打开？", "Page didn't open?")
            if ok
            else t("浏览器启动失败", "Browser launch failed")
        )
        if not ok and self.isVisible() and self.reader is None:
            self.read(True)

    def read(self, failed):
        if self.reader is not None:
            return
        self.task.stop()
        self.status.setText(
            t("项目主页", "Project") if self.url == project.PROJECT else t("发行记录", "Releases")
        )
        self.reader = Reader(self.window(), self.url, failed)
        self.reader.finished.connect(self.closed)
        self.reader.open()

    def closed(self, _result):
        self.reader.deleteLater()
        self.reader = None
