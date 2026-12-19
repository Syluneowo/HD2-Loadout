"""Button selection, recovery and sync with a synthetic Apex 5."""

import tempfile
import unittest
from itertools import permutations
from pathlib import Path
from unittest.mock import patch

from fixtures import CODES, LIB, FakePad, slot

from apex import Session, bodies, replace, runs, show, validate_edit
from engine import Engine
from macrolib import BUTTONS, KEYS, REINFORCE
from presets import Loadout, Presets, load_keys, save_keys, swap
from vision import Hit, Scan

BACK = (18, 19, 20, 21)
MIXED = (20, 7, 19, 23)


class ButtonTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.session = Session(self.folder / "backups")
        self.pad = FakePad()
        self.macros = [LIB[s] for s in CODES[4:]]

    def test_all_button_orders(self):
        original = slot()
        self.assertEqual(set(BUTTONS), {7, 8, 18, 19, 20, 21, 22, 23})
        for keys in permutations(BUTTONS, 4):
            new = replace(original, self.macros, keys)
            validate_edit(original, new)
            self.assertEqual(show(new), {4: REINFORCE, **dict(zip(keys, CODES[4:]))})
            self.assertEqual(bodies(new)[4], bodies(original)[4])
            self.assertEqual(new[768:], original[768:])
            for i in range(231):
                if i not in {13 + 3 * k for k in set(KEYS) ^ set(keys)}:
                    self.assertEqual(new[i], original[i])

    def test_remap_releases_previous_paddles_and_restores(self):
        original = slot()
        self.session.apply(self.pad, self.macros, keys=BACK)
        self.assertEqual([self.pad.data[13 + 3 * k] for k in BACK], [32] * 4)
        self.assertEqual([self.pad.data[13 + 3 * k] for k in KEYS], [255] * 4)
        self.session.apply(self.pad, self.macros, keys=MIXED)
        self.assertEqual([self.pad.data[13 + 3 * k] for k in BACK], [5, 32, 32, 7])
        self.assertEqual(Session(self.session.folder).get(self.pad)[0], original)
        self.assertTrue(self.session.restore(self.pad))
        self.assertEqual(self.pad.data, original)
        self.assertFalse(set(self.pad.events) & {166, 171, 175})

    def test_reject_unsafe_keys_and_other_edits(self):
        for keys in [(4, 19, 20, 21), (22, 22, 7, 8), (5, 22, 7, 8), (23, 7, 8)]:
            with self.assertRaises((RuntimeError, ValueError)):
                self.session.apply(self.pad, self.macros, keys=keys)
        self.assertEqual(self.pad.written, 0)
        for i in (13 + 4 * 3, 13 + 20 * 3, 14 + 18 * 3, 15 + 21 * 3, 13 + 7 * 3, 100, 225, 820):
            bad = bytearray(replace(slot(), self.macros, BACK))
            bad[i] ^= 1
            with self.assertRaises(RuntimeError):
                validate_edit(slot(), bad)
        self.pad.data[13 + 18 * 3] = 254
        with self.assertRaises(RuntimeError):
            self.session.apply(self.pad, self.macros, keys=BACK)
        self.assertEqual(self.pad.written, 0)

    def test_interrupted_remap_recovers_partial_key_table(self):
        new = replace(slot(), self.macros, BACK)
        for n in range(1, sum(count for _, count in runs(slot(), new)) + 1):
            pad = FakePad(fail_at=n)
            with self.assertRaises(RuntimeError):
                self.session.apply(pad, self.macros, keys=BACK)
            self.assertEqual(pad.data, slot(), n)

    def test_manual_and_auto_use_the_same_buttons(self):
        e = Engine(self.folder)
        e.lib = LIB
        e.session = self.session
        expected = dict(zip(MIXED, CODES[4:]))
        with patch("engine.Pad", return_value=self.pad), patch("engine.time.sleep"):
            e.load_manual(CODES[4:], MIXED)
            self.assertEqual(e.verified, expected)
            self.session.restore(self.pad)
            result = Scan("ok", 1, tuple(Hit(s, 0.97, 0.2) for s in CODES[4:]))
            e.enabled = e.can_apply = True
            e.detector = object()
            e.auto_keys = MIXED
            with (
                patch("engine.game", return_value=True),
                patch.object(e.reader, "frame", return_value=result),
            ):
                for _ in range(5):
                    e.tick()
            self.assertEqual(show(self.pad.data), {4: REINFORCE, **expected})
            self.assertEqual(self.pad.events.count(162), 3)

    def test_preset_and_order_compatibility(self):
        p = Presets(self.folder)
        p.path.write_text('{"old":["0121","110","20112","203011"]}', "utf-8")
        self.assertEqual(p.plans()["old"], Loadout(tuple(KEYS), CODES[:4]))
        p.save("new", CODES[4:], LIB, MIXED)
        self.assertEqual(p.plans()["new"], Loadout(MIXED, CODES[4:]))
        self.assertEqual(load_keys(self.folder), tuple(KEYS))
        save_keys(self.folder, MIXED)
        self.assertEqual(load_keys(self.folder), MIXED)
        self.assertRaises(ValueError, save_keys, self.folder, (4, 22, 7, 8))
        self.assertEqual(swap(CODES[:4], 0, 2), (CODES[2], CODES[1], CODES[0], CODES[3]))
