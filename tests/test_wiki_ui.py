"""Use the real Qt review workflow with fake network and controller endpoints."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from fixtures import FakePad
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from test_wiki_library import result, row

import app
import wiki_library
from macrolib import catalog
from wiki_ui import DAY_MS


class UpdateWindowTest(unittest.TestCase):
    def settle(self, win):
        deadline = time.monotonic() + 7
        while (win.pending or win.updates.busy) and time.monotonic() < deadline:
            self.qt.processEvents()
            time.sleep(0.01)
        self.qt.processEvents()
        self.assertFalse(win.pending or win.updates.busy)

    def test_explicit_addition_and_recheck(self):
        self.qt = QApplication.instance() or QApplication([])
        self.qt.setStyleSheet(app.STYLE)
        dev = FakePad()
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        folder = Path(tmp)
        self.enterContext(patch("app.APPDIR", folder))
        self.enterContext(patch("engine.Pad", return_value=dev))
        self.enterContext(patch("app.QSystemTrayIcon.isSystemTrayAvailable", return_value=False))
        self.enterContext(patch("macrolib._private_names", return_value={}))
        rows = [row(k, v) for k, v in catalog().items()] + [
            row("203120", "Test Alpha"),
            row("21022", "Test Beta"),
        ]
        get = self.enterContext(patch("wiki_library._get", return_value=result()))
        self.enterContext(patch("wiki_library.parse_page", return_value=rows))
        w = app.Window()
        w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        w.show()
        try:
            self.settle(w)
            initial = w.selection
            up = w.updates
            get.assert_not_called()
            up.start()
            self.settle(w)
            self.assertEqual(get.call_count, 1)
            self.assertTrue(up.daily.isActive())
            self.assertEqual(up.daily.interval(), DAY_MS)
            self.assertEqual(DAY_MS, 86400000)
            self.assertIn("+2", up.button.text())
            self.assertNotIn("203120", w.lib)
            up.button.click()
            dlg = up.dialog
            self.assertFalse(dlg.confirm.isEnabled())
            dlg.boxes[0][1].click()
            self.assertTrue(dlg.confirm.isEnabled())
            dlg.reject()
            self.assertFalse(wiki_library.accepted(folder, catalog()))
            up.open()
            dlg = up.dialog
            self.assertFalse(dlg.selected())
            dlg.boxes[0][1].click()
            w.set_active(True)
            self.assertFalse(dlg.confirm.isEnabled())
            w.set_active(False)
            dlg.confirm.click()
            self.settle(w)
            self.assertEqual(w.selection, initial)
            self.assertIn("203120", w.lib)
            self.assertNotIn("21022", w.lib)
            self.assertIn("+1", up.button.text())
            self.assertFalse(dlg.confirm.isEnabled())
            dlg.reject()
            picker = app.Picker(w.lib, w.selection, 0, w)
            picker.search.setText("Test Alpha")
            self.assertEqual(picker.grid.count(), 1)
            picker.search.setText("Test Beta")
            self.assertEqual(picker.grid.count(), 0)
            picker.reject()
            get.side_effect = OSError()
            up.next_allowed = 0
            up.daily.timeout.emit()
            self.settle(w)
            self.assertEqual(get.call_count, 2)
            self.assertEqual(up.state, "offline")
            self.assertEqual(len(up.rows), 1)
            self.assertEqual(dev.written, 0)
            self.assertIn("203120", w.lib)
        finally:
            w.finish()
            w.thread_.wait(5000)
