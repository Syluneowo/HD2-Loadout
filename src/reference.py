"""Select a player by nickname or a pair of local masks. Never store full screenshots."""

import tempfile
from pathlib import Path

import cv2
import numpy as np

from macrolib import ASSETS
from player_match import NAME_LIMIT
from presets import read_json, save_json


def nickname(folder):
    """An invalid nickname profile must not silently select a previous player."""
    try:
        path = folder / "player.json"
        if not path.exists():
            return ""
        value = read_json(path).get("name")
        if (
            isinstance(value, str)
            and len(value) <= NAME_LIMIT
            and (not value or (value.strip() and value.isprintable()))
        ):
            return value.strip()
    except (OSError, ValueError, RecursionError):
        pass
    return None


def save_name(folder, name):
    if (
        not isinstance(name, str)
        or len(name) > NAME_LIMIT
        or (name and (not name.strip() or not name.isprintable()))
    ):
        raise ValueError("Invalid player name")
    save_json(folder / "player.json", {"name": name.strip()})


def calibrate(frame, column):
    if (
        column not in (1, 2, 3, 4)
        or frame is None
        or frame.shape[0] < 700
        or not 1.70 <= frame.shape[1] / frame.shape[0] <= 1.85
    ):
        raise ValueError("需要一张未裁剪的 16∶9 武装配置截图")
    h, w = frame.shape[:2]
    masks = {}
    for stem, x, y, width, height in [
        ("user", 181 + (column - 1) * 614, 275, 132, 23),
        ("header", 460, 127, 130, 33),
    ]:
        p = frame[
            round(y * h / 1440) : round((y + height) * h / 1440),
            round(x * w / 2560) : round((x + width) * w / 2560),
        ]
        val = cv2.resize(p, (width, height)).min(axis=2).astype(np.float32)
        mask = np.clip((val - 115) * 1.9, 0, 255).astype(np.uint8)
        if mask.std() < 25:
            raise ValueError("没有找到玩家名或武装配置标题，请检查分辨率、列号和 HUD 比例")
        masks[stem] = mask
    ASSETS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ASSETS) as temp:
        for stem, mask in masks.items():
            cv2.imencode(".png", mask)[1].tofile(str(Path(temp) / (stem + ".png")))
        for file in Path(temp).glob("*.png"):
            file.replace(ASSETS / file.name)
