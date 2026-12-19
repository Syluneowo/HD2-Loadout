"""Short in-app guide and local screenshot setup for the recognition backend."""

import cv2
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

import lang
import reference
from km_panel import t
from macrolib import ASSETS, DATA
from player_match import NAME_LIMIT, PlayerMatch
from vision import load_image


def note(text, size=14, color="#c0cbd4", bold=False):
    label = QLabel(text)
    label.setWordWrap(True)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setStyleSheet(f"font-size:{size}px; color:{color}; font-weight:{'bold' if bold else 'normal'};")
    return label


def action(text, callback, name=""):
    b = QPushButton(text)
    b.setAutoDefault(False)
    b.setObjectName(name)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    b.clicked.connect(callback)
    return b


def steps(index):
    if index == 0:
        return (
            (
                t("选满四格", "Fill four slots"),
                t(
                    "点卡片里的 + 或图标，按中文、英文或方向搜索。拖动图标只交换配备。",
                    "Click + or an icon. Search by either language or direction sequence. Drag icons to swap items.",
                ),
            ),
            (
                t("检查键位", "Check keys"),
                t(
                    "在「键鼠设置」选 F1～F5 等预设，对齐游戏的呼叫键、按住方式和方向。检查鼠标冲突，未列出的键也请核实。",
                    "Choose a preset in Key settings. Match the menu key, Hold and directions. Verify mouse conflicts and unlisted defaults in game.",
                ),
            ),
            (
                t("启用快捷键", "Enable hotkeys"),
                t(
                    "例如按住左 Ctrl，轻按 F1～F4 选择四格，F5 增援。松开或切窗中止，F10 默认停用。若方向是 WASD，先松开移动键。",
                    "For example, hold Left Ctrl and tap F1–F4 for a slot or F5 for Reinforce. Release or switch away to stop. F10 disables hotkeys by default. Release WASD first if used for directions.",
                ),
            ),
            (
                t("仅在游戏前台生效 · Beta", "Game in focus only · Beta"),
                t(
                    "启动时快捷键关闭。聊天和菜单前请停用。兼容性和账号风险尚未确认。",
                    "Hotkeys start off. Disable them before chat or menus. Compatibility and account risk are unverified.",
                ),
            ),
        )
    if index == 1:
        return (
            (
                t("准备八爪鱼 5", "Prepare the Apex 5"),
                t(
                    "用 2.4 GHz 接收器连接。在飞智空间站备份配置，将第 2 档命名为 HD2。给 M5、M6、X、Y、A 设置单次方向宏，A 固定增援。",
                    "Connect via 2.4 GHz. In Space Station, back up your profile and name slot 2 HD2. Set single-play direction macros on M5, M6, X, Y and A. Keep A on Reinforce.",
                ),
            ),
            (
                t("选择并载入", "Select and apply"),
                t(
                    "选中第 2 档，点「读取手柄」。点键名换键，点图标选配备，再点「载入手柄」。只改工作内存，可点「恢复原配置」撤销。",
                    "Select slot 2 and click Read controller. Click labels and icons to pick bindings, then Apply to controller. Changes stay in RAM. Restore original undoes them.",
                ),
            ),
            (
                t("先打开呼叫菜单", "Open the stratagem menu first"),
                t(
                    "呼叫键已设为宏时，先在空间站把空闲实体键映射为呼叫键。游戏里按住呼叫键，等菜单出现后别松手，再轻按配备键。",
                    "If a macro uses the menu button, map a spare button to the menu input in Space Station. In game, hold the menu button until the menu opens. Keep holding it and tap the button on the card.",
                ),
            ),
            (
                t("宏空间不足时", "If the macros do not fit"),
                t(
                    "四键都不会改动。暂停自动切换，在空间站将四个配备宏各设为含 9 个方向的单次宏，A 保持增援。保存后点「读取手柄」，再载入。",
                    "All four bindings stay unchanged. Pause auto mode. In Space Station, give each loadout macro nine directions and keep A on Reinforce. Save, click Read controller and apply again.",
                ),
            ),
        )
    return (
        (
            t("输入游戏昵称", "Enter your player name"),
            t(
                "照着游戏中显示的名称输入，注意大小写和空格，点击「保存昵称」。昵称只保存在本机。",
                "Match the spelling, spaces and case shown in game. Choose Save name. Your name stays on this PC.",
            ),
        ),
        (
            t("自动查找四列", "Find your column automatically"),
            t(
                "关闭说明并开始自动模式，在简体中文 16∶9「武装配置」页选满四格。助手会逐列查找，未找到或重名时保留上次配备。",
                "Close Help and start detection. Fill all four slots on the Simplified Chinese 16:9 loadout screen. If your name is missing or ambiguous, the previous loadout stays active.",
            ),
        ),
        (
            t("特殊字体或昵称识别困难时", "If your font or name is hard to match"),
            t(
                "可改用截图定位。选自己所在列，再选完整出战截图。成功后将替代昵称定位，只保存本机定位样本。",
                "Optional fallback: pick your column and a full screenshot. The app replaces name matching with local masks and discards the screenshot.",
            ),
        ),
    )


class Guide(QDialog):
    def __init__(self, win, recognition=False):
        super().__init__(win)
        self.win = win
        self.folder = win.km.folder
        self.changed = False
        self.setWindowTitle(t("使用说明", "Help"))
        self.setFixedWidth(622)
        body = QVBoxLayout(self)
        body.setContentsMargins(22, 20, 22, 18)
        body.setSpacing(13)
        header = QHBoxLayout()
        header.addWidget(note(t("使用说明", "Quick start"), 20, "#f0f4f7", True))
        header.addStretch()
        self.tabs = []
        for i, name in enumerate((t("键鼠", "KB/M"), t("手柄", "Apex 5"), t("自动识别", "Recognition"))):
            b = action(name, lambda _, n=i: self.switch(n), "cat")
            b.setCheckable(True)
            self.tabs.append(b)
            header.addWidget(b)
        body.addLayout(header)
        card = QFrame()
        card.setObjectName("card")
        self.rows = []
        lines = QVBoxLayout(card)
        lines.setContentsMargins(16, 16, 16, 16)
        lines.setSpacing(12)
        for i in range(4):
            row = QFrame()
            row.setStyleSheet("background:transparent;")
            content = QVBoxLayout(row)
            content.setContentsMargins(0, 0, 0, 0)
            content.setSpacing(4)
            heading = note("", 15, "#ffdc5c", True)
            detail = note("", 13)
            content.addWidget(heading)
            content.addWidget(detail)
            self.rows.append((row, heading, detail))
            lines.addWidget(row)
        body.addWidget(card)
        self.entry = QFrame()
        bar = QHBoxLayout(self.entry)
        bar.setContentsMargins(0, 0, 0, 0)
        bar.addWidget(note(t("游戏昵称", "Player name"), 13))
        self.name = QLineEdit()
        self.name.setPlaceholderText(t("输入游戏里显示的完整昵称", "Exact name displayed in game"))
        self.name.setText(reference.nickname(self.folder) or "")
        self.name.setClearButtonEnabled(True)
        self.name.returnPressed.connect(self.save)
        bar.addWidget(self.name, 1)
        self.savebtn = action(t("保存昵称", "Save name"), self.save, "apply")
        bar.addWidget(self.savebtn)
        body.addWidget(self.entry)
        self.controls = QFrame()
        settings = QHBoxLayout(self.controls)
        settings.setContentsMargins(0, 0, 0, 0)
        settings.addWidget(note(t("截图定位（可选）", "Fallback"), 13))
        self.column = QButtonGroup(self)
        for n in range(1, 5):
            item = QPushButton(str(n))
            item.setObjectName("cat")
            item.setCheckable(True)
            item.setAutoDefault(False)
            item.setChecked(n == 1)
            item.setFixedWidth(44)
            item.setAccessibleName(t(f"第 {n} 列", f"Column {n}"))
            self.column.addButton(item, n)
            settings.addWidget(item)
        settings.addSpacing(6)
        self.pick = action(t("选择截图", "Choose screenshot"), self.choose)
        settings.addWidget(self.pick)
        settings.addStretch()
        settings.addWidget(note(t(f"{win.count} 个识别模板", f"{win.count} templates"), 13))
        body.addWidget(self.controls)
        self.state = note("", 13, "#a9dbce")
        body.addWidget(self.state)
        foot = QHBoxLayout()
        self.html = DATA.parent / "Guide.html"
        self.more = action(t("图文教程 ↗", "Illustrated guide ↗"), self.read)
        self.more.setVisible(self.html.is_file())
        foot.addWidget(self.more)
        foot.addStretch()
        foot.addWidget(action(t("完成", "Done"), self.accept))
        body.addLayout(foot)
        self.switch(2 if recognition else 0 if win.keyboard else 1)

    def switch(self, index):
        self.page = index
        for i, tab in enumerate(self.tabs):
            tab.setChecked(i == index)
        items = steps(index)
        for i, (row, heading, detail) in enumerate(self.rows):
            row.setVisible(i < len(items))
            if i < len(items):
                heading.setText(f"{i + 1:02}   " + items[i][0])
                detail.setText(items[i][1])
        self.controls.setVisible(index == 2)
        self.entry.setVisible(index == 2)
        self.state.setVisible(index == 2)
        if index == 2:
            ready = all((ASSETS / name).is_file() for name in ("user.png", "header.png"))
            if not self.win.count:
                msg = t(
                    "缺少识别模板。请使用完整的 Windows 发行包。",
                    "No templates found. Extract the full Windows release.",
                )
            elif not self.idle():
                msg = t(
                    "设置前请暂停自动模式并关闭快捷键。",
                    "Pause detection and disable hotkeys before setup.",
                )
            elif reference.nickname(self.folder):
                msg = t(
                    "已使用昵称定位，无需选列。",
                    "Name matching is set. You can skip the column selector.",
                )
            elif ready:
                msg = t(
                    "已保存定位样本，可以关闭窗口并拖入截图预览。",
                    "Calibration saved. Close and drop a screenshot to preview.",
                )
            else:
                msg = t(
                    "尚未设置定位方式。手动选配无需设置。",
                    "Choose a matching method for detection. Manual selection needs no setup.",
                )
            self.state.setText(msg)
            self.pick.setEnabled(bool(self.win.count) and self.idle())
            self.entry.setEnabled(bool(self.win.count) and self.idle())
        self.adjustSize()

    def idle(self):
        w = self.win
        return not (w.km.armed or w.pending or w.transferring or w.enabled or w.quitting)

    def save(self):
        if not self.idle() or not self.win.count:
            return
        value = self.name.text().strip()
        if not value or not value.isprintable() or len(value) > NAME_LIMIT:
            self.state.setText(
                t(
                    f"请填写 1～{NAME_LIMIT} 个可见字符。",
                    f"Enter a name with 1–{NAME_LIMIT} printable characters.",
                )
            )
            return
        matcher = PlayerMatch(value)
        if not matcher.header or not matcher.templates:
            self.state.setText(
                t(
                    "本机字体无法显示昵称或游戏标题，请改用截图定位。",
                    "Missing fonts for this name or game title. Use the screenshot option.",
                )
            )
            return
        try:
            reference.save_name(self.folder, value)
        except OSError:
            self.state.setText(
                t("无法保存，请检查文件夹权限。", "Could not save. Check folder permissions.")
            )
            return
        self.changed = True
        self.name.setText(value)
        self.switch(2)
        self.state.setText(
            t(
                "昵称已保存。开启自动模式后会在四列里查找，无需选列。",
                "Name saved. Detection will search all four columns.",
            )
        )

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            t("选择武装配置截图", "Choose loadout screenshot"),
            "",
            "PNG / JPEG (*.png *.jpg *.jpeg)",
        )
        if not path or not self.idle():
            return
        try:
            reference.calibrate(load_image(path), self.column.checkedId())
            reference.save_name(self.folder, "")
            self.name.clear()
        except (OSError, ValueError, cv2.error):
            self.state.setText(
                t(
                    "未保存。请核对截图、列号、画面比例和文件夹写入权限。",
                    "Not saved. Check the screenshot, column, aspect ratio and folder permissions.",
                )
            )
            return
        self.changed = True
        self.switch(2)

    def read(self):
        url = QUrl.fromLocalFile(str(self.html))
        if lang.English:
            url.setQuery("lang=en")
        if self.page == 2:
            url.setFragment("setup")
        QDesktopServices.openUrl(url)
