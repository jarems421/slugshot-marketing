"""Hero slug shots: every slug shot in a scene gets the same proven sequence (owner, 2026-11-30: "any scene involving
shooting a slug ... should be the star of the scene, but it's always just underwhelming and messy"; it "needs to be
consistently good").

A `shoot` beat with a `slug` becomes, around its launch time T and hit time T + flight:

  1. aim     hero_aim from T - 0.9: in front of the shooter, a third of the way toward the open side, their face
             and the blaster aimed just past the lens (an aim beat is added if the script has none), cut just after
             the slug leaves the muzzle;
  2. follow  hero_follow, one unbroken camera to the end: beside the slug on the lane's open side, swinging from
             ahead of it (its face, the twirl, the transformation) to just behind side-on while closing in and zooming;
             tight on the contact; then pulling back to frame the knockback and turning to the victim;

with the take's speed on a curve (speed_curve): slowing as the slug leaves the muzzle, slower still into the
contact, all but stopped for its first moment, then straight back to full speed for the knockback (owner,
2026-11-30). A flash and a camera shake mark the contact (lighter for Floppy's 7 damage). The hit lands on the
victim's body surface (`stop`), never inside it. The script's own shots are trimmed around the window.
Ambient extras are kept off the lane and the camera lines (`clear_lanes`, before ambient expands), and the hero
cameras never film from inside one: anyone at a lens or in the way steps out of that shot (runtime `solid_extras`).

Beat options:
  "hero": false      opt out, with "why" (e.g. a fast montage of misses); a whole spec opts out with "hero_shots": false
  "flight": s        seconds from launch to hit (default from the lane length: about 30 studs/s, Floppy 20)
  "victim": actor    who gets hit: a flinch on contact
  "knockback": mark  (or {"mark", "duration", "arc", "tumble"}) the victim is thrown there on contact; never for Floppy
  "side": 1 | -1     force the camera side (default: the side with open floor)
  "hold": s          how long the camera holds after the hit (default 1.3)
  "slowmo": mode     "ramp" (default), "full" (stays slow through the knockback) or "none" (real speed throughout)
  "stop": studs      how far short of the target point a hit on a person lands (default from the slug, with a victim)
  "mood": name       the flying slug's face in the close ride: nervous, scared, determined, smug, sleepy, happy
                     (Floppy only: the other flying forms have no face rig; Actors.MOODS)
  "wisps": false     no wind streaks round the flying slug (on by default, every slug shot)
  "impact_sound": x  the one sound at contact: "hit", "big", "floppy", "none" or a file path (default: Floppy's splat
                     for Floppy, the big hit for Shove Punch, the punch for any other hit); see hit_sfx
  "ability": "shove_punch"   Rammstone's armed shot: the game's own act (rear up, coil, a lunging hook that stops dead
                     in the target and drives through, the meteor fist's clap), the wind-up and hook slowed further

Slow motion lengthens the video by inserting silence, so the shot needs a pause in the narration from launch to just
after the hit: put a [beat] in the script there. Runtime: runtime/Scene/Cameras.luau (hero_aim, hero_follow),
Shots.luau (flight, stop, wisps, moods, Shove Punch), init.luau (speed curves, crowd cheating).
"""
import copy
import json
import math
from pathlib import Path

AIM_LEAD = 0.9  # the aim shot starts this long before launch
CUT_TO_RIDE = 0.07  # after launch: the slug is seen leaving the muzzle first
HOLD = 1.3
# The whole flight is in slow motion now, so flights are short in scene time (owner, 2026-11-30)
CRUISE = {"Floppy": 20.0}  # staged studs/s; others 30
FLIGHT = {"Floppy": (0.7, 1.1)}  # clamp; others (0.55, 0.85)
ABILITIES = {"shove_punch": "Rammstone"}
PUNCH_FLIGHT = 0.95  # the hook winds up 0.375 s before contact (RammstoneMotion HIT), inside the flight
SLOWMO = ("ramp", "full", "none")
# Body surface: a person's torso is about a stud deep, and Floppy flies as himself (the forms' noses are placed on the
# hit point by the game's Transformation.contact).
# The one sound a hero shot gets, at contact (owner, 2026-11-30: sound effects only for moments viewers would miss;
# nothing for the launch, flight, transformation or slowdown, which the music carries). Owner's picks from the Mixkit
# kit (assets/LICENSES.csv); the big hit is chosen per character per video with `impact_sound`.
IMPACT_SOUNDS = {"floppy": "assets/sfx/hits/floppy_splat.wav", "hit": "assets/sfx/hits/hit_punch.wav",
                 "big": "assets/sfx/hits/hit_big.wav"}
IMPACT_DB = {"floppy": -4, "hit": -4, "big": -2}
STOP = {"Floppy": 1.2}  # studs short of the victim's chest point; others 0.6


def speed_curve(mode, T, hit, punch):
    """The take's speed round a hero shot as {t, rate} points (owner, 2026-11-30): it slows as the slug leaves the
    muzzle and through the transformation while the camera closes in, all but stops for the first moment of contact,
    then snaps back to full speed for the knockback. "full" stays slow through the knockback; "none" never slows."""
    if mode == "none":
        return None
    start = [[T - 0.03, 1.0], [T + 0.06, 0.35]]
    if punch:  # the wind-up and the hook itself slow further
        approach = [[hit - 0.42, 0.3], [hit - 0.36, 0.2], [hit - 0.03, 0.16]]
    else:
        approach = [[hit - 0.12, 0.28], [hit - 0.025, 0.1]]
    if mode == "full":
        end = [[hit + 0.02, 0.07], [hit + 0.12, 0.3], [hit + 0.9, 0.3], [hit + 1.1, 1.0]]
    else:
        end = [[hit + 0.025, 0.06], [hit + 0.11, 1.0]]
    return [[round(t, 3), r] for t, r in start + approach + end]
MOODS = {"nervous", "scared", "determined", "smug", "sleepy", "happy"}  # runtime/Scene/Actors.luau MOODS
GLOW = {name: look["glow"] for name, look in json.loads(
    (Path(__file__).resolve().parent.parent / "library" / "library.json").read_text(encoding="utf-8"))["species"].items()}


def wanted(spec, beat):
    return (beat.get("action") == "shoot" and beat.get("slug") and spec.get("hero_shots", True) is not False
            and beat.get("hero", True) is not False)


def _pos(spec, name, t, beats):
    """Where an actor stands (feet) or a mark is at scene time t, in spec coordinates: the last move_to before t."""
    marks, actors = spec.get("marks", {}), spec.get("actors", {})
    if name not in actors:
        return marks.get(name)
    at = actors[name].get("mark")
    for b in sorted((b for b in beats if b.get("actor") == name and b.get("action") == "move_to"
                     and isinstance(b.get("time"), (int, float))), key=lambda b: b["time"]):
        if b["time"] <= t:
            at = b.get("mark", at)
    return marks.get(at)


def _geometry(spec, beat):
    """Muzzle (approximate), target point and lane length for a shoot beat at its resolved time."""
    beats = spec.get("timeline", [])
    a = _pos(spec, beat["actor"], beat["time"], beats)
    b = _pos(spec, beat["target"], beat["time"], beats)
    if not a or not b:
        return None
    muzzle = (a[0], (a[1] if len(a) > 1 else 0) + 3.3, a[2])
    to = list(b[:3])
    if beat["target"] in spec.get("actors", {}):
        to[1] = (to[1] or 0) + 3.0  # an actor target: chest height
    d = math.dist((muzzle[0], muzzle[2]), (to[0], to[2]))
    return muzzle, tuple(to), d


def _flight(beat, length):
    lo, hi = FLIGHT.get(beat["slug"], (0.6, 1.3))
    return round(min(max(length / CRUISE.get(beat["slug"], 30.0), lo), hi), 3)


def _numbered(spec):
    """(beat, k): each shooter's slug shots counted in time order, as the runtime's `shot: N` counts them."""
    out, count = [], {}
    shots = [b for b in spec.get("timeline", []) if b.get("action") == "shoot" and b.get("slug")
             and isinstance(b.get("time"), (int, float))]
    for b in sorted(shots, key=lambda b: b["time"]):
        count[b["actor"]] = count.get(b["actor"], 0) + 1
        out.append((b, count[b["actor"]]))
    return out


def _points(p, q, step=2.0):
    n = max(1, int(math.dist(p, q) / step))
    return [[round(p[0] + (q[0] - p[0]) * i / n, 2), round(p[1] + (q[1] - p[1]) * i / n, 2)] for i in range(n + 1)]


def clear_lanes(spec, resolve):
    """Before ambient expands: keep extras off each hero shot's firing lane and the lines from the hit and from behind
    the shooter to where the cameras can stand (both sides; the runtime picks one). `resolve(copy)` resolves the
    copy's line anchors so beats have times."""
    if "ambient" not in spec or not any(wanted(spec, b) for b in spec.get("timeline", [])):
        return
    probe = copy.deepcopy(spec)
    resolve(probe)
    avoid = spec["ambient"].setdefault("avoid", [])
    for beat, _ in _numbered(probe):
        if not wanted(probe, beat):
            continue
        g = _geometry(probe, beat)
        if not g:
            continue
        muzzle, to, d = g
        m, t = (muzzle[0], muzzle[2]), (to[0], to[2])
        if d < 1e-3:
            continue
        way = ((t[0] - m[0]) / d, (t[1] - m[1]) / d)
        right = (-way[1], way[0])
        avoid += _points(m, t)
        knock = beat.get("knockback")
        land = probe.get("marks", {}).get(knock.get("mark") if isinstance(knock, dict) else knock)
        if land:  # where the victim is thrown
            avoid += _points(t, (land[0], land[2]))
        size = (20 if beat.get("ability") else 18) if knock else 12
        dist = size / (2 * math.tan(math.radians(23)))

        for k in (1, -1):
            # the lines from the hit and the shooter to where the cameras stand; anyone else near a lens during a hero
            # shot is moved out of that shot by the runtime (init.luau clearExtras)
            cam = (t[0] + right[0] * k * dist * 0.93 - way[0] * dist * 0.37, t[1] + right[1] * k * dist * 0.93 - way[1] * dist * 0.37)
            avoid += _points(t, cam)
            # the aim shot, in front of the shooter a third of the way toward the side (Cameras hero_aim)
            avoid += _points(m, (m[0] + way[0] * 8.1 + right[0] * k * 4.6, m[1] + way[1] * 8.1 + right[1] * k * 4.6))


def _camera_spots(muzzle, to, k, far, near, after):
    """Where the hero cameras stand on side k (1 the slug's right, -1 its left), in spec x/z: the aim shot, the follow
    camera along the flight and its pull-back, as Cameras.luau hero_aim and hero_follow place them, each with the point
    it looks at."""
    m, t = (muzzle[0], muzzle[2]), (to[0], to[2])
    d = math.dist(m, t) or 1.0
    way = ((t[0] - m[0]) / d, (t[1] - m[1]) / d)
    right = (-way[1] * k, way[0] * k)
    out = []
    a = math.radians(33)
    out.append(((m[0] + (way[0] * math.cos(a) + right[0] * math.sin(a)) * 8.5,
                 m[1] + (way[1] * math.cos(a) + right[1] * math.sin(a)) * 8.5), m))
    for i in range(9):
        u = i / 8
        ang = math.radians(45 - 60 * u)
        fov = math.radians(50 - 10 * u)
        dist = (far + (near - far) * u) / (2 * math.tan(fov / 2))
        p = (m[0] + (t[0] - m[0]) * u, m[1] + (t[1] - m[1]) * u)
        out.append(((p[0] + (right[0] * math.cos(ang) + way[0] * math.sin(ang)) * dist,
                     p[1] + (right[1] * math.cos(ang) + way[1] * math.sin(ang)) * dist), p))
    swing = math.radians(22)
    dist = after / (2 * math.tan(math.radians(23)))
    out.append(((t[0] + (right[0] * math.cos(swing) - way[0] * math.sin(swing)) * dist,
                 t[1] + (right[1] * math.cos(swing) - way[1] * math.sin(swing)) * dist), t))
    return out


def _blocked(spots, others):
    """How many cast members stand in a camera's view (within 2.5 studs of the line from a camera to what it looks at,
    or 3 studs of the lens)."""
    n = 0
    for pos in others:
        q = (pos[0], pos[2])
        for cam, aim in spots:
            sx, sz = aim[0] - cam[0], aim[1] - cam[1]
            ln = sx * sx + sz * sz or 1e-6
            u = max(0.0, min(1.0, ((q[0] - cam[0]) * sx + (q[1] - cam[1]) * sz) / ln))
            if math.dist(q, (cam[0] + sx * u, cam[1] + sz * u)) < (3.0 if u < 0.15 else 2.5):
                n += 1
                break
    return n


def _slowmo_errors(beat, a, b, words):
    spoken = [w["text"].strip() for w in words if w["startMs"] / 1000 < b and w["endMs"] / 1000 > a]
    if not spoken:
        return []
    return [f"hero shot at {beat['time']:.2f}s ({beat['actor']} fires {beat['slug']}): its slow motion needs silence from "
            f"{a:.2f}s to {b:.2f}s, but the voice says {spoken}. Add a [beat] in the script where the shot lands, move the "
            f"shot, or mark it \"hero\": false with a \"why\""]


def expand(spec, words):
    """After anchors resolve: build each hero shot's cameras, slow motion, fx and beats. Returns error strings."""
    errs = []
    shots = spec.get("shots", [])
    timeline = spec.setdefault("timeline", [])
    plans = []
    for beat, k in _numbered(spec):
        if beat.get("action") == "shoot" and beat.get("hero") is False and not beat.get("why"):
            errs.append(f"shoot at {beat['time']:.2f}s: \"hero\": false needs a \"why\" (every slug shot is a hero shot "
                        "unless there's a reason)")
        if not wanted(spec, beat):
            continue
        g = _geometry(spec, beat)
        if not g:
            errs.append(f"hero shot at {beat['time']:.2f}s: can't place {beat['actor']} or {beat.get('target')}")
            continue
        species, T = beat["slug"], beat["time"]
        flight = float(beat.get("flight") or _flight(beat, g[2]))
        ability = beat.get("ability")
        if ability and ABILITIES.get(ability) != species:
            errs.append(f"hero shot at {T:.2f}s: ability {ability!r} isn't {species}'s (built: {ABILITIES})")
        if ability:
            flight = max(flight, PUNCH_FLIGHT)  # room for the wind-up after the transformation
        beat["flight"] = flight
        if beat.get("slowmo", "ramp") not in SLOWMO:
            errs.append(f"hero shot at {T:.2f}s: slowmo is one of {SLOWMO}")
        if beat.get("victim") and "stop" not in beat:
            beat["stop"] = STOP.get(species, 0.6)
        if species != "Floppy" and "arc" not in beat:
            # a transformed form arrives level: the default lob (6% of the lane) had it nose-diving into the hit, a
            # "dip" before it reared (owner, 2026-11-30, Burpy); Floppy keeps his lob
            beat["arc"] = round(0.015 * g[2], 3)
        beat.pop("speed", None)  # the flight time sets the speed
        mood = beat.get("mood")
        if mood and mood not in MOODS:
            errs.append(f"hero shot at {T:.2f}s: mood {mood!r} is one of {sorted(MOODS)}")
        elif mood and species != "Floppy":
            errs.append(f"hero shot at {T:.2f}s: only Floppy's flying model has a face rig for a mood; {species}'s "
                        "transformed form has none (its face needs bones in the game model first)")
        knock = beat.get("knockback")
        if knock and species == "Floppy":
            errs.append(f"hero shot at {T:.2f}s: Floppy has no knockback (docs/game-truth.md); the victim can flinch or "
                        "fall over by themselves")
        if (knock or beat.get("victim")) and beat.get("victim") not in spec.get("actors", {}):
            errs.append(f"hero shot at {T:.2f}s: victim {beat.get('victim')!r} is not an actor in this scene")
        hit = T + flight
        plans.append({"beat": beat, "k": k, "T": T, "hit": hit, "a": T - AIM_LEAD, "b": hit + float(beat.get("hold", HOLD)),
                      "g": g})
    plans.sort(key=lambda p: p["T"])
    for p, q in zip(plans, plans[1:]):
        if q["a"] < p["b"]:
            errs.append(f"hero shots at {p['T']:.2f}s and {q['T']:.2f}s overlap (each needs {AIM_LEAD}s before launch and "
                        f"{HOLD}s after the hit); space them out or mark one \"hero\": false with a \"why\"")
    if errs:
        return errs

    for p in plans:
        beat, k, T, hit, species = p["beat"], p["k"], p["T"], p["hit"], p["beat"]["slug"]
        floppy = species == "Floppy"
        punch = bool(beat.get("ability"))
        knock = beat.get("knockback")
        far, near = (13, 5) if floppy else (18, 12 if punch else 10)
        after_size = 15 if knock else 12
        side = beat.get("side", "auto")
        if side == "auto":
            # the side where no one else in the cast stands in a hero camera's view (hero_test v10: the second shooter
            # stood in front of the follow camera, a black silhouette across the punch); scenery decides a tie (runtime)
            others = [_pos(spec, n, T, timeline) for n, a in spec.get("actors", {}).items()
                      if n not in (beat["actor"], beat.get("victim")) and not n.startswith("amb_") and a.get("kind") == "human"]
            others = [o for o in others if o]
            muzzle, to, _ = p["g"]
            cost = {k: _blocked(_camera_spots(muzzle, to, k, far, near, after_size), others) for k in (1, -1)}
            if cost[1] != cost[-1]:
                side = 1 if cost[1] < cost[-1] else -1
        curve = speed_curve(beat.get("slowmo", "ramp"), T, hit, punch)
        if curve:
            errs += _slowmo_errors(beat, curve[0][0], curve[-1][0], words)
        # the script's own shots, trimmed round the window [a, b]
        starts, t = [], 0.0
        for s in shots:
            starts.append(t)
            t += float(s.get("duration") or 0)
        before, after = [], []
        for s, s0 in zip(shots, starts):
            e0 = s0 + float(s.get("duration") or 0)
            if s.get("preset") == "split" and s0 < p["b"] and e0 > p["a"]:
                errs.append(f"hero shot at {T:.2f}s falls in a split shot; split duels carry their own shots (mark the beat "
                            "\"hero\": false with a \"why\")")
            if e0 <= p["a"] + 1e-6:
                before.append(dict(s))
            elif s0 < p["a"]:
                before.append(dict(s, duration=round(p["a"] - s0, 3)))
            if s0 >= p["b"] - 1e-6:
                after.append(dict(s))
            elif e0 > p["b"]:
                after.append(dict(s, duration=round(e0 - p["b"], 3)))
        a, b = max(p["a"], 0.0), p["b"]  # a launch in the first 0.9 s: the aim shot opens the scene
        if before and before[-1]["duration"] < 0.3:  # a sliver: the aim shot starts earlier instead
            a -= before.pop()["duration"]
        if after and after[0]["duration"] < 0.3:  # a sliver: the impact holds on instead
            b += after.pop(0)["duration"]
        p["win"] = (a, b)
        cut = T + CUT_TO_RIDE
        follow = {"preset": "hero_follow", "target": beat["actor"], "shot": k, "side": side, "victim": beat.get("victim"),
                  "solid_extras": True, "far": far, "near": near, "after": after_size,
                  "angle_end": -15 if floppy or punch else 0,
                  "lead": 2.5 if knock else 0.8}
        # frame heights in studs; v09 was "too zoomed in" (owner, 2026-11-30: you couldn't see the slug that was shot or
        # its transformation): wide at the launch, and the contact still shows the slug and the victim's upper body
        shots[:] = before + [
            {"preset": "hero_aim", "target": beat["actor"], "shot": k, "side": side, "subject": beat["actor"],
             "solid_extras": True, "duration": round(cut - a, 3), "_hero": T},
            dict({x: y for x, y in follow.items() if y is not None}, duration=round(b - cut, 3), _hero=T),
        ] + after
        if curve:
            spec.setdefault("slowmo", []).append({"from": curve[0][0], "until": curve[-1][0],
                                                  "rate": min(r for _, r in curve), "curve": curve, "hero": True})
        spec.setdefault("fx", [])
        spec["fx"] += [{"type": "flash", "at": round(hit, 3), "duration": 0.45 if punch else 0.35,
                        "strength": 0.18 if floppy else 0.55 if punch else 0.42, "tint": GLOW.get(species, [255, 236, 205])},
                       {"type": "shake", "at": round(hit, 3), "duration": 0.6 if punch else 0.45,
                        "amplitude": 0.1 if floppy else 0.5 if punch else 0.3}]
        if not any(x.get("actor") == beat["actor"] and x.get("action") == "aim" and isinstance(x.get("time"), (int, float))
                   and T - 1.6 <= x["time"] <= T for x in timeline):
            timeline.append({"time": round(T - AIM_LEAD, 3), "actor": beat["actor"], "action": "aim",
                             "target": beat["target"], "duration": round(AIM_LEAD + 0.45, 3)})
        victim = beat.get("victim")
        if victim:
            timeline.append({"time": round(hit, 3), "actor": victim, "action": "gesture", "move": "flinch",
                             "weight": 0.7 if floppy else 1.0})
        if knock and victim:
            kb = knock if isinstance(knock, dict) else {"mark": knock}
            here = _pos(spec, victim, hit, timeline)
            there = spec.get("marks", {}).get(kb.get("mark"))
            d = math.dist((here[0], here[2]), (there[0], there[2])) if here and there else 6.0
            timeline.append({"time": round(hit + 0.02, 3), "actor": victim, "action": "move_to", "mark": kb.get("mark"),
                             "gait": "fly", "duration": kb.get("duration", round(0.35 + d / 16, 2)),
                             "arc": kb.get("arc", round(0.6 + 0.15 * d, 2)), "tumble": kb.get("tumble", -200)})
    # The blaster is drawn for the shot and holstered after it (owner, 2026-11-30: an idle hand "has the slug canister in
    # it, which is weird"): drawn a frame before the aim shot's cut, holstered on the cut out of the impact shot (or kept
    # out between shots that follow on). A script with its own equip/holster beats for a shooter keeps them.
    actors = spec.get("actors", {})
    for shooter in {p["beat"]["actor"] for p in plans}:
        if any(b.get("actor") == shooter and b.get("action") in ("equip", "holster") for b in timeline):
            continue
        mine = sorted((p for p in plans if p["beat"]["actor"] == shooter), key=lambda p: p["T"])
        actors[shooter]["blaster"] = False
        for i, p in enumerate(mine):
            a, b = p["win"]
            if i == 0 or a - mine[i - 1]["win"][1] > 1.0:
                timeline.append({"time": round(max(a - 0.01, 0.0), 3), "actor": shooter, "action": "equip"})
            if i + 1 == len(mine) or mine[i + 1]["win"][0] - b > 1.0:
                timeline.append({"time": round(b, 3), "actor": shooter, "action": "holster"})
    return errs


def _rate(segment, t):
    """The take's speed at scene time t inside one slow-motion segment, as runtime/Scene/init.luau buildWarp has it."""
    a, b = segment["from"], segment["until"]
    if t <= a or t >= b:
        return 1.0

    def smooth(u):  # Actors.smooth (smootherstep)
        u = max(0.0, min(1.0, u))
        return u * u * u * (u * (u * 6 - 15) + 10)
    curve = segment.get("curve")
    if curve:
        for (t0, r0), (t1, r1) in zip(curve, curve[1:]):
            if t <= t1:
                return r0 + (r1 - r0) * smooth((t - t0) / max(t1 - t0, 1e-6))
        return curve[-1][1]
    ramp = min(segment.get("ramp", 0.08), (b - a) / 2)
    e = smooth((t - a) / ramp) if t < a + ramp else smooth((b - t) / ramp) if t > b - ramp else 1.0
    return 1 - (1 - segment["rate"]) * e


def video_time(spec, t):
    """Where scene time t lands in the finished video: slow motion before it adds the time it stretches."""
    out = t
    for seg in spec.get("slowmo", []):
        a, b = seg["from"], min(seg["until"], t)
        if b <= a:
            continue
        n = 2000
        h = (b - a) / n
        out += sum((1 / _rate(seg, a + (i + 0.5) * h) - 1) * h for i in range(n))
    return out


def hit_sfx(spec):
    """The edit's sound effects for a validated spec's hero shots: one impact per shot at the video time of contact,
    as `ss assemble` "sfx" entries ({src, at, db})."""
    out = []
    for beat in spec.get("timeline", []):
        if not (wanted(spec, beat) and isinstance(beat.get("flight"), (int, float))):
            continue
        kind = beat.get("impact_sound") or ("floppy" if beat["slug"] == "Floppy" else "big" if beat.get("ability") else "hit")
        if kind == "none":
            continue
        src = IMPACT_SOUNDS.get(kind, kind)
        out.append({"src": src, "at": round(video_time(spec, beat["time"] + beat["flight"]), 3),
                    "db": IMPACT_DB.get(kind, -3), "_hero": f"{beat['actor']} {beat['slug']} at {beat['time']:.2f}s"})
    return sorted(out, key=lambda x: x["at"])
