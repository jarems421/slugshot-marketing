"""The Roblox production engine's offline parts: species registry, place builder, grove, floor maps, lens and picture checks."""
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "roblox-native" / "tools"), str(ROOT / "scripts")]

import ambient  # noqa: E402
import director  # noqa: E402
import floormap  # noqa: E402
import grove  # noqa: E402
import hero  # noqa: E402
import make_marketing_place as place  # noqa: E402
import qc  # noqa: E402
import scene  # noqa: E402
import take  # noqa: E402

LIBRARY = json.loads((ROOT / "roblox-native/library/library.json").read_text(encoding="utf-8"))


class Species(unittest.TestCase):
    def test_every_tool_knows_the_same_slugs(self):
        names = set(LIBRARY["species"])
        self.assertEqual(names, scene.SPECIES)
        self.assertEqual(names, set(ambient.SPECIES))
        self.assertEqual(names, set(director.SPECIES.values()))
        self.assertEqual(names, set(hero.GLOW))
        self.assertLessEqual(names, set(ambient.PERSONA))
        for known in LIBRARY["species"].values():
            self.assertTrue(known["model"])
            self.assertEqual(3, len(known["glow"]))

    def test_grove_residents_are_known_species(self):
        saved = json.loads((ROOT / "roblox-native/library/grove.json").read_text(encoding="utf-8"))["slugs"]
        self.assertLessEqual({s["species"] for s in saved}, set(LIBRARY["species"]))


def game_place():
    """The smallest place every patch fits: each edited module holds the lines the patches look for."""
    sources = {}
    for name, old, _, times in place.MODULE_EDITS:
        sources[name] = sources.get(name, "--!strict\n") + "".join(old + f"-- gap {i}\n" for i in range(times))
    for name in place.FILM_TIME_MODULES:
        sources[name] = "--!strict\nlocal t = os.clock()\n" + "".join(old for old, _ in place.FILM_TIME_EXTRA.get(name, []))
    sources["StoreA"] = sources["StoreB"] = place.CONNECT
    scripts = "".join(f'<Item><string name="Name">{n}</string><![CDATA[{s}]]></Item>\n' for n, s in sources.items())
    return scripts + "".join(f'<Item class="{s}" referent="r">' for s in ("ServerStorage", "ReplicatedStorage", "ServerScriptService"))


class PlaceBuilder(unittest.TestCase):
    def test_patches_isolate_and_put_modules_on_film_time(self):
        text, misfits = place.patch_game(game_place())
        self.assertEqual([], misfits)
        self.assertEqual(2, text.count('do return nil, "MarketingIsolated" end'))
        for name in place.FILM_TIME_MODULES:
            source = re.search(rf'"Name">{name}</string><!\[CDATA\[(.*?)\]\]>', text, re.S).group(1)
            self.assertTrue(source.startswith("--!strict\n" + place.FILM_TIME_HEADER))
            self.assertNotIn("os.clock()", source)

    def test_every_misfit_is_reported_at_once(self):
        broken = game_place().replace("flash(t)", "flash(now)").replace("distantGlint(camera, now)", "glint(now)")
        _, misfits = place.patch_game(broken)
        self.assertEqual(2, len(misfits))
        self.assertTrue(any(m.startswith("HubMotion") for m in misfits))
        self.assertTrue(any(m.startswith("HubDetail") for m in misfits))

    def test_a_patched_place_is_never_patched_again(self):
        text, _ = place.patch_game(game_place())
        self.assertTrue(place.patch_game(text)[1])

    def test_a_misfit_writes_nothing(self):
        with tempfile.TemporaryDirectory() as folder:
            studio, source = Path(folder) / "studio", Path(folder) / "game.rbxlx"
            studio.mkdir()
            source.write_text(game_place().replace("flash(t)", "flash(now)"), encoding="utf-8")
            kept, argv = place.STUDIO, sys.argv
            place.STUDIO, sys.argv = studio, ["build", "--source", str(source)]
            try:
                with self.assertRaises(SystemExit) as stop:
                    place.main()
            finally:
                place.STUDIO, sys.argv = kept, argv
            self.assertIn("nothing was written", str(stop.exception))
            self.assertEqual([], list(studio.iterdir()))


HUB_ART = """
local GROVE = CFrame.new(layout.pond.radius, 0, 0) * CFrame.Angles(0, math.pi / 2, 0)
local GROVE_SITES =
	{ 1, 2, 3, 4 }
local GROVE_INFERNOS = { [1] = true, [4] = true }
local GROVE_OTHERS: { [number]: string } = {
	[2] = "Tormato",
}
if ReplicatedStorage:FindFirstChild("ArachnetAsset") then
	GROVE_OTHERS[4] = "Arachnet"
end
local ARACHNET_HOMES: { [number]: Vector3 } =
	{ [4] = Vector3.new(141, 2.2, -44) }
			CFrame.new(home or GROVE * Vector3.new(site.x, site.y, site.z))
"""


class Grove(unittest.TestCase):
    SITES = [{"x": -10, "y": 1, "z": 5, "heading": 0}, {"x": 4, "y": 0.5, "z": -3, "heading": 3.5},
             {"x": 0, "y": 0, "z": 0, "heading": 0}, {"x": 1, "y": 1, "z": 1, "heading": 0}]

    def test_reads_species_positions_and_moved_homes(self):
        got = grove.residents(HUB_ART, self.SITES, 100)
        self.assertEqual(["Inferno", "Tormato", "Floppy", "Arachnet"], [s["species"] for s in got])
        self.assertEqual([105, 1, 10], got[0]["at"])
        self.assertEqual(-159, got[1]["yaw"])
        self.assertEqual([141, 2.2, -44], got[3]["at"])

    def test_stops_when_the_game_places_them_another_way(self):
        with self.assertRaises(SystemExit):
            grove.residents(HUB_ART.replace("GROVE * Vector3", "OTHER * Vector3"), self.SITES, 100)


class FloorMaps(unittest.TestCase):
    def survey(self, folder, **changes):
        data = {"hub_built": True, "source": {"source_sha256": "new", "game_commit": "abc"}, "species": {"Floppy": True, "Arachnet": False},
                "floors": [{"name": "hub_test", "origin": [0, 0], "step": 0.5, "rle": "P{20}|" * 19 + "P{20}"}], "grove": []} | changes
        path = Path(folder) / "survey.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    def test_import_saves_the_map_and_names_missing_models(self):
        with tempfile.TemporaryDirectory() as folder:
            said = StringIO()
            with redirect_stdout(said):
                floormap.import_survey(self.survey(folder), folder)
            saved = json.loads((Path(folder) / "hub_test.json").read_text(encoding="utf-8"))
            self.assertIn("Arachnet", said.getvalue())
        floor = floormap.Floor(saved)
        self.assertTrue(floor.standable(5, 5))
        self.assertEqual([], floormap.outdated([floor], "new"))
        self.assertEqual(["hub_test"], floormap.outdated([floor], "newer"))

    def test_bad_surveys_are_refused(self):
        bad = [{"hub_built": False}, {"floors": [{"name": "a", "origin": [0, 0], "step": 0.5, "rle": "P{20}|P{4}"}]},
               {"floors": [{"name": "a", "origin": [0, 0], "step": 0.5, "rle": "!{20}|!{20}"}]}]
        with tempfile.TemporaryDirectory() as folder:
            for change in bad:
                with self.assertRaises(SystemExit):
                    floormap.import_survey(self.survey(folder, **change), folder)
            self.assertEqual(["survey.json"], [p.name for p in Path(folder).iterdir()])


class PictureChecks(unittest.TestCase):
    def test_a_covered_lens_is_found_and_darkness_is_not(self):
        frames = np.random.default_rng(1).integers(40, 200, (50, 96, 54), dtype=np.uint8)
        self.assertEqual([], qc.empty_moments(frames))
        covered = frames.copy()
        covered[20:25, :, :36] = 110  # a sleeve over two thirds of the picture for a second
        self.assertEqual([(4.0, 5.0)], qc.empty_moments(covered))
        dark = frames.copy()
        dark[20:25] = 3
        self.assertEqual([], qc.empty_moments(dark))
        card = covered.copy()
        card[40:] = 110  # a plain end card: the sleeve is still reported, the card isn't
        self.assertEqual([(4.0, 5.0)], qc.empty_moments(card))

    def test_takes_report_lens_cover_but_not_a_flicker(self):
        lines = take.covered({"covered": [{"shot": 4, "from": 11.5, "until": 12.4, "share": 0.6},
                                          {"shot": 5, "from": 14.0, "until": 14.0, "share": 0.3}]})
        self.assertEqual(1, len(lines))
        self.assertIn("shot 4", lines[0])
        self.assertEqual([], take.covered({}))


if __name__ == "__main__":
    unittest.main()
