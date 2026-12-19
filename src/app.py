import os
import sys
import time
import traceback
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QLockFile, QPointF, QRectF, Qt, QThread, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QIcon,
    QImage,
    QKeySequence,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QShortcut,
)
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from engine import Engine
from macrolib import ASSETS, KEYS
from vision import Scan, features

ALIGN = Qt.AlignmentFlag
GOLD = "#ffda47"
WHITE = "#f2f4f7"
DIM = "#9ba5b1"
APPDIR = (
    Path(sys.executable).parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent.parent
) / "data"
BRIEF = "绝地潜兵 2 配备助手"
STYLE = """
QWidget { background:#101316; color:#edf1f4; font-family:"Microsoft YaHei UI"; font-size:14px; }
QLabel { background:transparent; border:none; }
QToolTip { color:#eceff3; background:#22272c; padding:6px; border:1px solid #454d56; }
QFrame#hero { border:1px solid #343a40; border-radius:12px; background:#1d2227; }
QFrame#card { border:1px solid #30363c; border-radius:10px; background:#181d21; }
QLabel#tag { color:#aab6bf; background:#22292e; border:1px solid #343b40; padding:5px 11px; border-radius:11px; font-size:12px; }
QLabel#chip { background:#2c3339; color:#f0f3f5; border:1px solid #434b53; border-bottom:3px solid #424a51; border-radius:6px; font: bold 17px "Segoe UI"; padding:3px 9px; }
QPushButton, QComboBox { background:#22282e; border:1px solid #373f47; border-radius:7px; padding:8px 15px; font-weight:500; }
QPushButton:hover, QComboBox:hover { background:#2d353d; border:1px solid #586570; }
QPushButton:pressed { background:#161d22; }
QPushButton:focus { border:1px solid #ffe077; }
QPushButton:disabled { color:#626b74; background:#191d22; border-color:#252b30; }
QPushButton#start { background:#ffda47; color:#151819; border:none; font-weight:bold; font-size:16px; padding:13px 22px; }
QPushButton#start:hover {background:#ffe57c;}
QPushButton#start:disabled {background:#967f36; color:#433a21;}
QPushButton#pause { background:#313940; border:1px solid #535f69; font-size:16px; padding:12px 22px; }
QPushButton#pause:hover { background:#404b52; }
QPushButton#muted { background:transparent; color:#bac5cd; border:none; padding:6px 4px; font-size:13px; }
QPushButton#muted:hover { color:#ffda47; }
QMenu { border:1px solid #48505b; padding:5px; }
QMenu::item { padding:9px 20px; }
QMenu::item:selected { background:#3f4a55; }
QComboBox QAbstractItemView { selection-background-color:#3c454c; }
"""


def icon_pix(sz=80):
    pm = QPixmap(sz, sz)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(sz / 80, sz / 80)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(GOLD))
    p.drawRoundedRect(QRectF(1, 1, 78, 78), 17, 17)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor("#14191b"), 5))
    p.drawEllipse(QPointF(40, 40), 21, 21)
    for x, y in [(1, 0), (0, 1), (-1, 0), (0, -1)]:
        p.drawLine(40 + x * 13, 40 + y * 13, 40 + x * 31, 40 + y * 31)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#14191b"))
    p.drawPolygon(QPolygonF([QPointF(40, 31), QPointF(49, 40), QPointF(40, 49), QPointF(31, 40)]))
    p.end()
    return pm


def label(txt="", size=14, color=WHITE, bold=False, align=None):
    v = QLabel(txt)
    v.setTextFormat(Qt.TextFormat.PlainText)
    v.setStyleSheet(f"color:{color};font-size:{size}px;font-weight:{'bold' if bold else 'normal'};")
    if align:
        v.setAlignment(align)
    return v


def button(text, fn, obj=""):
    b = QPushButton(text)
    b.setObjectName(obj)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(fn)
    return b


def row(spacing=10):
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(spacing)
    return layout


def preview(patch, size=68):
    bgr = np.ascontiguousarray(patch[:, :, :3])
    im = QImage(bgr.data, bgr.shape[1], bgr.shape[0], bgr.strides[0], QImage.Format.Format_BGR888)
    return QPixmap.fromImage(im).scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


def thumb(seq, sz=78):
    pm = QPixmap(str(ASSETS / "icons" / (seq + ".png")))
    if pm.isNull():
        return pm
    im = pm.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    data = np.frombuffer(im.bits(), dtype=np.uint8).reshape((im.height(), im.bytesPerLine() // 4, 4))
    # Only the colored and white reference marks are drawn on the card.
    data[:, :, 3] = np.clip((data[:, :, :3].max(axis=2).astype(float) - 42) * 3, 0, 255).astype("uint8")
    return QPixmap.fromImage(im).scaled(
        sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


class Card(QFrame):
    def __init__(self, index, key):
        super().__init__()
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 14, 15, 16)
        root.setSpacing(6)
        top = row()
        chip = QLabel(key)
        chip.setObjectName("chip")
        top.addWidget(chip)
        top.addStretch()
        top.addWidget(label("0" + str(index), 14, "#87919c", True))
        root.addLayout(top)
        self.image = label("＋", 33, "#57626b", False, ALIGN.AlignCenter)
        self.image.setFixedHeight(86)
        root.addWidget(self.image)
        self.name = label("", 16, WHITE, True, ALIGN.AlignCenter)
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.name.setFixedHeight(27)
        root.addWidget(self.name)
        self.arrows = label("", 17, "#b6c1c9", False, ALIGN.AlignCenter)
        self.arrows.setStyleSheet('font: bold 18px "Segoe UI Symbol";color:#b8c4cd;')
        self.arrows.setMinimumHeight(27)
        self.arrows.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        root.addWidget(self.arrows)
        self.note = label("", 12, DIM, False, ALIGN.AlignCenter)
        self.note.setMinimumHeight(19)
        root.addWidget(self.note)
        self.paint_value(None)

    def paint_value(self, macro, hit=None, patch=None):
        if macro is None:
            self.name.setText("等待配备")
            self.image.setText("＋")
            self.arrows.setText("—")
            self.note.setText("空槽" if patch is not None else "尚未读取")
            self.note.setStyleSheet("color:#8f9ca6;font-size:12px;")
            return
        name = macro.name.partition(" - ")[2]
        self.name.setStyleSheet(f"font-weight:bold;font-size:{16 if len(name) < 9 else 13}px;")
        self.name.setText(name)
        self.name.setToolTip(macro.name)
        self.arrows.setText(macro.arrows if len(macro.seq) <= 7 else macro.arrows.replace(" ", ""))
        self.image.setPixmap(thumb(macro.seq) if hit is None or hit.ok else preview(patch))
        self.note.setText(
            ("相似度 " if hit.ok else "待确认 · ") + f"{hit.score:.0%}" if hit else "当前绑定"
        )
        self.note.setStyleSheet(
            "font-size:12px;color:" + ("#ffcf66" if hit and not hit.ok else "#9da9b4") + ";"
        )


class Window(QWidget):
    command = Signal(str, object)
    ending = Signal()

    def __init__(self, auto=False, initial=None):
        super().__init__()
        self.setWindowTitle(BRIEF)
        self.setWindowIcon(QIcon(icon_pix(128)))
        self.setMinimumSize(844, 542)
        self.resize(956, 585)
        self.setAcceptDrops(True)
        self.enabled = False
        self.pending = True
        self.preview_result = None
        self.initial = initial
        self.autostart = auto
        self.initialized = False
        self.lib = {}
        self.quitting = False
        self.cards = []
        main = QVBoxLayout(self)
        main.setContentsMargins(26, 22, 26, 19)
        main.setSpacing(14)
        title = row(12)
        logo = QLabel()
        logo.setPixmap(icon_pix(40))
        title.addWidget(logo)
        title.addWidget(label("配备助手", 23, WHITE, True))
        title.addWidget(label("HD2", 14, GOLD, True))
        title.addStretch()
        self.link = QLabel("正在读取手柄")
        self.link.setObjectName("tag")
        title.addWidget(self.link)
        title.addWidget(button("使用说明", self.help, "muted"))
        main.addLayout(title)
        hero = QFrame()
        hero.setObjectName("hero")
        hr = QHBoxLayout(hero)
        hr.setContentsMargins(21, 17, 20, 17)
        hr.setSpacing(17)
        hl = QVBoxLayout()
        hl.setSpacing(5)
        self.head = label("准备读取 HD2", 20, WHITE, True)
        self.sub = label("正在检查宏库和当前档位。", 13, "#abb6c1")
        self.sub.setWordWrap(True)
        self.sub.setMinimumHeight(23)
        hl.addWidget(self.head)
        hl.addWidget(self.sub)
        hr.addLayout(hl, 1)
        self.start = button("开始自动切换", self.toggle, "start")
        self.start.setMinimumWidth(172)
        hr.addWidget(self.start)
        main.addWidget(hero)
        section = row()
        self.source = label("战略配备", 16, WHITE, True)
        section.addWidget(self.source)
        self.column = label("", 13, DIM)
        section.addWidget(self.column)
        section.addStretch()
        section.addWidget(label("A   增援固定", 13, "#c5cfd7", True))
        section.addWidget(label(" /   20 ms", 13, DIM))
        main.addLayout(section)
        cards = row(12)
        for i, key in enumerate(KEYS.values(), 1):
            card = Card(i, key)
            self.cards.append(card)
            cards.addWidget(card, 1)
        main.addLayout(cards, 2)
        controls = row(9)
        self.readbtn = button("读取手柄", lambda: self.send("profile"))
        self.imgbtn = button("导入截图", self.pick)
        self.imgbtn.setToolTip("支持拖放图片和 Ctrl+V 粘贴。仅预览，绝不写入。")
        self.learnbtn = button("校准图标", self.teach)
        self.restorebtn = button("恢复原配置", self.restore)
        controls.addWidget(self.readbtn)
        controls.addWidget(self.imgbtn)
        controls.addWidget(self.learnbtn)
        controls.addStretch()
        controls.addWidget(self.restorebtn)
        main.addLayout(controls)
        bottom = row()
        self.stats = label("飞智八爪鱼 5  /  第 2 档 HD2", 12, DIM)
        bottom.addWidget(self.stats)
        bottom.addStretch()
        bottom.addWidget(label("仅本次连接生效  ·  不写入闪存", 12, DIM))
        main.addLayout(bottom)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        menu = QMenu(self)
        menu.addAction("打开配备助手", self.bring)
        self.trayact = menu.addAction("开始自动切换", self.toggle)
        menu.addAction("退出", self.finish)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(
            lambda why: (
                self.bring()
                if why
                in (
                    QSystemTrayIcon.ActivationReason.DoubleClick,
                    QSystemTrayIcon.ActivationReason.Trigger,
                )
                else None
            )
        )
        self.tray.setToolTip(BRIEF)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        QShortcut(QKeySequence.StandardKey.Paste, self, activated=self.paste)
        self.thread_ = QThread(self)
        self.worker = Engine(APPDIR)
        self.worker.moveToThread(self.thread_)
        self.command.connect(self.worker.run)
        self.ending.connect(self.worker.close)
        self.thread_.started.connect(self.worker.init)
        self.thread_.finished.connect(self.worker.deleteLater)
        self.worker.status.connect(self.status)
        self.worker.connected.connect(self.connection)
        self.worker.display.connect(self.display)
        self.worker.state.connect(self.set_active)
        self.worker.done.connect(self.finished)
        self.worker.ready.connect(self.on_ready)
        self.worker.notice.connect(self.notify)
        self.sync_buttons()
        self.thread_.start()

    def connection(self, msg):
        self.link.setText("●  " + msg)
        self.link.setStyleSheet("color:" + ("#8ed8b3" if "已连接" in msg else "#efc96b") + ";")

    def status(self, head, sub):
        self.head.setText(head)
        self.sub.setText(sub)
        self.tray.setToolTip(BRIEF + "\n" + head)

    def notify(self, message):
        if self.tray.isVisible():
            self.tray.showMessage(BRIEF, message, QSystemTrayIcon.MessageIcon.Information, 2400)

    def on_ready(self, library, count):
        self.lib = library
        self.stats.setText(f"飞智八爪鱼 5   /   第 2 档 HD2   /   {count} 个配备图标")

    def display(self, result, source):
        scan = isinstance(result, Scan)
        self.preview_result = result if scan and source == "截图预览" else None
        self.source.setText(source)
        self.column.setText(f"·  第 {result.column} 列" if scan and result.column else "")
        for i, card in enumerate(self.cards):
            if scan and result.hits:
                hit = result.hits[i]
                card.paint_value(self.lib.get(hit.seq), hit, result.patches[i])
            else:
                card.paint_value(self.lib.get(result[i]) if not scan else None)
        self.sync_buttons()

    def sync_buttons(self):
        self.trayact.setEnabled(not self.pending)
        self.start.setEnabled(not self.pending)
        for b in (self.imgbtn, self.readbtn, self.restorebtn):
            b.setEnabled(not self.enabled and not self.pending)
        self.learnbtn.setEnabled(
            not self.pending
            and not self.enabled
            and bool(self.preview_result and self.preview_result.patches)
        )

    def set_active(self, on):
        self.enabled = on
        self.start.setObjectName("pause" if on else "start")
        self.start.setText("暂停自动切换" if on else "开始自动切换")
        self.trayact.setText(self.start.text())
        self.start.style().unpolish(self.start)
        self.start.style().polish(self.start)
        self.sync_buttons()

    def finished(self):
        self.pending = False
        self.sync_buttons()
        if not self.initialized:
            self.initialized = True
            if self.initial:
                self.send("preview", self.initial)
            elif self.autostart:
                self.send("start")

    def send(self, op, data=None):
        if self.pending or self.quitting:
            return
        self.pending = True
        self.worker.can_apply = False
        self.sync_buttons()
        self.command.emit(op, data)

    def toggle(self):
        if not self.enabled:
            self.preview_result = None
            if self.source.text() == "截图预览":
                self.display(Scan(""), "战略配备")
        self.send("pause" if self.enabled else "start")

    def restore(self):
        self.send("restore")

    def pick(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "选择武装配置截图", "", "截图 (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if path:
            self.send("preview", path)

    def paste(self):
        if self.enabled or self.pending:
            return
        im = QApplication.clipboard().image()
        if im.isNull():
            return
        im = im.convertToFormat(QImage.Format.Format_RGB888)
        v = np.frombuffer(im.bits(), dtype=np.uint8).reshape(im.height(), im.bytesPerLine())
        self.send(
            "array",
            np.ascontiguousarray(v[:, : im.width() * 3].reshape(im.height(), im.width(), 3)[:, :, ::-1]),
        )

    def dragEnterEvent(self, event):
        if not self.enabled and event.mimeData().hasUrls() and event.mimeData().urls()[0].isLocalFile():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if not self.enabled:
            self.send("preview", event.mimeData().urls()[0].toLocalFile())
            event.acceptProposedAction()

    def teach(self):
        res = self.preview_result
        if self.enabled or not res or not res.patches:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("校准图标")
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(label("只为识别有误的图标指定正确宏", 17, WHITE, True))
        layout.addWidget(label("只保存选中格的小图。新样本会在下次识别时生效。", 13, DIM))
        choices = []
        for k, patch in zip(KEYS.values(), res.patches):
            line = row(14)
            line.addWidget(label(k, 16, GOLD, True))
            img = QLabel()
            img.setPixmap(preview(patch, 54))
            line.addWidget(img)
            cb = QComboBox()
            cb.setMaxVisibleItems(12)
            cb.addItem("不修改", None)
            eligible = features(patch)
            if eligible:
                for s, m in self.lib.items():
                    if (
                        m.name[0] != "任"
                        and {"支": 0, "轨": 2, "鹰": 2, "防": 1}.get(m.name[0]) == eligible[0]
                    ):
                        cb.addItem(m.name, s)
            else:
                cb.setEnabled(False)
            line.addWidget(cb, 1)
            layout.addLayout(line)
            choices.append(cb)
        foot = row()
        foot.addWidget(button("打开样本文件夹", self.open_samples, "muted"))
        foot.addStretch()
        foot.addWidget(button("取消", dlg.reject))
        foot.addWidget(button("保存样本", dlg.accept, "start"))
        layout.addLayout(foot)
        if not dlg.exec():
            return
        folder = APPDIR / "learned"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            n = 0
            for i, b in enumerate(choices):
                if s := b.currentData():
                    cv2.imencode(".png", res.patches[i])[1].tofile(str(folder / (s + "-user.png")))
                    n += 1
            self.status(f"已保存 {n} 个校准样本", "可重新导入原图检查结果。尚未写入手柄。")
        except Exception as e:
            self.status("样本保存失败", str(e))

    def open_samples(self):
        f = APPDIR / "learned"
        f.mkdir(parents=True, exist_ok=True)
        os.startfile(f)

    def help(self):
        QMessageBox.information(
            self,
            "使用说明",
            "1. 连接八爪鱼 5，先切到第 2 档 HD2。用自动切换时，请勿同时在空间站里编辑。\n\n"
            "2. 点击“开始自动切换”，回到游戏武装配置，选满后停留约 3 秒，等同步提示。图标从左到右绑定 M5、M6、X、Y，A 保持增援。\n\n"
            "3. 最小化后继续运行。暂停后可拖入完整截图或按 Ctrl+V 预览，识别有误可用“校准图标”。\n\n"
            "4. 暂停或退出会保留当前临时映射。用“恢复原配置”还原，或重启手柄回到上次在飞智里保存的配置。\n\n"
            "仅适用于已校准的玩家名、中文界面、16∶9 和当前 HUD 比例。",
        )

    def bring(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event):
        super().changeEvent(event)
        if (
            event.type() == event.Type.WindowStateChange
            and self.isMinimized()
            and hasattr(self, "tray")
            and self.tray.isVisible()
        ):
            QTimer.singleShot(0, self.hide)

    def closeEvent(self, event):
        if self.quitting:
            event.accept()
            return
        event.ignore()
        self.finish()

    def finish(self):
        if self.quitting:
            return
        self.quitting = True
        self.worker.can_apply = False
        self.worker.stopping = True
        self.setEnabled(False)
        self.head.setText("正在安全退出…")
        self.thread_.finished.connect(QApplication.instance().quit)
        self.ending.emit()
        self.tray.hide()


def diagnostic(file):
    # Package-level read-only check, also useful after moving the app.
    from capture import MSS

    log = APPDIR / "检查结果.txt"
    win = None
    try:
        with MSS():
            pass
        win = Window(False)
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        win.show()

        def settle():
            limit = time.monotonic() + 8
            while win.pending and time.monotonic() < limit:
                QApplication.processEvents()
                time.sleep(0.015)
            if win.pending:
                raise RuntimeError("界面响应超时")
            QApplication.processEvents()

        settle()
        lines = [win.head.text(), win.sub.text(), win.stats.text()]
        if file:
            win.send("preview", file)
            settle()
            lines.extend([win.head.text(), win.sub.text()])
            lines.extend(
                key + "  " + card.name.text() + "  " + card.note.text()
                for key, card in zip(KEYS.values(), win.cards)
            )
            win.grab().save(str(APPDIR / "识别预览.png"))
        log.write_text("\n".join(lines) + "\n", "utf-8-sig")
    except Exception:
        log.write_text(traceback.format_exc(), "utf-8-sig")
        raise
    finally:
        if win:
            win.finish()
            win.thread_.wait(8000)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName(BRIEF)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    APPDIR.mkdir(exist_ok=True, parents=True)
    lock = QLockFile(str(APPDIR / "app.lock"))
    if not lock.tryLock(60):
        QMessageBox.information(None, BRIEF, "配备助手已在运行，请从任务栏通知区域打开。")
        return
    file = next(
        (
            Path(x)
            for x in sys.argv[1:]
            if Path(x).is_file() and Path(x).suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp")
        ),
        None,
    )
    if "--check" in sys.argv:
        diagnostic(file)
        lock.unlock()
        return
    win = Window("--auto" in sys.argv, file)
    win.show()
    app.exec()
    if win.thread_.isRunning():
        win.worker.can_apply = False
        win.worker.stopping = True
        win.ending.emit()
        win.thread_.wait()
    lock.unlock()


if __name__ == "__main__":
    main()
