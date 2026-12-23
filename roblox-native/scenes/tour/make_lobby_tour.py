"""Build scenes/tour/lobby_tour.json from the voiced tour (out/dialogue/lobby-tour/dialogue.json).

  python roblox-native/scenes/tour/make_lobby_tour.py

Each line opens its shot 0.6 s before it is spoken. v4 (owner, 2026-12-01):
- a drone flight from the opening wide: a full orbit around the Maelstrom over the whole lobby, then a spiral up to
  the centre that tilts into the Sky Well as the Sky Well line is spoken ("almost like you're a drone");
- the portals in one path from Training to Veylume, high behind the pylons, ending on Veylume ("it doesn't go fully
  to the right");
- the grove lineup kept, with slugs hopping about behind it ("have slugs in the background hopping").
Clearances were probed in a playtest: the orbit at height 105 and radius 138 is clear all the way round; the inner
pylons top out at y 35.6 and the outer ones at 44.
"""
import json
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SCENE = Path(__file__).with_name("lobby_tour.json")
LEAD = 0.6      # a shot opens this long before its line
TAIL = 4.7      # the last shot holds this long after the last line

spec = json.loads(SCENE.read_text(encoding="utf-8"))
dialogue = json.loads((ROOT / "out" / "dialogue" / "lobby-tour" / "dialogue.json").read_text(encoding="utf-8"))
lines = dialogue["lines"]
start = [ln["start"] for ln in lines]


def word(n, text):
    """When line n (1-based) says `text`."""
    return next(w["start"] for w in lines[n - 1]["words"] if w["text"].strip(".,?!").lower() == text.lower())


marks = spec["marks"]
for name in [k for k in marks if k.startswith(("drone_", "portal_", "bg_"))]:
    del marks[name]


def mark(name, x, y, z):
    marks[name] = [round(x, 2), round(y, 2), round(z, 2), 0]
    return name


def path(prefix, ways):
    out = []
    for i, (t, pos, look, fov) in enumerate(ways):
        out.append({"at": round(t, 3), "pos": mark(f"{prefix}_p{i}", *pos), "look": mark(f"{prefix}_l{i}", *look),
                    "fov": fov})
    return out


# 1. Opening wide -> orbit -> up into the Sky Well, one continuous flight.
end1 = start[2] - LEAD
# v4 take 1 looked down at (0, 12, 0): the pit filled every frame and the rim mushrooms the bottom; aimed higher,
# the districts across the cavern pass behind the Maelstrom.
ORBIT_R, ORBIT_H, CENTRE = 132, 108, (0, 40, 0)
orbit_from, step = 5.5, 1.45
ways = [(0, (0, 150, 230), (0, 20, -60), 75), (orbit_from, (0, ORBIT_H + 6, 146), (0, 36, -6), 76)]
for k in range(1, 13):  # 180 -> 540 degrees: south, west (Slugworks), north (portals), east (grove), south
    a = math.radians(180 + 30 * k)
    ways.append((orbit_from + k * step, (math.sin(a) * ORBIT_R, ORBIT_H, -math.cos(a) * ORBIT_R), CENTRE, 78))
orbit_end = orbit_from + 12 * step
sky = word(2, "Sky")
ways += [
    # up into the Sky Well, but only about 60 degrees: straight up was a full frame of swirl with nothing around it
    (orbit_end + 2.4, (0, 114, 70), (0, 90, -40), 80),
    (sky - 0.1, (0, 120, 42), (0, 280, -62), 88),
    (end1, (0, 128, 34), (0, 292, -58), 86),
]
shots = [{"preset": "path", "path": path("drone", ways), "duration": round(end1, 3)}]

# 2-3. Maelstrom and the bridge, as in v3.
old = {s.get("from"): s for s in spec["shots"] if s.get("preset") == "glide"}
t = end1
for n, key in ((3, "mael_a"), (4, "bridge_a")):
    s = dict(old[key])
    s["duration"] = round(start[n] - LEAD - t, 3)
    shots.append(s)
    t += s["duration"]

# 4. The portals, one shot each, on their own lines: from in front, between the pylons and the portal, wide and
# pushing in. A single path behind the pylons flew right over one (take 1 at 50 s: a dark block filled the frame).
PORTALS = [  # (from, to, look, fov_from, fov_to)
    ((-59, 27, -110), (-62, 23, -122), (-62.6, 17, -152.6), 80, 66),
    ((-4, 31, -108), (2, 27, -121), (0, 22, -161), 82, 70),
    ((57, 27, -110), (62.6, 22, -125), (62.6, 17, -152.6), 80, 62),
]
for k, (a, b, look, f0, f1) in enumerate(PORTALS):
    n = 5 + k
    dur = start[n] - LEAD - t
    shots.append({"preset": "glide", "from": mark(f"portal_{k}_a", *a), "to": mark(f"portal_{k}_b", *b),
                  "look": mark(f"portal_{k}_l", *look), "fov_from": f0, "fov_to": f1, "duration": round(dur, 3)})
    t += dur

# 5-8. Slugworks, the grove, the far cavern, the end, as in v3.
for n, key in ((8, "gun_a"), (9, "grove_a"), (10, "far_a"), (None, "end_a")):
    s = dict(old[key])
    s["duration"] = round((start[n] - LEAD if n else lines[-1]["end"] + TAIL) - t, 3)
    shots.append(s)
    if key == "grove_a":
        grove = (t, t + s["duration"])
    t += s["duration"]
spec["shots"] = shots

# The lineup turns to the lens on "Wild slugs", from the middle out, smiles and hops.
turn = word(9, "Wild") - 0.03
timeline = []
for name, dt in (("floppy", 0), ("rammstone", 0.22), ("phosphoro", 0.27), ("inferno", 0.44), ("boondoc", 0.49)):
    a = f"line_{name}"
    timeline += [
        {"time": round(turn + dt, 3), "actor": a, "action": "face", "target": "lens", "duration": 0.45},
        {"time": round(turn + dt + 0.25, 3), "actor": a, "action": "express", "set": {"smile": 1}, "ease": 0.3},
        {"time": round(turn + dt + 0.35, 3), "actor": a, "action": "hop", "height": 0.4, "duration": 0.45},
    ]

# Slugs about the grove behind the lineup, each hopping between two clear spots (library/floors/hub_grove.json).
actors = {k: v for k, v in spec["actors"].items() if not k.startswith("bg_")}
# Close behind the row, inside the close-up's frame (take 1 put them out at the pond's far edge: tiny, in the dark).
BACK = [
    ("Inferno", (118, 9), (120, 11.5)), ("Phosphoro", (122, 12), (124, 9)), ("BoonDoc", (122, -1), (124.5, 1)),
    ("Rammstone", (117, 13), (119.5, 14.5)), ("Phosphoro", (124, -4), (126, -6)), ("Inferno", (123, 15), (121, 16)),
    ("BoonDoc", (130, 9), (131, 7)), ("Floppy", (128.5, 15), (130.5, 15)),
]
rng = random.Random(7)
for i, (species, a, b) in enumerate(BACK):
    name = f"bg_{species.lower()}_{i}"
    ma, mb = mark(f"bg_{i}_a", a[0], 0, a[1]), mark(f"bg_{i}_b", b[0], 0, b[1])
    yaw = rng.choice([200, 240, 270, 300, 330])
    marks[ma][3] = yaw
    actors[name] = {"kind": "slug", "species": species, "mark": ma}
    at, here = grove[0] + rng.uniform(0.2, 1.8), "a"
    while at < grove[1] - 1.2:
        if rng.random() < 0.7:
            here = "b" if here == "a" else "a"
            timeline.append({"time": round(at, 3), "actor": name, "action": "move_to", "gait": "hop",
                             "mark": mb if here == "b" else ma, "height": 0.45})
            at += rng.uniform(2.4, 3.6)
        else:
            timeline.append({"time": round(at, 3), "actor": name, "action": "hop", "height": 0.5, "duration": 0.45})
            at += rng.uniform(1.2, 2.0)
spec["actors"] = actors
spec["timeline"] = sorted(timeline, key=lambda b: b["time"])
spec["note"] = ("Scenic tour of the real lobby (owner, 2026-12-01). v4: a drone flight (orbit around the whole lobby, "
                "then up into the Sky Well), the portals in one path ending on Veylume, slugs hopping behind the grove "
                "lineup; built by make_lobby_tour.py from the voiced timings; filmed live (Scene.live). World coordinates.")
SCENE.write_text(json.dumps(spec, indent=1), encoding="utf-8")
total = sum(s["duration"] for s in shots)
print(f"{SCENE.name}: {len(shots)} shots, {total:.3f}s, {len(actors)} actors, {len(timeline)} beats; grove {grove[0]:.2f}-{grove[1]:.2f}, turn {turn:.2f}")
