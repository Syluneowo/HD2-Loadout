import tempfile
import unittest
from itertools import permutations
from pathlib import Path

from fixtures import CODES, LIB, FakePad, slot

from apex import Session, bodies, replace, runs, show, validate_edit
from macrolib import KEYS, REINFORCE
from vision import Hit, Scan, Stability


class Baseline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.session = Session(Path(self.tmp.name))
        self.chosen = [LIB[x] for x in CODES[4:]]

    def test_orders_and_boundaries(self):
        for order in permutations(self.chosen):
            before = slot()
            after = replace(before, order)
            validate_edit(before, after)
            self.assertEqual(bodies(after)[4], bodies(before)[4])
            self.assertEqual(show(after), {4: REINFORCE, **dict(zip(KEYS, [m.seq for m in order]))})
            self.assertEqual(before[:231] + before[768:], after[:231] + after[768:])

    def test_apply_no_repeat_and_restore(self):
        d = FakePad()
        self.assertTrue(self.session.apply(d, self.chosen))
        self.assertFalse(self.session.apply(d, self.chosen))
        self.assertEqual(d.events.count(162), 1)
        self.assertTrue(self.session.restore(d))
        self.assertEqual(bytes(d.data), slot())
        self.assertFalse(set(d.events) & {166, 171, 175})

    def test_interrupted_transfer(self):
        after = replace(slot(), self.chosen)
        count = sum(size for _, size in runs(slot(), after))
        self.assertGreater(count, 1)
        for n in range(1, count + 1):
            d = FakePad(fail_at=n)
            with self.assertRaises(RuntimeError):
                self.session.apply(d, self.chosen)
            self.assertEqual(bytes(d.data), slot())

    def test_external_edits_and_guard(self):
        d = FakePad()
        d.active = 2
        with self.assertRaises(RuntimeError):
            self.session.apply(d, self.chosen)
        self.assertNotIn(164, d.events)
        d.active = 1
        self.session.apply(d, self.chosen)
        d.data[150] ^= 1
        with self.assertRaises(RuntimeError):
            self.session.restore(d)

    def test_bad_selection(self):
        with self.assertRaises(RuntimeError):
            replace(slot(), self.chosen[:1] * 4)

    def test_ambiguous_reset(self):
        valid = Scan("valid", 1, tuple(Hit(s, 0.97, 0.2) for s in CODES[:4]))
        blank = Scan("empty")
        uncertain = Scan("few", 1, (Hit(CODES[4], 0.86, 0.002), *valid.hits[1:]))
        s = Stability()
        self.assertEqual(
            [s.feed(x) for x in (blank, valid, valid, uncertain, valid, valid, valid)],
            [False, False, False, False, False, False, True],
        )
