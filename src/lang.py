"""Live Chinese and English UI text. Keep factory and user macro names unmodified."""

import re
from functools import lru_cache

from macrolib import REINFORCE, WIKI_ZH, catalog
from presets import read_json, save_json
from zh_names import ALIASES, TITLES

EN = {
    "键鼠模式已就绪": "Keyboard and mouse ready",
    "键鼠配备": "Keyboard loadout",
    "选择四件配备或开始自动识别，启用快捷键前请核对游戏键位。": "Pick four items or start detection. Check game bindings before enabling hotkeys.",
    "键鼠设置已保存": "Keyboard settings saved",
    "启用前会检查游戏按键是否冲突。": "Game bindings will be checked before activation.",
    "已暂停自动识别": "Detection paused",
    "保留上一次确认的四格，快捷键可单独开关。": "The last four slots are retained. Hotkeys have a separate switch.",
    "自动识别中，保留上一次确认的四格。": "Detecting. Keeping the last confirmed loadout.",
    "已匹配四格配备": "Four stratagems matched",
    "识别只更新四格，快捷键状态请看右上角。": "Detection updates the slots. Check hotkey status in the top right.",
    "快捷键已关闭": "Hotkeys off",
    "游戏键位已变化": "Game bindings changed",
    "请重新检查游戏键位后启用。": "Check your game bindings again before enabling hotkeys.",
    "快捷键已启用": "Hotkeys enabled",
    "自动识别和快捷键可以分开使用。": "Hotkeys and detection work independently.",
    "请检查本地目录的写入权限。": "Check write access to the local folder.",
    "快捷键配备未保存": "Could not save keyboard loadout",
    "按住呼叫键再按槽位键，松开呼叫键即停止。": "Hold the menu key and press a slot key. Release the menu key to cancel.",
    "快捷键启用失败": "Could not enable hotkeys",
    "本次输入已跳过": "Input skipped",
    "请先松开其他 Ctrl、Alt 或 Win 键。": "Release any other Ctrl, Alt or Windows keys first.",
    "请松开移动键或将战略配备方向改为独立方向键。": "Release movement keys or set separate stratagem directions.",
    "已输入方向": "Directions sent",
    "等待匹配四格配备": "Waiting for four slots",
    "识别成功后才会响应快捷键。": "Hotkeys will respond after all four slots match.",
    "恢复键鼠默认设置？现有手柄配置和方案不变。": "Reset keyboard settings? Controller bindings and presets will stay unchanged.",
    "增援": "Reinforce",
    "绝地潜兵 2 配备助手": "HD2 Loadout Assistant",
    "配备助手": "Loadout",
    "正在读取手柄": "Reading controller",
    "使用说明": "Help",
    "准备读取 HD2": "Reading HD2",
    "正在检查宏库和当前档位。": "Checking the library and active profile.",
    "开始自动切换": "Start auto mode",
    "暂停自动切换": "Pause auto mode",
    "战略配备": "Stratagems",
    "A   增援固定": "A   Reinforce locked",
    "读取手柄": "Read controller",
    "恢复原配置": "Restore original",
    "载入手柄": "Apply to controller",
    "保存方案": "Save preset",
    "我的方案": "My presets",
    "选择按键": "Choose button",
    "选择已占用的按键可互换": "Pick an assigned button to swap",
    "拖动或按 Ctrl + ← / → 交换": "Drag or Ctrl + ← / → to swap",
    "点按键改绑定，点图标选配备，拖动图标交换位置。": "Click a button to rebind it. Click an icon to choose a stratagem, or drag to swap.",
    "请从 M1～M6、X、Y 中选择四个不同的按键": "Pick four distinct buttons from M1–M6, X and Y.",
    "该按键已有连发或特殊映射，未覆盖": "This button has Turbo or a special mapping. Nothing changed.",
    "按键设置无效": "Invalid button layout",
    "按键顺序未保存": "Could not save button order",
    "请重新选择按键或读取手柄。自动切换已暂停。": "Choose a button or read the controller again. Auto mode is paused.",
    "等待配备": "Choose a stratagem",
    "空槽": "Empty",
    "尚未读取": "Not loaded",
    "当前绑定": "On controller",
    "待载入": "Pending",
    "选择配备": "Select a stratagem",
    "已读取 HD2": "HD2 ready",
    "自动切换已暂停": "Auto mode paused",
    "操作未完成": "Operation failed",
    "开始后切回游戏，选满四格并停留约 3 秒，等同步提示。": "Click a card to edit, or start auto mode and switch back to the game.",
    "点击任意卡片更换配备，也可以开始自动切换。": "Click a card to edit, or start auto mode and switch back to the game.",
    "等待连接 HD2": "Waiting for HD2",
    "手柄未就绪": "Controller not ready",
    "同步已暂停": "Sync paused",
    "八爪鱼 5 已连接": "Apex 5 connected",
    "手柄当前配置": "Current bindings",
    "手动配备": "Manual loadout",
    "正在载入四键配备": "Applying loadout",
    "正在核对 HD2 档位，请不要切换手柄配置。": "Checking the HD2 profile. Keep the same slot active.",
    "手柄配置已回读": "Controller profile read back",
    "手柄配置未变化": "Controller profile unchanged",
    "A 键保留增援。游戏中先按住呼叫键，等菜单出现后再按配备键。": "A keeps Reinforce. Hold the menu button until the menu opens, then tap a loadout button.",
    "旧版宏位置已改变": "Legacy macro positions changed",
    "部分按键可能失效。请先点「恢复原配置」，再重新载入。": "Some buttons may be silent. Click Restore original, then reapply your loadout.",
    "仅本次连接生效  ·  不写入闪存": "Temporary mapping  ·  No flash writes",
    "打开配备助手": "Open Loadout",
    "退出": "Quit",
    "正在安全退出…": "Finishing controller operations…",
    "配备助手已在运行，请从任务栏通知区域打开。": "Already running. Open Loadout from the system tray.",
    "手柄已回读": "Verified on controller",
    "已恢复原配置": "Original restored",
    "已经是原配置": "Already restored",
    "已回读核对。自动切换处于暂停状态。": "Verified on controller. Auto mode is paused.",
    "已暂停自动切换": "Auto mode paused",
    "保留手柄上当前的配备，可随时恢复。": "Current bindings stay active. You can restore them at any time.",
    "正在等待出战画面": "Waiting for the loadout screen",
    "只识别前台游戏中你的配备栏。": "Only your loadout in the foreground game is scanned.",
    "正在核对图标": "Checking icons",
    "出战画面": "In-game loadout",
    "相同配备不会重复写入。": "No changes needed.",
    "正在同步八爪鱼 5": "Syncing Apex 5",
    "请勿切换档位或编辑飞智空间站。": "Do not switch profiles or edit in Space Station.",
    "已回读核对，A 键仍为增援。": "Readback verified. A still calls Reinforce.",
    "自动切换运行中，未写入新的配备。": "Auto mode is running. No new bindings have been applied.",
    "暂时无法读取配置": "Cannot read configuration",
    "等待游戏回到前台": "Waiting for the game to be in focus",
    "当前画面非 16∶9，已暂停识别": "Paused. Use a 16∶9 game window",
    "等待「武装配置」页面": "Waiting for the loadout screen",
    "自动识别需先准备本地图标和定位样本": "Prepare local icons and calibration first",
    "请先设置游戏昵称或定位样本": "Set your player name or calibrate from a screenshot first",
    "请在「使用说明」的「自动识别」页设置游戏昵称或定位样本。": "Open Help and select Recognition to set a player name or calibrate from a screenshot.",
    "未定位到你的玩家名": "Your player name was not found",
    "等待选满 4 个战略配备": "Waiting for all four stratagems",
    "图标不够明确，保留原配置": "Uncertain match. Keeping current bindings",
    "识别到重复配备，保留原配置": "Duplicate match. Keeping current bindings",
    "请使用 16∶9 完整出战画面": "Use a full 16∶9 loadout screenshot",
    "没有收到画面": "No image received",
    "截图预览": "Preview only",
    "截图匹配完成": "Preview ready",
    "请使用未裁剪的中文武装配置截图。": "Use an uncropped screenshot of the Chinese loadout screen.",
    "校准图标": "Calibrate",
    "只为识别有误的图标指定正确宏": "Correct mismatched icons",
    "只保存选中格的小图。新样本会在下次识别时生效。": "Only selected icons are saved. Changes take effect on the next scan.",
    "不修改": "No change",
    "打开样本文件夹": "Open samples",
    "取消": "Cancel",
    "保存样本": "Save samples",
    "样本保存失败": "Could not save samples",
    "可重新导入原图检查结果。尚未写入手柄。": "Paste the image again to check. No bindings have changed.",
    "全部": "All",
    "轨道": "Orbital",
    "飞鹰": "Eagle",
    "支援": "Support",
    "防御": "Defense",
    "搜索中文名、英文名或方向序列": "Search names or arrow codes",
    "没有找到匹配的配备": "No matching stratagems",
    "已选择手动配备": "Ready to apply",
    "点击「载入手柄」生效。自动切换已暂停。": "Click Apply to controller. Auto mode is paused.",
    "已选择方案": "Preset selected",
    "方案已保存": "Preset saved",
    "方案已删除": "Preset removed",
    "输入方案名称": "Preset name",
    "覆盖同名方案？": "Replace the preset with this name?",
    "删除所选方案？": "Delete the selected preset?",
    "删除方案": "Delete preset",
    "方案中的配备已不在当前宏库": "One or more entries are unavailable",
    "配置文件格式错误": "Invalid configuration file",
    "方案名需为 1 至 32 个字符，且四格配备必须不同": "Use a 1–32 character name and four distinct stratagems.",
    "请为四个按键选择不同的有效配备": "Choose four different stratagems.",
    "请连接一只八爪鱼 5（2.4G 或 USB）": "Connect one Apex 5 via the 2.4 GHz receiver or USB.",
    "请先在手柄上选第 2 档 HD2": "Select slot 2 (HD2) on the controller.",
    "当前工具只对八爪鱼 5 固件 7.0.4.5 开放同步": "Sync requires Apex 5 firmware 7.0.4.5.",
    "手柄通信繁忙": "Controller busy. Try again.",
    "没有本工具的切换记录": "No saved session to restore.",
    "手柄已更换": "The connected controller changed.",
    "无法确认手柄身份": "Could not verify the controller.",
    "无法发送配置数据": "Could not send configuration data.",
    "第 2 档名称不是 HD2": "Slot 2 must be named HD2.",
    "HD2 的 5 个宏键与预期不符，未操作": "Expected five macro buttons on HD2. No changes made.",
    "手柄档位版本已改变，请重新读取": "The profile version changed. Read it again.",
    "手柄状态与档位内容不一致，已停止": "Profile contents do not match the live version.",
    "当前手柄与已有备份不匹配，已停止": "This controller does not match the saved backup.",
    "手柄内容由其他程序改动，重启手柄后再试": "External changes detected. Restart the controller and try again.",
    "配置已在外部变更，未覆盖。可重启手柄回到已保存的配置": "External changes detected. Restart the controller to return to the saved profile.",
    "检测到其他配置操作，请暂停飞智空间站编辑": "Another editor is active. Stop editing in Space Station.",
    "重新连接后配置有变化，请检查其他改键程序": "Readback changed after reconnecting. Check other remapping apps.",
    "设备或档位已切换，未确认结果": "Controller or profile changed. Unverified.",
    "应用后回读内容不一致": "Readback after activation did not match.",
    "传输后回读内容不一致": "Readback after transfer did not match.",
    "四键宏与选项不一致": "The four bindings do not match the selection.",
    "不支持的板载配置版本": "Unsupported profile format.",
    "拒绝改变 A、其他设置或宏键顺序": "Refusing to change A, other settings, or macro order.",
    "A 键不是增援，已停止": "A is not bound to Reinforce.",
    "无法读取图片，请选 PNG 或 JPG 格式": "Cannot read the image. Use PNG or JPG.",
    "手柄内容已改变，请重新读取": "Bindings changed. Read the controller again.",
    "备份大小异常": "Invalid backup size.",
    "发现非方向键宏，拒绝替换": "Non-directional macro detected. Nothing replaced.",
    "语言": "Language",
    "写入范围异常": "Unexpected write range.",
    "只接受 20 ms 方向键宏": "Only 20 ms directional macros are supported.",
    "宏写入范围异常": "Unexpected macro offsets.",
    "宏数量、按键或模式不匹配": "Unexpected macro count, trigger or mode.",
    "宏索引异常": "Unexpected macro index.",
    "必须是四个不同的配备": "Pick four different stratagems.",
    "未知命令": "Unsupported command.",
    "板载档位或版本变化": "Profile slot or version changed.",
    "检测到其他操作，禁止覆盖": "External changes detected. Refusing to overwrite.",
    "读取后配置发生变化，已停止": "The profile changed after reading. Sync stopped.",
    "HD2 宏空间不足，未写入。请按使用说明在空间站预留更长的方向宏。": "Macros do not fit. No changes made. See Help to prepare longer macros in Space Station.",
    "配置正在被修改": "Another process is editing this profile.",
    "宏清单不完整，请重新导入方向宏": "Incomplete library. Import the directional macros again.",
    "方向序列格式无效": "Invalid direction code.",
    "无法读取当前版本的飞智记录": "Unsupported Space Station record format.",
    "未找到 20 ms 增援宏，已停止": "Missing 20 ms Reinforce macro.",
    "本地宏清单格式无效": "Invalid local macro library.",
    "飞智记录不完整": "Incomplete Space Station record.",
    "飞智记录格式错误": "Invalid Space Station record.",
    "已识别 4 个配备": "Four stratagems recognized",
}
English = False


def load(folder):
    global English
    try:
        English = read_json(folder / "ui.json").get("language") == "en"
    except (ValueError, OSError):
        English = False


def set_language(folder, english):
    global English
    save_json(folder / "ui.json", {"language": "en" if english else "zh-CN"})
    English = english


def text(s):
    if not English:
        return s
    if s in EN:
        return EN[s]
    for pattern, repl in (
        (r"第 (\d+) 列  ·  连续识别 (\d) / 3", r"Column \1  ·  Stable frames \2 / 3"),
        (r"第 (\d+) 列 · 仅预览，未写入手柄。", r"Column \1  ·  Preview only. No bindings changed."),
        (r"手柄未应答 \((\d+)\)，请唤醒后重试", r"No reply (\1). Wake the controller and retry."),
        (r"已保存 (\d+) 个校准样本", r"Samples saved: \1"),
    ):
        if re.fullmatch(pattern, s):
            return re.sub(pattern, repl, s)
    if s.startswith("宏库有重复方向序列"):
        return "Duplicate direction sequence in the local library."
    if "未确认恢复" in s:
        return "Recovery unconfirmed. Restart the controller and select HD2."
    if "已确认原数据" in s:
        return "Sync failed. Previous data verified."
    return s


@lru_cache(maxsize=1)
def titles():
    return catalog() | {REINFORCE: "Reinforce"}


def english_title(m):
    return m.wiki_title or titles().get(m.seq, m.name.split(" - ", 1)[-1])


def chinese_title(m):
    name = m.name.split(" - ", 1)[-1].strip()
    # The factory English name is also the reference icon filename. Only
    # translate that fallback. A user's own label still takes priority.
    if name and name != english_title(m):
        return name
    if m.seq == REINFORCE:
        return "增援"
    return TITLES.get(m.seq) or WIKI_ZH.get(m.wiki_title) or english_title(m)


def title(m):
    return english_title(m) if English else chinese_title(m)


def searchable(m):
    """Include both locales and the public name even for a privately renamed macro."""
    terms = (
        m.name,
        english_title(m),
        chinese_title(m),
        TITLES.get(m.seq, ""),
        WIKI_ZH.get(m.wiki_title, ""),
        ALIASES.get(m.seq, ""),
        m.seq,
        m.arrows,
        m.arrows.replace(" ", ""),
    )
    return " ".join(dict.fromkeys(term for term in terms if term))
