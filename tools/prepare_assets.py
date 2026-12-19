"""Render user-provided reference SVGs and derive two private screen masks offline."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import cv2
import numpy as np
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "src" / "assets"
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


def calibrate(frame, column):
    if frame is None or not 1.70 <= frame.shape[1] / frame.shape[0] <= 1.85:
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
    for stem, mask in masks.items():
        cv2.imencode(".png", mask)[1].tofile(str(ASSETS / (stem + ".png")))
    print("已生成本机玩家名及标题定位样本，未复制原图。")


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


if __name__ == "__main__":
    main()
