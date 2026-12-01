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
CHANNELS = {"smiles": {"smile": 1}, "is angry": {"angry": 1}, "reacts": {"react": 1}, "looks up": {"look_up": 1},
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
    for slug, owner in owners.items():
        o = home.get(owner, home[lead])
        home[slug] = [o[0] + 1.4, 0.0, o[2] - 0.8]
    if loc in PLACES:  # off cracks, pits and ledges (library/floors), nearest safe ground first
        for n, p in home.items():
            home[n] = safe_ground(p, PLACES[loc])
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


def plan_shots(phr, names, lead, kinds, forced, holds, crowd_times, total, down=()):
    shots, last_subject, last_key, side = [], None, None, 1

    def up(n, t0, t1):
        return not any(v == n and t0 < until and t1 > since for v, since, until in down)
    tight_budget = 0.0
    hold_until = -1.0
    for i, p in enumerate(phr):
        if p["start"] < hold_until or (shots and p["end"] - p["start"] < MIN_SHOT):
            # inside a held payoff, or too short to read as a shot (a flash): the previous shot carries on
            shots[-1]["duration"] = round(shots[-1]["duration"] + (p["end"] - p["start"]), 3)
            continue
        subj = subject_of(p, names, lead, last_subject)
        if not up(subj, p["start"], p["end"]):
            subj = lead
        dur = max(0.25, p["end"] - p["start"])
        crowd = any(p["start"] <= t < p["end"] for t in crowd_times)
        pause_before = p["words"][0]["start"] - (phr[i - 1]["words"][-1]["end"] if i else 0)
        if i == 0 or any(p["start"] - 0.1 <= t < p["end"] for t in forced) or crowd:
            shot = {"preset": "wide", "target": subj, "size": 4.5, "side": 15 * side, "fov": 46}
        elif pause_before >= 0.35 and len(names) > 1 and last_subject:
            # after a held pause: the reaction, on someone other than the last speaker
            other = next((n for n in names if n != last_subject and kinds[n]["kind"] == "human"
                          and up(n, p["start"], p["end"])), subj)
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
        if n in owners and owners[n] == lead:
            # a companion faces where its owner does: turned to them, its close-up was lensed through their legs
            # (laugh_tax v01, 2026-11-30)
            face = first_victim or "centre"
        a = dict(kinds[n], mark=f"{n}_m", face=face if face in names else (f"{face}_m" if f"{face}_m" in marks else "centre"))
        if a["kind"] == "human":
            a["blaster"] = n in shooters
            loaded = next((d["parsed"]["slug"] for d in directions if d["parsed"]["kind"] == "shoot" and d["parsed"]["actor"] == n), None)
            if loaded:
                a["loaded"] = loaded
        actors[n] = a
    total = round(dia["duration"] + 1.0, 3)
    timeline, reactions, forced, holds = [], [], [], []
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
                       down)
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
        groups = ([{"activities": ["ring"], "focus": "centre", "people": 10, "slugs": 3, "radius": 13, "open": [150, 210]}]
                  if crowd == "ring" else
                  [{"zone": [c[0] - 14, c[2] - 22, c[0] + 14, c[2] - 12], "people": 6, "slugs": 3,
                    "activities": ["stroll", "chat", "watch"]}])
        spec["ambient"] = {"seed": 7, "clear": [f"{n}_m" for n in names], "clear_radius": 3, "groups": groups}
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
