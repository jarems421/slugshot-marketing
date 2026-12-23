r"""Auto-director: a cast script plus its voice manifest -> a complete scene spec, with no hand-written beats.

  python roblox-native/tools/director.py jobs/dialogue/<id>.txt [--manifest out/dialogue/<id>/dialogue.json]
                                         [--out roblox-native/scenes/auto/<scene_id>.json]

The script is the ordinary `ss dialogue` file. Two kinds of comment lines (which the voice step ignores) direct it:

  #@ location: plaza            plaza | grove | bedroom | classroom | market | wild_cavern
  #@ me: kai                    who "I", "me" and "my" are in the narration (the first-person narrator's character)
  #@ cast: kai, raf, floppy     actors on set who don't speak (speakers are added automatically)
  #@ with: floppy=kai           a slug that stays beside its owner
  #@ crowd: hangout             hangout (people around, default on the plaza and grove) | ring | none
  #@ format: WORLD              the edit preset
  #@ mood: comedy               ss make's music bed: comedy, silly, mystery, sad, wholesome, tense, horror, showdown,
                                awkward, chase, victory (default the house bed); or #@ music: <licensed file>
  #@ murmur: on                 ss make: keep the constant crowd murmur (off by default; reactions always stay)
  #@ ambience: on               ss make: keep the place's noise bed (cavern air, waterfalls; off by default: it hissed)
  #@ label: Fictional story     ss make: an on-screen label (none by default for an obvious story)

  #> kai shoots Floppy at raf                     a hero slug shot (any species; "with shove punch", "nervous";
                                                 "quick" = real speed for a montage, no pause needed)
  #> music tense | sfx heartbeat [-8]             the edit's sound at this point (scripts/make_video.py); the bed
                                                 switch follows the energy rule in scripts/music_beds.py
  #> raf walks to kai | raf runs to kai           move next to someone
  #> kai looks at raf | kai faces raf
  #> kai smiles | raf is angry | mira reacts | floppy looks up | kai smirks
  #> kai shrugs | raf laughs | juno facepalms | mira cheers   (any human move in library.json)
  #> floppy hops
  #> crowd gasps | crowd cheers | crowd laughs | crowd scatters
  #> floppy hops to kai [slowly] [over 9]   a slug crosses the ground in hops to someone ("over" times the crossing)
  #> show floppy                    the camera's subject from here (narration that doesn't name who it's about)
  #@ layout: lineup               kids in a row facing the plaza, each slug opposite the kid it hops to; a slow one at the back
  #@ instructor: vane             (lineup) the adult running it: in front of the row's left end, facing the kids, taller
  #@ pen: inferno 2, phosphoro 2  (lineup) slugs waiting at the back that pick nobody, hopping now and then
  #> wide                                         the next shot is a wide (a new place, a group moment)
  #> hold 3                                       hold one shot for 3 s from here (a payoff to watch)

A direction acts at the start of the next spoken line; put "@L4.end+0.2" first to place it exactly.

Shots follow the edit research (docs/creative/edit-study.md §8, toolkit `phrase_cut`): a new steady shot on nearly every
narrated phrase (about one every 1.2 s), mediums by default, close-ups for faces and reactions, a wide to establish and
whenever the crowd reacts, never the same framing twice in a row. Slug shots become hero shots (tools/hero.py), which
trim these shots around them. The spec then goes through the usual validate -> ambient -> acting -> hero passes.
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
LIBRARY = json.loads((ROOT / "library" / "library.json").read_text(encoding="utf-8"))
CAST = json.loads((REPO / "config" / "cast.json").read_text(encoding="utf-8"))["characters"]
PLACES = {"plaza": [19, 0, 20], "grove": [120, 0, 10]}
LOCATIONS = ROOT / "library" / "locations"
SPECIES = {s.lower(): s for s in ("Floppy", "Inferno", "Aquabeek", "Rammstone", "Tormato", "BoonDoc", "Phosphoro")}
CHANNELS = {"smiles": {"smile": 1}, "sleeps": {"squint": 1}, "wakes": {"squint": 0}, "is angry": {"angry": 1}, "reacts": {"react": 1}, "looks up": {"look_up": 1},
            "squints": {"squint": 0.6}, "smirks": {"smirk": 1}, "leans in": {"lean": 1}, "gasps": {"open": 1}}
CROWD = {"gasps": "gasp", "cheers": "cheer", "laughs": "laugh", "scatters": "scatter", "points": "point", "flinches": "flinch"}
SETTING = re.compile(r"^#@\s*(\w+)\s*:\s*(.+?)\s*$")
DIRECTION = re.compile(r"^#>\s*(?:@(\S+)\s+)?(.+?)\s*$")
SPOKEN = re.compile(r"^\s*([A-Z][A-Z0-9_]*)\s*(?:\([^)]*\))?\s*:\s*\S")
PHRASE_MAX, PHRASE_MIN = 1.0, 0.45  # seconds: a long phrase splits, a short one merges into the next
MIN_SHOT = 0.55  # seconds: shorter pieces stay on the previous shot
HUMAN_HEIGHT = 5.0


def yaw_to(a, b):
    """Degrees to face from a to b, as the runtime turns a mark (Actors.luau yawTo: 0 faces -z)."""
    return round(math.degrees(math.atan2(-(b[0] - a[0]), -(b[2] - a[2]))) % 360, 1)


def read_script(path):
    settings, directions, n = {}, [], 0
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        s = SETTING.match(raw)
        if s:
            settings[s.group(1).lower()] = s.group(2)
            continue
        d = DIRECTION.match(raw)
        if d:
            directions.append({"anchor": d.group(1), "text": d.group(2).strip(), "after_line": n})
            continue
        if SPOKEN.match(raw):
            n += 1
    for d in directions:  # by default at the next line's start; after the last line, just after it ends
        if not d["anchor"]:
            d["anchor"] = f"L{d['after_line'] + 1}.start" if d["after_line"] < n else f"L{n}.end+0.3"
    return settings, directions


def anchor_time(anchor, lines):
    m = re.match(r"^L(\d+)(?:\.(start|end))?\s*([+-]\s*[0-9.]+)?$", anchor)
    if not m:
        raise SystemExit(f"can't read anchor {anchor!r} (use L4, L4.start+0.2 or L4.end-0.1)")
    ln = lines[int(m.group(1)) - 1]
    t = ln["end"] if m.group(2) == "end" else ln["start"]
    return round(t + (float(m.group(3).replace(" ", "")) if m.group(3) else 0.0), 3)


def actor_kind(name):
    if name in SPECIES:
        return {"kind": "slug", "species": SPECIES[name]}
    if name in LIBRARY["humans"]:
        return {"kind": "human", "human": name}
    raise SystemExit(f"{name}: not a slug species or a human in library.json")


def cast_of(settings, lines, directions):
    names = []
    for ln in lines:
        a = CAST.get(ln["speaker"], {}).get("actor")
        if a and a not in names:
            names.append(a)
    for n in re.split(r"[,\s]+", settings.get("cast", "")):
        if n and n.lower() not in names:
            names.append(n.lower())
    if settings.get("me") and settings["me"].lower() not in names:
        names.insert(0, settings["me"].lower())
    fired = {(m.group(1), m.group(2)) for d in directions
             for m in [re.match(r"^(\w+) shoots (\w+) at", d["text"].lower())] if m}
    for pair in re.split(r"[,\s]+", settings.get("with", "")):  # companion slugs, unless their owner fires them
        if "=" in pair:
            slug, owner = (x.strip().lower() for x in pair.split("=", 1))
            if slug not in names and (owner, slug) not in fired:
                names.append(slug)
    for d in directions:  # anyone a direction names
        for w in re.findall(r"[a-z_]+", d["text"].lower()):
            if (w in LIBRARY["humans"] or w in SPECIES) and w not in names and not re.search(rf"shoots\s+{w}\b", d["text"].lower()):
                names.append(w)
    return names


def parse_direction(text, names):
    t = text.lower()
    m = re.match(r"^(\w+) shoots (\w+) at (\w+)(.*)$", t)
    if m:
        extra = m.group(4)
        mood = next((x for x in ("nervous", "scared", "determined", "smug", "sleepy", "happy") if x in extra), None)
        return {"kind": "shoot", "actor": m.group(1), "slug": SPECIES.get(m.group(2)), "victim": m.group(3),
                "ability": "shove_punch" if "shove" in extra else None, "mood": mood, "quick": "quick" in extra}
    m = re.match(r"^(music|sfx) (\S+)(?: (-?[0-9.]+))?$", t)
    if m:  # the edit's sound (scripts/make_video.py); nothing for the scene
        return {"kind": m.group(1), "name": m.group(2), "db": float(m.group(3)) if m.group(3) else None}
    m = re.match(r"^(\w+) (walks|runs) to (\w+)$", t)
    if m:
        return {"kind": "walk", "actor": m.group(1), "to": m.group(3), "gait": "run" if m.group(2) == "runs" else "walk"}
    m = re.match(r"^(\w+) (looks at|faces) (\w+)$", t)
    if m:
        return {"kind": "look" if m.group(2) == "looks at" else "face", "actor": m.group(1), "target": m.group(3)}
    m = re.match(r"^crowd (\w+)$", t)
    if m and m.group(1) in CROWD:
        return {"kind": "crowd", "react": CROWD[m.group(1)]}
    if t == "wide":
        return {"kind": "wide"}
    m = re.match(r"^hold ([0-9.]+)$", t)
    if m:
        return {"kind": "hold", "seconds": float(m.group(1))}
    m = re.match(r"^(\w+) hops to (\w+)(?: (slowly))?(?: over ([0-9.]+))?$", t)
    if m:  # a slug crossing the ground in hops; "over N" times the whole crossing to N seconds
        return {"kind": "hopto", "actor": m.group(1), "to": m.group(2), "slow": bool(m.group(3)),
                "over": float(m.group(4)) if m.group(4) else None}
    m = re.match(r"^show (\w+)$", t)
    if m:  # the camera's subject from here, for narration that doesn't name who it's about
        return {"kind": "show", "actor": m.group(1)}
    m = re.match(r"^(\w+) hops$", t)
    if m:
        return {"kind": "hop", "actor": m.group(1)}
    m = re.match(r"^(\w+) (.+)$", t)
    if m and m.group(1) in names:
        rest = m.group(2)
        if rest in CHANNELS:
            return {"kind": "express", "actor": m.group(1), "set": CHANNELS[rest]}
        move = {"laughs": "laugh", "cheers": "cheer", "shrugs": "shrug", "facepalms": "facepalm", "waves": "wave",
                "nods": "nod", "salutes": "salute", "applauds": "applaud", "cowers": "cower", "thinks": "think",
                "points": "point_emote", "dances": "dance", "crosses arms": "arms_crossed", "shakes head": "head_shake",
                "is confused": "confused", "is sad": "sad", "is happy": "happy", "can't believe it": "disbelief"}.get(rest)
        if move and move in LIBRARY["human_moves"]:
            return {"kind": "gesture", "actor": m.group(1), "move": move}
    raise SystemExit(f"can't read direction {text!r}; see the director's help for the forms it understands")


def safe_ground(p, origin):
    """The nearest standable spot (floor maps) within 4 studs of p, set-relative; p itself if it's fine or unmapped."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import floormap
    x, z = origin[0] + p[0], origin[2] + p[2]
    if not floormap.floor_at(x, z) or floormap.standable(x, z):
        return p
    for r in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0):
        for a in range(0, 360, 30):
            dx, dz = r * math.sin(math.radians(a)), r * math.cos(math.radians(a))
            if floormap.floor_at(x + dx, z + dz) and floormap.standable(x + dx, z + dz):
                return [p[0] + dx, p[1], p[2] + dz]
    return p


def stage(names, settings, directions, kinds):
    """Marks relative to the set: the first-person character (or first actor) near the camera side, everyone else on
    an arc facing them; a shot's victim 13 studs down the lane (the hero-shot distance); slugs beside their owners."""
    loc = settings.get("location", "plaza").lower()
    if loc in PLACES:
        centre = [0.0, 0.0, -10.0]
    else:
        lm = json.loads((LOCATIONS / f"{loc}.json").read_text(encoding="utf-8"))["marks"]
        c = lm.get("center") or next(iter(lm.values()))
        centre = [float(c[0]), 0.0, float(c[2])]
    lead = (settings.get("me") or next((n for n in names if kinds[n]["kind"] == "human"), names[0])).lower()
    owners = {s.lower(): o.lower() for s, o in (p.split("=", 1) for p in re.split(r"[,\s]+", settings.get("with", "")) if "=" in p)
              if s.lower() in names}
    shots = [d for d in directions if d.get("parsed", {}).get("kind") == "shoot"]
    victims = [d["parsed"]["victim"] for d in shots]
    marks, home = {}, {}
    small = loc not in PLACES
    if settings.get("layout", "").lower() == "lineup":
        # "Your slug picks you" (2026-12-01): the kids stand in a row facing the plaza, each slug waits opposite the kid
        # it will hop to, and a slug that crosses "slowly" starts far at the back. The narrator ends the row.
        picks = {}
        for d in directions:  # a slug's pick is its first crossing (a later one, at a rival, isn't where it waits)
            if d.get("parsed", {}).get("kind") == "hopto":
                picks.setdefault(d["parsed"]["actor"], d["parsed"])
        # The adult running the ceremony stands out in front of the row's left end, facing the kids (owner, 2026-12-01:
        # "an instructor who's got clear authority"), and the pen's slugs wait at the back ("more of each slug").
        boss = (settings.get("instructor") or "").strip().lower() or None
        kids = [n for n in names if kinds[n]["kind"] == "human" and n not in (lead, boss)] + [lead]
        pen = []
        for part in re.split(r"\s*,\s*", settings.get("pen", "").strip()):
            m = re.match(r"^(\w+)(?:\s+(\d+))?$", part.lower())
            if m and m.group(1) in SPECIES:
                pen += [(f"pen_{m.group(1)}_{i + 1}", SPECIES[m.group(1)]) for i in range(int(m.group(2) or 1))]
        rng = __import__("random").Random(11)
        rng.shuffle(pen)  # mixed, not grouped by species
        # rows of five behind the slugs that pick, staggered, offsets from the row's middle (x) and line (z)
        pen_at = [(((i % 5) - 2) * 2.6 + (1.3 if (i // 5) % 2 else 0), -10.5 - 2.6 * (i // 5)) for i in range(len(pen))]
        settings["_pen"] = pen
        far, near_back = 14.0, 6.0
        SPACING = 4.4  # wide enough that a close-up of one kid has no neighbour's arm in it
        if loc in PLACES:
            # the whole lineup on clean floor: every kid, every landing spot in front of them, the slugs' starts and the
            # slow one's start far back (the plaza in front of the default centre is crossed by cracks)
            sys.path.insert(0, str(Path(__file__).resolve().parent))
            import floormap
            o = PLACES[loc]

            def clean(x, z):
                return floormap.floor_at(o[0] + x, o[2] + z) and floormap.standable(o[0] + x, o[2] + z)
            best = None
            for cx in range(-40, 41):
                for cz in range(-50, 31):
                    xs = [cx + SPACING * (i - (len(kids) - 1) / 2) for i in range(len(kids))]
                    pts = [(x, cz + 4) for x in xs] + [(x, cz + 2.2) for x in xs] + [(x, cz + 4 - near_back) for x in xs] \
                        + [(xs[-1], cz + 4 - far)] + [(cx + dx, cz + 4 + dz) for dx, dz in pen_at] \
                        + ([(cx, cz + 4 - 8.0)] if boss else [])
                    if all(clean(x, z) for x, z in pts):
                        d = math.hypot(cx - centre[0], cz - centre[2])
                        if best is None or d < best[0]:
                            best = (d, cx, cz)
            if best:
                centre = [float(best[1]), 0.0, float(best[2])]
        for i, k in enumerate(kids):
            home[k] = [centre[0] + SPACING * (i - (len(kids) - 1) / 2), 0.0, centre[2] + 4.0]
        if boss:
            # centred 8 studs in front of the row, facing it, the pen behind her: the ceremony picture, and every kid
            # sees her with a head turn under 45 degrees (off at the row's end, the kids turned their heads 74 degrees
            # to her and their close-ups showed the backs of their heads; her own close-ups were lensed through Juno)
            home[boss] = [centre[0], 0.0, centre[2] + 4.0 - 8.0]
        for (n, _), (dx, dz) in zip(pen, pen_at):
            home[n] = [centre[0] + dx, 0.0, centre[2] + 4.0 + dz]
        for s in (n for n in names if kinds[n]["kind"] != "human"):
            p = picks.get(s)
            x = home[p["to"]][0] if p and p["to"] in home else centre[0]
            slow = p and (p["slow"] or (p["over"] or 0) >= 5)
            home[s] = [x, 0.0, centre[2] + 4.0 - (far if slow else near_back)]
        if loc in PLACES:
            for n, p in home.items():
                home[n] = safe_ground(p, PLACES[loc])
        for n, p in home.items():
            look = [p[0], 0, p[2] + (-10 if n in kinds and kinds[n]["kind"] == "human" else 10)]
            if n == boss:
                look = [centre[0], 0, centre[2] + 4.0]
            elif n.startswith("pen_"):  # milling about, roughly toward the kids
                look = [p[0] + rng.uniform(-8, 8), 0, p[2] + 10]
            marks[f"{n}_m"] = [round(p[0], 2), 0, round(p[2], 2), yaw_to(p, look)]
        marks["row_m"] = [centre[0], 0, centre[2] + 4.0, 0]
        marks["centre"] = [centre[0], 0, centre[2], 0]
        return marks, lead, owners, loc
    near = 2.5 if small else 4.0
    home[lead] = [centre[0], 0.0, centre[2] + (near if not shots else 4.0)]
    others = [n for n in names if n != lead and n not in owners]
    row = [v for v in dict.fromkeys(victims) if v != lead and v in others]
    for i, v in enumerate(row):  # the people hit stand in a row down the lane, centred on it (hero-shot distance)
        home[v] = [centre[0] + 3.0 * (i - (len(row) - 1) / 2), 0.0, centre[2] - 9.0]
        others.remove(v)
    shooters = [s for s in dict.fromkeys(d["parsed"]["actor"] for d in shots) if s != lead and s in others]
    for i, s in enumerate(shooters):  # other shooters stand beside the lead, so every lane runs the same way
        home[s] = [centre[0] + 3.5 * (i // 2 + 1) * (1 if i % 2 == 0 else -1), 0.0, centre[2] + 4.0]
        others.remove(s)
    arc = [n for n in others]
    for i, n in enumerate(arc):
        if len(arc) == 1:
            ang = 0.0
        else:
            ang = -50 + 100 * i / (len(arc) - 1)
        r = 4.5 if small else 6.0
        home[n] = [centre[0] + r * math.sin(math.radians(ang)), 0.0, centre[2] - r * math.cos(math.radians(ang)) + (0 if not shots else -1)]
    if loc in PLACES:  # off cracks, pits and ledges (library/floors), nearest safe ground first
        for n, p in home.items():
            home[n] = safe_ground(p, PLACES[loc])
    # A companion stands clear of its owner's legs and hanging arm (R6: arms out to 2 studs). At 1.4 studs, and snapped to
    # safe ground on its own, Floppy stood inside Kai's leg (laugh_tax v02, owner 2026-12-01). Placed after the owner is
    # snapped; the other side if snapping pulls it back in.
    for slug, owner in owners.items():
        o = home.get(owner, home[lead])
        for dx in (2.3, -2.3):
            p = [o[0] + dx, 0.0, o[2] - 0.6]
            if loc in PLACES:
                p = safe_ground(p, PLACES[loc])
            if math.hypot(p[0] - o[0], p[2] - o[2]) >= 2.0:
                break
        home[slug] = p
    for n, p in home.items():
        look_at = home[lead] if n != lead else (home[victims[0]] if victims else centre)
        if n in owners:
            look_at = home[lead] if owners[n] != lead else centre
        marks[f"{n}_m"] = [round(p[0], 2), 0, round(p[2], 2), yaw_to(p, look_at)]
    for v in dict.fromkeys(victims):
        p = home[v]
        tall = 2.6 if kinds[v]["kind"] == "human" else 0.8
        marks[f"{v}_chest"] = [p[0], tall, p[2], 0]
        shooter = next(d["parsed"]["actor"] for d in shots if d["parsed"]["victim"] == v)
        sp = home[shooter]
        dx, dz = p[0] - sp[0], p[2] - sp[2]
        k = 6.0 / max(0.1, math.hypot(dx, dz))
        marks[f"{v}_kb"] = [round(p[0] + dx * k, 2), 0, round(p[2] + dz * k, 2), marks[f"{v}_m"][3]]
    marks["centre"] = [centre[0], 0, centre[2], 0]
    return marks, lead, owners, loc


def phrases(lines, total):
    """Word-timed phrases: split at punctuation and at long runs, merge very short pieces."""
    out = []
    for ln in lines:
        cur = []
        for w in ln.get("words", []):
            cur.append(w)
            dur = cur[-1]["end"] - cur[0]["start"]
            if re.search(r"[.,!?;:…]$", w["text"].strip()) or dur >= PHRASE_MAX:
                out.append({"line": ln, "words": cur})
                cur = []
        if cur:
            out.append({"line": ln, "words": cur})
    merged = []
    for p in out:
        d = p["words"][-1]["end"] - p["words"][0]["start"]
        if merged and d < PHRASE_MIN and merged[-1]["line"] is p["line"]:
            merged[-1]["words"] += p["words"]
        else:
            merged.append(p)
    for i, p in enumerate(merged):
        p["start"] = 0.0 if i == 0 else merged[i]["words"][0]["start"] - 0.08  # cut just before the word (confident)
        p["text"] = " ".join(w["text"] for w in p["words"])
    for i, p in enumerate(merged):
        p["end"] = merged[i + 1]["start"] if i + 1 < len(merged) else total
    return merged


def subject_of(p, names, lead, last):
    actor = CAST.get(p["line"]["speaker"], {}).get("actor")
    if actor in names:
        return actor
    words = [w.lower().strip(".,!?;:…'\"") for w in p["text"].split()]
    for w in words:
        if w in names:
            return w
        if w in ("i", "me", "my", "i'm", "mine", "myself") and lead in names:
            return lead
    return last or lead


def plan_shots(phr, names, lead, kinds, forced, holds, crowd_times, total, down=(), shows=(), hoptos=()):
    shots, last_subject, last_key, side = [], None, None, 1

    def up(n, t0, t1):
        return not any(v == n and t0 < until and t1 > since for v, since, until in down)

    def shown(t):
        """A `show X` direction holds the camera on X until the next one (at most 9 s)."""
        current = None
        for i, (at, who) in enumerate(shows):
            end = min(at + 9.0, shows[i + 1][0] if i + 1 < len(shows) else at + 9.0)
            if at - 0.1 <= t < end:
                current = who
        return current
    tight_budget = 0.0
    hold_until = -1.0
    for i, p in enumerate(phr):
        if p["start"] < hold_until or (shots and p["end"] - p["start"] < MIN_SHOT):
            # inside a held payoff, or too short to read as a shot (a flash): the previous shot carries on
            shots[-1]["duration"] = round(shots[-1]["duration"] + (p["end"] - p["start"]), 3)
            continue
        subj = subject_of(p, names, lead, last_subject)
        speaking = CAST.get(p["line"]["speaker"], {}).get("actor")
        if shown(p["start"]) in names and not (speaking and speaking in names):
            subj = shown(p["start"])
        if not up(subj, p["start"], p["end"]):
            subj = lead
        # Someone speaking their own line, someone the narration names, or a `show` is who the shot is of; the
        # reaction rule below only fills narration about nobody in particular (v1 of "your slug picks you" cut away
        # from Juno's "Knew it." and Raf's "YES! Let's GO!" to Kai).
        mentioned = any(w.lower().strip(".,!?;:…'\"") in names for w in p["text"].split())
        explicit = (speaking in names) or mentioned or shown(p["start"]) in names
        dur = max(0.25, p["end"] - p["start"])
        crowd = any(p["start"] <= t < p["end"] for t in crowd_times)
        pause_before = p["words"][0]["start"] - (phr[i - 1]["words"][-1]["end"] if i else 0)
        if i == 0 or any(p["start"] - 0.1 <= t < p["end"] for t in forced) or crowd:
            shot = {"preset": "wide", "target": subj, "size": 4.5, "side": 15 * side, "fov": 46}
            goal = next((h["to"] for h in hoptos if h["actor"] == subj and h["time"] <= p["start"] + 0.1), None)
            if kinds.get(subj, {}).get("kind") != "human" and goal in names:
                # a wide of a slug crossing toward someone: over that person's shoulder, the slug small across the
                # ground between them (a slug-sized "wide" was still a close-up)
                shot = {"preset": "over_shoulder", "from": goal, "target": subj, "fov": 40, "shoulder": side}
        elif pause_before >= 0.35 and len(names) > 1 and last_subject and not explicit:
            # after a held pause: the reaction, on someone other than the last speaker
            # the least-seen person so far, so reactions go round the group (v1 gave Juno five in a row)
            seen = {n: sum(1 for s in shots if s.get("target") == n) for n in names}
            pool = [n for n in names if n != last_subject and kinds[n]["kind"] == "human" and up(n, p["start"], p["end"])]
            other = min(pool, key=lambda n: (seen[n], names.index(n))) if pool else subj
            shot = {"preset": "close_up", "target": other, "size": 1.6, "side": 25 * side, "fov": 36,
                    "tight": "reaction after a pause"}
        elif subj == CAST.get(p["line"]["speaker"], {}).get("actor") and i % 3 == 1:
            shot = {"preset": "close_up", "target": subj, "size": 1.6, "side": 22 * side, "fov": 36,
                    "tight": "speaker's face on their own line"}
        else:
            size = 2.4 if kinds.get(subj, {}).get("kind") == "human" else 3.2
            shot = {"preset": "close_up", "target": subj, "size": size, "side": 20 * side, "fov": 38, "headroom": 0.1}
        key = (shot["preset"], shot["target"], shot.get("size"))
        if key == last_key:  # never the same framing twice in a row
            shot["side"] = -shot["side"]
            shot["size"] = round(shot.get("size", 2.4) * (1.25 if shot["preset"] == "close_up" else 0.85), 2)
        if shot.get("tight"):
            tight_budget += dur
            if tight_budget > 0.35 * total:  # keep tight frames well under the validator's 45%
                shot.pop("tight")
                shot["size"] = 2.4
        shot["duration"] = round(dur, 3)
        shot["solid_extras"] = True  # a watcher between the lens and the subject steps out of the shot (init.luau)
        for h_at, h_len in holds:
            if p["start"] - 0.1 <= h_at < p["end"]:
                hold_until = p["start"] + h_len
                shot["duration"] = round(max(shot["duration"], h_len), 3)
        shots.append(shot)
        last_subject, last_key, side = subj, (shot["preset"], shot["target"], shot.get("size")), -side
    return shots


def direct(script, manifest, scene_id):
    settings, directions = read_script(script)
    dia = json.loads(Path(manifest).read_text(encoding="utf-8"))
    lines = dia["lines"]
    for d in directions:
        d["parsed"] = None
    names = cast_of(settings, lines, directions)
    for d in directions:
        d["parsed"] = parse_direction(d["text"], names)
        d["time"] = anchor_time(d["anchor"], lines)
    kinds = {n: actor_kind(n) for n in names}
    marks, lead, owners, loc = stage(names, settings, directions, kinds)
    shooters = {d["parsed"]["actor"] for d in directions if d["parsed"]["kind"] == "shoot"}
    actors = {}
    first_victim = next((d["parsed"]["victim"] for d in directions if d["parsed"]["kind"] == "shoot"), None)
    for n in names:
        # spawn facing, as the hand-directed specs set it: the lead toward the first target (or the centre of the
        # group), everyone else toward the lead
        own_target = next((d["parsed"]["victim"] for d in directions if d["parsed"]["kind"] == "shoot" and d["parsed"]["actor"] == n), None)
        face = ((first_victim or "centre") if n == lead else own_target
                or (owners.get(n) if n in owners and owners[n] != lead else lead))
        if settings.get("layout", "").lower() == "lineup":
            # a row faces the plaza (turned to the lead, close-ups on the kids looked down the row through the
            # backs of their neighbours' heads: "your slug picks you" v1)
            face = "centre"
        if n in owners and owners[n] == lead:
            # a companion faces where its owner does: turned to them, its close-up was lensed through their legs
            # (laugh_tax v01, 2026-11-30)
            face = first_victim or "centre"
        if n == (settings.get("instructor") or "").strip().lower():
            face = "row"
        a = dict(kinds[n], mark=f"{n}_m", face=face if face in names else (f"{face}_m" if f"{face}_m" in marks else "centre"))
        if a["kind"] == "human":
            a["blaster"] = n in shooters
            loaded = next((d["parsed"]["slug"] for d in directions if d["parsed"]["kind"] == "shoot" and d["parsed"]["actor"] == n), None)
            if loaded:
                a["loaded"] = loaded
            if n == (settings.get("instructor") or "").strip().lower():
                a["scale"] = 1.22  # an adult among the kids
        actors[n] = a
    total = round(dia["duration"] + 1.0, 3)
    timeline, reactions, forced, holds, shows, hoptos = [], [], [], [], [], []
    # The pen's slugs: on set but never a shot's subject, each hopping on the spot now and then so the plaza is alive.
    rng = __import__("random").Random(5)
    for n, species in settings.get("_pen", []):
        actors[n] = {"kind": "slug", "species": species, "mark": f"{n}_m"}
        t = rng.uniform(0.5, 4.0)
        while t < total - 1:
            timeline.append({"time": round(t, 3), "actor": n, "action": "hop", "height": rng.choice([0.3, 0.4, 0.5]),
                             "duration": 0.45})
            t += rng.uniform(2.5, 6.0)
    now = {n: marks[f"{n}_m"] for n in actors}  # where each actor is as the directions play (hops move slugs)
    for d in directions:
        p, t = d["parsed"], d["time"]
        if p["kind"] == "shoot":
            if p["actor"] not in actors or p["victim"] not in actors or not p["slug"]:
                raise SystemExit(f"shot {d['text']!r}: shooter, slug and target must be known")
            b = {"time": t, "actor": p["actor"], "action": "shoot", "slug": p["slug"], "target": f"{p['victim']}_chest",
                 "victim": p["victim"]}
            if p["slug"] != "Floppy":
                b["knockback"] = f"{p['victim']}_kb"
            if p["ability"]:
                b["ability"] = p["ability"]
            if p["mood"] and p["slug"] == "Floppy":
                b["mood"] = p["mood"]
            if p["quick"]:  # a montage hit: the hero cameras at real speed, so no pause is needed in the narration
                b["slowmo"] = "none"
            timeline.append(b)
        elif p["kind"] == "walk":
            tgt = marks.get(f"{p['to']}_m") or marks.get(p["to"])
            src = marks[f"{p['actor']}_m"]
            k = 2.5 / max(0.1, math.hypot(tgt[0] - src[0], tgt[2] - src[2]))
            spot = [round(tgt[0] - (tgt[0] - src[0]) * k, 2), 0, round(tgt[2] - (tgt[2] - src[2]) * k, 2), yaw_to(src, tgt)]
            name = f"{p['actor']}_to_{p['to']}"
            marks[name] = spot
            gait = {"gait": p["gait"]} if actors[p["actor"]]["kind"] == "human" else {}
            dist = math.hypot(spot[0] - src[0], spot[2] - src[2])
            speed = 14.0 if p["gait"] == "run" else 7.0
            timeline.append({"time": t, "actor": p["actor"], "action": "move_to", "mark": name,
                             "duration": round(max(0.4, dist / speed), 2), **gait})
        elif p["kind"] in ("look", "face"):
            tgt = p["target"] if p["target"] in actors else f"{p['target']}_m"
            timeline.append({"time": t, "actor": p["actor"], "action": p["kind"], "target": tgt,
                             **({"duration": 0.4} if p["kind"] == "face" else {})})
        elif p["kind"] == "express":
            timeline.append({"time": t, "actor": p["actor"], "action": "express", "set": p["set"], "ease": 0.25})
        elif p["kind"] == "gesture":
            timeline.append({"time": t, "actor": p["actor"], "action": "gesture", "move": p["move"], "duration": 1.6})
        elif p["kind"] == "hop":
            timeline.append({"time": t, "actor": p["actor"], "action": "hop", "height": 0.4, "duration": 0.45})
        elif p["kind"] == "hopto":
            # from where it is now to where they are now ("inferno hops to floppy" after Floppy has crossed to Kai)
            src, tgt = now[p["actor"]], now[p["to"]]
            dist = math.hypot(tgt[0] - src[0], tgt[2] - src[2])
            # stop just in front of them, on safe ground: back along the path until the floor is clean (snapping a
            # spot on a crack to the nearest clean ground put Floppy on Kai's feet)
            for stop in (1.8, 2.2, 2.6, 3.0, 3.4, 3.8):
                k = stop / max(0.1, dist)
                spot = [round(tgt[0] + (src[0] - tgt[0]) * k, 2), 0, round(tgt[2] + (src[2] - tgt[2]) * k, 2)]
                if loc not in PLACES or safe_ground(spot, PLACES[loc]) == spot:
                    break
            spot = spot[:3] + [yaw_to(spot, tgt)]
            name = f"{p['actor']}_to_{p['to']}"
            marks[name] = spot
            n, air = max(1, round(dist * (1 - k) / 1.3)), 0.42
            if p["slow"] or (p["over"] or 0) >= 5:
                # a long crossing is a plod of many small hops, not a few big ones with long waits
                n = max(n, round((p["over"] or n * 1.0) / 1.0))
            gap = (max(0.08, (p["over"] - n * air) / max(1, n - 1)) if p["over"]
                   else 0.5 if p["slow"] else 0.2)
            timeline.append({"time": t, "actor": p["actor"], "action": "move_to", "mark": name, "gait": "hop",
                             "hops": n, "hop_time": air, "gap": round(gap, 3)})
            hoptos.append({"time": t, "actor": p["actor"], "to": p["to"]})
            now[p["actor"]] = spot
        elif p["kind"] == "show":
            shows.append((t, p["actor"]))
        elif p["kind"] == "crowd":
            focus = next((b.get("victim") or b["actor"] for b in reversed(timeline) if b.get("action") == "shoot"), lead)
            reactions.append({"at": t, "kind": p["react"], "focus": focus, "hold": 1.6})
        elif p["kind"] == "wide":
            forced.append(t)
        elif p["kind"] == "hold":
            holds.append((t, p["seconds"]))
    # Someone knocked back walks back on before they're hit again (off camera: an instant move once the knockback has
    # played, as the hand-directed hero test does), facing whoever shoots next.
    shoots = sorted((b for b in timeline if b.get("action") == "shoot"), key=lambda b: b["time"])
    down = []  # (victim, from, until): knocked down, so no close-up frames them (v01 filmed the floor)
    for i, b in enumerate(shoots):
        if not b.get("knockback"):
            continue
        nxt = next((x for x in shoots[i + 1:] if x.get("victim") == b["victim"]), None)
        at = round(min(b["time"] + 3.2, nxt["time"] - 0.6) if nxt else b["time"] + 3.2, 3)
        down.append((b["victim"], b["time"], at + 0.1))
        if at > b["time"] + 1.8 and at < total:
            timeline.append({"time": at, "actor": b["victim"], "action": "move_to", "mark": f"{b['victim']}_m", "duration": 0.02})
            timeline.append({"time": round(at + 0.03, 3), "actor": b["victim"], "action": "face",
                             "target": nxt["actor"] if nxt else lead, "duration": 0.02})
    shots = plan_shots(phrases(lines, total), names, lead, kinds, forced, holds, [r["at"] for r in reactions], total,
                       down, sorted(shows), hoptos)
    if settings.get("layout", "").lower() == "lineup":
        boss = (settings.get("instructor") or "").strip().lower()
        row_x = marks["row_m"][0]
        for s in shots:
            if s.get("preset") != "close_up":
                continue
            if s.get("target") == boss:
                s["max_dist"] = 7.5  # in front of the row: a 13-stud lens would stand among the kids
            elif kinds.get(s.get("target"), {}).get("kind") == "human" and s.get("target") != boss:
                # the lens on the side the kid looks to (the instructor, the middle of the row): on the far side it
                # filmed the back of a head turned to her. Positive side turns the lens to the subject's left (-x).
                x = marks[f"{s['target']}_m"][0]
                s["side"] = abs(s.get("side", 18)) * (1 if x > row_x else -1)
    spent = sum(s["duration"] for s in shots)
    if spent < total:
        shots[-1]["duration"] = round(shots[-1]["duration"] + total - spent, 3)
    crowd = settings.get("crowd", "hangout" if loc in PLACES else "none").lower()
    spec = {"id": scene_id, "note": f"auto-directed from {Path(script).as_posix()} (tools/director.py)",
            "format": "vertical",
            "truth": {"mode": "staged_fiction", "source": "staged_runtime", "gameplay_mechanics": "fictional",
                      "match_outcome": "n/a", "label": "Fictional story"},
            "dialogue": (Path(manifest).relative_to(REPO) if Path(manifest).is_relative_to(REPO) else Path(manifest)).as_posix(),
            "set": ({"kind": "place", "origin": PLACES[loc], "yaw": 0} if loc in PLACES else {"kind": "location", "location": loc}),
            "capture": {"ui": "hidden", "sample": 0.5},
            "marks": marks, "actors": actors, "shots": shots, "timeline": sorted(timeline, key=lambda b: b["time"])}
    if crowd != "none" and loc in PLACES:
        c = marks["centre"]
        # a lineup with its instructor and pen spans about 31 studs: the watching ring stands well outside it (at 17 a
        # watcher stood between the instructor and her close-up camera)
        ring = 22 if settings.get("layout", "").lower() == "lineup" else 13
        groups = ([{"activities": ["ring"], "focus": "centre", "people": 12 if ring > 13 else 10, "slugs": 3,
                    "radius": ring, "open": [150, 210]}]
                  if crowd == "ring" else
                  [{"zone": [c[0] - 14, c[2] - 22, c[0] + 14, c[2] - 12], "people": 6, "slugs": 3,
                    "activities": ["stroll", "chat", "watch"]}])
        spec["ambient"] = {"seed": 7, "clear": [f"{n}_m" for n in actors], "clear_radius": 3, "groups": groups}
        if reactions:
            spec["ambient"]["reactions"] = reactions
    warnings = []
    for b in spec["timeline"]:
        if b.get("action") == "shoot" and b.get("slowmo") != "none":
            t = b["time"]
            spoken = [(ln["n"], w["text"]) for ln in lines for w in ln.get("words", [])
                      if w["end"] > t - 0.05 and w["start"] < t + 0.9]  # the slow-motion window (scene.py checks exactly)
            if spoken:
                warnings.append(f"slug shot at {t:.2f}s: the voice is still speaking (line {spoken[0][0]}, "
                                f"{' '.join(w for _, w in spoken)!r}); put a [beat 1.2] there so the slow motion has a gap")
    return spec, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--manifest")
    ap.add_argument("--out")
    ap.add_argument("--id")
    a = ap.parse_args()
    stem = Path(a.script).stem
    manifest = a.manifest or f"out/dialogue/{stem}/dialogue.json"
    if not (REPO / manifest).exists() and not Path(manifest).exists():
        raise SystemExit(f"no voice manifest at {manifest}: run `ss dialogue {a.script}` first")
    scene_id = a.id or re.sub(r"[^a-z0-9_]", "_", stem.lower())
    spec, warnings = direct(a.script, manifest if Path(manifest).exists() else REPO / manifest, scene_id)
    out = Path(a.out) if a.out else ROOT / "scenes" / "auto" / f"{scene_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(spec, indent=1), encoding="utf-8")
    n = len(spec["shots"])
    print(f"{out}: {len(spec['actors'])} actors, {n} shots over {sum(s['duration'] for s in spec['shots']):.1f}s "
          f"({n / (sum(s['duration'] for s in spec['shots']) / 60):.0f} a minute), {len(spec['timeline'])} beats")
    for w in warnings:
        print("warning: " + w)


if __name__ == "__main__":
    sys.exit(main())
