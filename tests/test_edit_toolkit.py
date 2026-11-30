"""Edit toolkit (2026-11-30): toolkit integrity, beat phases, advisory checks, merging repeat sound runs.

  .venv\\Scripts\\python -m unittest tests.test_edit_toolkit
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import edit_toolkit as et  # noqa: E402

TK = et.load_toolkit()


class Toolkit(unittest.TestCase):
    def test_every_named_tool_exists_and_is_evidenced(self):
        ids = {t["id"] for t in TK["tools"]}
        self.assertEqual(len(ids), len(TK["tools"]), "duplicate tool ids")
        for fmt, prof in TK["formats"].items():
            for tid in prof["picture_tools"] + prof["sound_tools"]:
                self.assertIn(tid, ids, f"{fmt} names unknown tool {tid}")
        for t in TK["tools"]:
            self.assertTrue(set(t["phases"]) <= set(TK["phases"]), t["id"])
            self.assertTrue(t["evidence"], t["id"])
            for e in t["evidence"]:
                self.assertIn(e["strength"], {"A", "B", "C", "D", "S", "O"}, t["id"])
                self.assertIn(e.get("confidence", "high"), {"high", "medium", "low"}, t["id"])
            for f in t.get("formats", []):
                self.assertIn(f, TK["formats"], t["id"])

    def test_sound_counts_stay_low_confidence(self):
        # edit-study §7: Gemini sound counts vary 20-50% between runs
        for prof in TK["formats"].values():
            for k, v in prof["observed"].items():
                if k.startswith(("sfx", "first_sfx")):
                    self.assertEqual(v["confidence"], "low", k)

    def test_story_time_offers_no_meme_tools(self):
        ids = {t["id"] for t in et.tools_for(TK, "story_time")}
        self.assertNotIn("meme_reaction", ids)
        self.assertNotIn("sfx_meme_joke", ids)
        self.assertIn("hold_payoff", ids)


class Phases(unittest.TestCase):
    SCRIPT = "\n".join([
        "# a comment",
        "NARRATOR (hook): In my world, your mum picks your slug.",
        "NARRATOR: So Kai always gets Floppy.",
        "NARRATOR: Floppy is slow.",
        "NARRATOR: Everyone laughs at him.",
        "[beat 0.4]",
        "RAF (deadpan): Too easy.",
        "NARRATOR: But Kai practised every night.",
        "NARRATOR: He learned the angle.",
        "NARRATOR: He stopped missing.",
        "NARRATOR (shouting, delighted): Now nobody laughs.",
        "FLOPPY: Mm. Welcome.",
    ])

    def beats(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.txt"
            p.write_text(self.SCRIPT, encoding="utf-8")
            return et.guess_phases(et.read_beats(p))

    def test_reads_speakers_pauses_and_skips_comments(self):
        b = self.beats()
        self.assertEqual(len(b), 10)
        self.assertEqual(b[4]["speaker"], "Raf")
        self.assertEqual(b[4]["pause_before"], 0.4)

    def test_first_guess_of_phases(self):
        ph = [x["phase"] for x in self.beats()]
        self.assertEqual(ph[0], "hook")
        self.assertEqual(ph[-1], "ending")
        self.assertEqual(ph[5], "turn")
        self.assertEqual(ph[4], "punchline")
        self.assertEqual(ph[8], "payoff")

    def test_plan_lists_candidates_and_questions(self):
        md = et.plan_markdown(self.beats(), "story_time", TK, "s.txt")
        self.assertIn("| 1 | hook |", md)
        self.assertIn("stakes_hook", md)
        self.assertIn("ask:", md)
        table = md.split("## Beats")[1].split("## Tool questions")[0]
        self.assertNotIn("meme_reaction", table)
        self.assertIn("Avoid in this format: meme_reaction", md)


class Check(unittest.TestCase):
    def test_notes_are_advisory_and_evidenced(self):
        edit = {"format": "WORLD", "sfx": [{"src": "media/meme/soundboard/vine.wav", "at": 1}],
                "scenes": [{"kind": "video", "seconds": 20}, {"kind": "card", "text": "Follow!", "seconds": 6}]}
        notes = et.check_edit(edit, "story_time", TK)
        tools = {n["tool"] for n in notes}
        self.assertTrue({"music_bed", "short_cta", "sfx_meme_joke"} <= tools)
        self.assertTrue(all(n["evidence"] for n in notes))

    def test_clean_edit_has_no_notes(self):
        edit = {"format": "WORLD", "music": "assets/music/bed.wav", "emphasis": ["Floppy"],
                "scenes": [{"kind": "video", "seconds": 30}, {"kind": "video", "seconds": 20}]}
        self.assertEqual(et.check_edit(edit, "story_time", TK), [])


class Review(unittest.TestCase):
    def test_keeps_effects_heard_in_two_of_three_runs(self):
        runs = [{"sfx": [{"t": 1.0, "sound": "boom"}, {"t": 5.0, "sound": "pop"}]},
                {"sfx": [{"t": 1.3, "sound": "boom"}]},
                {"sfx": [{"t": 9.0, "sound": "ding"}, {"t": 0.8, "sound": "hit"}]}]
        kept = et.merge_sfx(runs)
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["heard_in_runs"], 3)
        self.assertAlmostEqual(kept[0]["t"], 1.03, places=2)

    def test_busy_story_and_memes_are_noted(self):
        pics = [{"t": i * 1.0, "type": "story_scene_new_angle"} for i in range(60)] + [{"t": 3, "type": "meme_image"}]
        s = et.review_summary({"pictures": pics, "music": {"present": True}}, [], 60, "story_time", TK)
        self.assertTrue(any("Busier" in n for n in s["notes"]))
        self.assertTrue(any("meme" in n for n in s["notes"]))


if __name__ == "__main__":
    unittest.main()
