"""Build the standalone, bilingual Windows guide from ten clean UI screenshots."""

import argparse
import base64
import html
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from project import AUTHOR, PROJECT, RELEASES, TAG  # noqa: E402

WIKI = "https://helldivers.wiki.gg/wiki/Stratagems"
LICENSE = "https://creativecommons.org/licenses/by-nc-sa/4.0/"

# Only reviewed screenshots with these exact names are embedded in the guide.
SECTIONS = (
    ("main", "启动助手", "Start here"),
    ("picker", "选择配备", "Pick a loadout"),
    ("keys", "键鼠模式", "Keyboard & mouse"),
    ("pad", "八爪鱼 5", "Apex 5"),
    ("setup", "自动识别", "Recognition"),
    ("update", "检查更新", "Updates"),
    ("help", "常见问题", "Troubleshooting"),
)

ZH = {
    "main": """
<p class="intro">先手动选好四格，再按你的设备选择键鼠或手柄模式。要自动寻找自己的配备栏，可在「自动识别」保存你的游戏昵称。</p>
<ol>
<li>从<a href="{releases}">项目发行页</a>下载名称以 <code>windows-x64.zip</code> 结尾的文件。右键选择<b>全部解压</b>，保存在有写入权限的文件夹。无需另装 Python。</li>
<li>打开解压后的 <code>HD2-Loadout</code> 文件夹，双击 <b>HD2-Loadout.exe</b>。请保留旁边的 <code>runtime</code> 和 <code>src</code> 文件夹。需要桌面入口时，给 EXE 创建快捷方式。</li>
<li>顶部可切换<b>手柄</b>和<b>键鼠 β</b>。没有手柄也能使用键鼠。助手未运行时，双击 <code>Loadout-Keyboard.cmd</code> 也能直接进入键鼠模式。</li>
</ol>
<aside>启动器尚未进行代码签名。遇到 Windows 警告时先核对下载来源与发行页的 SHA-256 校验文件。无法确认时请取消，保持系统防护开启。</aside>
""",
    "picker": """
<p class="intro">95 项内置配备都有离线图标和中英文名称。手动选择无需联网、导入宏或准备截图。</p>
<ol>
<li>点击任意卡片的<b>图标</b>或 <b>＋</b>。点上方分类，或输入中文名、英文名、型号、方向序列。试着搜索 <b>激光</b>、<b>Laser</b> 或 <b>→ → ↓ →</b>。</li>
<li>点击结果填入当前格，选满四个不同的配备。点卡片左上角的<b>键名</b>可改键。拖动图标到另一格可交换配备，按键留在原位。</li>
<li>点<b>保存方案</b>并命名，下次从<b>我的方案</b>载入。要在游戏中使用，还需按下方设备说明启用快捷键或载入手柄。</li>
</ol>
""",
    "keys": """
<p class="intro">每次启动时快捷键都处于关闭状态。以下用左 Ctrl 和 F1～F5 举例，请以游戏里实际的键位为准。</p>
<ol>
<li>选择<b>键鼠 β</b>，打开<b>键鼠设置</b>，选 <b>F1–F5</b>。把游戏内的战略配备呼叫方式设为<b>按住</b>，确认呼叫键和四个方向与助手一致。用 WASD 移动时，可在两边都把配备方向改为独立方向键。</li>
<li>用<b>测试按键</b>核对输入，再点<b>保存设置</b>。打开<b>检查键位</b>。鼠标侧键和滚轮可能还承担通信、背包、换装备或地图缩放等动作。标为「待核对」的键也可能有默认功能。</li>
<li>选满四格后点<b>启用快捷键</b>，核实冲突后再确认。回到游戏，松开占用的方向键，按住呼叫键，轻按一次槽位键。等方向输入结束后再松开呼叫键，自己投掷信标。</li>
</ol>
<table><caption>F1–F5 示例</caption><tr><th>按住左 Ctrl 再按</th><th>执行动作</th></tr>
<tr><td><kbd>F1</kbd> <kbd>F2</kbd> <kbd>F3</kbd> <kbd>F4</kbd></td><td>从左到右对应第 1 至 4 格</td></tr>
<tr><td><kbd>F5</kbd></td><td>增援</td></tr></table>
<aside>松开呼叫键或切窗可中止输入。游戏前台单按 <kbd>F10</kbd> 可停用快捷键或取消等待，也可以回到助手点<b>关闭快捷键</b>。聊天或打开菜单前请先停用。键鼠功能仍在测试，游戏兼容性和账号风险尚未确认。</aside>
""",
    "pad": """
<p class="intro">使用飞智八爪鱼 5 和 2.4 GHz 接收器。首次设置请先备份板载配置。</p>
<ol>
<li>在飞智空间站将板载<b>第 2 档</b>命名为 <code>HD2</code>。预先为 M5、M6、X、Y 和 A 各设置一个只播放一次的方向宏，按键间隔 20 ms。<b>A 必须是增援</b>。选中这一档后可退出空间站。</li>
<li>在助手选择<b>手柄</b>，点<b>读取手柄</b>。确认四格配备，按需点键名从 M1～M6、X、Y 中选择四个键。用背键时会暂时替代其原有映射。</li>
<li>点<b>载入手柄</b>，等回读完成。传输时请勿换档、断开设备或同时编辑空间站。助手仅修改手柄工作内存。</li>
<li>在游戏中按住呼叫键，等菜单出现后再轻按配备键。若呼叫键本身已设为宏，先把其他空闲键映射为呼叫键。</li>
</ol>
<aside>回读只能确认存储内容。为保证播放位置不变，宏空间不足时助手会取消整次载入。可先备份原档，再在空间站为四个配备键各保存一个含 9 个方向的单次宏，保留 A 增援，重新读取 HD2 后再载入。</aside>
<table><caption>默认手柄布局</caption><tr><th>第 1 格</th><th>第 2 格</th><th>第 3 格</th><th>第 4 格</th><th>增援</th></tr>
<tr><td>M5</td><td>M6</td><td>X</td><td>Y</td><td>A</td></tr></table>
<p>退出助手后，临时设置会继续生效。需要撤销时，点<b>恢复原配置</b>，或重启手柄以重新载入已保存的板载配置。</p>
""",
    "setup": """
<p class="intro">可选功能。使用游戏的简体中文、16∶9「武装配置」页，助手界面语言可自由切换。Windows 包内置 95 个 Wiki 图标。用昵称定位时，无需截图或选择列号。</p>
<ol>
<li>暂停自动模式，关闭快捷键，打开<b>使用说明 → 自动识别</b>。</li>
<li>在<b>游戏昵称</b>中输入出战页面实际显示的名字，大小写和空格都要一致。点<b>保存昵称</b>。名字保存在本机 <code>data/player.json</code>，请勿分享这个文件。</li>
<li>关闭说明窗口。键鼠模式点<b>开始自动识别</b>，手柄模式点<b>开始自动切换</b>。回到游戏前台，选满四个不同的配备并停留约 3 秒，等待确认。</li>
</ol>
<aside>助手在本机比对四列可见的玩家昵称。未找到唯一匹配、配备未选满或图标不确定时，保留上次确认的配备。手柄模式确认后更新当前 HD2 档的工作内存。键鼠快捷键需单独启用。</aside>
<details><summary>昵称匹配失败时，改用截图模板</summary>
<p>特殊字体、暂不支持的文字或符号可能影响匹配。先暂停自动模式并关闭快捷键。打开<b>使用说明 → 自动识别</b>，从左到右选择自己的列号 1～4，点<b>选择截图</b>。选取一张未裁剪、保留标题和玩家名的完整出战截图（PNG 或 JPG）。</p>
<p>保存后，本机截图模板将替代昵称匹配。关闭说明窗口，在暂停状态把同一张截图拖到主窗口核对四格。个别图标不准时可用<b>校准图标</b>。再次保存昵称即可改回昵称匹配。</p></details>
""",
    "update": """
<p class="intro">程序和配备库分别更新。默认在启动时和运行期间每 24 小时检查一次。</p>
<ol>
<li>点击主窗口底部的<b>检查更新</b>，查看当前版本和 GitHub 发行页。可以在此关闭程序的自动检查。</li>
<li>从 v0.5.1 起，Windows 便携包支持程序内更新。发现新版时先暂停自动模式、关闭键鼠快捷键，等待手柄传输完成。备份旧目录，再点<b>下载并更新</b>。助手会下载、校验、安装并重启，保留个人数据和模板。</li>
<li>从旧版升级或自动更新失败时，先退出助手，把新 ZIP 解压到新目录。备份后迁移原有的 <code>data</code>、<code>src/assets/icons</code>、<code>src/assets/header.png</code> 和 <code>src/assets/user.png</code>。保留新版 <code>icons.json</code>，重新创建快捷方式。</li>
<li>要查看新战备，打开右上角的<b>配备库</b>。核对 Wiki 条目及方向序列，勾选需要的项目后再确认加入。</li>
</ol>
<p>从 v0.5.2 起，点击项目或发行页链接后，如果默认浏览器闪退，助手会显示 GitHub 最新的项目说明或发行记录，离线时显示随包文档。也可点<b>助手内查看</b>或<b>复制链接</b>。阅读窗口中的<b>用 Edge 打开</b>不会更改默认浏览器。</p>
""",
    "help": """
<details open><summary>只有英文名称，或看不到图标</summary>
<p>先在右上角选「简体中文」，再看底部版本是否为 v0.5.1 或更新。若旧版仍在托盘中，请退出并从新版目录启动。公开内置的 95 项可离线显示，新加入的 Wiki 条目可能只有英文名。</p></details>
<details><summary>双击后没有出现新窗口</summary>
<p>检查系统托盘中是否已有助手。确保已完整解压 ZIP，且 EXE 和原来的文件夹都在一起。若启动器缺失或损坏，请从项目发行页重新下载完整包。</p></details>
<details><summary>按键没反应或同时触发其他动作</summary>
<p>确认游戏在前台、已选满四格、快捷键已启用，游戏的呼叫键使用按住方式。松开方向键再试。若鼠标原动作仍在触发，请改用已核对过的空闲按键。</p></details>
<details><summary>想反馈问题</summary>
<p>到<a href="{project}/issues">问题页</a>说明助手版本、设备模式、复现步骤和报错内容。请遮挡玩家名、账号和设备标识，不要附上个人数据目录。</p></details>
""",
}


EN = {
    "main": """
<p class="intro">Start by choosing four stratagems, then follow the steps for your input device. For automatic recognition, save your in-game name in the Recognition tab.</p>
<ol>
<li>Download the file ending in <code>windows-x64.zip</code> from <a href="{releases}">GitHub Releases</a>. Right-click it and choose <b>Extract All</b>. Pick a writable folder. Python is included.</li>
<li>Open the extracted <code>HD2-Loadout</code> folder and double-click <b>HD2-Loadout.exe</b>. Keep the <code>runtime</code> and <code>src</code> folders beside it. For desktop access, create a shortcut to the EXE.</li>
<li>Select <b>English</b> in the top-right language menu. Switch between <b>Apex 5</b> and <b>KB/M β</b> at the top. For keyboard and mouse without a controller, you can also start with <code>Loadout-Keyboard.cmd</code> when the app is closed.</li>
</ol>
<aside>The launcher is unsigned. If Windows warns you, verify the download source and the release SHA-256 checksum. Cancel if unsure and keep Windows protections enabled.</aside>
""",
    "picker": """
<p class="intro">All 95 built-in stratagems have offline icons and English and Chinese labels. Manual selection works without a connection, imported macros or screenshots.</p>
<ol>
<li>Click a slot’s <b>icon</b> or <b>＋</b>. Filter by category or search by English or Chinese name, model or direction sequence. Try <b>Laser</b>, <b>激光</b> or <b>→ → ↓ →</b>.</li>
<li>Click a result. Fill all four slots with different items. Click the <b>key label</b> to rebind. Drag an icon onto another slot to swap the items while leaving both keys in place.</li>
<li>Use <b>Save preset</b> to name your loadout and <b>My presets</b> to recall it. Follow the steps for your device to activate the selection.</li>
</ol>
""",
    "keys": """
<p class="intro">Hotkeys start off every time. This example uses Left Ctrl and F1–F5. Check your actual in-game bindings first.</p>
<ol>
<li>Choose <b>KB/M β → Key settings → F1–F5</b>. Set the game’s stratagem menu to <b>Hold</b>. Match the menu key and all four directions in the app. If you move with WASD, consider using arrow keys for stratagems in both places.</li>
<li>Try <b>Test controls</b> and <b>Save settings</b>. Select <b>Check keys</b>. Mouse side buttons and the wheel may activate communication, backpack, equipment or map controls. Unverified keys may still have game defaults.</li>
<li>Fill all four slots. Click <b>Enable hotkeys</b> and review conflicts before confirming. In the foreground game, release any held direction keys. Hold the menu key, tap a trigger, wait for the sequence to finish and release the menu key. Throw the beacon yourself.</li>
</ol>
<table><caption>F1–F5 example</caption><tr><th>Hold Left Ctrl and tap</th><th>Action</th></tr>
<tr><td><kbd>F1</kbd> <kbd>F2</kbd> <kbd>F3</kbd> <kbd>F4</kbd></td><td>Slots 1–4 from left to right</td></tr>
<tr><td><kbd>F5</kbd></td><td>Reinforce</td></tr></table>
<aside>Release the menu key or switch windows to cancel a sequence. Press <kbd>F10</kbd> alone in the game to disable hotkeys or cancel waiting. You can also click <b>Disable hotkeys</b> in the app. Disable them before chat or menus. KB/M is in beta. Game compatibility and account risk are unverified.</aside>
""",
    "pad": """
<p class="intro">Use a Flydigi Apex 5 with its 2.4 GHz receiver. Back up your onboard profile before making changes.</p>
<ol>
<li>In Flydigi Space Station, name onboard <b>slot 2</b> exactly <code>HD2</code>. Prepare single-play direction macros on M5, M6, X, Y and A using 20 ms intervals. <b>A must call Reinforce.</b> Keep slot 2 selected. You can close Space Station.</li>
<li>Select <b>Apex 5</b> and click <b>Read controller</b>. Review your four stratagems. Click the key labels to choose four buttons from M1–M6, X and Y. Assigning a paddle temporarily replaces its current mapping.</li>
<li>Click <b>Apply to controller</b> and wait for readback. Avoid switching slots, disconnecting or editing the profile in Space Station during transfer. Changes stay in controller RAM.</li>
<li>Hold the menu button until the stratagem menu opens, then tap the loadout button. If a macro uses the menu button, assign its original action to another free button.</li>
</ol>
<aside>Readback only checks stored data. To keep the playback addresses intact, the app cancels the whole transfer if a macro cannot fit. Back up your profile, then save four single-play macros of nine directions each in Space Station. Keep A on Reinforce. Read HD2 again before applying.</aside>
<table><caption>Default controller layout</caption><tr><th>Slot 1</th><th>Slot 2</th><th>Slot 3</th><th>Slot 4</th><th>Reinforce</th></tr>
<tr><td>M5</td><td>M6</td><td>X</td><td>Y</td><td>A</td></tr></table>
<p>Closing the app leaves temporary changes active. Use <b>Restore original</b> to undo them, or restart the controller to reload the saved profile.</p>
""",
    "setup": """
<p class="intro">Optional. The game’s loadout screen must use Simplified Chinese and a 16∶9 layout. Either app language works. The Windows ZIP includes 95 Wiki icons. Name matching needs no screenshot or column selection.</p>
<ol>
<li>Pause automatic mode and disable hotkeys. Open <b>Help → Recognition</b>.</li>
<li>In <b>Player name</b>, type your name exactly as shown on the loadout screen, including capitalization and spaces. Click <b>Save name</b>. Keep the local <code>data/player.json</code> file private.</li>
<li>Close Help. Click <b>Start detection</b> for KB/M or <b>Start auto mode</b> for the controller. Return to the game, choose four different stratagems and stay on the loadout screen for about three seconds. Wait for confirmation.</li>
</ol>
<aside>The app compares the visible player names in all four columns locally. Missing or ambiguous matches and empty or uncertain slots keep your last confirmed loadout. Controller mode updates the active HD2 profile in RAM. Enable keyboard shortcuts separately.</aside>
<details><summary>Use a screenshot template if your name does not match</summary>
<p>Unusual fonts, unsupported scripts or symbols may prevent a match. Pause automatic mode and disable hotkeys again. Open <b>Help → Recognition</b>, select your column (1–4 from the left) and click <b>Choose screenshot</b>. Select an uncropped PNG or JPG of the full loadout screen with the title and your name visible.</p>
<p>This replaces name matching with a local screenshot template. Close Help and drop the same screenshot onto the paused app to verify all four items. Calibrate individual icons if needed. Save your name again to switch back to name matching.</p></details>
""",
    "update": """
<p class="intro">The app and stratagem library update separately. By default both check at startup and every 24 hours while running.</p>
<ol>
<li>Click <b>Check for updates</b> in the footer to see the current app version and GitHub Releases. You can turn off automatic program checks here.</li>
<li>Windows portable releases from v0.5.1 support in-app upgrades. When a newer release appears, pause automatic mode, turn off hotkeys and wait for controller operations to finish. Back up the old folder, then choose <b>Update now</b>. The app downloads, verifies and installs the update, then restarts with your data and templates preserved.</li>
<li>For older versions or failed updates, exit the app and extract the new ZIP into a fresh folder. After backing up, copy your existing <code>data</code>, <code>src/assets/icons</code>, <code>src/assets/header.png</code> and <code>src/assets/user.png</code> if present. Keep the new <code>icons.json</code> and recreate shortcuts.</li>
<li>For new stratagems, open <b>Library</b> at the top right. Review Wiki entries and direction codes, select the ones you want and confirm.</li>
</ol>
<p>From v0.5.2, if the default browser closes immediately after you open the project or release link, the app shows the latest GitHub README or release notes. Offline, it uses the bundled documents. You can also choose <b>View in app</b> or <b>Copy link</b>. In the reader, <b>Open in Edge</b> leaves your default browser unchanged.</p>
""",
    "help": """
<details open><summary>Only English names or missing icons</summary>
<p>Check the language menu and the version in the footer. Exit older instances from the system tray and run v0.5.1 or later. All 95 built-in entries work offline. New Wiki entries may initially have only English names.</p></details>
<details><summary>Double-clicking does not open a new window</summary>
<p>Look in the system tray for an existing instance. Extract the entire ZIP and keep the EXE with its folders. If the launcher is missing or damaged, download the complete package from the release page.</p></details>
<details><summary>A trigger does nothing or also activates another action</summary>
<p>Keep the game in focus. Check that all slots are filled, hotkeys are enabled and the game uses Hold for the menu. Release direction keys before trying again. If the original mouse action still triggers, choose a different key after checking your game settings.</p></details>
<details><summary>Report a problem</summary>
<p>Include the app version, mode, steps and error text on the <a href="{project}/issues">issue tracker</a>. Hide account, player and device identifiers. Keep your personal data folder private.</p></details>
""",
}


STYLE = """
*{box-sizing:border-box}
:root{color-scheme:dark;--ink:#f3f6f9;--sub:#aebac7;--rule:#313d46;--yellow:#ffda47;--card:#1a2026}
html{scroll-padding-top:88px}
body{margin:0;background:#101418;color:var(--ink);font:16px/1.85 "Segoe UI","Microsoft YaHei UI",sans-serif}
html[lang=zh-CN] [lang=en],html[lang=en] [lang=zh-CN]{display:none}
a{color:#8bd6ff;text-underline-offset:4px}a:hover{color:var(--yellow)}
a:focus-visible,button:focus-visible,summary:focus-visible{outline:2px solid var(--yellow);outline-offset:4px}
button{font:inherit;color:inherit;cursor:pointer}
header{position:sticky;top:0;z-index:2;background:#101418f5;border-bottom:1px solid var(--rule)}
.wrap{max-width:1160px;margin:auto;padding:0 36px}
.bar,.brand,.languages,footer .wrap{display:flex;align-items:center}
.bar,footer .wrap{justify-content:space-between;gap:8px}
.bar{height:70px}.brand{gap:12px;font-size:19px;font-weight:700;color:var(--ink);text-decoration:none}
.brand svg{width:32px}.version{color:var(--sub);font-size:13px;font-weight:500}
.languages{border:1px solid #43505b;background:#202830;border-radius:8px;overflow:hidden}
.languages button{background:none;padding:5px 14px;border:0;font-size:14px}
.languages [aria-pressed=true]{background:var(--yellow);color:#111820;font-weight:700}
.languages button:focus-visible{outline:2px solid white;outline-offset:-3px}
.layout{display:grid;grid-template-columns:204px minmax(0,1fr);gap:56px}
nav{position:sticky;top:112px;align-self:start;padding-right:10px}
nav a{display:flex;align-items:baseline;gap:12px;color:#c1cad4;text-decoration:none;padding:9px 12px;
border-left:2px solid var(--rule);font-size:15px}
nav a[aria-current],nav a:hover{color:var(--yellow);background:#282716;border-color:var(--yellow)}
.num,.eyebrow{font:600 13px/1.6 Consolas,monospace;letter-spacing:.06em}
.num{opacity:.72}.eyebrow{color:var(--yellow)}
main{min-width:0}
section{padding:38px 0 48px;border-top:1px solid var(--rule)}
section:first-child{border:none}
h1,h2{font-size:30px;line-height:1.35;margin:8px 0 16px;letter-spacing:-.025em}
h1{font-size:clamp(31px,4vw,42px)}
p,ol,figure,table,aside{margin:18px 0 0}
.intro{font-size:17px;color:#d2dae3;line-height:1.8;margin:0}
ol{padding:0;list-style:none;counter-reset:steps}
li{position:relative;padding-left:39px;margin-top:17px;color:#d3dce3;counter-increment:steps}
li:before{content:counter(steps);position:absolute;left:0;top:3px;text-align:center;font:700 14px/24px Consolas,monospace;
width:24px;height:24px;background:#322e1d;border-radius:6px;color:var(--yellow);border:1px solid #64572b}
b{font-weight:650;color:#fff}
code,kbd{font:14px/1.6 Consolas,monospace;overflow-wrap:anywhere;background:#29323b;border-radius:5px;color:#e0eeff;padding:2px 5px}
kbd{display:inline-block;border:1px solid #46525b;border-bottom-width:3px;padding:0 6px;color:white}
aside{font-size:15px;background:#21282e;color:#c8d3de;padding:12px 17px;border-left:3px solid #87c9ed}
figure{margin-top:24px;padding:13px;border:1px solid var(--rule);background:var(--card);border-radius:12px}
figure button{background:transparent;border:none;padding:0;cursor:zoom-in;display:block;max-width:100%;margin:auto}
figure img{display:block;max-width:100%;height:auto;border-radius:5px}
figcaption,caption{font-size:13px;color:var(--sub);text-align:left}
figcaption{display:flex;justify-content:space-between;gap:16px;margin-top:10px}
figcaption em{font-style:normal;white-space:nowrap;color:#8bd6ff}
table{border-collapse:collapse;width:100%;font-size:15px}
caption{margin-bottom:7px}th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--rule)}
th{font-weight:600;background:#222a32;color:#d6e0eb}
details{padding:14px 0;border-bottom:1px solid var(--rule)}
summary{cursor:pointer;font-weight:600}details[open] summary{color:var(--yellow)}details p{margin-top:7px;color:#cbd4dd}
footer{border-top:1px solid var(--rule);padding:26px 0 32px;color:var(--sub);font-size:13px}
footer p{margin:4px 0}footer code{font-size:13px}footer .wrap{align-items:flex-start;flex-wrap:wrap}
dialog{padding:10px;border-radius:12px;border:1px solid var(--rule);background:#171e24;max-width:97vw;max-height:97vh}
dialog::backdrop{background:#000c}dialog img{display:block;width:min(1320px,92vw);height:auto}
dialog form{display:flex;justify-content:flex-end;margin:0 0 8px}
dialog button{border:1px solid var(--rule);border-radius:6px;background:#29323b;padding:2px 12px;font-size:14px}
@media(max-width:900px){
.wrap{padding:0 22px}.layout{display:block}nav{position:static;padding:18px 0 0;display:flex;flex-wrap:wrap;gap:5px}
nav a{border:1px solid var(--rule);border-radius:5px;padding:4px 9px;font-size:14px;gap:5px}
.num{font-size:11px}section{padding:28px 0 32px}h2{font-size:26px}
}
@media(max-width:550px){
body{font-size:15px}.wrap{padding:0 15px}.bar{height:59px}.brand{font-size:16px;gap:7px}
.brand svg{width:26px}.version{display:none}.languages button{font-size:13px;padding:4px 8px}
.intro{font-size:16px}figure{padding:8px}th,td{padding:7px;font-size:14px}li{padding-left:34px}
figcaption{font-size:12px;gap:6px}nav .num{display:none}
}
@media print{
:root{color-scheme:light;--ink:#111;--sub:#444;--rule:#ccc;--yellow:#222}
body,header,figure,aside,th,kbd,code{background:white!important}
body{font-size:11pt}.wrap{padding:0}header{position:static}.layout{display:block}
nav,.languages,figcaption em,dialog{display:none!important}
section{break-before:page;padding:0;border:0}section:first-child{break-before:auto}
li,figure,table,aside{break-inside:avoid}*{color:#151515!important}
figure img{max-height:105mm}li:before{background:white}
}
"""

SCRIPT = """
const root=document.documentElement;
const tabs=document.querySelectorAll('[data-lang]');
const items=[...document.querySelectorAll("section")];
const links=[...document.querySelectorAll("nav a")];
function active(){
 const y=window.scrollY + window.innerHeight;
 let current=items[0];
 for(const item of items) if(item.getBoundingClientRect().top<=125) current=item;
 if(y>=document.documentElement.scrollHeight-2) current=items[items.length-1];
 for(const a of links) {
  if(a.hash==='#'+current.id) a.setAttribute('aria-current','location');
  else a.removeAttribute('aria-current');
 }
 return current;
}
function showLanguage(en,move){
 const prior=active();
 root.lang=en?'en':'zh-CN';
 document.title=(en?'Windows guide':'Windows 使用指南')+' · HD2-Loadout';
 for(const b of tabs) b.setAttribute('aria-pressed',String(b.dataset.lang===root.lang));
 if(move && window.scrollY>110) prior.scrollIntoView();
 active();
}
for(const b of tabs) b.onclick=()=>showLanguage(b.dataset.lang==='en',true);
showLanguage(new URLSearchParams(location.search).get('lang')==='en',false);
window.addEventListener('scroll',active,{passive:true});
window.addEventListener('resize',active);
const viewer=document.querySelector('dialog');
for(const b of document.querySelectorAll('figure button')){
 b.onclick=()=>{
  const src=b.querySelector("img").src;
  const out=viewer.querySelector('img');
  out.src=src;
  out.alt=b.querySelector('img').alt;
  viewer.showModal();
 };
}
viewer.addEventListener('click',e=>{if(e.target===viewer) viewer.close()});
"""


def bilingual(zh, en):
    return f'<span lang="zh-CN">{zh}</span><span lang="en">{en}</span>'


def figure(images, key, number, zh, en):
    if key in ("pad", "help"):
        return ""
    rows = []
    for prefix, locale, caption in (("zh", "zh-CN", zh), ("en", "en", en)):
        path = images / f"{prefix}-{key}.png"
        raw = path.read_bytes()
        if raw[:8] != b"\x89PNG\r\n\x1a\n" or raw[12:16] != b"IHDR":
            raise ValueError(f"Expected a PNG screenshot in {path}")
        width, height = struct.unpack(">II", raw[16:24])
        zoom = "点击图片放大" if prefix == "zh" else "Click to enlarge"
        data = base64.b64encode(raw).decode("ascii")
        rows.append(
            f'<figure lang="{locale}"><button type="button" aria-label="{caption} · {zoom}">'
            f'<img alt="HD2-Loadout · {caption}" width="{width}" height="{height}" '
            f'src="data:image/png;base64,{data}"></button>'
            f"<figcaption><span>{number:02} &nbsp; {caption}</span><em>{zoom} ↗</em></figcaption></figure>"
        )
    return "".join(rows)


def build(images):
    nav, sections = [], []
    links = {"project": PROJECT, "releases": RELEASES}
    for number, (key, zh, en) in enumerate(SECTIONS, 1):
        label = bilingual(zh, en)
        nav.append(f'<a href="#{key}"><span class="num">{number:02}</span>{label}</a>')
        title = f"<h2>{label}</h2>"
        if key == "main":
            title = "<h1>" + bilingual("HD2 配备助手使用指南", "HD2-Loadout guide") + "</h1>"
        sections.append(
            f'<section id="{key}"><div class="eyebrow">{number:02} / {len(SECTIONS):02}'
            f" &nbsp; · &nbsp; WINDOWS X64</div>{title}"
            f'<div lang="zh-CN">{ZH[key].format(**links)}</div>'
            f'<div lang="en">{EN[key].format(**links)}</div>'
            f"{figure(images, key, number, zh, en)}</section>"
        )
    license_links = (
        f'<a href="{WIKI}">Helldivers Wiki contributors</a> · <a href="{LICENSE}">CC BY-NC-SA 4.0</a>'
    )
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>Windows 使用指南 · HD2-Loadout</title>
<style>{STYLE}</style>
</head>
<body>
<header><div class="wrap bar">
<a href="#main" class="brand">
<svg viewBox="0 0 40 40" aria-hidden="true">
<rect width="40" height="40" rx="9" fill="#ffda47"/>
<g stroke="#11171b" stroke-width="2.5" fill="none">
<circle cx="20" cy="20" r="11"/><path d="M20 4v10m0 12v10M4 20h10m12 0h10"/></g>
<path fill="#11171b" d="m20 15 5 5-5 5-5-5z"/></svg>
HD2-Loadout <span class="version">{html.escape(TAG)}</span></a>
<div class="languages" role="group" aria-label="语言 / Language">
<button data-lang="zh-CN" aria-pressed="true">简体中文</button>
<button data-lang="en" aria-pressed="false">English</button>
</div></div></header>
<div class="wrap layout">
<nav aria-label="目录 / Contents">{"".join(nav)}</nav>
<main>{"".join(sections)}</main>
</div>
<footer><div class="wrap">
<div><p><a href="{PROJECT}">HD2-Loadout</a> {html.escape(TAG)} &nbsp; · &nbsp;
<a href="https://github.com/{AUTHOR}">{AUTHOR}</a> &nbsp; · &nbsp; MIT</p>
<p>{bilingual("战备图标", "Stratagem icons")} &nbsp; {license_links}</p>
<p>{bilingual("游戏素材及其他内容的权利归各自权利人。图标署名见", "Other rights remain with their respective owners. See")}
<code>src/assets/wiki/CREDITS.txt</code></p></div>
<a href="#main">{bilingual("返回顶部", "Back to top")} ↑</a>
</div></footer>
<dialog>
<form method="dialog"><button>{bilingual("关闭", "Close")} &nbsp; ×</button></form>
<img alt="">
</dialog>
<script>{SCRIPT}</script>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    guide = build(args.images)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(guide, encoding="utf-8")
    print(f"Created {args.output.name} with {guide.count('data:image/png;base64,')} embedded screenshots")


if __name__ == "__main__":
    main()
