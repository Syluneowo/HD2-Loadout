"""Render user-provided reference SVGs and derive two private screen masks offline."""

import argparse
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from reference import ASSETS, calibrate, save_name  # noqa: E402

REV = "2fe1d2ceb5397a3b14849afe43a14feb2f21ac58"


def make_icons(source):
    names = json.loads((ASSETS / "icons.json").read_text("utf-8"))
    app = QGuiApplication.instance() or QGuiApplication([])
    with ZipFile(source) as z:
        if z.comment and z.comment.decode("ascii") != REV:
            raise ValueError(f"请提供使用版本 {REV} 的参考图标压缩包。")
        files = {Path(n).stem: n for n in z.namelist() if n.endswith(".svg")}
        missing = set(names.values()) - files.keys()
        if missing:
            raise ValueError("缺少图标 " + ", ".join(sorted(missing)))
        folder = ASSETS / "icons"
        folder.mkdir(exist_ok=True, parents=True)
        for code, name in names.items():
            key = files[name]
            if z.getinfo(key).file_size > 1024 * 1024 or set(code) - set("0123"):
                raise ValueError(name)
            renderer = QSvgRenderer(z.read(key))
            if not renderer.isValid():
                raise ValueError(name)
            image = QImage(188, 188, QImage.Format.Format_RGB32)
            image.fill(0xFF292929)
            painter = QPainter(image)
            renderer.render(painter)
            painter.end()
            if not image.save(str(folder / (code + ".png"))):
                raise OSError("图标写入失败")
        print(f"已生成 {len(names)} 个本地图标")
    return app


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--icons", type=Path, help="Reference SVG zip, not extracted")
    p.add_argument("--screen", type=Path, help="Full Chinese loadout screenshot")
    p.add_argument("--column", type=int, choices=(1, 2, 3, 4), default=1)
    a = p.parse_args()
    if not a.icons and not a.screen:
        p.error("请指定 --icons 或 --screen")
    if a.icons:
        make_icons(a.icons)
    if a.screen:
        calibrate(cv2.imdecode(np.fromfile(a.screen, dtype=np.uint8), cv2.IMREAD_COLOR), a.column)
        save_name(ROOT / "data", "")
        print("已生成本机玩家名及标题定位样本，未复制原图。")


if __name__ == "__main__":
    main()
