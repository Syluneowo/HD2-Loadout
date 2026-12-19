"""Exercise review, persistence and failure paths without contacting the Wiki."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import wiki_library as wiki  # noqa: E402


def row(seq, name, icon=""):
    return dict(seq=seq, name=name, group="支", source="Example", icon=icon, event=False)


BASE = {"110": "Original"}
EXTRA = row("203120", "Test Addition", "/images/Test.svg?aaaaaa")
ROWS = [
    row("110", "Original"),
    row("21231", "Test Event") | {"event": True, "source": "Liberty Day"},
    EXTRA,
]


def result(rev=101):
    return json.dumps(
        {"parse": {"title": "Stratagems", "pageid": 556, "revid": rev, "text": "test"}}
    ).encode()


class WikiLibraryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.cache = self.folder / "wiki" / "available.json"
        self.active = self.folder / "wiki" / "accepted.json"
        self.download = wiki._get
        self.get = self.enterContext(patch("wiki_library._get", return_value=result()))
        self.parse = self.enterContext(patch("wiki_library.parse_page", return_value=ROWS))
        wiki.check(self.folder, BASE)

    def test_review_before_use_and_offline_reopen(self):
        self.get.assert_called_once_with(wiki.API, "application/json", wiki.MAX_SIZE)
        self.assertFalse(self.active.exists())
        _, pending, n = wiki.cached(self.folder, BASE)
        self.assertEqual((pending, n), ([EXTRA, ROWS[1]], 0))
        self.assertEqual(wiki.accepted(self.folder, BASE), {})
        self.get.side_effect = OSError("offline")
        self.assertEqual(wiki.approve(self.folder, BASE, [EXTRA]), (1, 0))
        old = self.cache.read_bytes()
        with self.assertRaises(OSError):
            wiki.check(self.folder, BASE)
        self.assertEqual(old, self.cache.read_bytes())
        self.assertEqual(wiki.accepted(self.folder, BASE), {EXTRA["seq"]: EXTRA})
        self.assertEqual(wiki.cached(self.folder, BASE)[1:], ([ROWS[1]], 1))
        with self.assertRaises(ValueError):
            wiki.approve(self.folder, BASE, [EXTRA])
        # A missing temporary entry on a later page cannot erase accepted data.
        self.get.side_effect = None
        self.get.return_value = result(102)
        self.parse.return_value = ROWS[:1]
        wiki.check(self.folder, BASE)
        self.assertEqual(wiki.cached(self.folder, BASE)[1:], ([], 1))

    def test_boundaries_and_conflicts_retain_snapshot(self):
        old = self.cache.read_bytes()
        for bad in (
            ROWS[1:],
            ROWS + [row("110", "Duplicate")],
            ROWS + [row("02130", "Reserved")],
            ROWS + [row("333", "Bad", "//example.invalid/file.svg")],
            ROWS + [row("440", "Bad")],
            [*ROWS[:2], EXTRA | {"seq": "333"}],
            [*ROWS[:2], EXTRA | {"name": "Replaced"}],
            ROWS + [row("003", "<b>wrong</b>")],
            ROWS + [row("003", "Test Addition")],
        ):
            self.parse.return_value = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                wiki.check(self.folder, BASE)
            self.assertEqual(old, self.cache.read_bytes())
        self.parse.return_value = ROWS
        for bad in (result(99), b"{}", b"<html>", result().replace(b"556", b"999")):
            self.get.return_value = bad
            with self.assertRaises(ValueError):
                wiki.check(self.folder, BASE)
            self.assertEqual(old, self.cache.read_bytes())
        for attempt in ([], [ROWS[0]], [EXTRA | {"name": "New name"}], [EXTRA, EXTRA]):
            with self.assertRaises(ValueError):
                wiki.approve(self.folder, BASE, attempt)
        self.assertFalse(self.active.exists())

    def test_corrupt_approvals_never_overwritten(self):
        self.active.write_bytes(b"{")
        self.assertEqual(wiki.accepted(self.folder, BASE), {})
        with self.assertRaises(ValueError):
            wiki.approve(self.folder, BASE, [EXTRA])
        self.assertEqual(self.active.read_bytes(), b"{")

    def test_optional_reference_after_approval(self):
        def download(url, content_type, size):
            self.assertEqual((url, content_type), (wiki.ORIGIN + EXTRA["icon"], "image/svg+xml"))
            self.assertTrue(self.active.exists())
            return b"synthetic"

        self.get.side_effect = download
        with patch("wiki_icons.render_icon", return_value=b"fixture") as render:
            self.assertEqual(wiki.approve(self.folder, BASE, [EXTRA]), (0, 0))
            render.assert_called_once_with(b"synthetic", "支")
        self.assertEqual((self.cache.parent / "icons" / "203120.png").read_bytes(), b"fixture")

    def test_http_limits(self):
        from urllib.error import HTTPError

        with patch("wiki_library.build_opener") as factory:
            open_url = factory.return_value.open
            response = open_url.return_value.__enter__.return_value
            response.status = 200
            response.headers.get_content_type.return_value = "application/json"
            response.read.return_value = b"123456"
            with self.assertRaises(ValueError):
                self.download(wiki.API, "application/json", 5)
            request = open_url.call_args.args[0]
            self.assertEqual(request.get_header("User-agent"), wiki.AGENT)
            self.assertEqual(request.full_url, wiki.API)
            open_url.side_effect = HTTPError(wiki.API, 429, "stop", {"Retry-After": "123"}, None)
            with self.assertRaises(wiki.Backoff) as e:
                self.download(wiki.API, "application/json", 5)
            self.assertEqual(e.exception.seconds, 123)
            self.assertGreaterEqual(wiki.Backoff(None).seconds, 5)
