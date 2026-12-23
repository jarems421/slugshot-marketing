"""Where the lobby's resident slugs live, read from the game's own layout (library/grove.json; ambient "residents" and
the director's grove scenes use it).

  python roblox-native/tools/grove.py           rewrite library/grove.json from ../slugshot (read only)
  python roblox-native/tools/grove.py --check   say what changed, write nothing (exit 1 when out of date)

Follows HubArt.server.luau: GROVE_SITES, GROVE_INFERNOS, GROVE_OTHERS (with the later per-slug additions) and any
*_HOMES overrides, placed at the grove_slugs.json sites. It stops if that code no longer looks the way it expects.
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
GAME = HERE.parent.parent / "slugshot"
OUT = HERE / "library" / "grove.json"
SHARED = "experiments/lobby/scale/shared"
HUB_ART = "experiments/lobby/hub/server/HubArt.server.luau"
SETTLE = "CFrame.new(home or GROVE * Vector3.new(site.x, site.y, site.z))"
GROVE_FRAME = "local GROVE = CFrame.new(layout.pond.radius, 0, 0) * CFrame.Angles(0, math.pi / 2, 0)"


def one(pattern, text, what):
    found = re.findall(pattern, text, re.S)
    if len(found) != 1:
        raise SystemExit(f"HubArt: expected {what} once, found {len(found)}; review grove.py against the game's new version")
    return found[0]


def residents(source, sites, radius):
    """[{species, at, yaw}] in world studs, from HubArt's source, the concept's sites and the pond's radius."""
    for line in (GROVE_FRAME, SETTLE):
        if line not in re.sub(r"\s+", " ", source):
            raise SystemExit(f"HubArt no longer places the grove with `{line}`; review grove.py")
    used = [int(n) for n in re.findall(r"\d+", one(r"local GROVE_SITES =\s*\{(.*?)\}", source, "GROVE_SITES"))]
    infernos = {int(n) for n in re.findall(r"\[(\d+)\] = true", one(r"local GROVE_INFERNOS = \{(.*?)\}", source, "GROVE_INFERNOS"))}
    others = {int(n): s for n, s in re.findall(r'\[(\d+)\] = "(\w+)"', one(r"local GROVE_OTHERS[^\n]*?= \{(.*?)\n\}", source, "GROVE_OTHERS"))}
    others |= {int(n): s for n, s in re.findall(r'GROVE_OTHERS\[(\d+)\] = "(\w+)"', source)}
    homes = {int(n): [float(v) for v in xyz.split(",")] for block in re.findall(r"local \w+_HOMES[^\n]*?=\s*\{(.*?)\}\n", source, re.S)
             for n, xyz in re.findall(r"\[(\d+)\] = Vector3\.new\(([^)]*)\)", block)}
    out = []
    for n in used:
        site = sites[n - 1]
        # GROVE turns the concept a quarter turn: its +Z points at the wall (+X), its +X at -Z.
        at = homes.get(n) or [radius + site["z"], site["y"], -site["x"]]
        yaw = (math.degrees(site["heading"]) + 180) % 360 - 180
        out.append({"species": others.get(n) or ("Inferno" if n in infernos else "Floppy"),
                    "at": [round(v, 2) for v in at], "yaw": round(yaw)})
    return out


def read_game(game=GAME):
    shared = game / SHARED
    return residents((game / HUB_ART).read_text(encoding="utf-8"),
                     json.loads((shared / "grove_slugs.json").read_text(encoding="utf-8")),
                     json.loads((shared / "layout.json").read_text(encoding="utf-8"))["pond"]["radius"])


def main():
    new = read_game()
    old = json.loads(OUT.read_text(encoding="utf-8"))
    known = json.loads((HERE / "library" / "library.json").read_text(encoding="utf-8"))["species"]
    strange = sorted({s["species"] for s in new} - set(known))
    if strange:
        raise SystemExit(f"the grove has slugs the species registry doesn't know: {strange}; add them to library.json first")
    order = lambda slugs: sorted(slugs, key=lambda s: (s["species"], s["at"]))
    same = order(old["slugs"]) == order(new)
    print(f"grove.json {'matches' if same else 'differs from'} the game: {len(old['slugs'])} saved, {len(new)} in the game")
    if "--check" in sys.argv:
        return 0 if same else 1
    if not same:
        lines = ",\n".join("  " + json.dumps(s) for s in new)
        OUT.write_text('{"_about": ' + json.dumps("The lobby grove's resident slugs in world studs, written by tools/grove.py "
                       "from the game's HubArt. Don't edit by hand.") + ',\n "slugs": [\n' + lines + "\n ]}\n",
                       encoding="utf-8", newline="\n")
        print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
