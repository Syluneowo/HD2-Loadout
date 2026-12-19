# HD2-Loadout

**English** · [简体中文](README.zh-CN.md) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

By **[Syluneowo](https://github.com/Syluneowo)** · [GitHub project](https://github.com/Syluneowo/HD2-Loadout) · [Release notes](https://github.com/Syluneowo/HD2-Loadout/releases/tag/v0.5.3)

HD2-Loadout is a Windows x64 companion for **Helldivers 2**. Pick four stratagems by hand or let the app recognize your row on the Chinese loadout screen. Choose **Apex 5** for a Flydigi controller or **KB/M** for keyboard and mouse support (Beta).

> [!WARNING]
> **Keyboard and mouse support (KB/M) is in beta and still under development.** In Helldivers 2, hotkeys may fail to trigger, or the game may ignore direction inputs even when the app sends them.

## Start with the Windows ZIP

1. Extract **[the complete Windows x64 ZIP](https://github.com/Syluneowo/HD2-Loadout/releases/download/v0.5.3/HD2-Loadout-v0.5.3-windows-x64.zip)** to a writable folder. Open **HD2-Loadout.exe** in the extracted folder. Keep `runtime/` and `src/` beside it. Python is included. The launcher is unsigned. If Windows warns you, verify the source and [SHA-256 checksum](https://github.com/Syluneowo/HD2-Loadout/releases/download/v0.5.3/Checksums-SHA256.txt). Keep system protections enabled.
2. Choose **English** or **简体中文** at the top right. Click a card icon or **＋**. All **95 built-in stratagems** have offline Wiki icons and English and Simplified Chinese names. Search in either language or by direction sequence. Manual selection needs no screenshot or separate downloads.
3. Select **Apex 5** or **KB/M β** and follow the device steps below. To open keyboard mode directly when the app is closed, run `Loadout-Keyboard.cmd`.

For illustrated instructions, open **Help → Illustrated guide** or `Guide.html` in the ZIP. You can also [download the bilingual guide](https://github.com/Syluneowo/HD2-Loadout/releases/download/v0.5.3/Guide.html) separately and open it offline.

## Automatic recognition (optional)

1. Pause automatic mode and disable hotkeys. Open **Help → Recognition**.
2. In **Player name**, type your name exactly as it appears on the loadout screen, including capitalization and spaces. Click **Save name**. No screenshot or column selection is required. Keep the local `data/player.json` file private.
3. Close Help. Choose **Start detection** for KB/M or **Start auto mode** for Apex 5. Return to the game's **Simplified Chinese, 16∶9 loadout screen**, fill all four slots and wait about three seconds. Either app language works.

The app compares your name locally against the visible text in all four player columns. Missing or ambiguous matches and uncertain or incomplete rows leave the last confirmed loadout unchanged. The foreground game must pass three consistent scans and a final check. Keyboard shortcuts require separate activation.

**Screenshot fallback.** Unusual fonts, unsupported scripts or symbols may prevent a match. Pause automatic mode and disable hotkeys again. In **Help → Recognition**, select your column (1–4 from the left) and click **Choose screenshot**. Use an uncropped PNG or JPG of the full loadout with the title and your name visible. This replaces name matching with a local screenshot template. Close Help and drag the same screenshot onto the paused window to check all four items. Save your name again to return to name matching.

## App updates

- **Coming from v0.5.0 or earlier?** Upgrade manually once. Exit the old app, back up its folder and extract the new ZIP to a fresh location. Copy your `data/` and any personal `src/assets/header.png`, `src/assets/user.png` and `src/assets/icons/` into the matching locations. Keep the new `src/assets/wiki/` and `icons.json`. Point any desktop shortcut to the new EXE.
- **Portable v0.5.1 and later** check GitHub Releases on startup and every 24 hours. Open **Check for updates** in the footer to check manually or turn off scheduled checks. For a newer version, pause automatic mode, disable hotkeys and wait for any controller transfer to finish. Click **Update now**.
- The updater verifies the ZIP against the SHA-256 digest from GitHub release metadata, replaces managed files and keeps your `data/` and personal masks. It restarts with hotkeys and automatic mode off. Previous program files stay under `.hd2-update-*/previous/`. If replacement or early startup fails, the updater attempts to roll back. Keep the backup if recovery is incomplete. **Library** handles Wiki additions separately.

From v0.5.2 onward, if the default browser closes immediately after you open the project or release link in **Check for updates**, the app shows the latest GitHub README or release notes. Offline, it uses the bundled documents. You can also select **View in app** or **Copy link**. **Open in Edge** in the reader leaves your default browser unchanged.

## Keyboard and mouse · Beta

**Test controls** checks whether the app detects your key presses. The game may still ignore them.

Select **KB/M** or append `--keyboard` to the launch command below. This mode works without a controller or Space Station. **Hotkeys start off every time**, even with `--auto`.

1. Open **Key settings**. Match the game's stratagem menu key, **Hold** behavior and four directions. Choose a preset or click a key to rebind it. **F1–F5** assigns F1–F4 to the four slots and F5 to Reinforce. **Test controls** stays inside the dialog.
2. Open **Check keys**. It reads local `input_settings.config` without editing it and lists mouse side buttons, wheel directions and middle click even when you use keyboard triggers. **Assigned** identifies a saved action. **Unverified** can include [game defaults](https://content.thehelldiversgame.com/help/inputs.md). Check in game before reusing a key. A mouse button may still trigger its original action.
3. Click icons to fill four slots, load a preset or choose **Start detection**. Presets share the slot order across modes. Keyboard bindings are saved separately. Detection updates the slots independently of hotkeys.
4. Choose **Enable hotkeys** and confirm the binding review. A detected menu or direction mismatch blocks activation. With detection running and empty slots, hotkeys wait for a confirmed set of four.
5. With the game in focus, hold the menu key and tap a trigger to enter one sequence. Throw the beacon yourself. Release the menu key or switch away to cancel the sequence. Holding a direction key blocks input, so use separate arrows in both the game and the app if you move with WASD.

Press **F10** in the game (default emergency pause) or click **Disable hotkeys** to turn off shortcuts, including while waiting for a match. Do this before opening chat or menus, which still count as game focus. In-game compatibility and account safety are unverified.

## Apex 5 setup

The app updates the active HD2 profile in controller RAM only. It reconnects to verify the stored bindings. This check cannot confirm that the game received the directions.

**Upgrading from v0.5.2 or earlier** — If you see a warning about legacy macro positions, click **Restore original** before applying your loadout. If you extracted a fresh copy without the old backup and the controller still has temporary macros, restart the controller and select HD2 before reading it. Restarting discards temporary changes.

| Loadout order | First | Second | Third | Fourth | Unchanged |
| --- | --- | --- | --- | --- | --- |
| Default button | M5 | M6 | X | Y | A · Reinforce |

- The tested controller is an Apex 5 on firmware 7.0.4.5 with the 2.4 GHz receiver.
- Back up your profile in Flydigi Space Station. Set the name of onboard slot 2 to **HD2** and assign single-play direction macros to M5, M6, X, Y and A. Keep A on Reinforce.
- Check which button opens the stratagem menu in the game. If its physical button now runs a macro, use Space Station to map a spare button to the menu input. Save the profile. You can then close Space Station.
- Keep slot 2 selected. Do not switch slots or edit the profile in another app while applying changes. The app rejects an unexpected profile, device change or external edit.

## Run from source

Open PowerShell in a checkout of the repository. Use Python 3.12 or the Windows build option below.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\pythonw.exe src\app.py
```

The repository contains the 95 direction codes and bilingual labels. For the Wiki artwork and matching templates, copy the complete `src/assets/wiki/` folder with `CREDITS.txt` from the Windows ZIP to your checkout. Keep those assets and your own calibration files out of Git. Controller macros use 20 ms steps. To reuse names from a compatible Space Station library, import a **local** snapshot. Set the path to your own Controller folder. This optional import expects the group prefixes 轨, 鹰, 支, 防 and 任 followed by a space, a hyphen and a space. Only recognized single-play direction sequences and their labels are used.

```powershell
$controller = Join-Path $env:ProgramFiles 'Flydigi Space Station\Configs\Controller'
.\.venv\Scripts\python.exe tools\import_library.py --controller $controller
```

## Use the Apex 5

1. Choose **English** or **简体中文** in the upper right. The setting persists across launches.
2. Click the **button label** on each card to choose **M1–M6, X or Y**. Choosing an occupied button swaps the two labels. A keeps its original Reinforce macro.
3. Click a **stratagem icon** to search by name or direction sequence. Drag the icon onto another card to swap only those two stratagems. Both buttons stay in place. Press Esc to cancel or focus an icon and press Ctrl + Left or Right to swap with a neighbor.
4. Gold borders mark pending changes. Click **Apply to controller** and wait for verification. A paddle temporarily replaces its original mapping while assigned. Releasing that paddle restores its previous mapping. A vacated original macro key returns to its native function.
5. **Hold the stratagem menu button in game.** When the menu appears, keep holding it and tap the physical button shown on the card. The macro enters the directions only.
6. **Save preset** stores both buttons and stratagems. **My presets** loads a set for review. Older presets use M5, M6, X and Y. The selected button order is saved locally in `data/buttons.json`.
7. For automatic switching, set up recognition as described above, click **Start auto mode** and select four stratagems in the game. The app follows the chosen buttons from left to right. Wait for verification. Editing pauses auto mode.
8. **Read controller** shows the current RAM bindings. **Restore original** restores the session baseline if the current state still matches. Exiting leaves temporary mappings active. Restarting the controller reloads its saved profile.

**If the macros do not fit**, the app leaves all four bindings unchanged. It uses the four existing macro slots, preserving their starting positions and A's Reinforce macro. To make room, pause auto mode and back up the profile. In Space Station, set each of the four loadout macros to play nine directions once. This covers the longest built-in sequence. Keep A on Reinforce. Save the profile, select HD2, click **Read controller** and apply your loadout again.

## Wiki library updates

**Library** checks the [Helldivers Wiki stratagem tables](https://helldivers.wiki.gg/wiki/Stratagems) in the background on launch and every 24 hours while the assistant runs. **Check now** requests a manual check. Checks stop when you exit. They send a fixed MediaWiki API request with the project name and contact URL. Screenshots, controller data, player names and presets stay on your PC.

A **+number** shows entries awaiting review. Pause auto mode, inspect the names, sources and directions, then tick the ones you want and click **Add selected**. Closing the dialog leaves the list pending. Limited events are labeled. Reviewing or adding items leaves the four bindings unchanged. Choose them in the picker and apply as usual.

The built-in 95 entries remain available offline. A failed check, incomplete page or conflicting direction code retains the last valid library. Confirmed additions and the review queue are stored separately under `data/wiki/`. After confirmation the app requests available reference icons from the Wiki and converts supported static shapes to local PNGs. A missing or unsupported icon still allows manual selection. Paste a screenshot while paused to calibrate it for automatic matching. Keep local files private and see [source credits](NOTICE.md).

## Personal Windows installation

With [uv](https://docs.astral.sh/uv/) installed, use PowerShell to create three shortcuts in a new folder. **HD2-Loadout Keyboard** opens KB/M mode with hotkeys off. Prepare the Wiki artwork as above if you want automatic mode. Use the published portable ZIP for in-app upgrades. Optionally append `-Controller $controller` to import local names.

```powershell
.\tools\make_portable.ps1 -Destination (Join-Path $env:LOCALAPPDATA 'HD2-Loadout')
```

The installer checks the [official CPython 3.14.11 embedded archive](https://www.python.org/downloads/release/python-31411/) and its interpreter signatures. Your shortcuts launch the Python source with that runtime. The Python Software Foundation signature covers the interpreter only. Keep Windows security features enabled.

## Testing and privacy

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools\check_tree.py
```

Automated tests use synthetic profiles and a simulated controller. On one Apex 5 running 7.0.4.5 with Space Station closed, Windows XInput reported the expected directions for X, Y, A, M5 and M6 after a change in macro length. This test stopped at controller output. Earlier checks of M1–M4 covered RAM readback and restoration of all 840 bytes. In-game playback was not tested.

Keep `data/`, player masks, `.hd2-update-*/` backups and personal builds private. They can contain device-specific backups, player information and third-party assets. See [maintenance notes](CONTRIBUTING.md) and [third-party references](NOTICE.md). This is an independent project with no affiliation to the game or hardware vendors. The code is MIT licensed. [Helldivers Wiki contributors](https://helldivers.wiki.gg/wiki/Stratagems) retain separate terms for the artwork. See [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) where applicable and the ZIP’s `src/assets/wiki/CREDITS.txt` for individual credits. Check the applicable game and device rules before use.
