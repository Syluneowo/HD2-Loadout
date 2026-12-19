"""Preferences and Qt-local capture using synthetic events. No keyboard driver."""

import json
import os
import sys
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QFontDatabase, QKeyEvent, QWheelEvent  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QPushButton  # noqa: E402

import km_config as km  # noqa: E402
import km_settings as ui  # noqa: E402


class PreferenceTests(unittest.TestCase):
    def test_valid_and_invalid_settings(self):
        default = km.Config()
        default.validate()
        replace(default, slots=km.FUNCTION_PRESET[:4], reinforce="F5", directions=km.WASD).validate()
        replace(default, press_ms=10, gap_ms=250, hold="ShiftRight", reinforce="Num9").validate()
        for bad in (
            {"slots": ("Mouse4", "Mouse4", "1", "2")},
            {"slots": ("Mouse4", "1", "2")},
            {"slots": ("1", "2", "3", "4", "5")},
            {"slots": ("F10", "1", "2", "3")},
            {"pause": "Space"},
            {"directions": ("Mouse4", "Y", "B", "C")},
            {"directions": ("A", "S", "D", "D")},
            {"directions": ("A", "B", "C", "CapsLock")},
            {"reinforce": "Down"},
            {"reinforce": "invalid"},
            {"hold": "WheelDown"},
            {"hold": "AltLeft", "reinforce": "F4"},
            {"hold": "AltRight", "pause": "F4"},
            {"hold": "AltRight", "reinforce": "Tab"},
            {"hold": "CtrlLeft", "reinforce": "Tab"},
            {"gap_ms": -1},
            {"press_ms": 9},
            {"press_ms": True},
            {"gap_ms": 251},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                replace(default, **bad).validate()

    def test_files_are_separate_and_validation_precedes_save(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertEqual(km.load(folder), km.Config())
            config = replace(km.Config(), slots=("A", "S", "D", "F"), reinforce="F9", hold="AltRight")
            km.save(folder, config)
            self.assertEqual(km.load(folder), config)
            path = folder / km.FILE
            with self.assertRaises(ValueError):
                km.save(folder, replace(config, hold="F9"))
            self.assertEqual(km.load(folder), config)
            self.assertEqual(list(folder.iterdir()), [path])
            data = json.loads(path.read_text("utf-8"))
            for bad in (
                [],
                {},
                data | {"version": False},
                data | {"slots": "ASDF"},
                data | {"enabled": True},
                data | {"directions": [[], 0, 0, 0]},
            ):
                path.write_text(json.dumps(bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    km.load(folder)


def wheel(target, delta):
    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(),
        QPoint(0, delta),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    QApplication.sendEvent(target, event)


class SettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        if cls.qt.platformName() != "offscreen":
            raise unittest.SkipTest("Use offscreen events only")
        if not QFontDatabase.families() and "WINDIR" in os.environ:
            for name in ("msyh.ttc", "segoeui.ttf"):
                f = Path(os.environ["WINDIR"]) / "Fonts" / name
                if f.is_file():
                    QFontDatabase.addApplicationFont(str(f))

    def test_rebind_slots_and_cancel(self):
        def record(invoke):
            timer = QTimer()
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self.qt.activeModalWidget().reject())
            timer.start(1500)
            QTimer.singleShot(20, lambda: invoke(self.qt.activeModalWidget()))
            value = ui.rebind(None, km.Config(), 0)
            timer.stop()
            return value

        first = record(lambda dlg: QTest.mouseClick(dlg.status, Qt.MouseButton.ForwardButton))
        self.assertEqual(first.slots, ("Mouse5", "Mouse4", "WheelUp", "WheelDown"))
        self.assertEqual(
            record(lambda dlg: wheel(dlg, 120)).slots, ("WheelUp", "Mouse5", "Mouse4", "WheelDown")
        )
        self.assertEqual(record(lambda dlg: wheel(dlg, -120)).slots[0], "WheelDown")
        self.assertEqual(record(lambda dlg: QTest.keyClick(dlg, Qt.Key.Key_X)).slots[0], "X")
        self.assertIsNone(record(lambda dlg: QTest.keyClick(dlg, Qt.Key.Key_Escape)))

    def test_modifier_and_keypad_variants(self):
        for key, scan, vk, expected in (
            (Qt.Key.Key_Control, 0x11D, 0x11, "CtrlRight"),
            (Qt.Key.Key_Control, 0x1D, 0x11, "CtrlLeft"),
            (Qt.Key.Key_Shift, 0x36, 0x10, "ShiftRight"),
            (Qt.Key.Key_Alt, 0xE038, 0x12, "AltRight"),
            (Qt.Key.Key_2, 0x50, 0x62, "Num2"),
        ):
            event = QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier, scan, vk, 0)
            self.assertEqual(ui._keyboard(event), expected)

    def test_preview_has_no_output(self):
        with patch("lang.English", True):
            dlg = ui._Capture(None, km.Config())
            dlg.show()
            self.addCleanup(dlg.close)
            QTest.keyPress(dlg, Qt.Key.Key_Control)
            self.assertTrue(dlg.held)
            QTest.mouseClick(dlg, Qt.MouseButton.BackButton)
            self.assertIn("Slot 1", dlg.status.text())
            wheel(dlg, -120)
            self.assertIn("Slot 4", dlg.status.text())
            QTest.mouseClick(dlg, Qt.MouseButton.MiddleButton)
            self.assertIn("Reinforce", dlg.status.text())
            QApplication.sendEvent(dlg, QEvent(QEvent.Type.WindowDeactivate))
            self.assertFalse(dlg.held)
            wheel(dlg, 120)
            self.assertIn("Hold", dlg.status.text())
            QTest.keyRelease(dlg, Qt.Key.Key_Control)
            self.assertIsNone(dlg.value)
            dlg.reject()

    def test_edit_presets_and_check_without_saving(self):
        for en in (False, True):
            with patch("lang.English", en):
                reviewed = []
                cfg = km.Config()
                dlg = ui._Settings(None, cfg, reviewed.append)
                dlg.show()
                self.addCleanup(dlg.close)
                self.qt.processEvents()
                for i, expected in enumerate((km.MOUSE_PRESET, km.NUMBER_PRESET, km.FUNCTION_PRESET)):
                    dlg.presets[i][0].click()
                    self.assertEqual((*dlg.current().slots, dlg.current().reinforce), expected)
                dlg.direction_buttons[1][0].click()
                dlg.press.setValue(50)
                dlg.gap.setValue(60)
                check = next(
                    b
                    for b in dlg.findChildren(QPushButton)
                    if b.text() in ("检查游戏键位", "Check game bindings")
                )
                check.click()
                self.assertEqual(
                    reviewed,
                    [
                        replace(
                            cfg,
                            slots=("F1", "F2", "F3", "F4"),
                            reinforce="F5",
                            directions=km.WASD,
                            press_ms=50,
                            gap_ms=60,
                        )
                    ],
                )
                dlg.direction_buttons[0][0].click()
                self.assertEqual(dlg.current().directions, km.ARROWS)
                dlg.reject()
                self.assertEqual(cfg, km.Config())
