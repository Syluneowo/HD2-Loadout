"""No physical device or display input. Exercise the window against a fake pad."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from fixtures import CODES, LIB, FakePad, slot
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import app


class TestWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setStyle("Fusion")
        cls.qt.setStyleSheet(app.STYLE)

    def settle(self, w):
        deadline = time.monotonic() + 7
        while w.pending and time.monotonic() < deadline:
            self.qt.processEvents()
            time.sleep(0.01)
        self.qt.processEvents()
        self.assertFalse(w.pending)

    def test_window(self):
        dev = FakePad()
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("app.APPDIR", Path(tmp)),
            patch("engine.Pad", return_value=dev),
            patch("engine.library", return_value=LIB),
            patch("capture.game", return_value=None),
        ):
            win = app.Window()
            win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
            win.show()
            try:
                self.settle(win)
                self.assertEqual(win.selection, CODES[:4])
                self.assertEqual(dev.written, 0)
                win.locale.setCurrentIndex(1)
                self.assertEqual(win.applybtn.text(), "Apply to controller")
                self.assertEqual(win.cards[1].name.text(), "Orbital Precision Strike")
                picker = app.Picker(LIB, win.selection, 1, win)
                picker.search.setText("500KG")
                self.assertEqual(picker.grid.count(), 1)
                picker.select(picker.grid.currentItem())
                self.assertEqual(picker.chosen, "01222")
                win.stage(CODES[4:])
                self.assertEqual(dev.written, 0)
                win.locale.setCurrentIndex(0)
                self.assertEqual(win.selection, CODES[4:])
                self.assertEqual(win.applybtn.text(), "载入手柄")
                win.applybtn.click()
                self.settle(win)
                self.assertEqual(win.binding, CODES[4:])
                self.assertIn(162, dev.events)
                win.restorebtn.click()
                self.settle(win)
                self.assertEqual(dev.data, slot())
                self.assertFalse(win.learnbtn.isVisible())
            finally:
                win.finish()
                win.thread_.wait(5000)
