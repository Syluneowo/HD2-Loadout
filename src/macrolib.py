"""Combine built-in and confirmed direction codes with private display names."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from functools import cache
from pathlib import Path

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
ASSETS = BASE / "assets"
DATA = (Path(sys.executable).parent if getattr(sys, "frozen", False) else BASE.parent) / "data"
FLY = Path(
    os.environ.get(
        "HD2_CONTROLLER_DIR",
        Path(os.environ.get("ProgramFiles", ".")) / "Flydigi Space Station" / "Configs" / "Controller",
    )
)
KEYS = {22: "M5", 23: "M6", 7: "X", 8: "Y"}
BUTTONS = {18: "M1", 19: "M2", 20: "M3", 21: "M4", **KEYS}
REINFORCE = "02130"
WIKI_ZH = {
    "BOM-30 Stone Burner": "BOM-30 石焚器",
    "DI-2 Shield Piercer": "DI-2 破盾器",
}


def checked_keys(keys):
    if (
        not isinstance(keys, (tuple, list))
        or len(keys) != 4
        or not all(type(k) is int and k in BUTTONS for k in keys)
        or len(set(keys)) != 4
    ):
        raise ValueError("请从 M1～M6、X、Y 中选择四个不同的按键")
    return tuple(keys)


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
    wiki_title: str = ""

    @property
    def arrows(self):
        return " ".join("↑→↓←"[int(ch)] for ch in self.seq)


def read_station(base=FLY):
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


def directional(seq, name, *, wiki_title=""):
    if not (3 <= len(seq) <= 16 and set(seq) <= set("0123")):
        raise ValueError("方向序列格式无效")
    steps = tuple(
        (int(k), event, 0 if i == 0 and event == 1 else 20) for i, k in enumerate(seq) for event in (1, 0)
    )
    return Macro(seq, name, steps, wiki_title)


def catalog():
    return json.loads((ASSETS / "icons.json").read_text("utf-8"))


@cache
def _standard_codes():
    return frozenset(catalog())


def selectable(m):
    return (
        m.seq != REINFORCE
        and not m.name.startswith("任")
        and (m.seq in _standard_codes() or bool(m.wiki_title))
    )


def _private_names(base, local, allowed):
    # Private files may customize names but never authorize a new code.
    saved = Path(local) / "macros.json"
    if saved.is_file():
        items = json.loads(saved.read_text("utf-8-sig"))
        if not isinstance(items, dict):
            raise ValueError("本地宏清单格式无效")
        result = {
            s: name
            for s, name in items.items()
            if s in allowed
            and isinstance(name, str)
            and name.startswith(("轨 - ", "鹰 - ", "支 - ", "防 - ", "任 - "))
        }
        if REINFORCE not in result or len(result) < 5:
            raise ValueError("宏清单不完整，请重新导入方向宏")
        return result
    if base is not None and (Path(base) / "macro" / "index.dat").is_file():
        return {s: m.name for s, m in read_station(base).items() if s in allowed}
    return {}


def library(base=FLY, local=DATA):
    from wiki_library import accepted

    standard = catalog()
    additions = accepted(Path(local), standard)
    try:
        private = _private_names(base, local, set(standard) | set(additions) | {REINFORCE})
    except (ValueError, OSError):
        if base is not None:
            raise
        private = {}
    defense = set(
        "201030 201031 201200 2013 20123 201201 20112 20121 20110 20113 203111 21231 203113 223131 2300 2301 2331 2332".split()
    )
    result = {}
    for seq, name in standard.items():
        cat = (
            "防"
            if seq in defense
            else "轨"
            if name.startswith("Orbital ")
            else "鹰"
            if name.startswith("Eagle ")
            else "支"
        )
        result[seq] = directional(seq, private.get(seq, cat + " - " + name))
    result[REINFORCE] = directional(REINFORCE, private.get(REINFORCE, "任 - 增援"))
    for seq, row in additions.items():
        if seq in result or seq != row["seq"] or row["group"] not in ("支", "轨", "鹰", "防"):
            continue
        title = row["name"]
        label = private.get(seq, "").partition(" - ")[2] or WIKI_ZH.get(title, title)
        result[seq] = directional(seq, row["group"] + " - " + label, wiki_title=title)
    return result
