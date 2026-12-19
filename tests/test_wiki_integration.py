"""Only confirmed Wiki direction codes may enter the four editable slots."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import numpy as np
from fixtures import CODES, LIB, FakePad, macro, slot

import lang
import wiki_library
from apex import Session, show
from engine import Engine
from macrolib import KEYS, REINFORCE, catalog, library, selectable
from presets import Presets, complete, save_json
from vision import Recognizer


def row(seq, name):
    return dict(seq=seq, name=name, group="支", source="Test", icon="", event=False)


ADDITIONS = {
    "21022": row("21022", "BOM-30 Stone Burner"),
    "203120": row("203120", "DI-2 Shield Piercer"),
    "00302": row("00302", "Example"),
}
SELECTION = ("21022", "203120", *CODES[:2])


class WikiIntegration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.station = self.path / "absent"
        rows = [row(s, name) for s, name in catalog().items()] + list(ADDITIONS.values())
        save_json(
            self.path / "wiki" / "available.json",
            {"version": 1, "revision": 1, "checked": 1, "source": wiki_library.SOURCE, "rows": rows},
        )

    def approve(self):
        wiki_library.approve(self.path, catalog(), list(ADDITIONS.values()))

    def test_names_and_codes_survive_private_snapshot(self):
        private = {s: m.name for s, m in LIB.items()}
        private["33303"] = "支 - Unknown"
        save_json(self.path / "macros.json", private)
        self.approve()
        lib = library(self.station, self.path)
        self.assertEqual(set(lib), set(catalog()) | set(ADDITIONS) | {REINFORCE})
        self.assertEqual(lib[REINFORCE], LIB[REINFORCE])
        self.assertEqual(lib[CODES[0]], LIB[CODES[0]])
        self.assertEqual(lib["21022"].arrows, "↓ → ↑ ↓ ↓")
        self.assertEqual(lib["203120"].arrows, "↓ ↑ ← → ↓ ↑")
        self.assertEqual(lib["21022"].steps, macro("21022").steps)
        with patch("lang.English", False):
            self.assertEqual(lang.title(lib["21022"]), "BOM-30 石焚器")
            self.assertEqual(lang.title(lib["203120"]), "DI-2 破盾器")
            self.assertEqual(lang.title(lib["00302"]), "Example")
            self.assertEqual(lang.english_title(lib["21022"]), "BOM-30 Stone Burner")
        with patch("lang.English", True):
            self.assertEqual(lang.title(lib["203120"]), "DI-2 Shield Piercer")
            self.assertEqual(lang.title(lib["110"]), "Orbital Precision Strike")

    def test_station_cannot_approve_codes_or_override_fixed_slots(self):
        index = self.station / "macro" / "index.dat"
        index.parent.mkdir(parents=True)
        index.touch()
        unknown = macro("33303")
        conflicts = {
            REINFORCE: row(REINFORCE, "Fake Reinforce"),
            "110": row("110", "Fake Override"),
        }
        with (
            patch("wiki_library.accepted", return_value=conflicts),
            patch("macrolib.read_station", return_value=LIB | {unknown.seq: unknown}),
        ):
            lib = library(self.station, self.path)
        self.assertNotIn(unknown.seq, lib)
        self.assertEqual(lib["110"], LIB["110"])
        self.assertEqual(lib[REINFORCE], LIB[REINFORCE])
        self.assertFalse(selectable(lib[REINFORCE]))
        self.assertFalse(selectable(unknown))
        engine = Engine(self.path)
        engine.lib = lib | {unknown.seq: unknown}
        for forbidden in (REINFORCE, unknown.seq, CODES[1]):
            seqs = (*CODES[:3], forbidden)
            self.assertFalse(complete(seqs, engine.lib))
            with self.assertRaises(RuntimeError):
                engine.choices(seqs)

    def test_preset_and_simulated_transfer(self):
        unapproved = library(self.station, self.path)
        self.assertNotIn("21022", unapproved)
        self.approve()
        lib = library(self.station, self.path)
        plans = Presets(self.path)
        save_json(plans.path, {"Legacy": CODES[:4]})
        plans.save("New", SELECTION, lib)
        self.assertEqual(plans.entries(), {"Legacy": CODES[:4], "New": SELECTION})
        pad = FakePad()
        engine = Engine(self.path)
        engine.lib = lib
        engine.session = Session(self.path / "backups")
        engine.commit(pad, plans.entries()["New"], True)
        self.assertEqual(show(pad.data), {4: REINFORCE, **dict(zip(KEYS, SELECTION))})
        self.assertTrue(engine.session.restore(pad))
        self.assertEqual(pad.data, slot())
        engine.lib = unapproved
        self.assertFalse(complete(plans.entries()["New"], engine.lib))
        self.assertTrue(complete(plans.entries()["Legacy"], engine.lib))
        writes = pad.written
        with self.assertRaises(RuntimeError):
            engine.commit(pad, SELECTION, True)
        self.assertEqual(pad.written, writes)

    def test_only_confirmed_codes_can_use_learned_samples(self):
        learned = self.path / "learned"
        learned.mkdir()
        for seq in ("21022", "33303", REINFORCE):
            (learned / f"{seq}-1.png").touch()
        sample = np.zeros((94, 94, 3), dtype=np.uint8)
        sample[24:66, 20:72] = (200, 100, 0)
        with patch("vision.ASSETS", self.path), patch("vision.load_image", return_value=sample):
            before = Recognizer(library(self.station, self.path), learned)
            self.approve()
            after = Recognizer(library(self.station, self.path), learned)
        self.assertEqual(before.count, 0)
        self.assertEqual(after.count, 1)
        self.assertEqual(after.templates[0][0][0], "21022")

    def test_refresh_is_atomic_and_never_touches_the_controller(self):
        engine = Engine(self.path)
        engine.enabled = engine.can_apply = True
        engine.verified = dict(zip(KEYS, CODES[:4]))
        ready, display, done = Mock(), Mock(), Mock()
        engine.ready.connect(ready)
        engine.display.connect(display)
        engine.done.connect(done)
        self.approve()
        lib = library(self.station, self.path)
        with (
            patch("engine.Pad") as pad,
            patch.object(engine, "off") as off,
            patch("engine.library", return_value=lib) as load,
            patch("engine.Recognizer") as detector,
        ):
            detector.return_value.count = 12
            engine.run("refresh", None)
            load.assert_called_once_with(local=self.path)
            ready.assert_called_once_with(lib, 12)
            previous = engine.detector
            load.return_value = LIB
            detector.side_effect = ValueError("bad sample")
            with self.assertLogs(level="WARNING"):
                engine.run("refresh", None)
            pad.assert_not_called()
            off.assert_not_called()
        self.assertIs(engine.lib, lib)
        self.assertIs(engine.detector, previous)
        self.assertTrue(engine.enabled and engine.can_apply)
        self.assertEqual(engine.verified, dict(zip(KEYS, CODES[:4])))
        ready.assert_called_once()
        display.assert_not_called()
        self.assertEqual(done.call_count, 2)
