"""No physical device or display input. Exercise the window against a fake pad."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from fixtures import CODES, LIB, FakePad, slot
from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QPushButton

import app


class TestWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        # Qt's offscreen platform on Windows may start without any system fonts.
        if not QFontDatabase.families() and "WINDIR" in os.environ:
            fonts = Path(os.environ["WINDIR"]) / "Fonts"
            for name in ("msyh.ttc", "segoeui.ttf"):
                if (fonts / name).is_file():
                    QFontDatabase.addApplicationFont(str(fonts / name))
        cls.qt.setStyle("Fusion")
        cls.qt.setStyleSheet(app.STYLE)

    def settle(self, w):
        deadline = time.monotonic() + 7
        while w.pending and time.monotonic() < deadline:
            self.qt.processEvents()
            time.sleep(0.01)
        self.qt.processEvents()
        self.assertFalse(w.pending)

    def choose(self, button, labels, index):
        """Inspect the actual popup and select a visible row, or cancel with Escape."""
        rows = []

        def inspect_menu():
            menu = self.qt.activePopupWidget()
            if not isinstance(menu, QMenu):
                if menu:
                    menu.close()
                return
            for action in menu.actions():
                if not action.isSeparator():
                    rect = menu.actionGeometry(action)
                    rows.append((action.text(), menu.rect().contains(rect), rect.height()))
            if index is None or index >= len(menu.actions()):
                QTest.keyClick(menu, Qt.Key.Key_Escape)
            else:
                pos = menu.actionGeometry(menu.actions()[index]).center()
                QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=pos)
                menu.close()

        QTimer.singleShot(30, inspect_menu)
        button.click()
        self.assertEqual([r[0] for r in rows], labels)
        self.assertTrue(all(inside and height >= 30 for _, inside, height in rows))
        self.assertFalse(button.isDown())

    def check_choices(self, win):
        controls = [win.locale, win.presetbtn, *(card.keybtn for card in win.cards)]
        for w, h in ((1038, 626), (912, 570)):
            win.resize(w, h)
            self.qt.processEvents()
            for btn in controls:
                self.assertIsInstance(btn, QPushButton)
                self.assertEqual(btn.height(), win.readbtn.height())
                self.assertGreaterEqual(btn.width(), btn.fontMetrics().horizontalAdvance(btn.text()) + 36)
                self.assertTrue(btn.parentWidget().rect().contains(btn.geometry()))
                self.assertNotIn("⌄", btn.text())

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
                self.assertIsInstance(win.locale, QPushButton)
                self.check_choices(win)
                self.choose(win.locale, ["简体中文", "English"], 1)
                self.check_choices(win)
                self.assertEqual(win.locale.text(), "English")
                self.assertEqual(win.applybtn.text(), "Apply to controller")
                self.assertEqual(win.cards[1].name.text(), "Orbital Precision Strike")
                self.choose(win.locale, ["简体中文", "English"], None)
                self.assertEqual(win.locale.text(), "English")
                with patch.object(app.Picker, "exec", return_value=0) as opened:
                    QTest.mouseClick(win.cards[0].image, Qt.MouseButton.LeftButton)
                    self.assertEqual(opened.call_count, 1)
                    QTest.keyClick(win.cards[1].image, Qt.Key.Key_Return)
                    self.assertEqual(opened.call_count, 2)
                    source = win.cards[0].image
                    dest = win.cards[2].image
                    point = source.mapFromGlobal(dest.mapToGlobal(dest.rect().center()))
                    QTest.mousePress(source, Qt.MouseButton.LeftButton)
                    QTest.mouseMove(source, point)
                    self.assertEqual(win.drop_index, 2)
                    QTest.mouseRelease(source, Qt.MouseButton.LeftButton, pos=point)
                    self.assertEqual(win.selection, (CODES[2], CODES[1], CODES[0], CODES[3]))
                    self.assertEqual(win.keys, (22, 23, 7, 8))
                    self.assertEqual(opened.call_count, 2)
                    for end in (QPoint(-200, -200), point):
                        QTest.mousePress(source, Qt.MouseButton.LeftButton)
                        QTest.mouseMove(source, end)
                        if end == point:
                            QTest.keyClick(source, Qt.Key.Key_Escape)
                        QTest.mouseRelease(source, Qt.MouseButton.LeftButton, pos=end)
                        self.assertEqual(win.selection, (CODES[2], CODES[1], CODES[0], CODES[3]))
                        self.assertIsNone(win.drop_index)
                    self.assertEqual(opened.call_count, 2)
                values = win.selection
                self.choose(win.cards[0].keybtn, ["M1", "M2", "M3", "M4", "M5", "M6", "X", "Y"], 0)
                self.assertEqual(win.keys, (18, 23, 7, 8))
                self.choose(win.cards[1].keybtn, ["M1", "M2", "M3", "M4", "M5", "M6", "X", "Y"], 0)
                self.assertEqual(win.keys, (23, 18, 7, 8))
                self.assertEqual(win.selection, values)
                self.assertEqual(dev.written, 0)
                self.assertEqual(win.cards[0].keybtn.text(), "M6")
                picker = app.Picker(LIB, win.selection, 1, win)
                picker.search.setText("500KG")
                self.assertEqual(picker.grid.count(), 1)
                picker.select(picker.grid.currentItem())
                self.assertEqual(picker.chosen, "01222")
                custom = (19, 21, 23, 8)
                win.presets.save("Test", CODES[4:], LIB, custom)
                self.choose(win.presetbtn, ["Test", "Delete preset"], 0)
                self.assertEqual(win.keys, custom)
                self.assertEqual(win.selection, CODES[4:])
                self.assertEqual(dev.written, 0)
                self.choose(win.locale, ["简体中文", "English"], 0)
                self.assertEqual(win.locale.text(), "简体中文")
                self.assertEqual(win.selection, CODES[4:])
                self.assertEqual(win.applybtn.text(), "载入手柄")
                win.applybtn.click()
                self.settle(win)
                self.assertEqual(win.device, dict(zip(custom, CODES[4:])))
                self.assertEqual(app.load_keys(Path(tmp)), custom)
                self.assertEqual(win.binding, CODES[4:])
                self.assertIn(162, dev.events)
                win.restorebtn.click()
                self.settle(win)
                self.assertEqual(dev.data, slot())
                self.assertEqual(win.keys, (22, 23, 7, 8))
                self.assertEqual(app.load_keys(Path(tmp)), win.keys)
                self.assertEqual(win.selection, CODES[:4])
                self.assertFalse(win.learnbtn.isVisible())
            finally:
                win.finish()
                win.thread_.wait(5000)
