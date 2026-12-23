"""Floor maps: where an extra can stand and walk without sinking into a crack (owner, 2026-11-27: people "sunken into
the ground", "spawning inside the cracks" on the spawn plaza, in most videos).

A map is a 0.5-stud height grid of a set's solid floor (CanCollide surfaces only, so glow, crystals and ink don't
count), read in a playtest with raycasts and saved in library/floors/<name>.json. Each cell is one character:
chr(48 + round((y + 4) * 8)) (heights -4..4.75 at 1/8 stud), "!" where there is no floor. Rows run +z, columns +x, from
`origin` (world x, z).

A spot is standable when the floor around it (radius 1.25 studs) has no step bigger than STEP between neighbouring
cells: gentle slopes pass, crack walls, pits, ledges and holes fail. A path is walkable when every half stud of it is
standable.

  python roblox-native/tools/floormap.py show hub_plaza      a text picture of the standable cells
  python roblox-native/tools/floormap.py import SURVEY.json  save the maps a playtest read (`ss roblox survey` says how)

Each map records which game build it was read from. `scene.py validate` says when the place has moved on since.
"""
import json
import math
import sys
from datetime import date
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FLOORS = ROOT / "library" / "floors"
PROVENANCE = ROOT / "studio" / "provenance.json"
ABOUT = ("Solid-floor heights (CanCollide only), read by Scene.survey in a playtest of SlugshotMarketing.rbxlx. World studs; "
         "rows +z from origin z, columns +x from origin x; cell = chr(48 + round((y + 4) * 8)), '!' = no floor. "
         "tools/floormap.py reads it.")
SURVEY_HELP = """Re-reading the lobby's floors (needs Studio on the marketing place, in a playtest, client side):
  1. run   return require(game.ReplicatedStorage.SlugshotMarketing.Scene).survey()
     and save the JSON it returns as data/local/survey.json (ignored by git)
  2. ss roblox survey data/local/survey.json
  3. ss roblox validate"""
STEP = 0.3        # studs between neighbouring cells (0.5 apart) that still counts as walkable floor
RADIUS = 1.25     # studs of clear floor needed around a standing spot


def decode_rle(text):
    """'P{18}RT' -> 'P' * 18 + 'RT'; rows separated by '|' (how the playtest hands the scan over)."""
    rows = []
    for line in text.split("|"):
        out, i = [], 0
        while i < len(line):
            c = line[i]
            if i + 1 < len(line) and line[i + 1] == "{":
                j = line.index("}", i)
                out.append(c * int(line[i + 2:j]))
                i = j + 1
            else:
                out.append(c)
                i += 1
        rows.append("".join(out))
    return rows


class Floor:
    def __init__(self, data):
        self.name = data["name"]
        self.source = data.get("source_sha256")
        self.x0, self.z0 = data["origin"]
        self.step = data["step"]
        self.rows = data["rows"]
        self.w = max(len(r) for r in self.rows)
        self.h = len(self.rows)

    def covers(self, x, z):
        return self.x0 <= x <= self.x0 + (self.w - 1) * self.step and self.z0 <= z <= self.z0 + (self.h - 1) * self.step

    def height(self, i, j):
        if not (0 <= j < self.h and 0 <= i < len(self.rows[j])):
            return None
        c = self.rows[j][i]
        return None if c == "!" else (ord(c) - 48) / 8 - 4

    @lru_cache(maxsize=200000)
    def standable_cell(self, i, j):
        r = int(math.ceil(RADIUS / self.step))
        for dj in range(-r, r + 1):
            for di in range(-r, r + 1):
                if di * di + dj * dj > r * r:
                    continue
                h = self.height(i + di, j + dj)
                if h is None:
                    return False
                for ni, nj in ((i + di + 1, j + dj), (i + di, j + dj + 1)):
                    if (ni - i) ** 2 + (nj - j) ** 2 > r * r:
                        continue
                    n = self.height(ni, nj)
                    if n is None or abs(n - h) > STEP:
                        return False
        return True

    def standable(self, x, z):
        return self.standable_cell(round((x - self.x0) / self.step), round((z - self.z0) / self.step))

    def walkable(self, a, b):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / self.step))
        return all(self.standable(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n) for k in range(n + 1))


@lru_cache(maxsize=None)
def all_floors():
    return [Floor(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(FLOORS.glob("*.json"))]


def floor_at(x, z):
    """The saved floor map covering world (x, z), or None (no map: nothing is checked there)."""
    return next((f for f in all_floors() if f.covers(x, z)), None)


def standable(x, z):
    f = floor_at(x, z)
    return True if f is None else f.standable(x, z)


def walkable(a, b):
    f = floor_at(*a) or floor_at(*b)
    return True if f is None else f.walkable(a, b)


def outdated(floors=None, built_from=None):
    """Names of the maps read from a different game build than the marketing place was made from."""
    if built_from is None:
        built_from = json.loads(PROVENANCE.read_text(encoding="utf-8")).get("source_sha256") if PROVENANCE.exists() else None
    return [f.name for f in (all_floors() if floors is None else floors) if built_from and f.source != built_from]


def import_survey(path, folder=FLOORS):
    """Saves a Scene.survey result as floor maps. Refuses a half-built lobby or an area that is mostly holes."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not data.get("hub_built"):
        raise SystemExit("the survey was taken before the lobby finished building; run it again")
    source = data.get("source") or {}
    maps = []
    for f in data["floors"]:
        rows = decode_rle(f["rle"])
        if len({len(r) for r in rows}) != 1:
            raise SystemExit(f"{f['name']}: the rows have different lengths, so the survey was cut short; run it again")
        holes = sum(r.count("!") for r in rows) / sum(map(len, rows))
        if holes > 0.6:
            raise SystemExit(f"{f['name']}: {holes:.0%} of it has no floor; the area has probably moved, check Survey.AREAS")
        maps.append({"name": f["name"], "origin": f["origin"], "step": f["step"], "about": ABOUT, "read_on": date.today().isoformat(),
                     "source_sha256": source.get("source_sha256"), "game_commit": source.get("game_commit"), "rows": rows})
    for m in maps:
        (Path(folder) / f"{m['name']}.json").write_text(json.dumps(m, indent=1), encoding="utf-8", newline="\n")
        print(f"{m['name']}: {len(m['rows'])} rows saved")
    missing = sorted(n for n, there in data.get("species", {}).items() if not there)
    if missing:
        print(f"no model loaded in the place for: {', '.join(missing)}")
    if data.get("grove"):
        saved = json.loads((ROOT / "library" / "grove.json").read_text(encoding="utf-8"))["slugs"]
        near = lambda a, b: a["species"] == b["species"] and math.dist(a["at"], b["at"]) < 0.6
        lost = [s for s in data["grove"] if not any(near(s, k) for k in saved)]
        print(f"grove: {len(data['grove'])} residents standing, {len(saved)} in grove.json" + (f"; not where we expect: {lost}" if lost else ", all where expected"))
    all_floors.cache_clear()


def show(name):
    f = next(f for f in all_floors() if f.name == name)
    for j in range(f.h - 1, -1, -2):
        print("".join("." if f.standable_cell(i, j) else ("~" if f.height(i, j) is None else "#") for i in range(0, f.w, 2)))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "show":
        show(sys.argv[2])
    elif len(sys.argv) > 2 and sys.argv[1] == "import":
        import_survey(sys.argv[2])
    elif len(sys.argv) > 1 and sys.argv[1] == "import":
        print(SURVEY_HELP)
    else:
        print(__doc__)
