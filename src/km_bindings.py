"""Read saved Helldivers 2 overrides. Missing entries can still inherit game defaults.

File format and default actions: https://content.thehelldiversgame.com/help/inputs.md
No game files are changed, cached or transmitted.
"""

import os
import re
from pathlib import Path

from km_config import ARROWS, HOLD, WASD, Config

Row = tuple[str, str, str, str]

# A conservative subset for hints only. The game replaces the whole action
# (including other device types) when it appears in input_settings.config.
_ACTIONS = {
    "Player.CommunicationWheelOpenBasic": ("Q", "通信轮盘", "Comm wheel"),
    "Player.CommunicationSpot": ("Q", "标记", "Ping"),
    "Player.VoicePushToTalk": ("CapsLock", "按键通话", "Voice chat"),
    "Player.OpenChat": ("Enter", "聊天", "Chat"),
    "Map.ZoomIn": ("WheelUp", "地图放大", "Map zoom in"),
    "Map.ZoomOut": ("WheelDown", "地图缩小", "Map zoom out"),
    "Avatar.ChangeEquipmentContextSensitiveLong": ("", "切换装备（长）", "Cycle gear (long)"),
    "Avatar.ChangeEquipmentContextSensitiveShort": ("", "切换装备（短）", "Cycle gear (short)"),
    "Avatar.WeaponFunctionUp": ("WheelUp", "武器功能上", "Weapon menu up"),
    "Avatar.WeaponFunctionDown": ("WheelDown", "武器功能下", "Weapon menu down"),
    "Avatar.SwitchAimMode": ("Middle", "切换瞄准模式", "Switch aim mode"),
    "Avatar.CameraSwitchSide": ("Mouse4", "切换肩位", "Switch shoulder"),
    "Avatar.BackpackFunction": ("5", "背包功能", "Backpack"),
    "Avatar.ChangeEquipmentPrimary": ("1", "主武器", "Primary"),
    "Avatar.ChangeEquipmentSecondary": ("2", "副武器", "Secondary"),
    "Avatar.ChangeEquipmentSupport": ("3", "支援武器", "Support weapon"),
    "Avatar.ChangeEquipmentGrenade": ("4", "投掷物", "Grenade"),
    "Avatar.QuickStim": ("V", "快速治疗", "Stim"),
    "Avatar.Melee": ("F", "近战", "Melee"),
    "Avatar.Reload": ("R", "换弹", "Reload"),
    "Avatar.Sprint": ("ShiftLeft", "冲刺", "Sprint"),
    "Avatar.Climb": ("Space", "攀爬", "Climb"),
    "Avatar.Dodge": ("AltLeft", "飞扑", "Dive"),
    "Avatar.MoveForward": ("W", "前进", "Forward"),
    "Avatar.MoveRight": ("D", "向右移动", "Move right"),
    "Avatar.MoveBack": ("S", "后退", "Back"),
    "Avatar.MoveLeft": ("A", "向左移动", "Move left"),
    "Stratagem.Start": ("CtrlLeft", "呼叫菜单", "Stratagem menu"),
    **{f"Stratagem.{s}": (k, f"配备方向{a}", f"Stratagem {s}") for s, k, a in zip(ARROWS, WASD, "↑→↓←")},
}


def _steam():
    try:
        import winreg
    except ImportError:
        return None, None

    def value(section, name):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam" + section) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None

    path = value("", "SteamPath")
    if not isinstance(path, str) or not path:
        path = None
    active = value(r"\ActiveProcess", "ActiveUser")
    if not path and os.getenv("ProgramFiles(x86)"):
        path = Path(os.environ["ProgramFiles(x86)"]) / "Steam"
    return Path(path) if path else None, str(active) if type(active) is int and active > 0 else None


def _locate():
    root, active = _steam()
    if root:
        users = root / "userdata"
        profiles = [users / active] if active else [p for p in users.glob("*") if p.name.isdecimal()]
        candidates = []
        for profile in profiles:
            game = profile / "553850"
            for base in (game / "remote", game):
                cfg = base / "input_settings.config"
                if cfg.is_file():
                    candidates.append(cfg)
                    break
        if len(candidates) > 1:
            raise ValueError("Multiple Steam users")
        if candidates:
            return candidates[0]
    if os.getenv("APPDATA"):
        saves = Path(os.environ["APPDATA"]) / "Arrowhead" / "Helldivers2" / "saves"
        candidates = list(saves.glob("*_input_settings.config"))
        if (saves / "input_settings.config").is_file():
            candidates.append(saves / "input_settings.config")
        if len(candidates) == 1:
            return candidates[0]
    raise ValueError("Missing or ambiguous game settings")


_TOKEN = re.compile(r'\s+|//[^\n]*|"(?:[^"\\\n]|\\.)*"|[\w.+-]+|[][={},]|.', re.ASCII)


def _parse(source):
    """Parse the game's assignment syntax with optional commas and // comments."""
    tokens = iter(
        t for t in _TOKEN.findall(source) if not t.isspace() and t != "," and not t.startswith("//")
    )

    def take():
        token = next(tokens, None)
        if token is None:
            raise ValueError("Incomplete input file")
        return token

    def mapping(end, depth):
        obj = {}
        while (name := next(tokens, None)) != end:
            if not name or not re.fullmatch("[a-zA-Z0-9_]{1,80}", name) or name in obj or take() != "=":
                raise ValueError("Invalid assignment")
            obj[name] = value(take(), depth + 1)
        return obj

    def value(token, depth):
        if depth > 8:
            raise ValueError("Excessive nesting")
        if token == "{":
            return mapping("}", depth)
        if token == "[":
            seq = []
            while (item := take()) != "]":
                seq.append(value(item, depth + 1))
            return seq
        if token.startswith('"') and len(token) > 1:
            return token[1:-1]
        if not re.fullmatch(r"[\w.+-]+", token):
            raise ValueError("Invalid value")
        return token

    return mapping(None, 0)


_KEY_NAMES = {k.lower(): k for k in HOLD}
_KEY_NAMES.update(
    {
        f"{side}{mod}".lower(): f"{mod}{side}"
        for mod in ("Ctrl", "Alt", "Shift")
        for side in ("Left", "Right")
    }
)
_KEY_NAMES.update({f"numpad{i}": f"Num{i}" for i in range(10)})
_MOUSE = {"MouseButton4": "Mouse4", "MouseButton5": "Mouse5", "MouseButtonMiddle": "Middle"}


def _keys(entry):
    if not isinstance(entry, dict) or not all(
        isinstance(entry.get(f), str) for f in ("device_type", "input", "trigger")
    ):
        raise ValueError("Malformed binding")
    device, raw = entry["device_type"], entry["input"]
    if device == "Keyboard":
        return (_KEY_NAMES.get(raw.lower().replace(" ", ""), ""),)
    if device == "Mouse":
        if raw == "MouseWheel":
            return {
                "Y+": ("WheelUp",),
                "Y-": ("WheelDown",),
                "Y": ("WheelUp", "WheelDown"),
                "Any": ("WheelUp", "WheelDown"),
            }.get(entry["trigger"], ())
        return (_MOUSE.get(raw, ""),)
    return ()


def _overrides(path):
    with path.open("rb") as stream:
        data = stream.read(512 * 1024 + 1)
    if len(data) > 512 * 1024:
        raise ValueError("Input file too large")
    parsed = _parse(data.decode("utf-8-sig"))
    if not parsed:
        raise ValueError("Empty settings")
    actions = {}
    for group, section in parsed.items():
        if group == "settings":
            continue
        if not isinstance(section, dict):
            raise ValueError("Malformed section")
        for name, rows in section.items():
            if not isinstance(rows, list):
                raise ValueError("Malformed action")
            actions[group + "." + name] = [(key, r["trigger"]) for r in rows for key in _keys(r)]
    return actions


def _names(actions):
    pairs = [_ACTIONS.get(n, ("", n[:40], n[:40])) for n in actions]
    suffix = "…" if len(pairs) > 3 else ""
    return "、".join(p[1] for p in pairs[:3]) + suffix, ", ".join(p[2] for p in pairs[:3]) + suffix


def scan(config: Config) -> list[Row]:
    """Check all five triggers, plus affected output/control keys. Never infer a key is free."""
    rows = []
    triggers = (*config.slots, config.reinforce)
    try:
        actions = _overrides(_locate())
    except (OSError, ValueError):
        return [
            (
                k,
                "unknown",
                "未读到有效的游戏键位，请手动核对",
                "Game bindings unavailable. Check manually.",
            )
            for k in triggers
        ]
    for key in (*triggers, config.pause):
        found = [a for a, items in actions.items() if any(k == key for k, _ in items)]
        defaults = [n for n, (k, *_) in _ACTIONS.items() if k == key and n not in actions]
        if found:
            zh, en = _names(found)
            rows.append((key, "bound", zh, en))
        elif defaults:
            zh, en = _names(defaults)
            rows.append((key, "unknown", f"默认可能占用 · {zh}", f"Possible default · {en}"))
        elif key in triggers:
            rows.append((key, "unknown", "未见显式绑定，请核对", "No explicit binding. Verify in game."))
    for expected, key, symbol in zip(
        ("Start", *ARROWS), (config.hold, *config.directions), ("", "↑", "→", "↓", "←")
    ):
        name = "Stratagem." + expected
        zh, en = ("配备方向" + symbol, "Direction " + symbol) if symbol else ("呼叫菜单", "Menu")
        other = [a for a, items in actions.items() if a != name and any(k == key for k, _ in items)]
        if name not in actions:
            default = _ACTIONS[name][0]
            if default != key and not other:
                rows.append(
                    (
                        key,
                        "unknown",
                        f"{zh}默认 {default}，请核对",
                        f"{en} defaults to {default}. Verify.",
                    )
                )
                continue
        elif not any(k == key and (symbol or trigger == "Hold") for k, trigger in actions[name]):
            mappings = actions[name]
            saved = "/".join(dict.fromkeys(k for k, _ in mappings if k))[:48]
            if not symbol:
                mode = next((v for k, v in mappings if k == key), "")
                if mode:
                    rows.append((key, "mismatch", "呼叫菜单应设为按住", "Set the menu to Hold."))
                    continue
            rows.append(
                (
                    key,
                    "mismatch",
                    f"{zh}为 {saved}" if saved else f"{zh}未匹配",
                    f"{en} uses {saved}" if saved else f"{en} does not match",
                )
            )
            continue
        if other:
            conflict_zh, conflict_en = _names(other)
            rows.append((key, "bound", conflict_zh, conflict_en))
    return rows
