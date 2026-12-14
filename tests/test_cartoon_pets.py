import os
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cartoon_pets
import cartoon_vfx


ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"


class CartoonVfxTests(unittest.TestCase):
    def test_all_six_characters_and_aliases_resolve_cleanly(self):
        expected = {
            "doraemon": ("doraemon", "cartoon-doraemon"),
            "shinchan": ("shinchan", "shin-chan", "cartoon-shin-chan"),
            "ninjahattori": ("ninjahattori", "ninja-hattori", "hattori", "cartoon-hattori"),
            "chhotabheem": ("chhotabheem", "chhota-bheem", "bheem", "cartoon-bheem"),
            "keymonache": ("keymonache", "keymon-ache", "keymon", "cartoon-keymon"),
            "mightyraju": ("mightyraju", "mighty-raju", "raju", "cartoon-raju"),
        }
        self.assertEqual(set(cartoon_vfx.CHARACTERS.keys()), set(expected.keys()))
        for canonical, aliases in expected.items():
            for alias in aliases:
                with self.subTest(alias=alias):
                    self.assertEqual(cartoon_vfx.resolve_character_name(alias), canonical)
        self.assertIsNone(cartoon_vfx.resolve_character_name("unknown-pet"))

    def test_render_pet_frame_with_each_signature_power_and_ambient_emote(self):
        for name, meta in cartoon_vfx.CHARACTERS.items():
            with self.subTest(character=name):
                frames = cartoon_vfx.load_gif_frames(ASSETS_DIR / meta["front"])
                self.assertGreaterEqual(len(frames), 3)
                for prog in (0.15, 0.55, 0.90):
                    img = cartoon_vfx.render_pet_frame(
                        frames[0][0],
                        facing_right=True,
                        view="front",
                        emote=meta["power"],
                        emote_progress=prog,
                    )
                    self.assertEqual(img.size, (cartoon_vfx.CANVAS_SIZE, cartoon_vfx.CANVAS_SIZE))
                    self.assertEqual(img.mode, "RGBA")

        sample = cartoon_vfx.load_gif_frames(ASSETS_DIR / "doraemon.gif")[0][0]
        for ambient in ("zzz", "dust", "sparkle"):
            out = cartoon_vfx.render_pet_frame(
                sample, facing_right=False, view="back", emote=ambient, emote_progress=0.5
            )
            self.assertEqual(out.size, (cartoon_vfx.CANVAS_SIZE, cartoon_vfx.CANVAS_SIZE))


class CartoonPetBrainTests(unittest.TestCase):
    def test_brain_stays_within_bounds_and_switches_front_back_views(self):
        bounds = (10.0, 20.0, 800.0, 500.0)
        brain = cartoon_pets.CartoonPetBrain("doraemon", 200.0, 200.0, bounds, rng=random.Random(7))
        seen_views = set()
        for _ in range(400):
            pose = brain.step()
            seen_views.add(pose.view)
            self.assertGreaterEqual(brain.x, bounds[0])
            self.assertLessEqual(brain.x, bounds[2])
            self.assertGreaterEqual(brain.y, bounds[1])
            self.assertLessEqual(brain.y, bounds[3])
        self.assertIn("front", seen_views)
        self.assertIn("back", seen_views)

    def test_pointer_proximity_triggers_signature_power_then_dodge(self):
        bounds = (0.0, 0.0, 1200.0, 800.0)
        brain = cartoon_pets.CartoonPetBrain("ninjahattori", 400.0, 400.0, bounds, rng=random.Random(3))
        cx = brain.x + cartoon_vfx.CANVAS_SIZE * 0.5
        cy = brain.y + cartoon_vfx.CANVAS_SIZE * 0.5
        triggered = brain.check_pointer_proximity(cx - 30.0, cy)
        self.assertTrue(triggered)
        self.assertEqual(brain.state, "power")
        pose = brain.step()
        self.assertEqual(pose.emote, "shuriken_storm")
        for _ in range(27):
            brain.step()
        self.assertEqual(brain.state, "dodge")
        self.assertGreater(brain.vx, 0.0)


class CartoonCliAndStateTests(unittest.TestCase):
    def test_parse_args_and_program_name_inference(self):
        with patch.object(sys, "argv", ["cartoon-bheem"]):
            args = cartoon_pets.parse_args([])
        self.assertEqual(args.resolved_characters, ["chhotabheem"])

        with patch.object(sys, "argv", ["pets"]):
            args_pets = cartoon_pets.parse_args([])
        self.assertEqual(args_pets.resolved_characters, list(cartoon_vfx.CHARACTERS.keys()))
        self.assertTrue(args_pets.detach)

        with patch.object(sys, "argv", ["pets-stop"]):
            args_stop = cartoon_pets.parse_args([])
        self.assertTrue(args_stop.stop)

        with patch.object(sys, "argv", ["hattori"]):
            args_hattori = cartoon_pets.parse_args([])
        self.assertEqual(args_hattori.resolved_characters, ["ninjahattori"])
        self.assertTrue(args_hattori.detach)

        with patch.object(sys, "argv", ["cartoon_pets.py"]):
            args_all = cartoon_pets.parse_args(["--all", "--no-panel", "--speed", "1.5"])
        self.assertEqual(args_all.resolved_characters, list(cartoon_vfx.CHARACTERS.keys()))
        self.assertTrue(args_all.no_panel)
        self.assertEqual(args_all.speed, 1.5)

    def test_state_dir_is_isolated_from_poke_deskbuddy(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(os.environ, {"XDG_STATE_HOME": tmp}, clear=False):
                sdir = cartoon_pets.state_dir()
                self.assertEqual(sdir, Path(tmp) / "cartoon-pets")
                self.assertNotIn("poke-deskbuddy", str(sdir))


if __name__ == "__main__":
    unittest.main()

