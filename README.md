# HD2-Loadout

在《绝地潜兵 2》的武装配置页面识别自己的四个战略配备，临时更换飞智八爪鱼 5 当前 HD2 档的方向宏。Windows 本地运行。工具不会触发游戏按键或向手柄闪存保存配置。

| 左起位置 | 1 | 2 | 3 | 4 | 固定 |
| --- | --- | --- | --- | --- | --- |
| 按键 | M5 | M6 | X | Y | A 增援 |

## 支持范围

- Windows x64，Python 3.12，八爪鱼 5 固件 7.0.4.5。已验证 2.4 GHz 接收器。请先备份自己的手柄设置。
- 第 2 档名为 HD2，已有 M5、M6、X、Y 四个方向宏及 A 键增援宏，单次触发。按键及松开间隔为 20 ms。不要在同步期间换档或在其他程序中编辑配置。
- 需要匹配的本地飞智宏库。名称以「轨 - 」「鹰 - 」「支 - 」「防 - 」「任 - 」开头，方向序列采用上右下左对应 0、1、2、3。仓库不包含他人的设备配置或宏文件。
- 简体中文、16∶9、默认界面布局。截图定位样本由本人生成，首次准备时选出自己所在的列。更改玩家名、语言或 HUD 比例后需重新校准。

## 本地运行

在项目根目录打开 PowerShell。请把环境变量改成自己飞智安装目录中的 Configs 下面的 Controller 文件夹。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-win.txt
$env:HD2_CONTROLLER_DIR = Join-Path $env:ProgramFiles 'Flydigi Space Station\Configs\Controller'
```

自行从 [参考图标项目](https://github.com/nvigneux/Helldivers-2-Stratagems-icons-svg/tree/2fe1d2ceb5397a3b14849afe43a14feb2f21ac58) 取得该版本的 ZIP，保存成项目下的 icons.zip。准备一张自己在第 1 列的完整「武装配置」截图，保存成 loadout.png。若在其他列，改用对应的 1 至 4 列号。

```powershell
.\.venv\Scripts\python.exe tools\prepare_assets.py --icons icons.zip --screen loadout.png --column 1
.\.venv\Scripts\pythonw.exe src\app.py
```

点击「开始自动切换」，回到游戏选满四格，停留约 3 秒等同步提示。识别不确定、未选满或切出游戏均会重置稳定计数。最小化后可从托盘打开。暂停后可读取手柄或恢复原配置。退出不主动改动手柄。重启手柄会回到上次持久保存的配置。

## 开发与检查

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\check_tree.py
```

自动测试使用合成设备数据，无需手柄、飞智、游戏和截图。可用 `python -m PyInstaller HD2-Loadout.spec` 本地构建 Windows 目录版。该构建包含本机图标及定位图，**不要公开分发个人构建目录**。

[维护说明](CONTRIBUTING.md) · [更新记录](CHANGELOG.md) · [第三方来源](NOTICE.md) · [MIT 许可](LICENSE)

非官方个人项目，与游戏及硬件厂商没有隶属关系。使用前请自行了解游戏服务和设备的相关规则。
