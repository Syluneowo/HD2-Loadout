"""Rebuild a small static subset of wiki icons before rendering them off-screen."""

import re
from xml.etree import ElementTree as ET

import cv2
import numpy as np
from PySide6.QtGui import QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

from vision import features

_SVG = "{http://www.w3.org/2000/svg}"
_STYLE = "fill-rule:evenodd;clip-rule:evenodd;stroke-linejoin:round;stroke-miterlimit:2"
_INK = {"支": 0, "防": 1, "鹰": 2, "轨": 2}  # vision.features uses BGR order.
_NUM = r"-?(?:[0-9]{1,4}(?:\.[0-9]{1,6})?|\.[0-9]{1,6})"
_TRANSLATE = re.compile(rf"translate\(({_NUM}) ({_NUM})\)(?:scale\(({_NUM})\))?")
_ARITY = {"m": 2, "l": 2, "h": 1, "v": 1, "s": 4, "q": 4, "c": 6, "a": 7, "z": 0}
_TOKEN = re.compile(r"[a-zA-Z]|-?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)")
# The current Affinity exports use these paths for the canvas and outer frame.
_CANVAS = "M276 306h256v256H276z"
_FRAME = "M276 15V0h256v15zM518 .82H290v13.36h228z"


def _check(condition):
    if not condition:
        raise ValueError("Unsupported or malformed wiki icon")


def _geometry(data, *, token_limit=1024):
    """Validate command arities and bound path complexity before Qt sees any numbers."""
    _check(data.startswith(("M", "m")) and len(data) <= 8192)
    _check(not _TOKEN.sub("", data).strip(" ,\n\r\t"))
    tokens = _TOKEN.findall(data)
    _check(len(tokens) <= token_limit)
    i = 0
    while i < len(tokens):
        cmd = tokens[i].lower()
        _check(cmd in _ARITY)
        i += 1
        start = i
        while i < len(tokens) and not tokens[i].isalpha():
            _check(re.fullmatch(_NUM, tokens[i]))
            i += 1
        size = _ARITY[cmd]
        if not size:
            _check(i == start)
            continue
        _check(i > start and (i - start) % size == 0)
        if cmd == "a":
            for j in range(start, i, size):
                _check(min(float(tokens[j]), float(tokens[j + 1])) >= 0.01)
                _check(tokens[j + 2] == "0" and all(t in ("0", "1") for t in tokens[j + 3 : j + 5]))
    return " ".join(tokens)


def _transform(value):
    if value:
        match = _TRANSLATE.fullmatch(value)
        _check(match and 0.01 <= float(match[3] or 1) <= 4)
    return value


def _static_svg(svg):
    # No DTDs, entity references, processing instructions or alternative encodings.
    _check(isinstance(svg, bytes) and 0 < len(svg) <= 16384 and svg.isascii())
    _check(not any(b in svg for b in (b"<!", b"<?", b"&", b"\0")) and svg.count(b"<") <= 64)
    try:
        root = ET.fromstring(svg.decode("ascii"))
    except ET.ParseError as exc:
        raise ValueError("Invalid SVG") from exc

    _check(root.tag == _SVG + "svg" and root.get("viewBox") == "0 0 256 256")
    _check(root.attrib.keys() <= {"viewBox", "style", "{http://www.w3.org/XML/1998/namespace}space"})
    _check(root.get("style", _STYLE) == _STYLE)
    # Only synthesized paths are handed to the renderer, never the downloaded XML.
    clean = ET.Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 256 256")

    def collect(parent, inherited="", depth=0):
        _check(depth <= 2 and not (parent.text or "").strip())
        for node in parent:
            _check(not (node.tail or "").strip())
            if node.tag == _SVG + "desc":
                _check(not node.attrib and len(node) == 0)
            elif node.tag == _SVG + "clipPath":
                _check(node.attrib == {"id": "a"} and len(node) == 1)
                _check(
                    node[0].tag == _SVG + "path"
                    and node[0].attrib == {"d": _CANVAS}
                    and len(node[0]) == 0
                )
            elif node.tag == _SVG + "g":
                _check(
                    node.attrib.keys() <= {"{https://www.affinity.studio/}id", "transform", "clip-path"}
                )
                _check(node.get("clip-path", "url(#a)") == "url(#a)")
                _check(not (inherited and node.get("transform")))
                collect(node, inherited or _transform(node.get("transform", "")), depth + 1)
            else:
                _check(node.tag == _SVG + "path" and len(node) == 0 and not node.text)
                _check(node.attrib.keys() <= {"d", "transform", "style", "fill"})
                _check(("style" in node.attrib) != ("fill" in node.attrib))
                style = node.get("style", "fill:" + node.get("fill", ""))
                _check(re.fullmatch(r"fill:(?:#[0-9a-fA-F]{3}(?:[0-9a-fA-F]{3})?|none)", style))
                data = node.get("d", "")
                transform = node.get("transform", "")
                if data == _FRAME and transform == "matrix(1 0 0 17.06667 0 306)":
                    continue
                geometry = _geometry(data)
                move = (inherited + " " + _transform(transform)).strip()
                if style not in ("fill:none", "fill:#011419", "fill:#190301", "fill:#081901"):
                    ET.SubElement(
                        clean,
                        "path",
                        d=geometry,
                        fill=style[5:],
                        transform=move,
                        attrib={"fill-rule": "evenodd"},
                    )

    collect(root)
    _check(0 < len(clean) <= 16)
    return ET.tostring(clean)


def render_icon(svg: bytes, group: str) -> bytes:
    """Return a 188px reference PNG suitable for the recognizer, without a GUI application."""
    return _render_static(_static_svg(svg), group)


def _render_static(clean: bytes, group: str) -> bytes:
    """Rasterize a newly constructed, validated document, never raw downloaded SVG."""
    _check(isinstance(group, str) and group in _INK)
    renderer = QSvgRenderer(clean)
    _check(renderer.isValid())
    image = QImage(188, 188, QImage.Format.Format_RGB32)
    image.fill(0xFF292929)
    painter = QPainter(image)
    try:
        renderer.render(painter)
    finally:
        painter.end()
    bgr = cv2.cvtColor(
        np.frombuffer(image.constBits(), np.uint8).reshape(188, 188, 4), cv2.COLOR_BGRA2BGR
    )
    description = features(bgr)
    _check(description is not None and description[0] == _INK[group])
    ok, png = cv2.imencode(".png", bgr)
    _check(ok)
    return png.tobytes()
