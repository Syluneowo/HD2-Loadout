"""Local button preferences and named presets, including 0.2 direction-only files."""

import json
from pathlib import Path
from typing import NamedTuple

from macrolib import BUTTONS, KEYS, checked_keys, selectable


class Loadout(NamedTuple):
    keys: tuple
    seqs: tuple


def swap(values, source, target):
    items = list(values)
    items[source], items[target] = items[target], items[source]
    return tuple(items)


def place(selection, index, code):
    seqs = list(selection)
    if code and code in seqs:
        other = seqs.index(code)
        seqs[other] = seqs[index]
    seqs[index] = code
    return tuple(seqs)


def complete(selection, lib):
    return (
        len(selection) == 4
        and len(set(selection)) == 4
        and all(s in lib and lib[s].seq == s and selectable(lib[s]) for s in selection)
    )


def save_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(path)


def read_json(path):
    if not path.is_file():
        return {}
    doc = json.loads(path.read_text("utf-8-sig"))
    if not isinstance(doc, dict):
        raise ValueError("配置文件格式错误")
    return doc


def key_names(keys):
    return [BUTTONS[k] for k in checked_keys(keys)]


def key_ids(names):
    codes = {v: k for k, v in BUTTONS.items()}
    if not isinstance(names, list) or not all(isinstance(s, str) for s in names):
        raise ValueError("配置文件格式错误")
    return checked_keys([codes.get(s) for s in names])


def load_keys(folder):
    path = folder / "buttons.json"
    return key_ids(read_json(path).get("buttons")) if path.exists() else tuple(KEYS)


def save_keys(folder, keys):
    save_json(folder / "buttons.json", {"buttons": key_names(keys)})


class Presets:
    def __init__(self, folder):
        self.path = Path(folder) / "presets.json"

    def plans(self):
        plans = {}
        for name, record in read_json(self.path).items():
            keys = tuple(KEYS)
            if isinstance(record, dict):
                keys = key_ids(record.get("buttons"))
                record = record.get("seqs")
            if (
                not isinstance(record, list)
                or len(record) != 4
                or not all(isinstance(s, str) for s in record)
            ):
                raise ValueError("配置文件格式错误")
            plans[name] = Loadout(keys, tuple(record))
        return plans

    def entries(self):
        return {name: plan.seqs for name, plan in self.plans().items()}

    def _write(self, doc):
        save_json(
            self.path,
            {name: {"buttons": key_names(plan.keys), "seqs": plan.seqs} for name, plan in doc.items()},
        )

    def save(self, name, seqs, lib, keys=tuple(KEYS)):
        name = name.strip()
        if not name or len(name) > 32 or not complete(seqs, lib):
            raise ValueError("方案名需为 1 至 32 个字符，且四格配备必须不同")
        doc = self.plans()
        doc[name] = Loadout(checked_keys(keys), tuple(seqs))
        self._write(doc)

    def remove(self, name):
        doc = self.plans()
        doc.pop(name, None)
        self._write(doc)
