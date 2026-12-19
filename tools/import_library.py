"""Save the public direction IDs with private display names, never raw profiles."""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from macrolib import DATA, FLY, REINFORCE, catalog, read_station  # noqa:E402


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--controller", type=Path, default=FLY)
    p.add_argument("--data", type=Path, default=DATA)
    a = p.parse_args()
    lib = read_station(a.controller)
    allowed = set(catalog()) | {REINFORCE}
    items = {key: macro.name for key, macro in lib.items() if key in allowed}
    if len(items) < 5:
        raise ValueError("没有足够的方向宏")
    a.data.mkdir(parents=True, exist_ok=True)
    tmp = a.data / "macros.json.tmp"
    tmp.write_text(json.dumps(items, indent=2, ensure_ascii=False), "utf-8")
    tmp.replace(a.data / "macros.json")
    print(f"已导入 {len(items) - 1} 个方向宏名称和增援。")


if __name__ == "__main__":
    main()
