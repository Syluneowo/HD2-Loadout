"""Local, device-independent presets. Only four known direction codes are saved."""

import json
from pathlib import Path

from macrolib import catalog


def place(selection, index, code):
    seqs = list(selection)
    if code and code in seqs:
        other = seqs.index(code)
        seqs[other] = seqs[index]
    seqs[index] = code
    return tuple(seqs)


def complete(selection, lib):
    known = catalog()
    return (
        len(selection) == 4
        and len(set(selection)) == 4
        and all(s in known and s in lib for s in selection)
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


class Presets:
    def __init__(self, folder):
        self.path = Path(folder) / "presets.json"

    def entries(self):
        doc = read_json(self.path)
        if not all(
            isinstance(k, str)
            and isinstance(v, list)
            and len(v) == 4
            and all(isinstance(s, str) for s in v)
            for k, v in doc.items()
        ):
            raise ValueError("配置文件格式错误")
        return {k: tuple(v) for k, v in doc.items()}

    def save(self, name, seqs, lib):
        name = name.strip()
        if not name or len(name) > 32 or not complete(seqs, lib):
            raise ValueError("方案名需为 1 至 32 个字符，且四格配备必须不同")
        doc = self.entries()
        doc[name] = tuple(seqs)
        save_json(self.path, doc)

    def remove(self, name):
        doc = self.entries()
        doc.pop(name, None)
        save_json(self.path, doc)
