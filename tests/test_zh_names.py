"""Bilingual display and search on a clean install with no imported names."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import lang  # noqa: E402
from macrolib import REINFORCE, catalog, directional, library  # noqa: E402
from zh_names import ALIASES, TITLES  # noqa: E402


class StratagemTitles(unittest.TestCase):
    def test_clean_install_translates_every_builtin_and_preserves_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            lib = library(base=None, local=Path(tmp))
        names = catalog()
        self.assertEqual(len(names), 95)
        self.assertEqual(TITLES.keys(), names.keys())
        self.assertTrue(ALIASES.keys() <= names.keys())
        self.assertEqual(len(set(TITLES.values())), len(names))
        with patch.object(lang, "English", False):
            for seq, english in names.items():
                with self.subTest(seq=seq):
                    macro = lib[seq]
                    self.assertEqual(lang.title(macro), TITLES[seq])
                    self.assertRegex(lang.title(macro), r"[\u4e00-\u9fff]")
                    self.assertEqual(lang.english_title(macro), english)
                    self.assertEqual(macro.seq, seq)
                    self.assertIn(TITLES[seq], lang.searchable(macro))
                    self.assertIn(english, lang.searchable(macro))
            self.assertEqual(lang.title(lib[REINFORCE]), "增援")
            lang.English = True
            self.assertEqual({s: lang.title(lib[s]) for s in names}, names)
            self.assertEqual(lang.title(lib[REINFORCE]), "Reinforce")

    def test_custom_label_is_displayed_and_both_languages_remain_searchable(self):
        macro = directional("20122", "支 - 我的配备")
        with patch.object(lang, "English", False):
            self.assertEqual(lang.title(macro), "我的配备")
            before = lang.searchable(macro)
            lang.English = True
            self.assertEqual(lang.title(macro), "Solo Silo")
            self.assertEqual(lang.searchable(macro), before)
            for term in ("我的配备", "Solo Silo", "导弹发射井", "MS-11", "20122", "↓↑→↓↓", "↓ ↑ → ↓ ↓"):
                self.assertIn(term, before)

    def test_wiki_custom_and_untranslated_entries(self):
        with patch.object(lang, "English", False):
            custom = directional("21022", "支 - 自定义名称", wiki_title="BOM-30 Stone Burner")
            self.assertEqual(lang.title(custom), "自定义名称")
            self.assertIn("石焚器", lang.searchable(custom))
            self.assertIn("Stone Burner", lang.searchable(custom))
            new = directional("00302", "支 - Example", wiki_title="Example")
            self.assertEqual(lang.title(new), "Example")

    def test_help_text_points_to_recognition(self):
        with patch.object(lang, "English", True):
            self.assertIn(
                "Recognition", lang.text("请在「使用说明」的「自动识别」页设置游戏昵称或定位样本。")
            )
