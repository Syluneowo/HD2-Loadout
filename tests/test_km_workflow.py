"""Exercise the keyboard/controller boundary with synthetic frames and a mock driver."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from fixtures import CODES, LIB, FakePad
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

import app
import km_config as km
import km_panel
from engine import Engine
from presets import Loadout, save_json
from vision import Hit, Scan


def fake_scan(cfg):
    return [(s, "unknown", "待核对", "Check") for s in (*cfg.slots, cfg.reinforce)]


def verified(seqs):
    return Scan("ok", 1, tuple(Hit(s, 1.0, 1.0) for s in seqs), (None,) * 4)


class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setStyle("Fusion")
        cls.qt.setStyleSheet(app.STYLE)

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch("app.APPDIR", self.folder))
        self.pad = FakePad()
        self.pad_open = self.enterContext(patch("engine.Pad", return_value=self.pad))
        self.enterContext(patch("app.QSystemTrayIcon.isSystemTrayAvailable", return_value=False))
        self.enterContext(patch("engine.game", return_value=None))
        self.enterContext(patch("capture.game", return_value=None))
        self.enterContext(patch("engine.library", return_value=LIB))
        self.driver = self.enterContext(patch("km_panel.Driver"))
        self.scan = self.enterContext(patch("km_bindings.scan", side_effect=fake_scan))

    def settle(self, w):
        deadline = time.monotonic() + 5
        while w.pending and time.monotonic() < deadline:
            self.qt.processEvents()
            time.sleep(0.01)
        self.qt.processEvents()
        self.assertFalse(w.pending)

    def window(self, keyboard=True):
        win = app.Window(keyboard=keyboard)

        def close():
            win.finish()
            self.assertTrue(win.thread_.wait(5000))

        self.addCleanup(close)
        win.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        win.show()
        self.settle(win)
        return win

    def test_no_implicit_activation_or_physical_io(self):
        w = self.window()
        self.assertTrue(w.keyboard)
        self.assertTrue(w.km_mode.isChecked())
        self.assertEqual(w.selection, ("",) * 4)
        self.assertFalse(w.applybtn.isEnabled())
        w.stage(CODES[:4])
        self.assertTrue(w.applybtn.isEnabled())
        self.assertFalse(w.km.armed)
        with patch("km_panel.review", return_value=0):
            w.applybtn.click()
        self.driver.assert_not_called()
        with patch("km_panel.review", return_value=1):
            w.applybtn.click()
        self.assertTrue(w.km.armed)
        d = self.driver.return_value
        cfg, seqs, cb = d.start.call_args.args
        self.assertEqual((cfg, seqs), (w.km.config, CODES[:4]))
        cb("paused", "")
        self.qt.processEvents()
        self.assertFalse(w.km.armed)
        d.stop.assert_called_once()
        with patch("km_panel.review", return_value=1):
            w.applybtn.click()
        cb("paused", "")  # obsolete driver, cannot stop the new session
        self.qt.processEvents()
        self.assertTrue(w.km.armed)
        w.exchange(0, 2)
        self.assertFalse(w.km.armed)
        self.assertEqual(w.selection, (CODES[2], CODES[1], CODES[0], CODES[3]))
        self.assertEqual(w.key_names(), w.km.names())
        self.assertFalse((self.folder / "buttons.json").exists())
        self.pad_open.assert_not_called()

    def test_button_review_blocks_mismatch(self):
        def occupied(cfg):
            rows = fake_scan(cfg)
            if cfg.slots[0] == "Mouse4":
                rows[0] = (cfg.slots[0], "bound", "轮盘", "Wheel")
            if cfg.directions != km.WASD:
                rows.append((cfg.directions[0], "mismatch", "不匹配", "Mismatch"))
            return rows

        self.scan.side_effect = occupied
        cfg = km_panel.recommended()
        self.assertEqual(cfg.slots, km.FUNCTION_PRESET[:4])
        self.assertEqual(cfg.directions, km.WASD)
        dialog = km_panel.BindingReview(None, km.Config(), True)
        self.assertIsNone(dialog.proceed)
        self.assertTrue(dialog.mismatch)
        dialog.close()
        dialog = km_panel.BindingReview(None, cfg, True)
        self.assertIsNotNone(dialog.proceed)
        self.scan.side_effect = lambda c: fake_scan(c) + [("F10", "bound", "占用", "Bound")]
        dialog.proceed.click()
        self.assertEqual(dialog.result(), 3)
        dialog.close()
        self.driver.assert_not_called()

    def test_never_carry_unconfirmed_scan_across_modes(self):
        w = self.window(False)
        original = w.binding
        samples = (np.zeros((96, 96, 3), dtype=np.uint8),) * 4
        uncertain = Scan("ok", 1, tuple(Hit(s, 0.2, 0.0) for s in CODES[4:]), samples)
        self.assertFalse(uncertain.valid)
        for source, scan in (("截图预览", verified(CODES[4:])), ("出战画面", uncertain)):
            w.display(scan, source)
            self.assertNotEqual(w.selection, original)
            w.km_mode.click()
            self.settle(w)
            self.assertEqual(w.selection, original)
            self.assertFalse(w.km.armed)
            w.pad_mode.click()
            self.settle(w)
        self.driver.assert_not_called()

    def test_mode_switch_preserves_controller_and_preset(self):
        w = self.window(False)
        self.assertEqual(w.selection, CODES[:4])
        w.presets.save("loadout", CODES[4:], LIB, (19, 22, 8, 7))
        w.km_mode.click()
        self.settle(w)
        self.assertTrue(km_panel.load_mode(self.folder))
        self.assertEqual(w.selection, CODES[:4])
        self.assertTrue(w.checkbtn.isVisible())
        self.assertIsNone(w.km.driver)
        with patch.object(w.presetbtn, "choose", return_value=("load", "loadout")):
            w.open_presets()
        self.assertEqual(w.selection, CODES[4:])
        self.assertEqual(w.keys, (22, 23, 7, 8))
        self.assertEqual(w.presets.plans()["loadout"].keys, (19, 22, 8, 7))
        with patch("km_panel.review", return_value=1):
            w.applybtn.click()
        w.pad_mode.click()
        self.settle(w)
        self.assertFalse(w.keyboard)
        self.assertFalse(km_panel.load_mode(self.folder))
        self.driver.return_value.stop.assert_called_once()
        self.assertEqual(w.selection, CODES[:4])
        self.assertEqual(self.pad.written, 0)
        self.assertFalse(w.checkbtn.isVisible())
        w.km_mode.click()
        self.settle(w)
        self.assertEqual(w.selection, CODES[4:])
        self.assertFalse(w.km.armed)

    def test_fourth_frame_and_reject_hardware_operations(self):
        e = Engine(self.folder, keyboard=True)
        e.init()
        e.detector.head = e.detector.name = object()
        e.detector.count = 95
        e.reload = Mock()
        e.reader.frame = Mock()
        results = []
        e.display.connect(lambda value, source: results.append((value, source)))
        try:
            for op in ("apply", "restore", "profile"):
                e.run(op, Loadout(tuple(range(4)), CODES[:4]))
            e.run("start", None)
            e.clock.stop()
            first = verified(CODES[:4])
            other = verified(CODES[4:])
            e.reader.frame.side_effect = [first] * 3 + [other] + [first] * 4 + [Scan("empty")]
            with patch("engine.game", return_value=(1, 0, 0, 2560, 1440)):
                for _ in range(3):
                    e.tick()
                self.assertEqual(results, [])
                for _ in range(3):
                    e.tick()
                self.assertEqual(results, [(first, "已匹配四格配备")])
                e.tick()
                self.assertEqual(len(results), 1)
            e.run("pause", None)
            self.assertFalse(e.enabled)
            self.driver.assert_not_called()
            self.pad_open.assert_not_called()
        finally:
            e.off()

    def test_auto_detection_and_hotkeys_are_separate(self):
        w = self.window()
        w.set_active(True)
        self.assertTrue(w.applybtn.isEnabled())
        with patch("km_panel.review", return_value=1):
            w.applybtn.click()
        self.assertTrue(w.km.waiting)
        d = self.driver.return_value
        self.assertIsNone(d.start.call_args.args[1])
        w.display(verified(CODES[:4]), "已匹配四格配备")
        self.assertFalse(w.km.waiting)
        d.update.assert_called_once_with(CODES[:4])
        d.start.assert_called_once()
        w.display(verified(CODES[4:]), "已匹配四格配备")
        d.update.assert_called_with(CODES[4:])
        w.set_active(False)
        self.assertTrue(w.km.armed)
        w.display(verified(CODES[:4]), "已匹配四格配备")
        self.assertEqual(w.selection, CODES[4:])
        w.km.disable()
        self.assertFalse(w.km.armed)
        self.pad_open.assert_not_called()

    def test_pause_while_waiting_never_arms_later(self):
        w = self.window()
        w.set_active(True)
        with patch("km_panel.review", return_value=1):
            w.applybtn.click()
        d = self.driver.return_value
        d.start.call_args.args[2]("paused", "")
        self.qt.processEvents()
        self.assertFalse(w.km.armed)
        self.assertFalse(w.km.waiting)
        d.stop.assert_called_once()
        w.display(verified(CODES[:4]), "已匹配四格配备")
        d.update.assert_not_called()
        self.assertEqual(w.selection, CODES[:4])

    def test_invalid_snapshots_cannot_start_input(self):
        save_json(self.folder / km.FILE, {"version": 0})
        save_json(self.folder / "keyboard_slots.json", {"seqs": [{}, None, 1, "12"]})
        w = self.window()
        self.assertEqual(w.selection, ("",) * 4)
        self.assertTrue(w.km.invalid)
        self.driver.assert_not_called()
        self.pad_open.assert_not_called()
