"""Local nickname, calibration and guide behavior with no hardware or network."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

import reference  # noqa: E402
import tutorial  # noqa: E402
from vision import Recognizer  # noqa: E402


class GuideTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.assets = self.home / "assets"
        for module in ("tutorial", "reference", "vision"):
            self.enterContext(patch(module + ".ASSETS", self.assets))
        self.win = QWidget()
        self.win.km = SimpleNamespace(folder=self.home, armed=False)
        self.win.keyboard = True
        self.win.enabled = self.win.pending = self.win.transferring = self.win.quitting = False
        self.win.count = 95
        self.addCleanup(self.win.deleteLater)
        self.guide = tutorial.Guide(self.win, True)

    def test_persist_only_explicit_name_and_preserve_when_busy(self):
        self.assertEqual(self.guide.page, 2)
        self.guide.name.setText("  星辰 8  ")
        with patch("tutorial.PlayerMatch"):
            self.guide.savebtn.click()
        self.assertTrue(self.guide.changed)
        self.assertEqual(reference.nickname(self.home), "星辰 8")
        self.assertEqual(tutorial.Guide(self.win, True).name.text(), "星辰 8")
        for text in ("", "  ", "a" * 33):
            self.guide.name.setText(text)
            self.guide.save()
            self.assertEqual(reference.nickname(self.home), "星辰 8")
        self.win.km.armed = True
        self.guide.switch(2)
        self.assertFalse(self.guide.entry.isEnabled())
        self.guide.name.setText("Another")
        self.guide.save()
        self.assertEqual(reference.nickname(self.home), "星辰 8")

    def test_corrupt_name_never_falls_back_to_older_calibration(self):
        self.assertEqual(reference.nickname(self.home), "")
        self.assets.mkdir()
        (self.assets / "user.png").write_bytes(b"must not load")
        for raw in ("{", "[]", "{}", '{"name":1}', '{"name":"  "}'):
            (self.home / "player.json").write_text(raw, "utf-8")
            self.assertIsNone(reference.nickname(self.home))
            rec = Recognizer({}, self.home / "learned")
            self.assertIsNone(rec.name)
            self.assertIsNone(rec.player)
            self.assertFalse(rec.ready)

    def test_bad_screenshot_keeps_name_good_one_uses_only_masks(self):
        reference.save_name(self.home, "Demo")
        self.guide.column.button(3).click()
        frame = np.zeros((1440, 2560, 3), np.uint8)
        with (
            patch("tutorial.QFileDialog.getOpenFileName", return_value=("test.png", "")),
            patch("tutorial.load_image", return_value=frame),
        ):
            self.guide.choose()
            self.assertEqual(reference.nickname(self.home), "Demo")
            frame[127:160, 460:510] = 255
            frame[275:298, 1410:1480] = 255
            self.guide.choose()
        self.assertEqual(reference.nickname(self.home), "")
        self.assertEqual(set(p.name for p in self.assets.iterdir()), {"user.png", "header.png"})
        rec = Recognizer({}, self.home / "learned")
        self.assertEqual(rec.name.shape, (23, 132))
        self.assertEqual(rec.head.shape, (33, 130))
        self.assertEqual(self.guide.name.text(), "")
