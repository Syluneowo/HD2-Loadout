"""Device-independent keyboard and mouse preferences. Never stores active state."""

from dataclasses import asdict, dataclass, fields
from pathlib import Path
from string import ascii_uppercase, digits

from presets import read_json, save_json

FILE = "keyboard_mouse.json"
MIN_MS, MAX_MS = 10, 250
MODIFIERS = frozenset(f"{mod}{side}" for mod in ("Ctrl", "Shift", "Alt") for side in ("Left", "Right"))
FUNCTIONS = frozenset(f"F{i}" for i in range(1, 13))
MOUSE = frozenset(("Mouse4", "Mouse5", "WheelUp", "WheelDown", "Middle"))
ARROWS = ("Up", "Right", "Down", "Left")
DIRECTIONS = frozenset((*ARROWS, *digits, *ascii_uppercase, *(f"Num{n}" for n in digits)))
KEYBOARD = (
    DIRECTIONS
    | FUNCTIONS
    | {
        "Space",
        "Tab",
        "CapsLock",
        "Enter",
        "Backspace",
        "Home",
        "End",
        "PageUp",
        "PageDown",
        "Insert",
        "Delete",
    }
)
TRIGGERS = KEYBOARD | MOUSE
HOLD = (TRIGGERS | MODIFIERS) - {"WheelUp", "WheelDown"}
MOUSE_PRESET = ("Mouse4", "Mouse5", "WheelUp", "WheelDown", "Middle")
NUMBER_PRESET = ("1", "2", "3", "4", "5")
FUNCTION_PRESET = ("F1", "F2", "F3", "F4", "F5")
WASD = ("W", "D", "S", "A")


@dataclass(frozen=True)
class Config:
    slots: tuple[str, ...] = MOUSE_PRESET[:4]
    reinforce: str = MOUSE_PRESET[4]
    hold: str = "CtrlLeft"
    directions: tuple[str, ...] = ARROWS
    press_ms: int = 40
    gap_ms: int = 40
    pause: str = "F10"

    def validate(self) -> None:
        if not all(type(v) is int and MIN_MS <= v <= MAX_MS for v in (self.press_ms, self.gap_ms)):
            raise ValueError("timing")
        if not all(isinstance(keys, tuple) and len(keys) == 4 for keys in (self.slots, self.directions)):
            raise ValueError("shape")
        triggers = (*self.slots, self.reinforce)
        keys = (*triggers, self.hold, *self.directions, self.pause)
        if not all(isinstance(key, str) for key in keys):
            raise ValueError("key")
        if self.hold not in HOLD or not set(triggers) <= TRIGGERS:
            raise ValueError("key")
        if self.pause not in FUNCTIONS:
            raise ValueError("pause")
        if not set(self.directions) <= DIRECTIONS:
            raise ValueError("direction")
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate")
        # Never configure OS/task shortcuts in the held modifier layer.
        reserved = {
            "Alt": {"Tab", "Space", "F4", "Enter"},
            "Ctrl": {"Tab"},
            "Shift": {"Delete"},
        }
        if any(
            self.hold.startswith(mod) and (set(triggers) | {self.pause}) & blocked
            for mod, blocked in reserved.items()
        ):
            raise ValueError("reserved")


def load(folder: Path) -> Config:
    path = Path(folder) / FILE
    if not path.exists():
        return Config()
    data = read_json(path)
    if (
        type(data.get("version")) is not int
        or data.pop("version") != 1
        or set(data) != {f.name for f in fields(Config)}
    ):
        raise ValueError("shape")
    for key in ("slots", "directions"):
        if not isinstance(data[key], list):
            raise ValueError("shape")
        data[key] = tuple(data[key])
    config = Config(**data)
    config.validate()
    return config


def save(folder: Path, config: Config) -> None:
    config.validate()
    save_json(Path(folder) / FILE, {"version": 1, **asdict(config)})
