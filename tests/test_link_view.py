"""Exercise link buttons, failed launches and fallback content without contacting a browser."""

import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import Qt, QUrl  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

import link_view  # noqa: E402
import project  # noqa: E402
from release_ui import About, SoftwareUpdates  # noqa: E402


class BrowserStatus(unittest.TestCase):
    def test_crashed_browser_is_not_success(self):
        for result, code, ok in (
            (0, 0x80000003, False),
            (0, 0, True),
            (258, None, True),
            (0xFFFFFFFF, None, False),
        ):
            with self.subTest(code=code, result=result):
                kernel = Mock()
                kernel.WaitForSingleObject.return_value = result

                def exit_code(handle, output):
                    output._obj.value = code
                    return 1

                kernel.GetExitCodeProcess.side_effect = exit_code
                self.assertEqual(link_view._started(kernel, 123), ok)
                kernel.CloseHandle.assert_called_once_with(123)

    def test_existing_browser_without_process(self):
        kernel = Mock()
        self.assertTrue(link_view._started(kernel, None))
        kernel.WaitForSingleObject.assert_not_called()
        kernel.CloseHandle.assert_not_called()

    def test_reject_other_protocols_before_launch(self):
        for url in ("file:///example", "https://example.org", project.PROJECT + "?example"):
            with self.assertRaises(ValueError):
                link_view.launch(url)


class LinkButtons(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.enterContext(patch("lang.English", False))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.open = self.enterContext(patch("link_view.launch", return_value=True))
        self.live = self.enterContext(patch("link_content.content_live", return_value="# Live"))
        self.local = self.enterContext(patch("link_content.content_local", return_value="# Bundled"))
        self.clip = self.enterContext(patch("link_view.QApplication.clipboard")).return_value
        self.win = QWidget()
        self.up = SoftwareUpdates(self.win, self.root)
        self.dlg = About(self.up)
        self.dlg.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
        self.bar = self.dlg.links
        self.dlg.show()
        self.app.processEvents()
        self.addCleanup(self.win.deleteLater)
        self.addCleanup(self.dlg.close)

    def wait(self, task):
        deadline = time.monotonic() + 3
        while task.isActive() and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.005)
        self.assertFalse(task.isActive())

    def test_normal_dispatch_shows_copy_and_manual_reader(self):
        self.dlg.project_link.click()
        self.dlg.project_link.click()
        self.wait(self.bar.task)
        self.open.assert_called_once_with(project.PROJECT)
        self.live.assert_not_called()
        self.assertIsNone(self.bar.reader)
        self.assertTrue(self.bar.copy.isVisible())
        self.clip.text.return_value = project.PROJECT
        self.bar.copy.click()
        self.clip.setText.assert_called_once_with(project.PROJECT)
        self.assertEqual(self.bar.copy.text(), "已复制")
        self.bar.view.click()
        self.wait(self.bar.reader.task)
        self.assertEqual(self.bar.reader.article.toPlainText(), "Live")
        self.bar.reader.reject()

    def test_no_handler_crash_and_offline(self):
        self.open.side_effect = OSError
        self.live.side_effect = OSError
        for button, url in [
            (self.dlg.project_link, project.PROJECT),
            (self.dlg.releases, project.RELEASES),
        ]:
            button.click()
            self.wait(self.bar.task)
            reader = self.bar.reader
            self.assertTrue(reader.isVisible())
            self.wait(reader.task)
            self.assertEqual(reader.url, url)
            self.assertIn("随包", reader.status.text())
            self.assertEqual(reader.article.toPlainText(), "Bundled")
            reader.copy.click()
            self.clip.setText.assert_called_with(url)
            reader.edge.click()
            self.wait(reader.browser)
            self.open.assert_called_with(url, True)
            reader.reject()
            self.assertIsNone(self.bar.reader)

    def test_release_available_and_render_without_external_requests(self):
        self.up.tag = "v9.9.9"
        with patch("installer.portable", return_value=True), patch("lang.English", True):
            self.dlg.refresh()
            self.assertTrue(self.dlg.releases.isVisible())
            self.assertTrue(self.dlg.install.isVisible())
            self.open.return_value = False
            self.live.return_value = "# New release\n\n[External](https://example.org)"
            self.dlg.releases.click()
            self.wait(self.bar.task)
            reader = self.bar.reader
            self.wait(reader.task)
            self.live.assert_called_once_with(project.release_page("v9.9.9"), True)
            self.assertIn("New release", reader.article.toPlainText())
            self.assertFalse(reader.article.openExternalLinks())
            self.assertFalse(reader.article.openLinks())
            reader.article.anchorClicked.emit(QUrl("https://example.org"))
            self.assertIn("example.org", reader.status.text())
            self.assertEqual(self.open.call_count, 1)
            reader.reject()
