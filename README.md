# HD2-Loadout

**English** · [简体中文](README.zh-CN.md) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

HD2-Loadout is a Windows companion for **Helldivers 2** and the **Flydigi Apex 5**. Pick four stratagems by hand or let the app recognize your row on the Chinese loadout screen. The app updates the active HD2 profile in controller RAM and checks it after reopening the connection. You still press the buttons yourself.

| Loadout order | First | Second | Third | Fourth | Unchanged |
| --- | --- | --- | --- | --- | --- |
| Default button | M5 | M6 | X | Y | A · Reinforce |

## Before you start

- Use 64-bit Windows. The tested controller is an Apex 5 on firmware 7.0.4.5 with the 2.4 GHz receiver.
- Prepare onboard **slot 2** in Flydigi Space Station, name it **HD2** and assign five single-play direction macros to M5, M6, X, Y and A. A must already call Reinforce. Back up that profile. You can close Space Station afterwards.
- Keep slot 2 selected. Do not switch slots or edit the profile in another app while applying changes. The app rejects an unexpected profile, device change or external edit.
- The manual picker works without game screenshots. Automatic recognition requires local templates, the Simplified Chinese loadout page and the calibrated 16∶9 HUD layout. Changing the app language does not change the game language it recognizes.

## Run from source

Open PowerShell in a checkout of the repository. Use Python 3.12 or the Windows build option below.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe src\app.py
```

The repository includes 95 direction codes and reference names. The default library uses 20 ms steps. To reuse names from a compatible Space Station library, import a **local** snapshot. Set the path to your own Controller folder. This optional import expects the group prefixes 轨, 鹰, 支, 防 and 任 followed by a space, a hyphen and a space. Only recognized single-play direction sequences and their labels are used.

```powershell
$controller = Join-Path $env:ProgramFiles 'Flydigi Space Station\Configs\Controller'
.\.venv\Scripts\python.exe tools\import_library.py --controller $controller
```

## Use the app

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

The app checks the foreground game's title area and player names, then reads the four slots for the matched player. It requires three stable scans and one final check. It does not read game memory, send keystrokes or save full game frames. While paused, paste or drop a screenshot for optional calibration. Uncertain or incomplete matches leave the current bindings alone.

## Personal Windows installation

With [uv](https://docs.astral.sh/uv/) installed, use PowerShell to create two shortcuts in a new folder. Prepare local templates first if you want automatic mode. Optionally append `-Controller $controller` to import local names.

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
