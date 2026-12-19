# HD2-Loadout

**English** · [简体中文](README.zh-CN.md) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

By **[Syluneowo](https://github.com/Syluneowo)** · [GitHub project](https://github.com/Syluneowo/HD2-Loadout) · [Download v0.5.0 for Windows x64](https://github.com/Syluneowo/HD2-Loadout/releases/download/v0.5.0/HD2-Loadout-v0.5.0-windows-x64.zip)

HD2-Loadout is a Windows x64 companion for **Helldivers 2**. Pick four stratagems by hand or let the app recognize your row on the Chinese loadout screen. Choose **Apex 5** for a Flydigi controller or **KB/M** for keyboard and mouse support (Beta).

Manual selection works without screenshots. Automatic recognition in either mode requires local templates, the Simplified Chinese loadout page and the calibrated 16∶9 HUD layout. Changing the app language does not change the game language it recognizes.

## Start with the Windows ZIP

1. Extract the entire ZIP to a writable folder. The package includes Python. Open `HD2-Loadout.cmd` for the normal launcher or `Loadout-Keyboard.cmd` to start directly in KB/M mode.
2. Choose **English** or **简体中文** in the upper right. Click a card icon to pick a stratagem. Follow the instructions for your device below before enabling hotkeys or applying changes.
3. For automatic recognition, close the app and drag the [reference icon ZIP](https://github.com/nvigneux/Helldivers-2-Stratagems-icons-svg/archive/2fe1d2ceb5397a3b14849afe43a14feb2f21ac58.zip) onto `Setup-Images.cmd`. After it finishes, drag your own full loadout screenshot (PNG or JPG) onto the same script. Enter your column from 1 to 4, counting from the left. Restart the app and drop the screenshot on the paused window to preview the match.

## App updates

Click **Check for updates** in the footer to open **About & updates**, check the latest stable release and visit the GitHub project. The app also checks GitHub Releases on launch and every 24 hours while running. Clear the checkbox in this dialog to disable automatic checks. Your screenshots, settings and device data stay on your PC. You choose when to download and install updates. **Library** handles Wiki updates separately.

To upgrade, exit the app from the tray, back up the old folder and extract the new ZIP to a fresh folder. Before launching, copy your own `data/`, `src/assets/icons/`, `src/assets/header.png` and `src/assets/user.png` if present. Keep the new `icons.json`. Recreate any desktop shortcuts using the new launchers.

## Keyboard and mouse · Beta

Select **KB/M** or append `--keyboard` to the launch command below. This mode works without a controller or Space Station. **Hotkeys start off every time**, even with `--auto`.

1. Open **Key settings**. Match the game's stratagem menu key, **Hold** behavior and four directions. Choose a preset or click a key to rebind it. **F1–F5** assigns F1–F4 to the four slots and F5 to Reinforce. **Test controls** stays inside the dialog.
2. Open **Check keys**. It reads local `input_settings.config` without editing it and lists mouse side buttons, wheel directions and middle click even when you use keyboard triggers. **Assigned** identifies a saved action. **Unverified** can include [game defaults](https://content.thehelldiversgame.com/help/inputs.md). Check in game before reusing a key. A mouse button may still trigger its original action.
3. Click icons to fill four slots, load a preset or choose **Start detection**. Presets share the slot order across modes. Keyboard bindings are saved separately. Detection updates the slots independently of hotkeys.
4. Choose **Enable hotkeys** and confirm the binding review. A detected menu or direction mismatch blocks activation. With detection running and empty slots, hotkeys wait for a confirmed set of four.
5. With the game in focus, hold the menu key and tap a trigger to enter one sequence. Throw the beacon yourself. Release the menu key or switch away to cancel the sequence. Holding a direction key blocks input, so use separate arrows in both the game and the app if you move with WASD.

Press **F10** in the game (default emergency pause) or click **Disable hotkeys** to turn off shortcuts, including while waiting for a match. Do this before opening chat or menus, which still count as game focus. In-game compatibility and account safety are unverified.

## Apex 5 setup

The app updates the active HD2 profile in controller RAM and checks it after reopening the connection. You still press the buttons yourself.

| Loadout order | First | Second | Third | Fourth | Unchanged |
| --- | --- | --- | --- | --- | --- |
| Default button | M5 | M6 | X | Y | A · Reinforce |

- The tested controller is an Apex 5 on firmware 7.0.4.5 with the 2.4 GHz receiver.
- Prepare onboard **slot 2** in Flydigi Space Station, name it **HD2** and assign five single-play direction macros to M5, M6, X, Y and A. A must already call Reinforce. Back up that profile. You can close Space Station afterwards.
- Keep slot 2 selected. Do not switch slots or edit the profile in another app while applying changes. The app rejects an unexpected profile, device change or external edit.

## Run from source

Open PowerShell in a checkout of the repository. Use Python 3.12 or the Windows build option below.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe src\app.py
```

The repository includes 95 direction codes and reference names. Controller macros use 20 ms steps. To reuse names from a compatible Space Station library, import a **local** snapshot. Set the path to your own Controller folder. This optional import expects the group prefixes 轨, 鹰, 支, 防 and 任 followed by a space, a hyphen and a space. Only recognized single-play direction sequences and their labels are used.

```powershell
$controller = Join-Path $env:ProgramFiles 'Flydigi Space Station\Configs\Controller'
.\.venv\Scripts\python.exe tools\import_library.py --controller $controller
```

## Use the Apex 5

1. Choose **English** or **简体中文** in the upper right. The setting persists across launches.
2. Click the **button label** on each card to choose **M1–M6, X or Y**. Choosing an occupied button swaps the two labels. A keeps its original Reinforce macro.
3. Click a **stratagem icon** to search by name or direction sequence. Drag the icon onto another card to swap only those two stratagems. Both buttons stay in place. Press Esc to cancel or focus an icon and press Ctrl + Left or Right to swap with a neighbor.
4. Gold borders mark pending changes. Click **Apply to controller** to activate the bindings. A paddle temporarily replaces its original mapping while assigned. Releasing that paddle restores its previous mapping. A vacated original macro key returns to its native function.
5. **Save preset** stores both buttons and stratagems. **My presets** loads a set for review. Older presets use M5, M6, X and Y. The selected button order is saved locally in `data/buttons.json`.
6. For automatic switching, prepare the samples below, click **Start auto mode** and select four stratagems in the game. The app follows the chosen buttons from left to right. Wait for verification. Editing pauses auto mode.
7. **Read controller** shows the current RAM bindings. **Restore original** restores the session baseline if the current state still matches. Exiting leaves temporary mappings active. Restarting the controller reloads its saved profile.

## Wiki library updates

**Library** checks the [Helldivers Wiki stratagem tables](https://helldivers.wiki.gg/wiki/Stratagems) in the background on launch and every 24 hours while the assistant runs. **Check now** requests a manual check. Checks stop when you exit. They send a fixed MediaWiki API request with the project name and contact URL. Screenshots, controller data, player names and presets stay on your PC.

A **+number** shows entries awaiting review. Pause auto mode, inspect the names, sources and directions, then tick the ones you want and click **Add selected**. Closing the dialog leaves the list pending. Limited events are labeled. Reviewing or adding items leaves the four bindings unchanged. Choose them in the picker and apply as usual.

The built-in 95 entries remain available offline. A failed check, incomplete page or conflicting direction code retains the last valid library. Confirmed additions and the review queue are stored separately under `data/wiki/`. After confirmation the app requests available reference icons from the Wiki and converts supported static shapes to local PNGs. A missing or unsupported icon still allows manual selection. Paste a screenshot while paused to calibrate it for automatic matching. Keep local files private and see [source credits](NOTICE.md).

## Local image recognition

Supply a ZIP of [the reference icon revision](https://github.com/nvigneux/Helldivers-2-Stratagems-icons-svg/tree/2fe1d2ceb5397a3b14849afe43a14feb2f21ac58) and an uncropped screenshot of your own loadout. Replace the file names below as needed. Set `--column` to your player position from 1 to 4 in that screenshot.

```powershell
.\.venv\Scripts\python.exe tools\prepare_assets.py --icons icons.zip --screen loadout.png --column 1
.\.venv\Scripts\pythonw.exe src\app.py --auto
```

The app checks the foreground game's title area and player names, then reads the four slots for the matched player. It requires three stable scans and one final check. Recognition itself never reads game memory, sends keystrokes or saves full game frames. While paused, paste or drop a screenshot for optional calibration. Uncertain or incomplete matches leave the current bindings alone.

## Personal Windows installation

With [uv](https://docs.astral.sh/uv/) installed, use PowerShell to create three shortcuts in a new folder. **HD2-Loadout Keyboard** opens KB/M mode with hotkeys off. Prepare local templates first if you want automatic mode. Optionally append `-Controller $controller` to import local names.

```powershell
.\tools\make_portable.ps1 -Destination (Join-Path $env:LOCALAPPDATA 'HD2-Loadout')
```

The installer checks the [official CPython 3.14.11 embedded archive](https://www.python.org/downloads/release/python-31411/) and its interpreter signatures. Your shortcuts launch the Python source with that runtime. The Python Software Foundation signature covers the interpreter only. Keep Windows security features enabled.

### Upgrading from the old EXE

1. Exit the previous app, including its tray icon. Keep a backup of the old installation. Copy your own `data` folder into the new installation before its first launch to retain presets, calibration and controller backups. Prepare the recognition templates separately as described above.
2. Open **HD2-Loadout** in the new folder for manual mode. The language selector in the top right identifies the new interface. **HD2-Loadout Auto** starts automatic mode when the app is closed. If already running, use **Start auto mode** in the open window.
3. Replace old desktop shortcuts with copies of the new shortcuts. If Windows shows a warning naming `HD2-Loadout.exe`, cancel it and check the shortcut's **Target** in Properties. An older shortcut can still point to a backup. The new target is `runtime\pythonw.exe` with `src\app.py` as the script.

## Testing and privacy

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\check_tree.py
```

Tests use synthetic profiles and a simulated controller. On one Apex 5 with the Space Station desktop app closed, moving the four macros to M1–M4 was verified by reading back RAM. Restoring the original profile matched all 840 bytes. The background service stayed running. In-game playback was not tested.

Keep `data/`, generated icons, player masks and personal builds private. They can contain device-specific backups, player information and third-party assets. See [maintenance notes](CONTRIBUTING.md) and [third-party references](NOTICE.md). This is an independent project with no affiliation to the game or hardware vendors. Check the applicable game and device rules before use.
