"""Tiny synthetic markup; the updater must not need a browser or network here."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from wiki_parser import parse_page  # noqa: E402


def section(group, name, arrows, source="Workshop P2", icon="Test"):
    cells = ("Icon", "Name", "Stratagem Code", "Base Cooldown", "Cost", "Unlock Level", "Source")
    header = "".join(f"<th>{label}</th>" for label in cells)
    directions = "".join(
        f'<span class="stratcode"><img alt="Stratagem Arrow {direction}.svg" /></span>'
        for direction in arrows.split()
    )
    return (
        f'<h3><span class="mw-headline" id="{group}_Permit">{group} Permit</span>'
        '<span class="mw-editsection">edit</span></h3>'
        f'<table class="wikitable sortable"><tbody><tr>{header}</tr>'
        f'<tr><td><img src="/images/{icon}.svg?ab1234"></td>'
        f'<td><a href="/wiki/Test">{name}</a></td>'
        f'<td><div class="stratcode-parent">{directions}</div></td>'
        f"<td>10s</td><td>1</td><td>N/A</td><td>{source}</td></tr></tbody></table>"
    )


SAMPLE = (
    section("Offensive", "Eagle Example", "Up Right Down", "Liberty Day 2026", "Test_Fallback")
    + section(
        "Supply", "S-1 Example", "Down Up Left", "Pilot’s Choice <small>P2</small>", "W.A.S.P._Example"
    )
    + section("Defensive", "Example Tower", "Left Up Down")
)


class WikiParserTest(unittest.TestCase):
    def test_permits_only(self):
        html = SAMPLE + section("Other", "Task", "Left Up Down")
        rows = parse_page(html)
        self.assertEqual(len(rows), 3)
        self.assertEqual(
            rows[0],
            {
                "seq": "012",
                "group": "鹰",
                "name": "Eagle Example",
                "source": "Liberty Day 2026",
                "event": True,
                "icon": "",
            },
        )
        self.assertEqual(
            rows[1],
            {
                "seq": "203",
                "group": "支",
                "name": "S-1 Example",
                "source": "Pilot’s Choice P2",
                "event": False,
                "icon": "/images/W.A.S.P._Example.svg?ab1234",
            },
        )
        self.assertEqual(rows[2]["group"], "防")
        self.assertEqual(parse_page(SAMPLE.replace("Eagle ", "Orbital "))[0]["group"], "轨")

    def test_refuse_partial_or_untrusted_data(self):
        for old, new in (
            ("Arrow Right", "Arrow Unknown"),
            ("Arrow Right", 'Arrow Right.svg" src="/images/Stratagem_Arrow_Down'),
            ("S-1 Example", "Eagle Example"),
            ("S-1 Example", "<script>alert(1)</script>"),
            ("S-1 Example", "&lt;b&gt;Name&lt;/b&gt;"),
            ("S-1 Example", "x" * 200),
            ("Workshop P2", "https://bad.invalid"),
            ("/images/Test.svg", "//other.invalid/Test.svg"),
            ("/images/Test.svg", "/images/../Test.svg"),
            ("Test.svg?ab1234", "Test.svg?ab1234&amp;redirect=x"),
            ("Stratagem Code", "Other"),
            ("<td>10s</td>", ""),
            ('id="Supply_Permit"', 'id="Other"'),
        ):
            with self.subTest(new=new), self.assertRaises(ValueError):
                parse_page(SAMPLE.replace(old, new))
        for bad in (
            "",
            "<html>Challenge</html>",
            SAMPLE[:-12],
            SAMPLE + SAMPLE,
            SAMPLE + section("Supply", "Other Item", "Up Right Down"),
        ):
            with self.assertRaises(ValueError):
                parse_page(bad)
