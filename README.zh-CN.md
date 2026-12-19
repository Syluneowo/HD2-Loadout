# HD2-Loadout 配备助手

[English](README.md) · **简体中文** · [更新记录](CHANGELOG.md) · [MIT 许可](LICENSE)

Windows 本地工具，适用于《绝地潜兵 2》和飞智八爪鱼 5。可以手动选择四个战略配备，也可以自动识别中文武装配置页面里自己的四格。每次同步只更改当前手柄工作内存，重新连接后再核对结果。游戏中的按键由你自己触发。

| 从左到右 | 第 1 格 | 第 2 格 | 第 3 格 | 第 4 格 | 保留原样 |
| --- | --- | --- | --- | --- | --- |
| 默认按键 | M5 左肩额外键 | M6 右肩额外键 | X | Y | A 增援 |

## 使用前准备

- 使用 Windows x64。已测试八爪鱼 5、固件 7.0.4.5 和 2.4 GHz 接收器。
- 在飞智空间站提前备份配置，将第 2 档命名为 **HD2**，在 M5、M6、X、Y 和 A 上各设置一个单次方向宏，A 必须是增援。设置好后可以退出空间站。
- 保持第 2 档激活。同步时请勿切换档位或在其他工具中编辑。手柄身份、档位、原有宏或版本不符合预期时会停止。
- 手动模式无需截图。自动模式需要本地图标和玩家定位样本，适配当前校准的简体中文、16∶9 武装配置页面。切换助手语言不会改变识别目标。

## 从源码启动

在项目根目录打开 PowerShell，使用 Python 3.12 或下方的独立安装方式。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe src\app.py
```

源码包含 95 个配备的方向序列和英文参考名。宏动作间隔为 20 ms。若要保留自己在飞智里改过的中文名，可按需导入本地清单。请把目录换成自己的 Controller 路径。导入器识别「轨 - 」「鹰 - 」「支 - 」「防 - 」「任 - 」前缀，只处理已知的单次方向宏。

```powershell
$controller = Join-Path $env:ProgramFiles 'Flydigi Space Station\Configs\Controller'
.\.venv\Scripts\python.exe tools\import_library.py --controller $controller
```

## 操作

1. 在右上角切换「简体中文」或「English」。下次启动时沿用上次选择。
2. 点卡片左上角的**按键名**，从 M1～M6、X、Y 里任选四个。选中已占用的按键时，只交换两格的按键。A 始终保留增援。
3. 点**配备图标**打开选择列表，支持按中英文名称或方向序列搜索。拖动图标到另一格，只交换这两格的配备，键位不动。按 Esc 或拖到卡片外松手可取消。用键盘聚焦图标后，按 Ctrl + 左右方向键可与相邻配备交换。
4. 金色边框表示待载入。点击「载入手柄」生效。背键被选中时临时替代原映射，换走并载入后会还原。原先用于宏的按键空出后恢复本键功能。
5. 「保存方案」会同时保存键位和配备。在「我的方案」选择后再载入。旧方案默认沿用 M5、M6、X、Y。所选键位顺序保存在本机 `data/buttons.json`。
6. 自动模式需要先准备下方的图标和定位样本。点击「开始自动切换」，回到前台游戏选满四格，等同步提示。识别结果从左到右依次分配给当前选择的四个键。手动编辑会暂停自动切换。
7. 「读取手柄」查看当前工作内存。「恢复原配置」会先核对现状，再恢复本工具留存的原始绑定。退出程序保留本次临时设置，重启手柄会重新载入上一次在空间站保存的配置。

## 配备库更新

助手在启动时和运行期间每 24 小时，通过 MediaWiki API 后台检查 [Helldivers Wiki 配备表](https://helldivers.wiki.gg/wiki/Stratagems)。也可打开「配备库」点「立即检查」。退出后不再检查，不创建系统计划任务。请求使用固定页面和项目标识，截图、手柄数据、玩家名和方案留在本机。

右上角的「配备库 +数字」表示有新配备待确认。暂停自动切换，核对名称、来源与方向后，勾选需要的条目，点「确认加入所选」。限时活动会单独标注。直接关闭窗口可留待下次处理。加入配备不会改变当前四键，需要时再点图标选择并载入手柄。

95 项内置配备可离线使用。断网、页面不完整或方向冲突时沿用上次有效数据。待确认清单和已加入的配备分开保存在 `data/wiki/`。确认后助手按需从 Wiki 获取图标，只将支持的静态路径渲染为本地 PNG。缺图时仍可手动选择，暂停后粘贴截图校准即可添加识别样本。来源及许可见[第三方资料](NOTICE.md)。

## 本地识别

自行取得[参考图标的对应版本](https://github.com/nvigneux/Helldivers-2-Stratagems-icons-svg/tree/2fe1d2ceb5397a3b14849afe43a14feb2f21ac58) ZIP，并准备一张完整的中文武装配置截图。把下方文件名改成实际文件名，按截图中自己的位置指定 1 至 4 列。

```powershell
.\.venv\Scripts\python.exe tools\prepare_assets.py --icons icons.zip --screen loadout.png --column 1
.\.venv\Scripts\pythonw.exe src\app.py --auto
```

程序仅在游戏处于前台时读取标题区域、玩家名和定位到的配备栏。连续三次结果一致，写入前再核对一次。空槽、重名、图标不确定时保留旧配置。不会访问游戏内存、发送按键或保存整个游戏画面。暂停后可粘贴或拖入截图做图标校准。

## 本机独立安装

安装 [uv](https://docs.astral.sh/uv/) 后，用 PowerShell 在新目录生成两个启动快捷方式。要用自动模式时先准备图标和定位样本。可以追加 `-Controller $controller` 导入个人名称。

```powershell
.\tools\make_portable.ps1 -Destination (Join-Path $env:LOCALAPPDATA 'HD2-Loadout')
```

安装器核验 [CPython 3.14.11 官方嵌入包](https://www.python.org/downloads/release/python-31411/) 和解释器签名，快捷方式用该运行环境启动项目源码。Python Software Foundation 的签名只覆盖解释器。请保持 Windows 安全防护开启。

### 从旧版 EXE 升级

1. 退出旧版助手，确认托盘里的旧窗口也已关闭。先备份旧目录，再把自己的 `data` 目录复制到尚未启动的新版目录中，保留方案、校准样本和手柄恢复记录。自动识别还需按上文准备定位样本和图标。
2. 从新目录打开「HD2-Loadout」进入手动模式，右上角可以切换语言。助手未运行时可以用「HD2-Loadout Auto」直接启动自动模式。助手已运行时，请在窗口内点「开始自动切换」。
3. 用新目录里的快捷方式替换桌面上的旧入口。若 Windows 提示的应用名为 `HD2-Loadout.exe`，请取消并检查快捷方式属性里的「目标」。旧入口可能仍然指向备份。新入口的目标是 `runtime\pythonw.exe`，启动参数中包含 `src\app.py`。

## 测试与隐私

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\check_tree.py
```

自动测试使用合成数据和模拟设备。已在空间站桌面程序退出、后台系统服务运行的情况下，将四个宏临时移到 M1～M4 并回读确认。恢复后与原配置的 840 字节完全一致，未验证游戏内按键播放。

请勿公开 data 目录、图标、玩家名样本或个人构建目录。其中可能包含设备备份、玩家信息及第三方素材。[维护说明](CONTRIBUTING.md)和[第三方来源](NOTICE.md)提供更多细节。本项目由个人独立开发，使用前请自行了解游戏和设备的相关规则。
