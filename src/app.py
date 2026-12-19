import os
import sys
import time
import traceback
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QLockFile, QPoint, QPointF, QRectF, QSize, Qt, QThread, QTimer, Signal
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
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import km_settings
import lang
import project
from engine import Engine
from km_panel import Keyboard, load_mode, recommended, review, t
from lang import text as tr
from macrolib import ASSETS, BUTTONS, DATA, KEYS, selectable
from presets import Loadout, Presets, complete, load_keys, place, save_json, save_keys, swap
from release_ui import SoftwareUpdates
from vision import Scan, features
from wiki_ui import Updates

ALIGN = Qt.AlignmentFlag
GOLD = "#ffda47"
WHITE = "#f2f4f7"
DIM = "#9ba5b1"
APPDIR = DATA
BRIEF = "绝地潜兵 2 配备助手"
STYLE = """
QWidget { background:#101316; color:#edf1f4; font-family:"Microsoft YaHei UI"; font-size:14px; }
QLabel { background:transparent; border:none; }
QToolTip { color:#eceff3; background:#22272c; font:normal 12px "Microsoft YaHei UI"; padding:0 4px; border:1px solid #454d56; }
QFrame#hero { border:1px solid #343a40; border-radius:12px; background:#1d2227; }
QFrame#card { border:1px solid #30363c; border-radius:10px; background:#181d21; }
QFrame#card[edited="true"] { border:1px solid #cba936; background:#23241e; }
QFrame#card[highlight="true"] { border:1px solid #ffda47; background:#21282c; }
QFrame#card[drop="true"] { border:2px solid #ffda47; background:#343126; }
QLabel#ghost { background:#232a30; border:1px solid #ffda47; border-radius:10px; }
QLabel#icon { font-size:30px; color:#8897a4; }
QLabel#icon:focus { border:1px solid #ffda47; border-radius:7px; }
QLineEdit {padding:9px; border:1px solid #414a51;background:#1b2126;border-radius:6px;}
QLineEdit:focus {border-color:#ffda47;}
QListWidget {background:transparent; outline:0; border:none;}
QListWidget::item {background:#1b2127; border:1px solid #303a41; border-radius:8px; padding:4px;}
QListWidget::item:hover {background:#303940; border-color:#c4cad0;}
QListWidget::item:selected {background:#353325; border-color:#ffda47; color:#ffda47;}
QScrollBar:vertical {background:#181e23;width:9px;border-radius:4px;}
QScrollBar::handle:vertical {background:#515e69; min-height:32px;border-radius:4px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0px;}
QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {background:transparent;}
QPushButton#cat {font-size:13px;padding:6px 16px;}
QPushButton#cat:checked {background:#393625; color:#ffdf64; border-color:#9e8b42;}
QPushButton#apply {color:#ffda47; border-color:#9a813e; font-weight:bold; background:#2b291d;}
QPushButton#apply:hover {background:#443b1f;}
QPushButton#apply:disabled {color:#969278;border-color:#4c493d;background:#20211e;}
QLabel#tag { color:#aab6bf; background:#22292e; border:1px solid #343b40; padding:5px 11px; border-radius:11px; font-size:12px; }
QLabel#chip { background:#2c3339; color:#f0f3f5; border:1px solid #434b53; border-bottom:3px solid #424a51; border-radius:6px; font: bold 17px "Segoe UI"; padding:3px 9px; }
QPushButton, QComboBox { background:#22282e; border:1px solid #373f47; border-radius:7px; padding:8px 15px; font-weight:500; }
QPushButton:hover, QComboBox:hover { background:#2d353d; border:1px solid #586570; }
QPushButton:pressed { background:#161d22; }
QPushButton:focus { border:1px solid #ffe077; }
QPushButton:disabled { color:#626b74; background:#191d22; border-color:#252b30; }
QPushButton#choice { text-align:left; padding:8px 32px 8px 12px; }
QPushButton#choice:pressed { background:#34342b; border-color:#cba936; }
QPushButton#choice[keycap="true"] { background:#2c3339; font:bold 16px "Segoe UI"; padding:4px 30px 4px 14px; }
QPushButton#choice[keycap="true"]:hover { background:#374149; border-color:#84909b; }
QPushButton#choice[keycap="true"]:pressed { background:#34342b; border-color:#ffda47; }
QPushButton#mode {border-radius:0; font-size:13px; padding:8px 13px;}
QPushButton#mode[side="left"] {border-top-left-radius:7px; border-bottom-left-radius:7px;}
QPushButton#mode[side="right"] {border-top-right-radius:7px; border-bottom-right-radius:7px;}
QPushButton#mode:checked {color:#ffda47; background:#332e1d; border-color:#a38a3f; font-weight:bold;}
QPushButton#start { background:#ffda47; color:#151819; border:none; font-weight:bold; font-size:16px; padding:13px 22px; }
QPushButton#start:hover {background:#ffe57c;}
QPushButton#start:disabled {background:#967f36; color:#433a21;}
QPushButton#pause { background:#313940; border:1px solid #535f69; font-size:16px; padding:12px 22px; }
QPushButton#pause:hover { background:#404b52; }
QPushButton#muted { background:transparent; color:#bac5cd; border:none; padding:6px 4px; font-size:13px; }
QPushButton#muted:hover { color:#ffda47; }
QMenu { background:#1d2227; border:1px solid #414a53; padding:4px; }
QMenu::item { padding:9px 16px; border-radius:5px; }
QMenu#languages, QMenu#presets, QMenu#buttons { border-radius:7px; }
QMenu#languages::item { padding:9px 11px; }
QMenu#presets::item { padding:9px 34px 9px 12px; }
QMenu::item:selected { background:#333d46; }
QMenu::item:checked { color:#ffda47; }
QMenu::item:disabled { color:#aab6bf; }
QMenu::separator { height:1px; background:#373f47; margin:4px 8px; }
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


class ChoiceButton(QPushButton):
    """A text button with a scale-independent chevron and a shared popup anchor."""

    def __init__(self, text, on_click):
        super().__init__(text)
        self.setObjectName("choice")
        self.setMinimumWidth(106)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(on_click)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = "#bac5cd" if self.isEnabled() else "#626b74"
        pen = QPen(QColor(GOLD if self.isDown() else color), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.translate(self.width() - 17, self.height() / 2)
        if self.isDown():
            p.rotate(180)
        p.drawPolyline(QPolygonF([QPointF(-4, -2), QPointF(0, 2), QPointF(4, -2)]))
        p.end()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Down, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
        else:
            super().keyPressEvent(event)

    def choose(self, menu):
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        menu.setMinimumWidth(self.width())
        self.setDown(True)
        try:
            action = menu.exec(self.mapToGlobal(QPoint(0, self.height() + 5)))
            return action.data() if action else None
        finally:
            self.setDown(False)
            menu.deleteLater()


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
        pm = QPixmap(str(APPDIR / "learned" / (seq + "-user.png")))
    if pm.isNull():
        pm = QPixmap(str(APPDIR / "wiki" / "icons" / (seq + ".png")))
    if pm.isNull():
        return pm
    im = pm.toImage().convertToFormat(QImage.Format.Format_RGBA8888)
    data = np.frombuffer(im.bits(), dtype=np.uint8).reshape((im.height(), im.bytesPerLine() // 4, 4))
    # Only the colored and white reference marks are drawn on the card.
    data[:, :, 3] = np.clip((data[:, :, :3].max(axis=2).astype(float) - 42) * 3, 0, 255).astype("uint8")
    return QPixmap.fromImage(im).scaled(
        sz, sz, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )


class EquipmentIcon(QLabel):
    """Keep an internal drag inside this window. File drops remain available for calibration."""

    clicked = Signal()
    moved = Signal(QPoint)
    released = Signal(QPoint)
    cancelled = Signal()
    nudge = Signal(int)

    def __init__(self):
        super().__init__("＋")
        self.setObjectName("icon")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAlignment(ALIGN.AlignCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.origin = None
        self.moving = False

    def enterEvent(self, event):
        self.parent().mark("highlight", True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.parent().mark("highlight", False)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.globalPosition().toPoint()
            self.moving = False
            event.accept()

    def mouseMoveEvent(self, event):
        if self.origin is None:
            return
        pos = event.globalPosition().toPoint()
        if self.moving or (pos - self.origin).manhattanLength() >= QApplication.startDragDistance():
            self.moving = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.moved.emit(pos)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self.origin is None:
            return
        pos = event.globalPosition().toPoint()
        dragged = self.moving or (pos - self.origin).manhattanLength() >= QApplication.startDragDistance()
        self.reset()
        if dragged:
            self.released.emit(pos)
        elif self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def reset(self):
        self.moving = False
        self.origin = None
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.reset()
            self.cancelled.emit()
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit()
        elif event.modifiers() == Qt.KeyboardModifier.ControlModifier and key in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
        ):
            self.nudge.emit(-1 if key == Qt.Key.Key_Left else 1)
        else:
            super().keyPressEvent(event)


class Card(QFrame):
    edit = Signal(int)
    assign = Signal(int)

    def __init__(self, index, key):
        super().__init__()
        self.index = index - 1
        self.key = key
        self.setObjectName("card")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        root = QVBoxLayout(self)
        root.setContentsMargins(15, 14, 15, 16)
        root.setSpacing(6)
        top = row()
        self.keybtn = ChoiceButton(key, lambda: self.assign.emit(self.index))
        self.keybtn.setProperty("keycap", True)
        self.keybtn.setFixedWidth(78)
        top.addWidget(self.keybtn, 0, ALIGN.AlignVCenter)
        top.addStretch()
        top.addWidget(label(f"{index:02}", 13, "#8e9ca8", True), 0, ALIGN.AlignVCenter)
        root.addLayout(top)
        self.image = EquipmentIcon()
        self.image.clicked.connect(lambda: self.edit.emit(self.index))
        self.image.setFixedHeight(86)
        root.addWidget(self.image)
        self.name = label("", 16, WHITE, True, ALIGN.AlignCenter)
        self.name.setObjectName("stratagemName")
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.name.setFixedHeight(42)
        self.name.setWordWrap(True)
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

    def mark(self, name, value):
        if self.property(name) != value:
            self.setProperty(name, value)
            self.style().unpolish(self)
            self.style().polish(self)
            self.update()

    def paint_value(self, macro, hit=None, patch=None, dirty=False):
        self.keybtn.setText(self.key)
        self.keybtn.setAccessibleName(tr("选择按键") + " " + self.key)
        self.keybtn.setToolTip(tr("选择已占用的按键可互换"))
        self.image.setAccessibleName(self.key + " " + tr("选择配备"))
        self.image.setToolTip(tr("拖动或按 Ctrl + ← / → 交换"))
        self.mark("edited", dirty)
        if macro is None:
            self.name.setText(tr("等待配备"))
            self.name.setToolTip("")
            self.image.setText("＋")
            self.arrows.setText("—")
            self.note.setText(tr("空槽" if patch is not None else "尚未读取"))
            self.note.setStyleSheet("color:#8f9ca6;font-size:12px;")
            return
        name = lang.title(macro)
        self.image.setAccessibleName(self.key + " " + tr("选择配备") + " · " + name)
        size = 16 if len(name) < (16 if lang.English else 9) else 13
        self.name.setStyleSheet(f"QLabel#stratagemName {{font-weight:bold;font-size:{size}px;}}")
        self.name.setText(name)
        self.name.setToolTip(name)
        self.arrows.setText(macro.arrows if len(macro.seq) <= 7 else macro.arrows.replace(" ", ""))
        pix = thumb(macro.seq) if hit is None or hit.ok else preview(patch)
        if pix.isNull():
            self.image.setText("◇" if macro.wiki_title else "＋")
        else:
            self.image.setPixmap(pix)
        ok = "Match " if lang.English else "相似度 "
        uncertain = "Uncertain · " if lang.English else "待确认 · "
        self.note.setText(
            (ok if hit.ok else uncertain) + f"{hit.score:.0%}"
            if hit
            else tr("待载入" if dirty else "当前绑定")
        )
        self.note.setStyleSheet(
            "font-size:12px;color:" + ("#ffcf66" if dirty or (hit and not hit.ok) else "#9da9b4") + ";"
        )


class Picker(QDialog):
    def __init__(self, lib, seqs, index, parent):
        super().__init__(parent)
        self.lib = lib
        self.selection = seqs
        self.keys = parent.key_names()
        self.index = index
        self.chosen = None
        self.category = ""
        self.setWindowTitle(tr("选择配备"))
        self.resize(846, 609)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 15)
        layout.setSpacing(11)
        head = row()
        chip = QLabel(self.keys[index])
        chip.setObjectName("chip")
        head.addWidget(chip)
        head.addWidget(label(tr("选择配备"), 19, WHITE, True))
        head.addStretch()
        self.search = QLineEdit()
        self.search.setFixedWidth(386)
        self.search.setPlaceholderText(tr("搜索中文名、英文名或方向序列"))
        self.search.setClearButtonEnabled(True)
        head.addWidget(self.search)
        layout.addLayout(head)
        tabs = row(8)
        self.buttons = {}
        for cat, name in (("", "全部"), ("轨", "轨道"), ("鹰", "飞鹰"), ("支", "支援"), ("防", "防御")):
            b = button(tr(name), lambda checked=False, c=cat: self.choose_category(c), "cat")
            b.setAutoDefault(False)
            b.setCheckable(True)
            self.buttons[cat] = b
            tabs.addWidget(b)
        tabs.addStretch()
        self.total = label("", 12, DIM)
        tabs.addWidget(self.total)
        layout.addLayout(tabs)
        self.grid = QListWidget()
        self.grid.setViewMode(QListWidget.ViewMode.IconMode)
        self.grid.setMovement(QListWidget.Movement.Static)
        self.grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.grid.setUniformItemSizes(True)
        self.grid.setWordWrap(True)
        self.grid.setSpacing(5)
        self.grid.setIconSize(QSize(55, 55))
        self.grid.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.grid.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.grid.itemClicked.connect(self.select)
        self.grid.itemActivated.connect(self.select)
        layout.addWidget(self.grid, 1)
        foot = row()
        self.footer = label("", 13, DIM)
        foot.addWidget(self.footer)
        foot.addStretch()
        cancel = button(tr("取消"), self.reject)
        cancel.setAutoDefault(False)
        foot.addWidget(cancel)
        layout.addLayout(foot)
        self.grid.currentItemChanged.connect(self.details)
        self.search.textChanged.connect(self.fill)
        self.search.returnPressed.connect(lambda: self.select(self.grid.currentItem()))
        self.choose_category("")
        self.search.setFocus()

    def choose_category(self, c):
        self.category = c
        for k, b in self.buttons.items():
            b.setChecked(c == k)
        self.fill()

    def details(self, item, *_):
        if not item:
            return
        seq = item.data(Qt.ItemDataRole.UserRole)
        msg = lang.title(self.lib[seq]) + "     " + self.lib[seq].arrows
        if seq in self.selection and self.selection.index(seq) != self.index:
            key = self.keys[self.selection.index(seq)]
            msg += "    Swap with " + key if lang.English else "    与 " + key + " 交换"
        self.footer.setText(msg)

    def fill(self, *_):
        self.grid.clear()
        term = self.search.text().strip().lower()
        current = None
        for seq, m in self.lib.items():
            if not selectable(m) or self.category and m.name[0] != self.category:
                continue
            if (
                term
                and term
                not in (
                    m.name + " " + lang.english_title(m) + " " + seq + " " + m.arrows.replace(" ", "")
                ).lower()
            ):
                continue
            item = QListWidgetItem(QIcon(thumb(seq, 55)), lang.title(m))
            item.setData(Qt.ItemDataRole.UserRole, seq)
            item.setSizeHint(QSize(148, 104))
            item.setTextAlignment(ALIGN.AlignCenter)
            item.setToolTip(lang.title(m) + "   " + m.arrows)
            if seq == self.selection[self.index]:
                current = item
            self.grid.addItem(item)
        self.total.setText(str(self.grid.count()))
        self.footer.setText("")
        if not self.grid.count():
            self.footer.setText(tr("没有找到匹配的配备"))
        elif current and not term:
            self.grid.setCurrentItem(current)
        else:
            self.grid.setCurrentRow(0)

    def select(self, item):
        if item:
            self.chosen = item.data(Qt.ItemDataRole.UserRole)
            self.accept()


class Window(QWidget):
    command = Signal(str, object)
    ending = Signal()

    def __init__(self, auto=False, initial=None, keyboard=None):
        super().__init__()
        lang.load(APPDIR)
        self.keyboard = load_mode(APPDIR) if keyboard is None else keyboard
        self.km = Keyboard(self, APPDIR)
        if self.keyboard:
            self.km.load()
        self.setWindowIcon(QIcon(icon_pix(128)))
        self.setMinimumSize(912, 570)
        self.resize(990, 605)
        self.setAcceptDrops(True)
        self.enabled = False
        self.pending = True
        self.transferring = False
        self.device = {}
        self.selection = ("",) * 4
        self.key_error = False
        try:
            self.keys = load_keys(APPDIR)
        except (ValueError, OSError):
            self.keys = tuple(KEYS)
            self.key_error = True
        self.drop_index = None
        self.request = None
        self.read_layout = False
        self.last_scan = None
        self.source_id = "战略配备"
        self.msg = ("准备读取 HD2", "正在检查宏库和当前档位。")
        self.connection_id = "正在读取手柄"
        self.presets = Presets(APPDIR)
        self.after_pause = None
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
        title = row(10)
        logo = QLabel()
        logo.setPixmap(icon_pix(40))
        title.addWidget(logo)
        self.brand = label(tr("配备助手"), 23, WHITE, True)
        title.addWidget(self.brand)
        title.addWidget(label("HD2", 14, GOLD, True))
        title.addStretch()
        modes = row(0)
        self.pad_mode = button("", lambda: self.change_mode(False), "mode")
        self.km_mode = button("", lambda: self.change_mode(True), "mode")
        for b, side in ((self.pad_mode, "left"), (self.km_mode, "right")):
            b.setProperty("side", side)
            b.setCheckable(True)
            modes.addWidget(b)
        title.addLayout(modes)
        self.link = QLabel("正在读取手柄")
        self.link.setObjectName("tag")
        title.addWidget(self.link)
        self.updates = Updates(self, APPDIR)
        title.addWidget(self.updates.button)
        self.locale = ChoiceButton("", self.choose_language)
        title.addWidget(self.locale)
        self.helpbtn = button(tr("使用说明"), self.help, "muted")
        title.addWidget(self.helpbtn)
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
        self.ainfo = label(tr("A   增援固定"), 13, "#c5cfd7", True)
        section.addWidget(self.ainfo)
        self.timing = label(" /   20 ms", 13, DIM)
        section.addWidget(self.timing)
        main.addLayout(section)
        cards = row(12)
        for i, key in enumerate(self.keys):
            card = Card(i + 1, BUTTONS[key])
            card.keybtn.setFixedHeight(self.locale.sizeHint().height())
            card.edit.connect(self.edit)
            card.assign.connect(self.select_button)
            card.image.moved.connect(lambda pos, src=i: self.drag_icon(src, pos))
            card.image.released.connect(lambda pos, src=i: self.drop_icon(src, pos))
            card.image.cancelled.connect(self.cancel_drag)
            card.image.nudge.connect(lambda delta, src=i: self.exchange(src, src + delta))
            self.cards.append(card)
            cards.addWidget(card, 1)
        main.addLayout(cards, 2)
        self.ghost = QLabel(self)
        self.ghost.setObjectName("ghost")
        self.ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.ghost.setFixedSize(72, 72)
        self.ghost.setAlignment(ALIGN.AlignCenter)
        self.ghost.hide()
        controls = row(9)
        self.readbtn = button("读取手柄", self.read_or_configure)
        self.checkbtn = button("", lambda: review(self, self.km.config))
        self.applybtn = button(tr("载入手柄"), self.apply_manual, "apply")
        self.presetbtn = ChoiceButton(tr("我的方案"), self.open_presets)
        self.savebtn = button(tr("保存方案"), self.save_preset)
        self.learnbtn = button("校准图标", self.teach)
        self.restorebtn = button("恢复原配置", self.restore)
        controls.addWidget(self.readbtn)
        controls.addWidget(self.checkbtn)
        controls.addWidget(self.presetbtn)
        controls.addWidget(self.savebtn)
        controls.addWidget(self.learnbtn)
        controls.addStretch()
        controls.addWidget(self.restorebtn)
        controls.addWidget(self.applybtn)
        main.addLayout(controls)
        bottom = row()
        self.stats = label("飞智八爪鱼 5  /  第 2 档 HD2", 12, DIM)
        bottom.addWidget(self.stats)
        bottom.addStretch()
        self.software = SoftwareUpdates(self, APPDIR)
        bottom.addWidget(self.software.button)
        bottom.addStretch()
        self.session_info = label(tr("仅本次连接生效  ·  不写入闪存"), 12, DIM)
        bottom.addWidget(self.session_info)
        main.addLayout(bottom)
        self.tray = QSystemTrayIcon(self.windowIcon(), self)
        menu = QMenu(self)
        self.openact = menu.addAction(tr("打开配备助手"), self.bring)
        self.trayact = menu.addAction("开始自动切换", self.toggle)
        self.stopkeys = menu.addAction("", self.km.disable)
        self.quitact = menu.addAction(tr("退出"), self.finish)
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
        self.worker = Engine(APPDIR, keyboard=self.keyboard)
        self.worker.moveToThread(self.thread_)
        self.command.connect(self.worker.run)
        self.ending.connect(self.worker.close)
        self.thread_.started.connect(self.worker.init)
        self.thread_.finished.connect(self.worker.deleteLater)
        self.worker.status.connect(self.status)
        self.worker.connected.connect(self.connection)
        self.worker.display.connect(self.display)
        self.worker.state.connect(self.set_active)
        self.worker.busy.connect(self.set_busy)
        self.worker.done.connect(self.finished)
        self.worker.ready.connect(self.on_ready)
        self.worker.notice.connect(self.notify)
        self.refresh_labels()
        self.thread_.start()

    def key_names(self):
        return self.km.names() if self.keyboard else tuple(BUTTONS[k] for k in self.keys)

    def change_mode(self, keyboard):
        self.pad_mode.setChecked(not self.keyboard)
        self.km_mode.setChecked(self.keyboard)
        if self.keyboard == keyboard or self.pending or self.transferring or self.quitting:
            return
        self.worker.can_apply = False
        self.km.stop()
        if keyboard and (
            self.source_id in ("出战画面", "截图预览") or (self.last_scan and not self.last_scan.valid)
        ):
            self.selection = self.binding
        self.keyboard = keyboard
        self.last_scan = self.preview_result = None
        self.enabled = False
        self.device = {}
        self.read_layout = False
        self.after_pause = None
        if keyboard:
            self.km.load()
            if complete(self.km.seqs, self.lib):
                self.selection = self.km.seqs
            elif not complete(self.selection, self.lib):
                self.selection = ("",) * 4
            self.source_id = "键鼠配备"
            self.msg = ("键鼠模式已就绪", "选择四件配备或开始自动识别，启用快捷键前请核对游戏键位。")
        else:
            self.selection = ("",) * 4
            self.connection_id = "正在读取手柄"
            self.source_id = "战略配备"
            self.msg = ("准备读取 HD2", "正在检查宏库和当前档位。")
        try:
            save_json(APPDIR / "device_mode.json", {"mode": "keyboard" if keyboard else "controller"})
        except OSError as exc:
            self.msg = ("操作未完成", str(exc))
        self.send("mode", keyboard)
        self.refresh_labels()

    def read_or_configure(self):
        if self.keyboard:
            self.configure_keyboard()
        else:
            self.send("profile")

    def configure_keyboard(self):
        if self.keyboard and not self.defer_edit(self.configure_keyboard):
            self.km.settings()

    def choose_language(self):
        menu = QMenu(self.locale)
        menu.setObjectName("languages")
        for english, name in ((False, "简体中文"), (True, "English")):
            action = menu.addAction(name)
            action.setData(english)
            action.setCheckable(True)
            action.setChecked(english == lang.English)
        selected = self.locale.choose(menu)
        if selected is None or selected == lang.English:
            return
        try:
            lang.set_language(APPDIR, selected)
        except OSError as exc:
            self.status("操作未完成", str(exc))
            return
        self.refresh_labels()

    def refresh_labels(self):
        self.setWindowTitle(f"{tr(BRIEF)}  ·  {project.TAG}")
        self.brand.setText(tr("配备助手"))
        self.pad_mode.setText(t("手柄", "Apex 5"))
        self.km_mode.setText(t("键鼠", "KB/M") + " β")
        self.km_mode.setToolTip(t("键盘与鼠标 · 测试功能", "Keyboard and mouse · Beta"))
        self.pad_mode.setChecked(not self.keyboard)
        self.km_mode.setChecked(self.keyboard)
        self.checkbtn.setVisible(self.keyboard)
        self.checkbtn.setText(t("检查键位", "Check keys"))
        self.stopkeys.setText(t("关闭快捷键", "Disable hotkeys"))
        self.stopkeys.setVisible(self.keyboard)
        self.updates.refresh()
        self.software.refresh()
        self.locale.setText("English" if lang.English else "简体中文")
        self.locale.setAccessibleName(tr("语言") + " · " + self.locale.text())
        self.ainfo.setText(tr("A   增援固定"))
        self.session_info.setText(tr("仅本次连接生效  ·  不写入闪存"))
        for b, s in [
            (self.readbtn, "读取手柄"),
            (self.applybtn, "载入手柄"),
            (self.savebtn, "保存方案"),
            (self.helpbtn, "使用说明"),
            (self.learnbtn, "校准图标"),
            (self.restorebtn, "恢复原配置"),
            (self.openact, "打开配备助手"),
            (self.quitact, "退出"),
        ]:
            b.setText(tr(s))
        self.presetbtn.setText(tr("我的方案"))
        self.timing.setText(" /   20 ms")
        if self.keyboard:
            self.readbtn.setText(t("键鼠设置", "Key settings"))
            self.restorebtn.setText(t("恢复默认", "Defaults"))
            self.ainfo.setText(t("增援  ", "Reinforce  ") + km_settings.title(self.km.config.reinforce))
            self.timing.setText(f" /   {self.km.config.press_ms} + {self.km.config.gap_ms} ms")
            self.session_info.setText(
                t("仅游戏前台  ·  ", "In game only  ·  ") + self.km.config.pause + t(" 暂停", " to pause")
            )
        self.connection(self.connection_id)
        self.status(*self.msg)
        self.on_ready(self.lib, getattr(self, "count", 0))
        self.set_active(self.enabled)
        self.draw_cards()

    def connection(self, msg):
        self.connection_id = msg
        if self.keyboard:
            msg = (
                t("快捷键已启用", "Hotkeys on")
                if self.km.armed and not self.km.waiting
                else t("等待四格", "Waiting")
                if self.km.armed
                else t("快捷键已关闭", "Hotkeys off")
            )
            self.link.setText("●  " + msg)
            self.link.setStyleSheet(
                "QLabel {color:"
                + ("#8ed8b3" if self.km.armed and not self.km.waiting else "#c8cfd4")
                + ";}"
            )
            return
        self.link.setText("●  " + tr(msg))
        self.link.setStyleSheet("color:" + ("#8ed8b3" if "已连接" in msg else "#efc96b") + ";")

    def status(self, head, sub):
        self.msg = (head, sub)
        self.head.setText(tr(head))
        self.sub.setText(tr(sub))
        self.tray.setToolTip(tr(BRIEF) + "\n" + tr(head))

    def notify(self, message):
        if self.tray.isVisible():
            if isinstance(message, tuple):
                message = "  ·  ".join(
                    key + " " + lang.title(self.lib[s]) for key, s in zip(self.key_names(), message)
                )
            self.tray.showMessage(tr(BRIEF), tr(message), QSystemTrayIcon.MessageIcon.Information, 2400)

    def on_ready(self, library, count):
        self.lib = library
        self.count = count
        if self.keyboard:
            if library and (not self.initialized or self.request == "mode"):
                self.source_id = "键鼠配备"
                if complete(self.km.seqs, library):
                    self.selection = self.km.seqs
                elif not complete(self.selection, library):
                    self.selection = ("",) * 4
                self.draw_cards()
            hold = km_settings.title(self.km.config.hold)
            self.stats.setText(
                t(
                    f"按住 {hold} + 槽位键   /   {count} 个图标",
                    f"Hold {hold} + slot key   /   {count} icons",
                )
            )
            if self.request == "refresh":
                self.draw_cards()
            return
        if self.request == "refresh":
            self.draw_cards()
        self.stats.setText(
            f"Flydigi Apex 5   /   Slot 2 HD2   /   {count} icons"
            if lang.English
            else f"飞智八爪鱼 5   /   第 2 档 HD2   /   {count} 个配备图标"
        )

    @property
    def binding(self):
        if self.keyboard:
            return self.km.seqs
        return tuple(self.device.get(k, "") for k in self.keys)

    def device_order(self, preferred):
        # Keep common buttons in place. The remaining physical bindings fill gaps
        # when a saved layout differs from the controller after a power cycle.
        extras = iter(
            k for k in dict.fromkeys((*KEYS, *BUTTONS)) if k in self.device and k not in preferred
        )
        return tuple(k if k in self.device else next(extras, k) for k in preferred)

    def display(self, result, source):
        if self.keyboard and source in ("手柄当前配置", "手柄已回读", "出战画面"):
            return
        if source == "已匹配四格配备" and (
            not self.keyboard or not self.enabled or self.pending or self.quitting or not result.valid
        ):
            return
        self.source_id = source
        self.last_scan = result if isinstance(result, Scan) else None
        self.preview_result = self.last_scan if source == "截图预览" else None
        if self.last_scan:
            self.selection = result.seqs if result.hits else ("",) * 4
            if source == "手柄已回读":
                self.device = dict(zip(self.keys, self.selection))
            elif source == "已匹配四格配备":
                self.km.activate(self.selection)
        elif source == "手柄当前配置":
            self.device = dict(result)
            order = self.device_order(tuple(KEYS) if self.request == "restore" else self.keys)
            self.read_layout = self.request in ("profile", "restore")
            if self.read_layout or self.key_error:
                self.keys = order
            self.selection = tuple(self.device.get(k, "") for k in order)
            if self.device and order != self.keys:
                self.source_id = "手动配备"
        else:
            self.selection = tuple(result)
        self.draw_cards()

    def draw_cards(self):
        self.source.setText(tr(self.source_id))
        scan = self.last_scan
        self.column.setText(
            (f"·  Column {scan.column}" if lang.English else f"·  第 {scan.column} 列")
            if scan and scan.column
            else ""
        )
        keys = self.key_names()
        for i, card in enumerate(self.cards):
            card.key = keys[i]
            card.keybtn.setFixedWidth(132 if self.keyboard else 78)
            if scan and scan.hits:
                hit = scan.hits[i]
                card.paint_value(self.lib.get(hit.seq), hit, scan.patches[i])
            else:
                card.paint_value(
                    self.lib.get(self.selection[i]), dirty=self.selection[i] != self.binding[i]
                )
                if self.keyboard:
                    card.note.setText(
                        t("已启用", "Enabled")
                        if self.km.armed and not self.km.waiting
                        else t("待启用", "Inactive")
                        if self.selection[i] in self.lib
                        else t("点击图标选择", "Click to choose")
                    )
        self.sync_buttons()

    def set_busy(self, busy):
        if self.transferring != busy:
            self.transferring = busy
            self.sync_buttons()
            self.updates.refresh_if_idle()

    def sync_buttons(self):
        idle = not self.pending and not self.transferring and not self.quitting
        manual = idle and not self.enabled
        self.pad_mode.setEnabled(idle)
        self.km_mode.setEnabled(idle)
        self.checkbtn.setEnabled(idle)
        self.trayact.setEnabled(idle)
        self.start.setEnabled(idle)
        for b in (self.readbtn, self.restorebtn, self.presetbtn):
            b.setEnabled(manual)
        for card in self.cards:
            card.setEnabled(idle and bool(self.lib))
        if not idle:
            self.cancel_drag()
        ok = (
            manual
            and complete(self.selection, self.lib)
            and self.preview_result is None
            and (not self.last_scan or self.last_scan.valid)
        )
        self.applybtn.setEnabled(ok)
        if self.keyboard:
            self.connection(self.connection_id)
            self.stopkeys.setEnabled(self.km.armed)
            self.readbtn.setEnabled(idle)
            self.applybtn.setText(
                t("关闭快捷键", "Disable hotkeys") if self.km.armed else t("启用快捷键", "Enable hotkeys")
            )
            self.applybtn.setEnabled(self.km.armed or (idle and (ok or self.enabled)))
        self.savebtn.setEnabled(ok)
        self.learnbtn.setVisible(bool(self.preview_result and self.preview_result.patches))
        self.learnbtn.setEnabled(manual)
        if self.updates.dialog:
            self.updates.dialog.sync()

    def defer_edit(self, callback):
        if self.pending or self.transferring or self.quitting:
            return True
        if self.enabled:
            self.after_pause = callback
            self.send("pause")
            return True
        return False

    def stage_keys(self, keys, seqs):
        try:
            save_keys(APPDIR, keys)
        except (ValueError, OSError) as exc:
            self.status("操作未完成", str(exc))
            return
        self.key_error = False
        self.keys = keys
        self.stage(seqs)

    def select_button(self, index):
        if self.defer_edit(lambda: self.select_button(index)):
            return
        if self.keyboard:
            self.km.settings(index)
            return
        button = self.cards[index].keybtn
        menu = QMenu(button)
        menu.setObjectName("buttons")
        for key, name in BUTTONS.items():
            if name == "X":
                menu.addSeparator()
            action = menu.addAction(name)
            action.setData(key)
            action.setCheckable(True)
            action.setChecked(key == self.keys[index])
        chosen = button.choose(menu)
        if chosen is not None and (chosen != self.keys[index] or self.key_error):
            base = self.selection if not self.last_scan or self.last_scan.valid else self.binding
            self.stage_keys(place(self.keys, index, chosen), base)

    def target_at(self, pos):
        return next((c.index for c in self.cards if c.rect().contains(c.mapFromGlobal(pos))), None)

    def drag_icon(self, source, pos):
        if self.pending or self.transferring or self.quitting or not self.selection[source]:
            return
        if self.ghost.isHidden():
            pix = self.cards[source].image.pixmap()
            if pix and not pix.isNull():
                self.ghost.setPixmap(
                    pix.scaled(
                        60,
                        60,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
            else:
                self.ghost.setText(self.key_names()[source])
            self.ghost.raise_()
            self.ghost.show()
        self.ghost.move(self.mapFromGlobal(pos) - QPoint(36, 36))
        target = self.target_at(pos)
        self.drop_index = target if target != source else None
        for c in self.cards:
            c.mark("drop", c.index == self.drop_index)

    def cancel_drag(self):
        self.drop_index = None
        self.ghost.hide()
        for c in self.cards:
            if c.image.origin is not None:
                c.image.reset()
            if c.property("drop"):
                c.mark("drop", False)

    def drop_icon(self, source, pos):
        target = self.target_at(pos)
        self.cancel_drag()
        if target is not None:
            self.exchange(source, target)

    def exchange(self, source, target):
        if source == target or not 0 <= target < len(self.cards) or not self.selection[source]:
            return
        if self.last_scan and not self.last_scan.valid:
            return
        seqs = swap(self.selection, source, target)
        if not self.defer_edit(lambda: self.stage(seqs)):
            self.stage(seqs)

    def edit(self, index):
        if self.defer_edit(lambda: self.edit(index)):
            return
        base = self.selection if not self.last_scan or self.last_scan.valid else self.binding
        picker = Picker(self.lib, base, index, self)
        if picker.exec() and picker.chosen:
            self.stage(place(base, index, picker.chosen))
        picker.deleteLater()

    def stage(self, seqs):
        if self.keyboard:
            self.km.stop()
            self.display(tuple(seqs), "键鼠配备")
            self.status("已选择手动配备", "启用前会检查游戏按键是否冲突。")
            return
        self.display(tuple(seqs), "手动配备")
        self.status("已选择手动配备", "点击「载入手柄」生效。自动切换已暂停。")

    def apply_manual(self):
        if self.keyboard:
            self.km.toggle()
            return
        if (
            not self.enabled
            and not self.transferring
            and self.preview_result is None
            and (not self.last_scan or self.last_scan.valid)
            and complete(self.selection, self.lib)
        ):
            self.send("apply", Loadout(self.keys, tuple(self.selection)))

    def question(self, message):
        dlg = QMessageBox(QMessageBox.Icon.Question, tr(BRIEF), tr(message), parent=self)
        yes = dlg.addButton("Confirm" if lang.English else "确定", QMessageBox.ButtonRole.AcceptRole)
        no = dlg.addButton(tr("取消"), QMessageBox.ButtonRole.RejectRole)
        dlg.setDefaultButton(no)
        dlg.exec()
        return dlg.clickedButton() == yes

    def save_preset(self):
        form = QInputDialog(self)
        form.setWindowTitle(tr("保存方案"))
        form.setLabelText(tr("输入方案名称"))
        form.setOkButtonText(tr("保存方案"))
        form.setCancelButtonText(tr("取消"))
        if not form.exec():
            return
        name = form.textValue().strip()
        try:
            if name in self.presets.entries() and not self.question("覆盖同名方案？"):
                return
            keys = self.keys
            if self.keyboard and (old := self.presets.plans().get(name.strip())):
                keys = old.keys
            self.presets.save(name, self.selection, self.lib, keys)
            self.status("方案已保存", name)
        except (OSError, ValueError) as e:
            self.status("操作未完成", str(e))

    def open_presets(self):
        try:
            doc = self.presets.plans()
            menu = QMenu(self.presetbtn)
            menu.setObjectName("presets")
            if not doc:
                menu.addAction("Save a loadout first" if lang.English else "先保存一套配备").setEnabled(
                    False
                )
            for name, value in doc.items():
                action = menu.addAction(name.replace("&", "&&"))
                action.setData(("load", name))
                action.setToolTip(
                    "  /  ".join(
                        (self.key_names()[i] if self.keyboard else BUTTONS[k])
                        + " "
                        + lang.title(self.lib[s])
                        for i, (k, s) in enumerate(zip(value.keys, value.seqs))
                        if s in self.lib
                    )
                )
            menu.setToolTipsVisible(True)
            if doc:
                menu.addSeparator()
                rem = menu.addMenu(tr("删除方案"))
                for name in doc:
                    rem.addAction(name.replace("&", "&&")).setData(("delete", name))
            chosen = self.presetbtn.choose(menu)
            if chosen:
                action, name = chosen
                if action == "load":
                    if not complete(doc[name].seqs, self.lib):
                        raise ValueError("方案中的配备已不在当前宏库")
                    if self.keyboard:
                        self.stage(doc[name].seqs)
                    else:
                        self.stage_keys(*doc[name])
                elif self.question("删除所选方案？"):
                    self.presets.remove(name)
                    self.status("方案已删除", name)
        except (OSError, ValueError) as e:
            self.status("操作未完成", str(e))

    def set_active(self, on):
        self.enabled = on
        self.start.setObjectName("pause" if on else "start")
        self.start.setText(tr("暂停自动切换" if on else "开始自动切换"))
        if self.keyboard:
            self.start.setText(
                t("暂停自动识别", "Pause detection") if on else t("开始自动识别", "Start detection")
            )
            if not on and self.km.waiting:
                self.km.stop()
        self.trayact.setText(self.start.text())
        self.start.style().unpolish(self.start)
        self.start.style().polish(self.start)
        self.sync_buttons()
        self.updates.refresh_if_idle()

    def finished(self):
        self.pending = False
        self.request = None
        if self.read_layout:
            self.read_layout = False
            try:
                save_keys(APPDIR, self.keys)
                self.key_error = False
            except (OSError, ValueError) as exc:
                self.status("按键顺序未保存", str(exc))
        self.sync_buttons()
        if self.after_pause is not None:
            callback = self.after_pause
            self.after_pause = None
            QTimer.singleShot(0, callback)
        if not self.initialized:
            self.initialized = True
            if self.key_error and not self.keyboard:
                self.status("按键设置无效", "请重新选择按键或读取手柄。自动切换已暂停。")
            elif self.initial:
                self.send("preview", self.initial)
            elif self.autostart:
                self.send("start")
        self.updates.refresh_if_idle()

    def send(self, op, data=None):
        if self.pending or self.quitting:
            return
        if self.keyboard and op in ("apply", "restore", "profile"):
            return
        if self.keyboard and op in ("preview", "array"):
            self.km.disable()
        if op in ("start", "apply") and self.key_error and not self.keyboard:
            self.status("按键设置无效", "请重新选择按键或读取手柄。自动切换已暂停。")
            return
        if op == "start":
            data = self.keys
        self.request = op
        self.pending = True
        if op != "refresh":
            self.worker.can_apply = False
        self.sync_buttons()
        self.command.emit(op, data)

    def toggle(self):
        if not self.enabled:
            self.preview_result = None
            if self.keyboard and self.source_id == "截图预览":
                self.display(self.km.seqs, "键鼠配备")
            elif not self.keyboard and self.source_id in ("截图预览", "手动配备"):
                self.display(self.device, "手柄当前配置")
        self.send("pause" if self.enabled else "start")

    def restore(self):
        if self.keyboard:
            if self.question("恢复键鼠默认设置？现有手柄配置和方案不变。"):
                self.km.stop()
                self.km.save_config(recommended())
            return
        self.send("restore")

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
        dlg.setWindowTitle(tr("校准图标"))
        layout = QVBoxLayout(dlg)
        layout.setContentsMargins(22, 22, 22, 22)
        layout.setSpacing(12)
        layout.addWidget(label(tr("只为识别有误的图标指定正确宏"), 17, WHITE, True))
        layout.addWidget(label(tr("只保存选中格的小图。新样本会在下次识别时生效。"), 13, DIM))
        choices = []
        for k, patch in zip(self.key_names(), res.patches):
            line = row(14)
            line.addWidget(label(k, 16, GOLD, True))
            img = QLabel()
            img.setPixmap(preview(patch, 54))
            line.addWidget(img)
            cb = QComboBox()
            cb.setMaxVisibleItems(12)
            cb.addItem(tr("不修改"), None)
            eligible = features(patch)
            if eligible:
                for s, m in self.lib.items():
                    if (
                        selectable(m)
                        and {"支": 0, "轨": 2, "鹰": 2, "防": 1}.get(m.name[0]) == eligible[0]
                    ):
                        cb.addItem(lang.title(m), s)
            else:
                cb.setEnabled(False)
            line.addWidget(cb, 1)
            layout.addLayout(line)
            choices.append(cb)
        foot = row()
        foot.addWidget(button(tr("打开样本文件夹"), self.open_samples, "muted"))
        foot.addStretch()
        foot.addWidget(button(tr("取消"), dlg.reject))
        foot.addWidget(button(tr("保存样本"), dlg.accept, "start"))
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
        if self.keyboard:
            QMessageBox.information(
                self,
                tr("使用说明"),
                t(
                    "1. 先在「键鼠设置」选择预设，核对游戏中的呼叫键、按住方式和四个方向。建议将方向与移动键分开。\n\n"
                    "2. 点图标选配备，或开始自动识别。点键名可重新录入。方案共用四格顺序，键鼠设置单独保存。\n\n"
                    "3. 点「启用快捷键」并检查冲突。仅在游戏前台按住呼叫键再按槽位键，助手输入一次方向。投掷由你操作。\n\n"
                    "4. 松开呼叫键或切窗中止当前输入。紧急暂停键关闭快捷键。游戏聊天和菜单仍属于前台，请先暂停。",
                    "1. Open Key settings. Match your in-game menu key, Hold behavior and directions. Separate movement and directions if possible.\n\n"
                    "2. Pick four items or start detection. Click a key to rebind it. Presets share slot order and keyboard bindings are saved separately.\n\n"
                    "3. Enable hotkeys and review conflicts. In the foreground game, hold the menu key and tap a slot to enter directions once. You throw the beacon.\n\n"
                    "4. Release the menu key or switch away to cancel. Use the emergency key to disable hotkeys before chat or menus.",
                ),
            )
            return
        message = (
            "1. Connect one Apex 5 and select slot 2 (HD2). Space Station can stay closed.\n\n"
            "2. Click a button label to choose M1–M6, X or Y. Selecting an assigned button swaps the two labels. Click an icon to choose a stratagem. Drag it onto a slot to swap just the two stratagems. Esc cancels a drag.\n\n"
            "3. Apply to controller activates the four mappings. Presets include buttons and stratagems. Auto mode uses your selected buttons on the Chinese loadout screen. Editing pauses auto mode.\n\n"
            "4. Restore original undoes temporary changes. Restarting the controller reloads its saved profile. Do not change slots while writing.\n\n"
            "5. Library checks the Wiki on launch and every 24 hours. Select new items and choose Add selected. Paste or drop a screenshot while paused to calibrate."
            if lang.English
            else "1. 连接八爪鱼 5，切到第 2 档 HD2。飞智空间站可以保持关闭。\n\n"
            "2. 点左上角选 M1～M6、X 或 Y。选已占用的按键会交换两个键位。点图标选配备，拖到另一格只交换两件配备。按 Esc 取消拖动。\n\n"
            "3. 点「载入手柄」生效。「保存方案」同时保存键位与配备。自动模式按设定键位匹配中文武装配置页的四格，手动编辑会暂停自动切换。\n\n"
            "4. 用「恢复原配置」撤销本次改动，也可重启手柄回到上次保存的配置。同步时请勿换档。\n\n"
            "5.「配备库」在启动时和运行中每 24 小时检查 Wiki。勾选新配备后点「确认加入所选」。暂停后可粘贴或拖入截图校准图标。"
        )
        QMessageBox.information(self, tr("使用说明"), message)

    def bring(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == event.Type.WindowDeactivate and hasattr(self, "ghost"):
            self.cancel_drag()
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
        self.km.stop()
        self.worker.can_apply = False
        self.worker.stopping = True
        self.setEnabled(False)
        self.head.setText(tr("正在安全退出…"))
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
                for key, card in zip(win.key_names(), win.cards)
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
        if "--check" not in sys.argv:
            (APPDIR / "activate").touch()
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
    import logging
    from logging.handlers import RotatingFileHandler

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            RotatingFileHandler(APPDIR / "loadout.log", maxBytes=64000, backupCount=1, encoding="utf-8")
        ],
    )
    forced = True if "--keyboard" in sys.argv else False if "--controller" in sys.argv else None
    win = Window("--auto" in sys.argv, file, keyboard=forced)

    def raise_existing():
        request = APPDIR / "activate"
        if request.is_file():
            try:
                request.unlink()
            except OSError:
                return
            win.bring()

    watch = QTimer(win)
    watch.timeout.connect(raise_existing)
    watch.start(600)
    win.show()
    win.updates.start()
    win.software.start()
    app.exec()
    win.km.stop()
    if win.thread_.isRunning():
        win.worker.can_apply = False
        win.worker.stopping = True
        win.ending.emit()
        win.thread_.wait()
    lock.unlock()


if __name__ == "__main__":
    main()
