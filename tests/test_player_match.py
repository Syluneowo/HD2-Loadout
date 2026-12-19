"""Exercise player labels drawn in memory, without loading game screenshots."""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cv2
import numpy as np
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from player_match import NAME_LIMIT, PITCH, PlayerMatch, _fonts, _render  # noqa: E402


def sample(frame, width=2560):
    height = width * 9 // 16
    screen = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)

    def roi(x, y, x2, y2):
        patch = screen[
            round(y * height / 1440) : round(y2 * height / 1440),
            round(x * width / 2560) : round(x2 * width / 2560),
        ]
        return cv2.resize(patch, (x2 - x, y2 - y))

    return roi


class PlayerMatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        if windows := os.getenv("WINDIR"):
            for family, filename in (("Arial", "arial.ttf"), ("Microsoft YaHei", "msyh.ttc")):
                if family not in QFontDatabase.families():
                    QFontDatabase.addApplicationFont(str(Path(windows) / "Fonts" / filename))

    def draw(self, frame, name, x, y, heading=False):
        family = "Arial" if name.isascii() else "Microsoft YaHei"
        if family not in _fonts():
            self.skipTest(f"Windows font unavailable: {family}")
        glyphs = _render(name, family, 32 if heading else 30)
        if glyphs is None:
            self.skipTest("No matching font")
        h, w = glyphs.shape
        frame[y : y + h, x : x + w] = glyphs[:, :, None] * 255

    def screen(self, name, column=0):
        frame = np.zeros((1440, 2560, 3), np.uint8)
        self.draw(frame, "武装配置", 463, 129, True)
        self.draw(frame, name, 182 + column * PITCH, 275)
        return frame

    def test_absent_fonts_or_invalid_label_never_selects(self):
        with patch("player_match._fonts", return_value=[]):
            for text in ("", None, "  ", "\n", "X" * (NAME_LIMIT + 1), "Pilot"):
                capture = Mock()
                self.assertIsNone(PlayerMatch(text).locate(capture))
                capture.assert_not_called()

    def test_full_name_and_page_required(self):
        screen = self.screen("Cobra17")
        capture = sample(screen)
        matcher = PlayerMatch("Cobra17")
        for name in ("Cobra", "Cobra19", "Cobra177", "Cora17", "cobra17"):
            with self.subTest(name=name):
                self.assertIsNone(PlayerMatch(name).locate(capture))
        self.assertTrue(matcher.on_loadout(capture))
        screen[100:180] = 0
        self.assertIsNone(matcher.locate(sample(screen)))
        self.assertFalse(matcher.on_loadout(sample(screen)))

    def test_correct_column_and_duplicate_refusal(self):
        name = "Cobra17"
        matcher = PlayerMatch(name)
        for slot in range(4):
            with self.subTest(slot=slot):
                screen = self.screen(name, slot)
                self.assertEqual(matcher.locate(sample(screen)), (slot, slot * PITCH, 0))
                self.draw(screen, name, 182 + ((slot + 1) % 4) * PITCH, 275)
                self.assertIsNone(matcher.locate(sample(screen)))

    def test_rightmost_card_with_adjusted_spacing(self):
        screen = self.screen("Another")
        self.draw(screen, "Cobra17", 182 + 3 * PITCH + 10, 275)
        slot, dx, dy = PlayerMatch("Cobra17").locate(sample(screen))
        self.assertEqual((slot, dy), (3, 0))
        self.assertAlmostEqual(dx, 3 * PITCH + 10, delta=1)

    def test_resampled_duplicate_names(self):
        name = "Cobra17"
        matcher = PlayerMatch(name)
        for column in (1, 2, 3):
            with self.subTest(column=column):
                screen = self.screen(name, column)
                # Simulate a client a pixel wider / taller than its 16:9 target,
                # shifting the downsampling phase between adjacent columns.
                frame = np.pad(screen, ((0, 2), (0, 1), (0, 0)))
                self.assertEqual(matcher.locate(sample(frame, 1280)), (column, column * PITCH, 0))
                self.draw(frame, name, 182, 275)
                self.assertIsNone(matcher.locate(sample(frame, 1280)))

    def test_resized_latin_and_chinese_names(self):
        for text in ("Cobra17", "星海潜兵"):
            matcher = PlayerMatch(text)
            screen = self.screen(text)
            for width in (2560, 1920, 1280):
                with self.subTest(text=text, width=width):
                    self.assertEqual(matcher.locate(sample(screen, width)), (0, 0, 0))
