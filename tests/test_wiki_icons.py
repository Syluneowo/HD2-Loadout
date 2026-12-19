"""Exercise only synthetic static shapes, without writing any image files."""

import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import QCoreApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from build_wiki_icons import render  # noqa: E402

from vision import features  # noqa: E402
from wiki_icons import render_icon  # noqa: E402


def document(shapes):
    return b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">' + shapes + b"</svg>"


SHAPE = b'<path style="fill:#55b9d2" d="M48 58h160v120H48z"/>'


class WikiIconsTest(unittest.TestCase):
    def test_export_variants_are_build_only(self):
        svg = document(
            b'<desc>Traced by Example</desc><g transform="translate(-276 -306)">'
            b'<g clip-path="url(#a)"><path style="fill:#190301" transform="translate(0 306)" '
            b'd="M276 0h256v256H276z"/><path style="fill:#dc6455" d="M30 40q80 -10 160 0v130H30z" '
            b'transform="matrix(1 0 0 1 276 306)"/>'
            b'<circle cx="376" cy="396" r="20" style="fill:#ffe" transform="translate(0)"/></g></g>'
        )
        with self.assertRaises(ValueError):
            render_icon(svg, "鹰")
        png, credit = render(svg, "鹰")
        self.assertEqual(credit, "Traced by Example")
        image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(image[0, 0].tolist(), [41, 41, 41])
        self.assertEqual(image[65, 74].tolist(), [238, 255, 255])
        self.assertEqual(image[79, 104].tolist(), [85, 100, 220])
        for bad in (
            b"<!DOCTYPE svg>" + svg,
            svg.replace(b"matrix(1", b"matrix(999"),
            svg.replace(b"#dc6455", b"url(http://example.org/)"),
            svg.replace(b"<circle ", b"<use "),
            svg.replace(b"Traced by Example", b"unknown"),
        ):
            with self.assertRaises(ValueError):
                render(bad, "鹰")

    def test_offscreen_in_worker(self):
        original = QCoreApplication.instance()
        svg = document(
            b'<desc>Example</desc><g transform="translate(-2 -2)">'
            b'<path style="fill:#011419" d="M0 0h256v256H0z"/>'
            + SHAPE.replace(b"<path ", b'<path transform="translate(2 2)scale(.99)" ')
            + b'<path fill="#ffe" d="M100 100h30v30H100z"/></g>'
        )
        with ThreadPoolExecutor(1) as pool:
            png = pool.submit(render_icon, svg, "支").result()
        self.assertIs(original, QCoreApplication.instance())
        self.assertTrue(png.startswith(b"\x89PNG\r\n\x1a\n"))
        image = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
        self.assertEqual(image.shape, (188, 188, 3))
        self.assertEqual(features(image)[0], 0)
        self.assertEqual(image[0, 0].tolist(), [41] * 3)
        self.assertEqual(image[90, 90].tolist(), [238, 255, 255])

    def test_wrong_ink_or_undetectable(self):
        for shape, group in (
            (SHAPE, "轨"),
            (SHAPE, ""),
            (SHAPE.replace(b"#55b9d2", b"#fff"), "支"),
            (SHAPE.replace(b"h160v120", b"h2v2"), "支"),
        ):
            with self.subTest(shape=shape, group=group), self.assertRaises(ValueError):
                render_icon(document(shape), group)

    def test_no_resources_or_dynamic_content(self):
        for extra in (
            b"<script>test</script>",
            b'<image href="data:abc"/>',
            b'<use href="https://example.org"/>',
            b"<animate/>",
            b"<style>* { fill:red }</style>",
            b'<g clip-path="url(https://example.org)"/>',
            b'<path d="M0 0" style="fill:url(#a)"/>',
            b'<path d="M0 0" onload="foo()" fill="#eee"/>',
            b'<path d="M0 0" transform="scale(9999)" fill="#eee"/>',
            b"<foreignObject/>",
            b"<g><g><g/></g></g>",
            b"&amp;",
        ):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                render_icon(document(SHAPE + extra), "支")

    def test_bounds(self):
        for bad in (
            b"<!DOCTYPE svg>" + document(SHAPE),
            b"\x00" + document(SHAPE),
            document(SHAPE)[:-4],
            document(SHAPE * 17),
            document(SHAPE + b" " * 17000),
            document(SHAPE).replace(b"256", b"10000"),
        ):
            with self.assertRaises(ValueError):
                render_icon(bad, "支")
        for path in (b"M0 0H10000", b"m1", b"M0 0C2 3", b"M0 0A1 2 0 2 0 1 1", b"M0 0" + b"h1" * 600):
            with self.assertRaises(ValueError):
                render_icon(document(SHAPE + b'<path d="' + path + b'" fill="#eee"/>'), "支")
