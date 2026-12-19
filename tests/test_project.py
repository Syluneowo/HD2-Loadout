"""Use synthetic public release responses. No browser or network access."""

import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from threading import Event
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

import lang  # noqa: E402
import project  # noqa: E402
from release_ui import DAY, SoftwareUpdates  # noqa: E402


def fixture(tag="v0.10.0", **overrides):
    doc = {
        "draft": False,
        "prerelease": False,
        "tag_name": tag,
        "html_url": "https://example.org/untrusted",
        "assets": [{"name": f"HD2-Loadout-{tag}-windows-x64.zip", "state": "uploaded"}],
    }
    return json.dumps({**doc, **overrides}).encode()


class ReleaseMetadata(unittest.TestCase):
    def test_semantic_order_and_fixed_destination(self):
        tag = project.parse_release(fixture())
        self.assertGreater(project.version(tag), project.version("v0.9.11"))
        self.assertGreater(project.version("v1.0.0"), project.version(tag))
        self.assertEqual(project.release_page(tag), project.PROJECT + "/releases/tag/v0.10.0")
        for bad in ("v02.1.0", "v0.0.1-rc1", "v1.2.3/foo", "https://example.org", None, 1):
            with self.assertRaises(ValueError):
                project.release_page(bad)

    def test_missing_package_and_malformed_metadata(self):
        for raw in (
            b"{}",
            b"[]",
            b"broken",
            fixture(draft=True),
            fixture(prerelease=True),
            fixture(assets=[]),
            fixture(assets=[{"name": "test", "state": "uploaded"}]),
            fixture().replace(b"uploaded", b"starter"),
            fixture("v1.0.0-beta.1"),
            fixture() + b" " * project.LIMIT,
        ):
            with self.assertRaises(ValueError):
                project.parse_release(raw)

    def test_read_only_request(self):
        with patch("project.build_opener") as factory:
            call = factory.return_value.open
            stream = call.return_value.__enter__.return_value
            stream.read.return_value = fixture(project.TAG)
            self.assertEqual(project.latest(), project.TAG)
            req = call.call_args.args[0]
            self.assertEqual(
                req.full_url, "https://api.github.com/repos/Syluneowo/HD2-Loadout/releases/latest"
            )
            self.assertIsNone(req.data)
            self.assertEqual(req.get_method(), "GET")
            self.assertIn("timeout", call.call_args.kwargs)
            stream.read.assert_called_once_with(project.LIMIT + 1)
            self.assertIsNone(factory.call_args.args[0].redirect_request())


class ReleaseWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.win = QWidget()
        self.addCleanup(self.win.close)
        self.enterContext(patch("lang.English", False))
        self.fetch = self.enterContext(patch("project.latest", return_value=project.TAG))
        self.browse = self.enterContext(patch("release_ui.QDesktopServices.openUrl", return_value=True))
        self.up = SoftwareUpdates(self.win, self.folder)

    def settle(self):
        deadline = time.monotonic() + 3
        while self.up.poll.isActive() and time.monotonic() < deadline:
            self.qt.processEvents()
            time.sleep(0.01)
        self.assertFalse(self.up.poll.isActive())

    def test_auto_opt_out_persists_manual_checks_still_work(self):
        self.up.start()
        self.settle()
        self.assertEqual(self.up.daily.interval(), DAY)
        self.assertTrue(self.up.daily.isActive())
        self.assertFalse(self.up.newer)
        self.browse.assert_not_called()
        self.up.button.click()
        self.settle()
        dlg = self.up.dialog
        self.assertIn("没有可用更新", dlg.status.text())
        dlg.auto.click()
        self.assertFalse(self.up.daily.isActive())
        dlg.reject()
        self.up = SoftwareUpdates(self.win, self.folder)
        self.fetch.reset_mock()
        self.up.start()
        self.fetch.assert_not_called()
        self.up.button.click()
        self.settle()
        self.fetch.assert_called_once()
        self.assertFalse(self.up.dialog.auto.isChecked())
        self.up.dialog.accept()

    def test_new_version_manual_links_and_offline_retry(self):
        self.fetch.return_value = "v2.10.0"
        self.up.open()
        self.settle()
        dlg = self.up.dialog
        self.assertIn("v2.10.0", self.up.button.text())
        self.assertIn(project.AUTHOR, self.up.button.text())
        self.assertIn("发现新版本", dlg.status.text())
        self.browse.assert_not_called()
        dlg.project_link.click()
        self.assertEqual(self.browse.call_args.args[0].toString(), project.PROJECT)
        dlg.releases.click()
        self.assertEqual(self.browse.call_args.args[0].toString(), project.release_page("v2.10.0"))
        lang.English = True
        self.up.refresh()
        self.assertIn("Update available", dlg.status.text())
        self.fetch.side_effect = OSError
        dlg.check.click()
        self.settle()
        self.assertIn("Could not verify", dlg.status.text())
        self.assertTrue(dlg.check.isEnabled())
        dlg.releases.click()
        self.assertEqual(self.browse.call_args.args[0].toString(), project.RELEASES)
        self.fetch.side_effect = None
        self.fetch.return_value = "v0.1.0"
        dlg.check.click()
        self.settle()
        self.assertFalse(self.up.newer)
        self.assertIn("No newer", dlg.status.text())
        dlg.accept()

    def test_close_in_flight_does_not_duplicate_requests(self):
        gate = Event()
        self.fetch.side_effect = lambda: (gate.wait(2), project.TAG)[1]
        self.up.start()
        self.up.open()
        self.assertFalse(self.up.dialog.check.isEnabled())
        self.up.dialog.reject()
        self.assertIsNone(self.up.dialog)
        gate.set()
        self.settle()
        self.fetch.assert_called_once()
        self.assertEqual(self.up.tag, project.TAG)
        self.browse.assert_not_called()
