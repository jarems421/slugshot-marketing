r"""One-command video: a cast script in, a checked master out (the 30-minute pipeline, owner 2026-11-30).

  .\ss make jobs\dialogue\<id>.txt            prep: voices -> auto-director scene -> validate -> edit plan -> film file
  (Studio: the printed steps; the take is hot-loaded, so no rebuild)
  .\ss make jobs\dialogue\<id>.txt --finish   decode -> slow-motion timing -> world sound -> hit sounds -> edit -> QC

The script is an ordinary `ss dialogue` file with `#@` settings and `#>` stage directions (roblox-native/tools/director.py).
Each stage's time is logged to out/make/<id>/timing.json against the 30-minute target. Outside the 30 minutes by
design: one-off extras (new costumes, custom cards, new sounds) and any engine work an idea needs.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
TOOLS = ROOT / "roblox-native" / "tools"
HOUSE_BED = "assets/music/M2a-cavern-sneak-chill-nature-subtle.wav"
# Top story Shorts use a bed that matches the story's mood (edit-study §6 music descriptions); `#@ mood:` picks one of the
# owner-approved scene beds (audio-design.md), `#@ music:` names any licensed file instead.
MOOD_BEDS = {"comedy": "S01-upbeat-fun.mp3", "silly": "S08-silly.mp3", "mystery": "S03-mystery-nature-subtle.wav",
             "sad": "S04-sad-nature-subtle.wav", "wholesome": "S05-wholesome-nature-subtle.wav", "tense": "S02-tense.mp3",
             "horror": "S09-dread.mp3", "showdown": "S06-showdown.mp3", "awkward": "S10-awkward-nature-subtle.wav",
             "chase": "S11-chase.mp3", "victory": "S07-victory.mp3"}
# Key-moment sounds a script can place with `#> sfx <name> [dB]` (all recorded, licensed in assets/LICENSES.csv)
SOUNDS = {"heartbeat": ("assets/sfx/tension/heartbeat.wav", -8), "splat": ("assets/sfx/hits/floppy_splat.wav", -4),
          "hit": ("assets/sfx/hits/hit_punch.wav", -4), "big": ("assets/sfx/hits/hit_big.wav", -2)}
EDIT_FORMAT = {"WORLD": "story_time", "PROMO": "devlog_promo", "SKIT": "skit", "PVP": "prank_event"}
TARGET_MIN = 30


def run(cmd, **kw):
    print("> " + " ".join(str(c) for c in cmd), flush=True)
    r = subprocess.run([str(c) for c in cmd], cwd=ROOT, **kw)
    if r.returncode:
        raise SystemExit(f"stopped: {Path(str(cmd[1])).name} failed ({r.returncode})")
    return r


def settings_of(script):
    out = {}
    for raw in Path(script).read_text(encoding="utf-8-sig").splitlines():
        m = re.match(r"^#@\s*(\w+)\s*:\s*(.+?)\s*$", raw)
        if m:
            out[m.group(1).lower()] = m.group(2)
    return out


class Clock:
    def __init__(self, work):
        self.path = work / "timing.json"
        self.data = json.loads(self.path.read_text(encoding="utf-8")) if self.path.exists() else {"stages": {}}

    def stage(self, name, fn):
        t = time.time()
        out = fn()
        self.data["stages"][name] = round(time.time() - t, 1)
        self.path.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        return out

    def report(self):
        s = self.data["stages"]
        total = sum(s.values())
        print("\nTime per stage: " + ", ".join(f"{k} {v / 60:.1f} min" for k, v in s.items()))
        print(f"Total so far {total / 60:.1f} min of the {TARGET_MIN}-minute target"
              + (" (filming time is added with --film-seconds)" if "film" not in s else ""))


def bed_for(name):
    name = (name or "").lower()
    return f"assets/music/{MOOD_BEDS[name]}" if name in MOOD_BEDS else HOUSE_BED


def sound_directions(script, dialogue, st, total, scene_id):
    """The script's `#> music <mood>` and `#> sfx <name> [dB]` lines, placed in video time (the slow-motion dialogue
    shifts later lines). Music changes become one bed track cut by scripts/music_beds.py (rising energy switches on
    the beat, falling sinks away over 3 s); named sounds come from SOUNDS or are a licensed file path."""
    sys.path.insert(0, str(TOOLS))
    import director
    _, directions = director.read_script(script)
    lines = json.loads(Path(dialogue).read_text(encoding="utf-8"))["lines"]
    first = st.get("music") or bed_for(st.get("mood"))
    beds, sfx = [{"src": first, "at": 0}], []
    for d in directions:
        m = re.match(r"^(music|sfx) (\S+)(?: (-?[0-9.]+))?$", d["text"].strip().lower())
        if not m:
            continue
        t = director.anchor_time(d["anchor"], lines)
        if m.group(1) == "music":
            beds.append({"src": bed_for(m.group(2)), "at": round(t, 3)})
        else:
            src, db = SOUNDS.get(m.group(2), (m.group(2), -6))
            if not (ROOT / src).exists():
                raise SystemExit(f"sfx {m.group(2)!r}: not a known sound ({', '.join(SOUNDS)}) or a file")
            sfx.append({"src": src, "at": round(t, 3), "db": float(m.group(3)) if m.group(3) else db})
    if len(beds) == 1:
        return first, sfx
    plan = ROOT / "out" / "make" / scene_id / "music_plan.json"
    out = ROOT / "out" / "make" / scene_id / "music.wav"
    plan.write_text(json.dumps({"out": out.relative_to(ROOT).as_posix(), "total": round(total, 3), "beds": beds},
                               indent=1), encoding="utf-8")
    run([PY, ROOT / "scripts" / "music_beds.py", plan])
    return out.relative_to(ROOT).as_posix(), sfx


def take_name(scene_id):
    takes = ROOT / "roblox-native" / "capture" / "takes"
    n = 1
    while (takes / f"{scene_id}_v{n:02d}.json").exists():
        n += 1
    return f"{scene_id}_v{n:02d}"


def prep(script, a):
    stem = Path(script).stem
    scene_id = re.sub(r"[^a-z0-9_]", "_", stem.lower())
    work = ROOT / "out" / "make" / scene_id
    work.mkdir(parents=True, exist_ok=True)
    clock = Clock(work)
    clock.data = {"stages": {}}  # a new run of the pipeline starts its own timing
    st = settings_of(script)
    preset = st.get("format", "WORLD").upper()
    manifest = ROOT / "out" / "dialogue" / stem / "dialogue.json"
    run([PY, ROOT / ".claude" / "skills" / "slugshot-script-writing" / "check_script.py", script,
         "--format", "imw" if preset == "WORLD" else "other"])
    if not manifest.exists() or manifest.stat().st_mtime < Path(script).stat().st_mtime or a.revoice:
        clock.stage("voices", lambda: run([PY, ROOT / "scripts" / "dialogue.py", script]))
    else:
        print(f"voices: {manifest.relative_to(ROOT)} is newer than the script (use --revoice to redo)")
    spec_path = ROOT / "roblox-native" / "scenes" / "auto" / f"{scene_id}.json"
    clock.stage("direct", lambda: run([PY, TOOLS / "director.py", script, "--manifest",
                                      manifest.relative_to(ROOT).as_posix(), "--id", scene_id, "--out", spec_path]))
    run([PY, TOOLS / "scene.py", "validate", spec_path])
    fmt = EDIT_FORMAT.get(preset, "story_time")
    run([PY, ROOT / "scripts" / "edit_toolkit.py", "plan", script, "--format", fmt,
         "--out", work / f"{scene_id}.plan.md"])
    spec_json = subprocess.run([PY, TOOLS / "scene.py", "json", scene_id], cwd=ROOT, capture_output=True,
                               text=True, encoding="utf-8", check=True).stdout.strip()
    # compact, with short floats: the whole spec is pasted into Studio through execute_luau
    spec_json = json.dumps(json.loads(spec_json, parse_float=lambda x: round(float(x), 3)), separators=(",", ":"))
    take = take_name(scene_id)
    eq = "=" * 6
    luau = (f'_G.SlugshotSceneSpecs = _G.SlugshotSceneSpecs or {{}}\n'
            f'_G.SlugshotSceneSpecs["{scene_id}"] = [{eq}[{spec_json}]{eq}]\n'
            f'local Scene = require(game.ReplicatedStorage.SlugshotMarketing.Scene)\n'
            f'Scene.start("film", "{scene_id}", {{take = "{take}", hold = 2}})\n'
            f'return "filming {take}"\n')
    (work / "film.luau").write_text(luau, encoding="utf-8")
    steps = [
        "Studio (marketing place only; one window, visible, not minimised: filming runs about 3x faster):",
        "  1. list_roblox_studios: SlugshotMarketing.rbxlx must be the open Studio (`ss roblox switch` only if the owner asks)",
        "  2. start_stop_play(is_start=true)",
        f"  3. .\\ss roblox rec start media\\takes\\{take}_g01.mkv     (in the background)",
        f"  4. execute_luau(Client): the contents of out\\make\\{scene_id}\\film.luau   (hot-loads the scene, no rebuild)",
        "  5. poll execute_luau(Client): return _G.SlugshotTake and _G.SlugshotTake.running   until false",
        "  6. .\\ss roblox rec stop",
        f"  7. execute_luau(Client): return _G.SlugshotTake.json   -> save as roblox-native\\capture\\takes\\{take}.json",
        f"  8. .\\ss make {script} --finish --take {take} --film-seconds <minutes filming took x 60>",
        "If the decode lists frames to re-film, run another pass with {first, last} into _g02.mkv and finish again.",
    ]
    (work / "film-steps.txt").write_text("\n".join(steps) + "\n", encoding="utf-8")
    json.dump({"scene": scene_id, "take": take, "script": str(script), "preset": preset, "format": fmt},
              open(work / "make.json", "w", encoding="utf-8"), indent=1)
    print("\n" + "\n".join(steps))
    clock.report()


def finish(script, a):
    stem = Path(script).stem
    scene_id = re.sub(r"[^a-z0-9_]", "_", stem.lower())
    work = ROOT / "out" / "make" / scene_id
    info = json.loads((work / "make.json").read_text(encoding="utf-8"))
    take = a.take or info["take"]
    clock = Clock(work)
    if a.film_seconds:
        clock.data["stages"]["film"] = a.film_seconds
    st = settings_of(script)
    take_json = ROOT / "roblox-native" / "capture" / "takes" / f"{take}.json"
    recs = sorted((ROOT / "media" / "takes").glob(f"{take}_g*.mkv"))
    if not take_json.exists() or not recs:
        raise SystemExit(f"need {take_json.relative_to(ROOT)} and media/takes/{take}_g01.mkv from the Studio steps")
    video = ROOT / "out" / "takes" / f"{take}.mp4"

    def frame_count(found) -> int:
        parts = [p.strip() for p in found.group(1).split(",") if p.strip()] if found else []
        return sum((int(b) - int(a) + 1) if b else 1 for a, _, b in (p.partition("-") for p in parts))

    def decode():
        # A decode newer than every recording and the manifest is reused: finishing again after a tolerated gap
        # shouldn't cost another five-minute decode.
        if video.exists() and video.stat().st_mtime > max(p.stat().st_mtime for p in [take_json, *recs]):
            print(f"reusing {video.relative_to(ROOT)} (newer than its recordings)")
            return
        r = subprocess.run([PY, TOOLS / "take.py", "film", take_json, *recs, "--out", video, "--crf", "12"], cwd=ROOT,
                           capture_output=True, text=True, encoding="utf-8")
        print(r.stdout + r.stderr, end="")
        if r.returncode == 0:
            return
        refilm = re.search(r"re-film: (.+?)\s\s", r.stdout)
        soft = re.search(r"soft \(texture caught streaming\): ([\d, -]+?)\s\s", r.stdout)
        # take.py repeats the previous frame for a missing one; a lone 1/30 s repeat is invisible (laugh_tax, 2026-11-30:
        # a patch pass lost its last frame to the recorder stop), a run of them is a visible freeze.
        n_missing, n_soft = frame_count(refilm), frame_count(soft)
        if n_missing > 2 or n_soft > 3 or not video.exists():
            raise SystemExit(f"stopped: frames to re-film ({refilm.group(1) if refilm else soft.group(1)}); run another pass "
                             f"with {{first, last}} into media/takes/{take}_g02.mkv and finish again")
        if n_missing:
            print(f"note: {n_missing} missing frame(s) ({refilm.group(1)}) repeat their neighbour")
        if n_soft:
            print(f"note: {n_soft} soft frame(s) ({soft.group(1)}) kept; a {{first, last}} patch can replace them later")

    clock.stage("decode", decode)
    manifest = ROOT / "out" / "dialogue" / stem / "dialogue.json"
    dialogue = manifest
    if json.loads(take_json.read_text(encoding="utf-8")).get("warp"):
        clock.stage("slowmo", lambda: run([PY, TOOLS / "take.py", "warp", take_json, manifest]))
        dialogue = manifest.parent / "warped" / take / "dialogue.json"
    world = ROOT / "out" / "takes" / f"{take}_world.wav"
    on = ("on", "yes", "true")
    murmur = [] if st.get("murmur", "off").lower() in on else ["--no-murmur"]
    murmur += [] if st.get("ambience", "off").lower() in on else ["--no-bed"]  # the noise bed hissed (2026-12-01)
    clock.stage("world", lambda: run([PY, ROOT / "scripts" / "soundscape.py", scene_id, take_json, world, *murmur]))
    hits = json.loads(subprocess.run([PY, TOOLS / "scene.py", "sfx", scene_id], cwd=ROOT, capture_output=True,
                                     text=True, encoding="utf-8", check=True).stdout or "[]")
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                               capture_output=True, text=True, check=True).stdout.strip())
    music, script_sfx = sound_directions(script, dialogue, st, dur, scene_id)
    spec = json.loads((ROOT / "roblox-native" / "scenes" / "auto" / f"{scene_id}.json").read_text(encoding="utf-8"))
    names = [n.title() for n in spec["actors"] if not n.startswith("amb_")]
    edit = {
        "_about": f"made by ss make from {Path(script).as_posix()} (auto-directed take {take})",
        "concept": "".join(w.title() for w in scene_id.split("_")), "hook_id": "Auto", "format": info["preset"],
        # no on-screen label by default: an In My World story is obviously fiction (owner, 2026-11-28 and 2026-11-30);
        # `#@ label: Fictional story` puts one back where staged footage could pass for real gameplay
        "label": st.get("label", ""), "language": "en",
        "dialogue": dialogue.relative_to(ROOT).as_posix(),
        "music": music, "music_db": -6,
        "ambience": world.relative_to(ROOT).as_posix(),
        "sfx": [{"src": h["src"], "at": h["at"], "db": h.get("db", -4)} for h in hits] + script_sfx,
        "emphasis": names, "hook": "", "end_card": False,
        "scenes": [{"kind": "video", "src": video.relative_to(ROOT).as_posix(), "seconds": round(dur, 3),
                    "fit": "crop", "volume": 0}],
    }
    job = ROOT / "jobs" / "auto" / f"{scene_id}.json"
    job.parent.mkdir(parents=True, exist_ok=True)
    job.write_text(json.dumps(edit, indent=1), encoding="utf-8")
    run([PY, ROOT / "scripts" / "edit_toolkit.py", "check", job, "--format", info["format"]])
    clock.stage("edit", lambda: run([PY, ROOT / "scripts" / "assemble.py", job]))
    clock.report()
    master = sorted((ROOT / "exports").glob(f"SS_*_{info['preset']}_{edit['concept']}_{edit['hook_id']}_V*_MASTER.mp4"))[-1]
    sys.path.insert(0, str(ROOT / "scripts"))
    import assemble
    minutes = round(sum(clock.data["stages"].values()) / 60, 1)
    print(assemble.dashboard_register(edit, master, info["preset"], minutes=minutes,
                                      notes=f"{edit['_about']}; {minutes} min from script to master (ss make)"))
    print(f"Watch it: http://127.0.0.1:47615/#/content   ({master.relative_to(ROOT)}; edit file {job.relative_to(ROOT)})."
          f" `ss edit review` gives a Gemini first-viewer pass (about $0.05).")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("script")
    ap.add_argument("--finish", action="store_true", help="after filming: decode, sound, edit, QC")
    ap.add_argument("--take", help="the take to finish (default: the one prep named)")
    ap.add_argument("--film-seconds", type=float, help="how long filming took, for the timing log")
    ap.add_argument("--revoice", action="store_true", help="regenerate the voices even if they look current")
    a = ap.parse_args()
    script = Path(a.script)
    if not script.exists():
        raise SystemExit(f"no script {script}")
    (finish if a.finish else prep)(script, a)


if __name__ == "__main__":
    main()
