"""Read the user's own direction sequences from the Flydigi library. No edits."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ASSETS = BASE / "assets"
FLY = Path(
    os.environ.get(
        "HD2_CONTROLLER_DIR",
        Path(os.environ.get("ProgramFiles", ".")) / "Flydigi Space Station" / "Configs" / "Controller",
    )
)
KEYS = {22: "M5", 23: "M6", 7: "X", 8: "Y"}
REINFORCE = "02130"


def decode(buf):
    i = 0

    def varint():
        nonlocal i
        value = 0
        for shift in range(0, 70, 7):
            b = buf[i]
            i += 1
            value |= (b & 127) << shift
            if b < 128:
                return value
        raise ValueError("飞智记录格式错误")

    fields = {}
    while i < len(buf):
        key = varint()
        if key & 7 == 0:
            value = varint()
        elif key & 7 == 2:
            n = varint()
            if i + n > len(buf):
                raise ValueError("飞智记录不完整")
            value = buf[i : i + n]
            i += n
        else:
            raise ValueError("无法读取当前版本的飞智记录")
        fields.setdefault(key >> 3, []).append(value)
    return fields


def value(obj, k, default=0):
    return obj.get(k, [default])[0]


@dataclass(frozen=True)
class Macro:
    seq: str
    name: str
    steps: tuple

    @property
    def arrows(self):
        return " ".join("↑→↓←"[int(ch)] for ch in self.seq)


def library(base=FLY):
    path = base / "macro"
    result = {}
    for entry in decode((path / "index.dat").read_bytes())[2]:
        record = decode(entry)
        name = value(record, 2).decode("utf-8")
        ident = value(record, 5).decode("ascii")
        if not name.startswith(("支 - ", "轨 - ", "防 - ", "鹰 - ", "任 - ")) or not ident.isdigit():
            continue
        msg = decode((path / (ident + ".dat")).read_bytes())
        steps = []
        for node in msg.get(4, []):
            a = decode(node)
            steps.append((value(a, 1), value(a, 3), value(a, 2)))
        if not (
            6 <= len(steps) <= 32
            and len(steps) % 2 == 0
            and value(msg, 2) == len(steps)
            and value(msg, 3) == 1
        ):
            continue
        if any(
            key not in range(4)
            or event != 1 - i % 2
            or delay != (20 if i else 0)
            or (i % 2 and key != steps[i - 1][0])
            for i, (key, event, delay) in enumerate(steps)
        ):
            continue
        seq = "".join(str(t[0]) for t in steps[::2])
        if seq in result:
            raise ValueError("宏库有重复方向序列，请核对 " + name)
        result[seq] = Macro(seq, name, tuple(steps))
    if REINFORCE not in result:
        raise ValueError("未找到 20 ms 增援宏，已停止")
    return result


def config_tag(uid, base=FLY):
    if len(uid) != 13 or not any(uid):
        raise ValueError("无法确认手柄序列号")
    path = base / "k5" / "onboard" / (uid.hex() + ".dat")
    if not path.is_file():
        raise ValueError("找不到这只八爪鱼 5 的飞智配置，先用空间站同步")
    slots = decode(path.read_bytes()).get(1, [])
    if len(slots) != 4:
        raise ValueError("板载配置数量异常")
    slot = decode(slots[1])
    if (value(slot, 1), value(slot, 2), value(slot, 5)) != (1, 769, b"HD2"):
        raise ValueError("第 2 档不是 HD2 或配置版本不支持")
    return value(slot, 4)
