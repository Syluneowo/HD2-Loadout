"""Locate a typed player name using local glyphs on the Chinese loadout page.

Only the heading and the four player-name strips are sampled. Reject unrelated
pages, clipped labels, uncertain matches and duplicate names.
"""

import os
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtGui import QFont, QFontDatabase, QFontMetrics, QGuiApplication, QImage, QPainter

PITCH = 614
NAME_LIMIT = 32
_HEADER = "武装配置"
_FAMILIES = ("Microsoft YaHei", "Noto Sans SC", "Segoe UI", "Arial", "Verdana", "Calibri", "Bahnschrift")


def _fonts():
    if not isinstance(QGuiApplication.instance(), QGuiApplication):
        return []
    names = set(QFontDatabase.families())
    if not names.intersection(_FAMILIES) and (windows := os.getenv("WINDIR")):
        # The offscreen Qt backend used for offline testing can start with no fonts.
        for filename in ("msyh.ttc", "segoeui.ttf", "arial.ttf", "verdana.ttf", "calibri.ttf"):
            QFontDatabase.addApplicationFont(str(Path(windows) / "Fonts" / filename))
        names = set(QFontDatabase.families())
    return [family for family in _FAMILIES if family in names]


def _crop(mask):
    x, y, w, h = cv2.boundingRect(np.uint8(mask > 0.45))
    return mask[y : y + h, x : x + w]


def _render(text, family, height=30, bold=False):
    font = QFont(family)
    font.setPixelSize(height)
    font.setBold(bold)
    metrics = QFontMetrics(font)
    if not all(metrics.inFontUcs4(ord(c)) for c in text):
        return None
    image = QImage(metrics.horizontalAdvance(text) + 40, 80, QImage.Format.Format_Grayscale8)
    image.fill(0)
    painter = QPainter(image)
    painter.setFont(font)
    painter.setPen(0xFFFFFFFF)
    painter.drawText(20, 51, text)
    painter.end()
    raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine())
    clipped = _crop(raw[:, : image.width()].astype(np.float32) / 255)
    return clipped if clipped.size else None


def _small_variants(sample):
    # At 720p a thin stroke can land in either neighboring pixel. Simulate
    # both phases before rendering back into the 1440p reference coordinates.
    h, w = sample.shape
    for x in (0, 1):
        for y in (0, 1):
            padded = cv2.copyMakeBorder(sample, y, (h + y) % 2, x, (w + x) % 2, cv2.BORDER_CONSTANT)
            half = cv2.resize(padded, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
            full = cv2.resize(half, None, fx=2, fy=2)
            result = _crop(np.clip((255 * full - 104) / 124, 0, 1))
            if result.size:
                yield result


def _ink(bgr):
    return np.clip((bgr[:, :, :3].min(axis=2).astype(np.float32) - 104) / 124, 0, 1)


def _ranges(mask):
    active = (mask > 0.45).any(axis=0)
    return np.flatnonzero(np.diff(np.r_[0, active, 0])).reshape(-1, 2)


def _vector(mask, width):
    normalized = cv2.resize(mask, (width, 26), interpolation=cv2.INTER_LINEAR)
    smooth = cv2.GaussianBlur(normalized, (5, 5), 0.92)
    vec = cv2.copyMakeBorder(smooth, 2, 2, 2, 2, cv2.BORDER_CONSTANT).ravel()
    vec -= vec.mean()
    return vec / (np.linalg.norm(vec) + 1e-8)


class _Line:
    def __init__(self, mask, chars):
        self.w = mask.shape[1]
        self.line = _vector(mask, chars * 22)
        self.glyphs = None
        spans = _ranges(mask)
        if len(spans) == chars:
            self.widths = (spans[:, 1] - spans[:, 0]) / self.w
            self.glyphs = np.array([_vector(mask[:, x:x2], 22) for x, x2 in spans])
            self.strokes = np.array([cv2.blur(g.reshape(30, 26), (5, 5)) for g in self.glyphs])

    def compare(self, other):
        if not 0.75 <= self.w / other.w <= 1.25:
            return 0.0
        line = float(self.line @ other.line)
        if self.glyphs is None or other.glyphs is None:
            # Joined letters and multi-part CJK glyphs cannot be segmented
            # reliably. Compare local sections of the complete line instead.
            diff = (self.line - other.line).reshape(30, -1)[:, 2:-2].reshape(30, -1, 22)
            return min(line, 1.0 - float((diff**2).sum(axis=(0, 2)).max()) * diff.shape[1] * 0.30)
        scores = (self.glyphs * other.glyphs).sum(axis=1)
        deviation = np.maximum(0, np.abs(self.widths - other.widths) * self.w - 2.0)
        scores -= deviation / np.maximum(self.widths * self.w, 8)
        # A single changed stroke (for example e vs o) must not disappear in
        # the average for a long, otherwise identical player name.
        delta = np.abs(self.strokes - other.strokes).max(axis=(1, 2))
        scores -= np.maximum(0, delta - 0.041) * 12
        return 0.12 * line + 0.25 * float(scores.mean()) + 0.63 * float(scores.min())


class PlayerMatch:
    def __init__(self, name):
        self.header = []
        self.templates = []
        if (
            not isinstance(name, str)
            or not 1 <= len(name.strip()) <= NAME_LIMIT
            or not name.isprintable()
        ):
            return
        name = name.strip()
        self.chars = len(name.replace(" ", ""))
        for family in _fonts():
            for bold in (False, True):
                title = _render(_HEADER, family, 32, bold)
                if title is not None:
                    self.header.append(_vector(title, 120))
                sample = _render(name, family, 30, bold)
                if sample is not None:
                    self.templates.append(_Line(sample, self.chars))
                    if not name.isascii() and family in ("Microsoft YaHei", "Noto Sans SC"):
                        for small in _small_variants(sample):
                            self.templates.append(_Line(small, self.chars))

    def _header(self, roi):
        if not self.header:
            return None
        mask = _ink(roi(449, 107, 605, 171))
        x, y, w, h = cv2.boundingRect(np.uint8(mask > 0.34))
        if not (108 <= w <= 141 and 21 <= h <= 37):
            return None
        vec = _vector(mask[y : y + h, x : x + w], 120)
        best = max(float(vec @ tpl) for tpl in self.header)
        if best < 0.61:
            return None
        dx = round(x + w / 2 - 76)
        dy = round(y + h / 2 - 36)
        return (0 if abs(dx) <= 2 else dx, 0 if abs(dy) <= 2 else dy)

    def on_loadout(self, roi):
        return self._header(roi) is not None

    def _candidate(self, mask):
        spans = _ranges(mask)
        if not len(spans):
            return 0.0, 0
        start, end = spans[0]
        if not 4 <= start <= 32:
            return 0.0, 0
        for x, x2 in spans[1:]:
            if x - end > 15:
                break
            end = x2
        if end == mask.shape[1]:
            return 0.0, 0
        sample = _crop(mask[:, start:end])
        if not 11 <= sample.shape[0] <= 36 or sample.shape[1] < 8:
            return 0.0, 0
        actual = _Line(sample, self.chars)
        score = max((actual.compare(tpl) for tpl in self.templates), default=0.0)
        # Multi-player card spacing can drift by several pixels by the fourth
        # slot. Ignore small differences from the first letter's side bearing.
        shift = int(start) - 16
        return score, 0 if abs(shift) <= 3 else shift

    def _score(self, strip):
        # Downsampling before the screen grab can attenuate the first or
        # last strokes differently in each column. Compare both contrast
        # levels, retaining the same acceptance threshold for either.
        intensity = strip[:, :, :3].min(axis=2).astype(np.float32)
        return max(
            self._candidate(np.clip((intensity - floor) / span, 0, 1))
            for floor, span in ((104, 124), (85, 100))
        )

    def locate(self, roi):
        """Return (zero-based slot, horizontal row shift, vertical shift) or None."""
        offset = self._header(roi)
        if offset is None or not self.templates:
            return None
        dx, dy = offset
        names = roi(166 + dx, 265 + dy, 591 + dx + 3 * PITCH, 305 + dy)
        scores = [(*self._score(names[:, i * PITCH : i * PITCH + 425]), i) for i in range(4)]
        scores.sort(reverse=True)
        score, shift, index = scores[0]
        if score < 0.885 or score - scores[1][0] < 0.085:
            return None
        return index, dx + PITCH * index + shift, dy
