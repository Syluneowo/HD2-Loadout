"""Exercise bundled Markdown and fixed remote sources without making requests."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import link_content as links  # noqa: E402
import project  # noqa: E402

TAG = "v1.2.3"
PAGE = project.release_page(TAG)


def row(tag=TAG):
    return dict(draft=False, tag_name=tag, name="Release title", body="## Changes\n\nDemo")


class LinkContent(unittest.TestCase):
    def setUp(self):
        self.factory = self.enterContext(patch("link_content.build_opener"))
        self.open = self.factory.return_value.open
        self.stream = self.open.return_value.__enter__.return_value

    def test_only_exact_public_links(self):
        for url in (project.PROJECT, project.RELEASES, PAGE):
            self.assertEqual(links.validate(url), url)
        for url in (
            None,
            "https://example.org/",
            project.PROJECT + "/",
            project.RELEASES + "?page=2",
            PAGE + "#fragment",
            PAGE + "/..",
            PAGE + "-rc",
            PAGE + "\n",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                links.content_live(url, True)
        self.factory.assert_not_called()

    def test_offline_language_and_changelog(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.object(links, "ROOT", folder):
            for url, english, name in (
                (project.PROJECT, True, "README.md"),
                (project.PROJECT, False, "README.zh-CN.md"),
                (project.RELEASES, True, "CHANGELOG.md"),
                (PAGE, False, "CHANGELOG.md"),
            ):
                (folder / name).write_text(name, "utf-8-sig")
                self.assertEqual(links.content_local(url, english), name)
        self.factory.assert_not_called()

    def test_main_branch_readmes(self):
        self.stream.read.return_value = b"# Help"
        for english, name in ((True, "README.md"), (False, "README.zh-CN.md")):
            self.assertEqual(links.content_live(project.PROJECT, english), "# Help")
            request = self.open.call_args.args[0]
            self.assertEqual(
                request.full_url, f"https://raw.githubusercontent.com/{project.REPO}/main/{name}"
            )
            self.assertEqual(request.get_header("User-agent"), project.AGENT)
            self.assertIsNone(request.data)
            self.assertIn("timeout", self.open.call_args.kwargs)
            self.assertIsInstance(self.factory.call_args.args[0], project._NoRedirect)
            self.stream.read.assert_called_with(project.LIMIT + 1)

    def test_releases_and_tag(self):
        records = [dict(row(), draft=True, body="private")] + [row(f"v1.2.{i}") for i in range(6)]
        self.stream.read.return_value = json.dumps(records).encode()
        text = links.content_live(project.RELEASES, True)
        self.assertEqual(text.count("Release title"), 5)
        self.assertNotIn("private", text)
        self.assertNotIn("v1.2.5", text)
        self.assertEqual(self.open.call_args.args[0].full_url, links.API + "?per_page=5")
        self.stream.read.return_value = json.dumps(row()).encode()
        text = links.content_live(PAGE, False)
        for value in (TAG, "Release title", "## Changes"):
            self.assertIn(value, text)
        self.assertEqual(self.open.call_args.args[0].full_url, links.API + "/tags/" + TAG)

    def test_failure_is_reported_to_caller(self):
        for raw in (
            b"",
            b"<html>proxy",
            b"x" * (project.LIMIT + 1),
            b"bad JSON",
            b"[]",
            json.dumps(row("v9.9.9")).encode(),
            json.dumps(dict(row(), draft=True)).encode(),
        ):
            self.stream.read.return_value = raw
            with self.assertRaises(ValueError):
                links.content_live(PAGE, False)
        self.open.side_effect = TimeoutError()
        with self.assertRaises(TimeoutError):
            links.content_live(project.PROJECT, True)
