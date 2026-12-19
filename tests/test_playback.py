"""Model playback using the macro addresses cached when the profile was selected."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fixtures import FakePad, macro, slot

from apex import Session, encode, validate_edit
from engine import Engine
from macrolib import KEYS, REINFORCE


def compact(m5="3021", m6="323", x="300213", y="31201"):
    return slot(packed=((23, m6), (4, REINFORCE), (7, x), (8, y), (22, m5)))


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.session = Session(folder.name)
        self.pad = FakePad()

    def check_playback(self, original, seqs):
        data = self.pad.data
        self.assertEqual(data[231:236], original[231:236])
        expected = dict(zip(KEYS, seqs))
        expected[4] = REINFORCE
        # Inspect the original addresses even if the writer emitted a new index.
        for offset in original[231:236]:
            start = 236 + 4 * offset
            key = data[start]
            self.assertEqual(data[13 + 3 * key], 32)
            block = encode(key, macro(expected.pop(key)))
            self.assertEqual(data[start : start + len(block)], block)
            if key == 4:
                self.assertEqual(original[start : start + len(block)], block)
        self.assertFalse(expected)

    def test_compact_profile_reassigns_bodies_without_moving_addresses(self):
        original = compact()
        self.pad.data[:] = original
        # Only X fits at the old M6 address. M6 needs the old X address.
        seqs = ("3030012", "123101", "330", "31001")
        self.assertTrue(self.session.apply(self.pad, [macro(s) for s in seqs]))
        self.check_playback(original, seqs)
        self.assertEqual(self.pad.data[236], 7)
        self.assertTrue(self.session.restore(self.pad))
        self.assertEqual(self.pad.data, original)

    def test_insufficient_slot_capacity_rejected_before_transfer(self):
        original = compact()
        self.pad.data[:] = original
        for seqs in (
            ("3000", "3010", "3020", "3030"),  # Nothing fits the first slot.
            ("3330123", "330", "3320031", "33001"),  # Two macros need the final slot.
        ):
            with self.subTest(seqs=seqs):
                with self.assertRaises(RuntimeError):
                    self.session.apply(self.pad, [macro(s) for s in seqs], reactivate=True)
                self.assertFalse(set(self.pad.events) & {162, 164, 165, 166})
                self.assertIsNone(self.session.get(self.pad))
                self.assertEqual(self.pad.data, original)

    def test_roomy_profile_handles_repeated_length_changes_and_restore(self):
        original = slot()
        for seqs in (("321012301", "332321", "302", "3011"), ("332", "3101", "32200123", "303122")):
            self.assertTrue(self.session.apply(self.pad, [macro(s) for s in seqs]))
            self.check_playback(original, seqs)
        self.assertTrue(self.session.restore(self.pad))
        self.assertEqual(self.pad.data, original)

    def test_restore_backup_from_legacy_repacking(self):
        original = compact()
        legacy = compact("332301", "3323111", "30201", "300")
        self.assertNotEqual(original[231:236], legacy[231:236])
        self.pad.data[:] = legacy
        self.session.file(self.pad).write_bytes(original + legacy)
        self.assertTrue(self.session.restore(self.pad))
        self.assertEqual(self.pad.data, original)
        self.assertEqual(self.session.get(self.pad), (original, original))

    def test_legacy_layout_warns_on_read_and_cannot_be_uploaded(self):
        original = compact()
        legacy = compact("332301", "3323111", "30201", "300")
        with self.assertRaises(RuntimeError):
            validate_edit(original, legacy, original)
        self.pad.data[:] = legacy
        self.session.file(self.pad).write_bytes(original + legacy)
        engine = Engine(Path(self.session.folder))
        engine.session = self.session
        with patch("engine.Pad", return_value=self.pad):
            engine.profile()
        self.assertIsNone(engine.verified)
        self.assertIn("恢复原配置", engine.last_msg[1])
        self.assertFalse(set(self.pad.events) & {162, 164, 165, 166})

    def test_invalidated_backup_cannot_change_reinforce(self):
        original = compact()
        corrupted = bytearray(original)
        a = 236 + 4 * original[232]
        corrupted[a + 6] ^= 1
        self.pad.data[:] = corrupted
        self.session.file(self.pad).write_bytes(original + bytes(corrupted))
        with self.assertRaises(RuntimeError):
            self.session.restore(self.pad)
        self.assertEqual(self.pad.written, 0)
