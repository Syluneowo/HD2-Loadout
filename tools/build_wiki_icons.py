"""Build the Windows artwork folder from a reviewed, local Helldivers Wiki cache.

The cache contains wiki/available.json from wiki_library.check and raw/<seq>.svg
from each listed icon URL. This tool does not fetch files or use player templates.
"""

import argparse
import hashlib
import re
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import wiki_icons as icons  # noqa: E402
import wiki_library as wiki  # noqa: E402
from macrolib import catalog  # noqa: E402

# One reviewed CorelDRAW export uses a DTD and CSS instead of inline fills.
# Only the two foreground paths of this exact export are retained.
_COREL = "8effadd3d319869d910d1565e78bc68e53b65db7a5e06e58e26f3cf0bf02ad74"
_NUM = r"-?(?:[0-9]{1,5}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})"
_MATRIX = re.compile(rf"matrix\(({_NUM}) 0 0 ({_NUM}) {_NUM} {_NUM}\)")
_ROTATE = re.compile(rf"rotate\((?:-45|135) {_NUM} {_NUM}\)scale\(({_NUM})(?: ({_NUM}))?\)")
_SINGLE = re.compile(rf"translate\({icons._NUM}\)")


def _transform(transform):
    match = _MATRIX.fullmatch(transform) or _ROTATE.fullmatch(transform)
    if match and all(0.01 <= abs(float(v)) <= 45 for v in match.groups("1")):
        return transform
    if _SINGLE.fullmatch(transform):
        return transform
    return icons._transform(transform)


def _corel(svg):
    # No DTD, CSS or other source markup reaches the renderer.
    xml = ET.fromstring(svg[svg.index(b"<svg ") :])
    clean = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 2666.67 2666.67")
    paths = xml.findall(".//" + icons._SVG + "path")
    for path, color in zip(paths[-2:], ("#55b9d2", "#ffffee"), strict=True):
        data = icons._geometry(path.attrib["d"], token_limit=2048)
        ET.SubElement(clean, "path", d=data, fill=color, attrib={"fill-rule": "evenodd"})
    return ET.tostring(clean)


def _affinity(svg):
    """Retain only recognized geometry in the export's clipped foreground group."""
    root = ET.fromstring(svg)
    if root.get("viewBox") != "0 0 256 256":
        raise ValueError("Unexpected canvas")
    g = icons._SVG + "g"
    layers = root.findall(f"./{g}[@transform='translate(-276 -306)']/{g}[@clip-path='url(#a)']")
    if len(layers) != 1 or not 1 <= len(layers[0]) <= 18:
        raise ValueError("Unexpected foreground group")
    clean = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 256 256")
    for node in layers[0]:
        style = node.get("style", "")
        if (
            style in ("fill:#011419", "fill:#190301", "fill:#081901")
            and node.get("d") == "M276 0h256v256H276z"
        ):
            continue
        transform = node.get("transform", "")
        if node.get("d") == icons._FRAME and transform == "matrix(1 0 0 17.06667 0 306)":
            continue
        if style not in ("fill:#55b9d2", "fill:#dc6455", "fill:#699655", "fill:#ffe"):
            raise ValueError("Unknown pigment")
        move = f"translate(-276 -306) {_transform(transform)}".strip()
        if node.tag == icons._SVG + "path":
            ET.SubElement(
                clean,
                "path",
                d=icons._geometry(node.attrib["d"]),
                fill=style[5:],
                transform=move,
                attrib={"fill-rule": "evenodd"},
            )
        elif node.tag == icons._SVG + "circle":
            circle = {k: node.attrib[k] for k in ("cx", "cy", "r")}
            if (
                not all(re.fullmatch(icons._NUM, s) for s in circle.values())
                or not 0 < float(circle["r"]) < 256
            ):
                raise ValueError("Unknown circle geometry")
            ET.SubElement(clean, "circle", transform=move, fill=style[5:], attrib=circle)
        else:
            raise ValueError("Unsupported foreground element")
    return ET.tostring(clean)


def render(svg, group):
    if len(svg) > 16384:
        raise ValueError("Excessive SVG size")
    if hashlib.sha256(svg).hexdigest() == _COREL:
        return icons._render_static(
            _corel(svg), group
        ), "Helldivers Wiki contributors (no SVG tracing credit)"
    if not svg.isascii() or any(x in svg for x in (b"<!", b"<?", b"&", b"\0")) or svg.count(b"<") > 64:
        raise ValueError("Unknown SVG encoding or declaration")
    credit = ET.fromstring(svg).findtext(icons._SVG + "desc", default="")
    if not re.fullmatch(r"Traced by [a-zA-Z0-9 _.-]{1,80}", credit):
        raise ValueError("Check tracing credit")
    try:
        png = icons.render_icon(svg, group)
    except ValueError:
        png = icons._render_static(_affinity(svg), group)
    return png, credit


def build(cache, output):
    base = catalog()
    revision, _, rows = wiki._read(cache / "wiki" / "available.json")
    wiki._compare(rows, base, {}, {})
    credits = [
        "Helldivers Wiki contributors · Stratagems",
        wiki.SOURCE,
        f"{wiki.SOURCE}?oldid={revision}",
        f"{wiki.SOURCE}?action=history",
        "",
        "Wiki contributions and adaptations, where applicable, are licensed under",
        "Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International",
        wiki.LICENSE,
        "HELLDIVERS 2 game artwork and trademarks remain with their respective owners.",
        "These images are separate from the project's MIT-licensed source code.",
        "The listed SVGs were rasterized at 188 x 188 pixels. The outer frame was",
        "omitted and the canvas replaced with neutral gray. Foreground colors and",
        "geometry are retained. No endorsement is implied.",
        "",
        "图标来源为 Helldivers Wiki 的 Stratagems 表，下列各项列出原文件和署名。",
        "图标去除外框、统一深灰底并转成 PNG。Wiki 贡献及其改编在适用时按 CC BY-NC-SA 4.0 许可。",
        "游戏图像及商标权利归原权利人所有，图标不适用程序代码的 MIT 许可。",
    ]
    pngs = {}
    for seq in base:
        row = rows[seq]
        url = row["icon"]
        if not url:
            raise ValueError(f"Missing source URL for {seq}")
        try:
            png, attribution = render((cache / "raw" / f"{seq}.svg").read_bytes(), row["group"])
        except Exception as exc:
            raise ValueError(f"Failed to process {seq} · {row['name']}") from exc
        pngs[seq] = png
        filename = url.partition("?")[0].split("/")[-1]
        credits.extend(
            (
                "",
                f"{seq}.png · {row['name']} · {attribution}",
                f"{wiki.ORIGIN}/wiki/File:{filename}",
                wiki.ORIGIN + url,
            )
        )
    if len(set(pngs.values())) != len(pngs):
        raise ValueError("Duplicate artwork")
    output.mkdir(parents=True, exist_ok=True)
    for seq, png in pngs.items():
        (output / f"{seq}.png").write_bytes(png)
    (output / "CREDITS.txt").write_text("\n".join(credits) + "\n", encoding="utf-8-sig")
    print(f"Rendered {len(pngs)} Wiki icons from Stratagems revision {revision}.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.cache, args.output)
