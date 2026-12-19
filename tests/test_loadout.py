"""Regression coverage for offline editing and independent live verification."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fixtures import CODES, LIB, FakePad, slot

import lang
from apex import Session
from engine import Engine
from macrolib import library
from presets import Presets, complete, place


class TestLoadout(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)
        self.d = FakePad()
        self.e = Engine(self.path)
        self.e.session = Session(self.path)
        self.e.lib = LIB

    def test_offline_library(self):
        entries = library(self.path / "absent", self.path)
        self.assertEqual(len(entries), 96)
        self.assertTrue(complete(CODES[:4], entries))

    def test_replace_and_swap(self):
        self.assertEqual(place(CODES[:4], 1, CODES[0]), (CODES[1], CODES[0], *CODES[2:4]))
        self.assertTrue(complete(place(CODES[:4], 3, CODES[4]), LIB))
        self.assertFalse(complete((CODES[0],) * 4, LIB))

    def test_local_preset(self):
        a = Presets(self.path)
        a.save("My loadout", CODES[:4], LIB)
        self.assertEqual(Presets(self.path).entries()["My loadout"], CODES[:4])
        self.assertRaises(ValueError, a.save, "", CODES[4:], LIB)
        a.remove("My loadout")
        self.assertEqual(a.entries(), {})

    def test_same_bindings_reactivate_without_write(self):
        with patch("engine.Pad", return_value=self.d) as device, patch("engine.time.sleep"):
            self.e.load_manual(CODES[:4])
            self.assertEqual(device.call_count, 2)
        self.assertEqual(self.d.events.count(162), 1)
        self.assertEqual(self.d.written, 0)
        self.assertEqual(self.d.data, slot())

    def test_reopen_checks_device_and_content(self):
        token, _ = self.e.commit(self.d, CODES[4:], True)
        other = FakePad()
        with patch("engine.Pad", return_value=other), patch("engine.time.sleep"):
            self.assertRaises(RuntimeError, self.e.verify, token)
            other.uid = bytes([42]) * 13
            self.assertRaises(RuntimeError, self.e.verify, token)
            self.assertIsNone(self.e.verified)

    def test_persist_locale(self):
        try:
            lang.set_language(self.path, True)
            lang.English = False
            lang.load(self.path)
            self.assertEqual(lang.text("载入手柄"), "Apply to controller")
            self.assertEqual(lang.title(LIB["110"]), "Orbital Precision Strike")
            lang.set_language(self.path, False)
            self.assertEqual(lang.text("载入手柄"), "载入手柄")
        finally:
            lang.English = False
