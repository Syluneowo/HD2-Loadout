"""Portable update tests. Use only in-memory archives and fake process/network boundaries."""

import hashlib
import json
import os
import stat
import sys
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from zipfile import ZipFile, ZipInfo

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

import installer  # noqa: E402
import project  # noqa: E402
from release_ui import About, SoftwareUpdates  # noqa: E402

TAG = "v20.10.1"
NAME = f"HD2-Loadout-{TAG}-windows-x64.zip"


def package(*, extra=None, missing=None, replace=None):
    entries = {name: b"MZ" if name.endswith(".exe") else b"docs" for name in installer.FILES}
    entries.update(
        {
            "runtime/pythonw.exe": b"MZ fake",
            "src/app.py": b"# example",
            "src/project.py": f'VERSION = "{TAG[1:]}"\n'.encode(),
            "src/assets/icons.json": b"{}",
            "src/assets/wiki/CREDITS.txt": b"credits",
            "tools/prepare_assets.py": b"# helper",
            "licenses/notice.txt": b"license",
        }
    )
    entries.update(replace or {})
    raw = BytesIO()
    with ZipFile(raw, "w") as archive:
        for key, value in entries.items():
            if key != missing:
                archive.writestr(f"{installer.PAYLOAD}/{key}", value)
        if extra:
            archive.writestr(extra, b"unexpected")
    return raw.getvalue()


class PortableInstall(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch("installer.ROOT", self.root))
        self.enterContext(patch("sys.executable", str(self.root / "runtime/pythonw.exe")))
        for name in (
            "Guide.html",
            "HD2-Loadout.exe",
            installer.HELPER,
            "src/app.py",
            "runtime/pythonw.exe",
            "data/presets.json",
            "src/assets/user.png",
        ):
            file = self.root / name
            file.parent.mkdir(exist_ok=True, parents=True)
            file.write_bytes(b"existing")
        self.raw = package()
        self.asset = {
            "name": NAME,
            "state": "uploaded",
            "size": len(self.raw),
            "digest": "sha256:" + hashlib.sha256(self.raw).hexdigest(),
            "browser_download_url": "https://example.org/ignored",
        }
        self.metadata = self.enterContext(patch("project.metadata"))
        self.metadata.return_value = self.release()
        self.opener = self.enterContext(patch("installer.build_opener")).return_value.open
        self.response = self.opener.return_value.__enter__.return_value
        self.response.status = 200
        self.spawn = self.enterContext(patch("installer.subprocess.Popen"))

    def release(self, *assets):
        return json.dumps(
            dict(draft=False, prerelease=False, tag_name=TAG, assets=assets or [self.asset])
        ).encode()

    def test_metadata_requires_exact_tag_unique_asset_digest_and_size(self):
        self.assertEqual(
            installer.release(TAG),
            (f"{project.RELEASES}/download/{TAG}/{NAME}", len(self.raw), self.asset["digest"][7:]),
        )
        for tag in (project.TAG, "v20.10.2"):
            with self.assertRaises(ValueError):
                installer.release(tag)
        self.metadata.return_value = self.release(self.asset, self.asset)
        with self.assertRaises(ValueError):
            installer.release(TAG)
        for bad in (
            {"digest": None},
            {"digest": "sha256:abc"},
            {"digest": "sha256:" + "g" * 64},
            {"size": 0},
            {"size": True},
            {"size": installer.MAX_DOWNLOAD + 1},
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.metadata.return_value = self.release(self.asset | bad)
                installer.release(TAG)
        self.opener.assert_not_called()

    def test_verified_download_stages_current_helper_and_leaves_install_untouched(self):
        self.response.read.side_effect = [self.raw[:64], self.raw[64:], b""]
        progress = []
        work = installer.stage(self.root, TAG, progress.append)
        self.assertEqual(progress, sorted(progress))
        self.assertIn(85, progress)
        self.assertEqual(progress[-1], 100)
        self.assertEqual(
            self.opener.call_args.args[0].full_url, f"{project.RELEASES}/download/{TAG}/{NAME}"
        )
        self.assertFalse((work / "update.zip").exists())
        self.assertEqual((work / installer.HELPER).read_bytes(), b"existing")
        self.assertEqual((work / installer.PAYLOAD / installer.HELPER).read_bytes(), b"MZ")
        for name in ("src/app.py", "data/presets.json", "src/assets/user.png"):
            self.assertEqual((self.root / name).read_bytes(), b"existing")
        self.spawn.assert_not_called()
        for keyboard, mode in ((True, "keyboard"), (False, "controller")):
            installer.start(work, keyboard)
            self.spawn.assert_called_with(
                [str(work / installer.HELPER), str(os.getpid()), mode], cwd=work, close_fds=True
            )
        (work / "previous").mkdir()
        installer.discard(work)
        self.assertTrue(work.exists())

    def test_wrong_bytes_size_or_cancellation_discard_only_staging(self):
        for payload in (self.raw[:-1], self.raw + b"x", self.raw[:-1] + b"x"):
            with self.subTest(length=len(payload)), self.assertRaises(ValueError):
                self.response.read.side_effect = [payload, b""]
                installer.stage(self.root, TAG, Mock())
        self.response.read.side_effect = [self.raw, b""]
        with self.assertRaises(installer.Cancelled):
            installer.stage(self.root, TAG, Mock(side_effect=installer.Cancelled))
        self.assertEqual(list(self.root.glob(".hd2-update-*")), [])
        self.assertEqual((self.root / "data/presets.json").read_bytes(), b"existing")
        self.spawn.assert_not_called()

    def test_source_checkout_and_unrelated_folders_are_protected(self):
        (self.root / ".git").mkdir()
        self.assertFalse(installer.portable(self.root))
        with self.assertRaises(ValueError):
            installer.stage(self.root, TAG, Mock())
        self.opener.assert_not_called()
        for foreign in (self.root / "data", self.root / "src" / (".hd2-update-" + "a" * 32)):
            foreign.mkdir(exist_ok=True)
            installer.discard(foreign)
            self.assertTrue(foreign.exists())
            with self.assertRaises(ValueError):
                installer.start(foreign, True)
        self.spawn.assert_not_called()

    def test_archive_filters_before_extraction(self):
        symlink = ZipInfo("HD2-Loadout/src/link")
        symlink.external_attr = stat.S_IFLNK << 16
        target = self.root / "staged"
        for path in (
            "../escape",
            "HD2-Loadout/data/presets.json",
            "HD2-Loadout/src/../data/test",
            "HD2-Loadout/src/assets/user.png",
            "HD2-Loadout/src/APP.py",
            "HD2-Loadout/src/CON.txt",
            "HD2-Loadout/src/test:stream",
            "HD2-Loadout/src/..\\data\\settings.json",
            symlink,
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                installer.unpack(BytesIO(package(extra=path)), target, TAG, Mock())
        with self.assertRaises(ValueError):
            installer.unpack(BytesIO(package(missing="src/app.py")), target, TAG, Mock())
        with patch("installer.MAX_EXPANDED", 1), self.assertRaises(ValueError):
            installer.unpack(BytesIO(self.raw), target, TAG, Mock())
        self.assertFalse(target.exists())

    def test_package_must_match_version_and_have_executables(self):
        for i, name in enumerate(
            ("src/project.py", "runtime/pythonw.exe", installer.HELPER, "HD2-Loadout.exe")
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                installer.unpack(
                    BytesIO(package(replace={name: b"bad"})), self.root / str(i), TAG, Mock()
                )


class UpdateDialog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.win = QWidget()
        self.addCleanup(self.win.close)
        self.win.keyboard = True
        self.win.pending = self.win.enabled = self.win.transferring = self.win.quitting = False
        self.win.km = SimpleNamespace(armed=False)
        self.win.updates = SimpleNamespace(busy=False, dialog=None)
        self.win.finish = Mock()
        self.enterContext(patch("lang.English", False))
        self.enterContext(patch("installer.portable", return_value=True))
        self.work = self.folder / "staged"
        self.stage = self.enterContext(patch("installer.stage", return_value=self.work))
        self.start = self.enterContext(patch("installer.start"))
        self.discard = self.enterContext(patch("installer.discard"))
        self.thread = self.enterContext(patch("release_ui.Thread"))
        self.up = SoftwareUpdates(self.win, self.folder)
        self.up.tag = TAG
        self.dialog = About(self.up)
        self.up.dialog = self.dialog
        self.addCleanup(self.dialog.transfer.stop)
        self.assertFalse(self.dialog.install.isHidden())

    def run_download(self):
        # Drive the worker and GUI queue deterministically, without a live thread.
        options = self.thread.call_args.kwargs
        options["target"](*options["args"])

    def test_busy_window_never_downloads(self):
        for parent, field in (
            (self.win, "pending"),
            (self.win, "enabled"),
            (self.win, "transferring"),
            (self.win, "quitting"),
            (self.win.km, "armed"),
            (self.win.updates, "busy"),
            (self.win.updates, "dialog"),
        ):
            with self.subTest(field=field), patch.object(parent, field, True):
                self.dialog.install.click()
                self.assertFalse(self.dialog.installing)
        self.thread.assert_not_called()
        self.start.assert_not_called()
        self.win.finish.assert_not_called()

    def test_cancellation_stops_progress(self):
        self.stage.side_effect = lambda root, tag, progress: progress(30)
        self.dialog.install.click()
        self.dialog.back.click()
        self.run_download()
        self.dialog.poll()
        self.assertIn("取消", self.dialog.error.text())
        self.assertFalse(self.dialog.installing)
        self.assertTrue(self.dialog.back.isEnabled())
        self.start.assert_not_called()
        self.win.finish.assert_not_called()

    def test_cancel_after_download_or_activity_before_handoff(self):
        for cancel in (True, False):
            self.dialog.install.click()
            self.run_download()
            if cancel:
                self.dialog.reject()
            else:
                self.win.km.armed = True
            self.dialog.poll()
            self.discard.assert_called_with(self.work)
            self.discard.reset_mock()
            self.assertFalse(self.dialog.installing)
        self.start.assert_not_called()
        self.win.finish.assert_not_called()

    def test_download_or_process_failure_allows_retry_without_exit(self):
        self.stage.side_effect = ValueError("bad ZIP")
        self.dialog.install.click()
        self.run_download()
        self.dialog.poll()
        self.assertTrue(self.dialog.check.isEnabled())
        self.assertFalse(self.dialog.install.isHidden())
        self.start.assert_not_called()
        self.stage.side_effect = None
        self.start.side_effect = OSError("unavailable")
        self.dialog.install.click()
        self.run_download()
        self.dialog.poll()
        self.discard.assert_called_once_with(self.work)
        self.assertFalse(self.dialog.error.isHidden())
        self.win.finish.assert_not_called()

    def test_ready_starts_helper_once_before_closing(self):
        self.dialog.install.click()
        self.dialog.update_now()
        self.up.check()
        self.thread.assert_called_once()
        self.assertFalse(self.dialog.check.isEnabled())
        self.run_download()
        self.win.finish.assert_not_called()
        self.dialog.poll()
        self.start.assert_called_once_with(self.work, True)
        self.win.finish.assert_called_once()
        self.discard.assert_not_called()
        self.assertFalse(self.dialog.transfer.isActive())
