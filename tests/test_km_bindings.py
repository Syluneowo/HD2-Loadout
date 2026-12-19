"""Exercise read-only input checks against synthetic text and isolated user profiles."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import km_bindings as b  # noqa: E402
from km_config import MOUSE_PRESET, WASD, Config  # noqa: E402


def key(device, name, trigger="Press"):
    return f'{{device_type="{device}",input="{name}",trigger="{trigger}",input_type="Button"}}'


def mouse(name, trigger="Press"):
    return key("Mouse", "MouseButton" + name, trigger)


def wheel(trigger):
    return f'{{input_type="Axis" trigger="{trigger}" device_type="Mouse" input="MouseWheel"}}'


def keyboard(name, trigger="Press"):
    return key("Keyboard", name, trigger)


def strat(name, items):
    return "Stratagem={" + name + "=[" + items + "]}"


MOUSE = Config(slots=MOUSE_PRESET[:4], reinforce=MOUSE_PRESET[4], directions=WASD)
FUNCTIONS = Config(slots=("F1", "F2", "F3", "F4"), reinforce="F5", directions=WASD)


class InputChecks(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {"APPDATA": str(self.tmp)}))
        self.steam = self.enterContext(patch("km_bindings._steam", return_value=(self.tmp, "11")))
        self.path = self.tmp / "userdata" / "11" / "553850" / "remote" / "input_settings.config"
        self.path.parent.mkdir(parents=True)
        self.path.write_text("settings = { sensitivity = [5 0.7] }", "utf-8-sig")

    def statuses(self, config=MOUSE):
        rows = b.scan(config)
        self.assertIs(type(rows), list)
        self.assertEqual([r[0] for r in rows[:5]], [*config.slots, config.reinforce])
        for row in rows:
            self.assertIs(type(row), tuple)
            self.assertEqual(len(row), 4)
            self.assertTrue(all(isinstance(field, str) and field for field in row))
            self.assertIn(row[1], ["bound", "unknown", "mismatch"])
        return {k: (status, zh, en) for k, status, zh, en in rows}

    def test_two_mouse_buttons_wheel_axis_and_middle(self):
        text = (
            '// An unrelated comment with input = "MouseButton5"\n'
            "Player={CommunicationWheelOpenBasic=[" + mouse("4", "Hold") + "]}"
            "Avatar={BackpackFunction=[" + mouse("5") + "] CameraSwitchSide=[] "
            "SwitchAimMode=[" + mouse("Middle") + "] "
            "Melee=[" + key("PadXBOX", "MouseButton4") + "," + keyboard("f") + "]}"
            "Map={ ZoomIn=[" + wheel("Y+") + "] ZoomOut=[" + wheel("Y-") + "]}"
        )
        self.path.write_text(text, "utf-8-sig")
        before = self.path.read_bytes()
        out = self.statuses()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(len(out), 5)
        self.assertEqual([out[k][0] for k in MOUSE_PRESET], ["bound"] * 5)
        self.assertEqual(out["Mouse4"][2], "Comm wheel")
        self.assertEqual(out["Mouse5"][2], "Backpack")
        self.assertEqual(out["Middle"][2], "Switch aim mode")
        self.assertEqual(out["WheelUp"][2], "Map zoom in")
        self.assertEqual(out["WheelDown"][2], "Map zoom out")
        self.path.write_text("Menu={Zoom=[" + wheel("Y") + "]}", "utf-8")
        self.assertEqual(self.statuses()["WheelUp"][2], "Menu.Zoom")
        self.assertEqual(self.statuses()["WheelDown"][2], "Menu.Zoom")

    def test_missing_overrides_do_not_mean_free(self):
        self.assertIn("默认", self.statuses()["Middle"][1])
        self.assertEqual(self.statuses()["Mouse5"][0], "unknown")
        self.assertTrue(all(item[0] == "unknown" for item in self.statuses(FUNCTIONS).values()))
        self.path.write_text("Avatar={SwitchAimMode=[]}", "utf-8")
        self.assertNotIn("默认", self.statuses()["Middle"][1])

    def test_trigger_mode_and_secondary_bindings(self):
        menu = keyboard("left ctrl", "Tap")
        self.path.write_text(strat("Start", menu), "utf-8")
        self.assertEqual(self.statuses()["CtrlLeft"][0], "mismatch")
        menu = keyboard("left ctrl", "Hold")
        self.path.write_text(strat("Start", menu), "utf-8")
        self.assertNotIn("CtrlLeft", self.statuses())
        self.path.write_text(strat("Up", keyboard("up") + keyboard("w")), "utf-8")
        self.assertNotIn("W", self.statuses())
        self.path.write_text(strat("Up", keyboard("up")), "utf-8")
        self.assertIn("Up", self.statuses()["W"][2])
        self.path.write_text("Player={Ping=[" + keyboard("f10") + "]}", "utf-8")
        self.assertEqual(self.statuses()["F10"][0], "bound")

    def test_mouse_can_also_be_a_conflicting_menu_key(self):
        config = Config(
            slots=FUNCTIONS.slots, reinforce=FUNCTIONS.reinforce, hold="Mouse4", directions=WASD
        )
        text = strat("Start", mouse("4", "Hold")) + "Avatar={Melee=[" + mouse("4") + "]}"
        self.path.write_text(text, "utf-8")
        out = self.statuses(config)
        self.assertEqual(out["Mouse4"][0], "bound")
        self.assertEqual(out["Mouse4"][2], "Melee")
        self.path.write_text("Avatar={Melee=[" + mouse("4") + "]}", "utf-8")
        self.assertEqual(self.statuses(config)["Mouse4"][0], "bound")

    def test_corruption_and_missing_source_are_unknown(self):
        for content in [
            b"\xff",
            b"",
            b"Avatar = {",
            b"Player={Melee=[{}]}",
            b"settings={x=" + b"[" * 40 + b"]" * 40 + b"}",
            b" " * 530000,
        ]:
            with self.subTest(content=content[:20]):
                self.path.write_bytes(content)
                self.assertTrue(all(v[0] == "unknown" for v in self.statuses().values()))
        self.steam.return_value = (self.tmp, "333")
        self.assertIn("unavailable", self.statuses()["Mouse4"][2])

    def test_active_steam_user_precedence_and_local_fallback(self):
        alt = self.tmp / "userdata" / "22" / "553850" / "input_settings.config"
        alt.parent.mkdir(parents=True)
        alt.write_text("settings={}", "utf-8")
        self.assertEqual(b._locate(), self.path)
        self.steam.return_value = (self.tmp, None)
        self.assertIn("unavailable", self.statuses()["Mouse5"][2])
        self.steam.return_value = (self.tmp, "22")
        self.assertEqual(b._locate(), alt)
        self.steam.return_value = (None, None)
        saves = self.tmp / "Arrowhead" / "Helldivers2" / "saves"
        saves.mkdir(parents=True)
        local = saves / "example_input_settings.config"
        local.write_text("settings={}", "utf-8")
        self.assertEqual(b._locate(), local)
        (saves / "second_input_settings.config").write_text("settings={}", "utf-8")
        self.assertIn("unavailable", self.statuses()["Mouse5"][2])
