"""Auto-director (2026-11-30): facing convention, stage directions, phrase cuts, a valid spec from a tiny script.

  .venv\\Scripts\\python -m unittest tests.test_director
"""
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "roblox-native" / "tools"))

import director  # noqa: E402
import scene  # noqa: E402


def words(text, start, step=0.3):
    out, t = [], start
    for w in text.split():
        out.append({"text": w, "start": round(t, 3), "end": round(t + step - 0.05, 3)})
        t += step
    return out


class Facing(unittest.TestCase):
    def test_yaw_matches_the_runtime(self):
        # Actors.luau yawTo: atan2(-dx, -dz); 0 faces -z (pipeline_test v01 filmed backs when this was reversed)
        self.assertEqual(director.yaw_to([0, 0, 0], [0, 0, -10]), 0.0)
        self.assertEqual(director.yaw_to([0, 0, 0], [0, 0, 10]), 180.0)
        self.assertEqual(director.yaw_to([0, 0, 0], [-10, 0, 0]), 90.0)


class Directions(unittest.TestCase):
    NAMES = ["kai", "raf", "floppy"]

    def test_forms(self):
        p = director.parse_direction("kai shoots Floppy at raf nervous", self.NAMES)
        self.assertEqual((p["kind"], p["slug"], p["victim"], p["mood"]), ("shoot", "Floppy", "raf", "nervous"))
        self.assertEqual(director.parse_direction("Kai shoots Rammstone at raf with shove punch", self.NAMES)["ability"],
                         "shove_punch")
        self.assertEqual(director.parse_direction("raf runs to kai", self.NAMES)["gait"], "run")
        self.assertEqual(director.parse_direction("crowd gasps", self.NAMES)["react"], "gasp")
        self.assertEqual(director.parse_direction("raf laughs", self.NAMES)["move"], "laugh")
        self.assertEqual(director.parse_direction("kai smiles", self.NAMES)["set"], {"smile": 1})
        self.assertEqual(director.parse_direction("hold 2.5", self.NAMES)["seconds"], 2.5)
        with self.assertRaises(SystemExit):
            director.parse_direction("kai juggles", self.NAMES)


class Phrases(unittest.TestCase):
    def test_cut_on_punctuation_and_long_runs(self):
        line = {"n": 1, "speaker": "NARRATOR", "actor": None, "start": 0.0, "end": 4.0,
                "words": words("In my world, every slug picks its owner and nobody ever argues with it.", 0.0)}
        ph = director.phrases([line], 5.0)
        self.assertEqual(ph[0]["text"], "In my world,")
        self.assertTrue(all(p["words"][-1]["end"] - p["words"][0]["start"] <= director.PHRASE_MAX + 0.31 for p in ph))
        self.assertEqual(ph[0]["start"], 0.0)
        self.assertEqual(ph[-1]["end"], 5.0)


class EndToEnd(unittest.TestCase):
    def test_tiny_script_gives_a_valid_spec(self):
        lines = [
            {"n": 1, "speaker": "NARRATOR", "actor": None, "text": "In my world, laughing at a slug costs you.",
             "start": 0.0, "end": 2.4, "words": words("In my world, laughing at a slug costs you.", 0.0)},
            {"n": 2, "speaker": "RAF", "actor": "raf", "text": "Seven damage? Cute.",
             "start": 2.7, "end": 3.6, "words": words("Seven damage? Cute.", 2.7)},
            {"n": 3, "speaker": "NARRATOR", "actor": None, "text": "So Kai answered.",
             "start": 3.9, "end": 4.8, "words": words("So Kai answered.", 3.9)},
            {"n": 4, "speaker": "NARRATOR", "actor": None, "text": "Nobody laughs now.",
             "start": 7.0, "end": 8.0, "words": words("Nobody laughs now.", 7.0)},
        ]
        script = "\n".join([
            "#@ location: plaza", "#@ me: kai", "#@ cast: raf", "#@ crowd: ring",
            "NARRATOR (playful): In my world, laughing at a slug costs you.",
            "#> raf laughs",
            "RAF (mocking): Seven damage? Cute.",
            "NARRATOR (dry): So Kai answered.",
            "[beat 2.0]",
            "#> @L3.end+0.15 kai shoots Floppy at raf",
            "#> crowd gasps",
            "NARRATOR (deadpan): Nobody laughs now.",
        ])
        with tempfile.TemporaryDirectory() as d:
            s = Path(d) / "tiny.txt"
            s.write_text(script, encoding="utf-8")
            m = Path(d) / "dialogue.json"
            m.write_text(json.dumps({"id": "tiny", "duration": 8.0, "lines": lines}), encoding="utf-8")
            spec, warnings = director.direct(s, m, "tiny_test")
        self.assertEqual(warnings, [])
        self.assertEqual(spec["actors"]["kai"]["face"], "raf")
        self.assertTrue(all(sh.get("solid_extras") for sh in spec["shots"]))
        self.assertTrue(any(b.get("action") == "shoot" and b.get("slug") == "Floppy" for b in spec["timeline"]))
        self.assertNotIn("knockback", next(b for b in spec["timeline"] if b.get("action") == "shoot"))  # never for Floppy
        spec["dialogue"] = None  # validate the staging, shots and beats without the manifest file
        spec.pop("dialogue")
        self.assertEqual(scene.validate(json.loads(json.dumps(spec))), [])


if __name__ == "__main__":
    unittest.main()
