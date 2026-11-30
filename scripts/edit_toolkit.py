r"""Edit toolkit: the edit research as tools per phase of a video (config/edit/toolkit.json).

  .\ss edit tools [--format story_time] [--phase payoff] [--tool hold_payoff]
  .\ss edit plan  jobs\dialogue\x.txt | jobs\scripts\x.md | jobs\x.json  --format story_time [--out jobs\plans\x.md]
  .\ss edit check jobs\x.json [--format story_time]
  .\ss edit review exports\x.mp4 --format story_time        (Gemini: one video pass + two sound-only passes, ~$0.05;
                                                              report in out\edit-reviews\)

Nothing here is a rule. `plan` lists, for every beat, the tools that could apply and the question that decides each;
the editor answers the questions and writes the choices into the edit. `check` and `review` print advisory notes with
their evidence and confidence; they never fail a build. Evidence: docs/creative/edit-study.md.
"""
import argparse
import json
import re
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLKIT = ROOT / "config" / "edit" / "toolkit.json"
PRESET_TO_FORMAT = {"WORLD": "story_time", "PROMO": "devlog_promo", "SKIT": "skit", "PVP": "prank_event"}
TURN_WORDS = re.compile(r"^(but|until|then one day|suddenly|except|however|that's when|so the)\b|"
                        r"\b(something strange|everything changed|nobody had ever|the twist|plot twist)\b", re.I)


def load_toolkit(path=TOOLKIT):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def tools_for(tk, fmt=None, phase=None):
    """Tools that fit a format (no 'formats' field = every format) and, optionally, a phase."""
    prof = tk["formats"].get(fmt) if fmt else None
    preferred = set(prof["picture_tools"] + prof["sound_tools"]) if prof else set()
    out = []
    for t in tk["tools"]:
        if fmt and t.get("formats") and fmt not in t["formats"]:
            continue
        if fmt and t["layer"] in ("picture", "sound") and t["id"] not in preferred:
            continue
        if phase and phase not in t["phases"]:
            continue
        out.append(t)
    return out


def evidence_text(t):
    return "; ".join(f"{e['strength']}{'/' + e['confidence'] if e.get('confidence') else ''}: {e['note']}" for e in t["evidence"])


# ---------- reading scripts ----------

def read_beats(source):
    """Spoken beats from a dialogue script (SPEAKER (direction): line), an assemble script (.md with [SCENE] blocks)
    or an assemble edit (.json pointing at either). Pauses ([beat 0.4]) are attached to the next beat."""
    p = Path(source)
    if p.suffix == ".json":
        edit = json.loads(p.read_text(encoding="utf-8"))
        for key in ("script", "dialogue_script"):
            if edit.get(key):
                return read_beats(ROOT / edit[key])
        raise SystemExit("The edit has no 'script'; pass the dialogue .txt or script .md instead.")
    beats, pause, scene = [], 0.0, ""
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = re.fullmatch(r"\[beat\s+([\d.]+)\]", line, re.I)
        if m:
            pause += float(m.group(1))
            continue
        if line.startswith("[") and line.endswith("]"):
            scene = line[1:-1]
            continue
        m = re.match(r"^([A-Z][A-Z0-9 _'-]+?)\s*(?:\(([^)]*)\))?\s*:\s*(.+)$", line)
        speaker, direction, text = (m.group(1).title(), m.group(2) or "", m.group(3)) if m else ("", "", line)
        beats.append({"n": len(beats) + 1, "speaker": speaker, "direction": direction, "scene": scene,
                      "text": text, "pause_before": round(pause, 2)})
        pause = 0.0
    return beats


def guess_phases(beats):
    """A first guess only: the editor confirms or changes every phase in the plan."""
    n = len(beats)
    turns = [i for i, b in enumerate(beats) if i >= max(1, n // 5) and i < n - 1 and TURN_WORDS.search(b["text"])]
    first_turn = turns[0] if turns else n
    for i, b in enumerate(beats):
        d = (b["direction"] + " " + b["scene"]).lower()
        short = len(b["text"].split()) <= 8
        if i == 0:
            ph = "hook"
        elif i == n - 1:
            ph = "ending"
        elif i in turns:
            ph = "turn"
        elif re.search(r"punch|joke|deadpan|comic", d) or (short and b["pause_before"] >= 0.35):
            ph = "punchline"
        elif re.search(r"reveal|payoff|impact|transform|shout|delight", d) or (i > first_turn and i >= n - max(2, n // 4)):
            ph = "payoff"
        elif i < first_turn and i <= max(1, n // 4):
            ph = "setup"
        else:
            ph = "escalation"
        b["phase"] = ph
    return beats


# ---------- commands ----------

def cmd_tools(a, tk):
    fmts = [a.format] if a.format else list(tk["formats"])
    if a.tool:
        t = next((t for t in tk["tools"] if t["id"] == a.tool), None)
        if not t:
            raise SystemExit(f"No tool {a.tool}. Ids: " + ", ".join(t["id"] for t in tk["tools"]))
        print(json.dumps(t, indent=1, ensure_ascii=False))
        return
    for fmt in fmts:
        prof = tk["formats"][fmt]
        print(f"\n# {fmt}: {prof['emphasis']}")
        for k, v in prof["observed"].items():
            val = f"top {v['top']} / bottom {v['bottom']}" if "top" in v else v.get("value")
            print(f"  observed {k}: {val} ({v['confidence']}, {v['source']})")
        if prof.get("premise_note"):
            print(f"  premise: {prof['premise_note']}")
        print("  avoid: " + "; ".join(prof["avoid"]))
        for ph in ([a.phase] if a.phase else tk["phases"]):
            ts = tools_for(tk, fmt, ph)
            if not ts:
                continue
            print(f"\n  [{ph}] {tk['phases'][ph]['job']}")
            for t in ts:
                print(f"   - {t['id']} ({t['layer']}): {t['what']}\n       ask: {t['ask']}\n       evidence: {evidence_text(t)}")
    print("\n" + tk["sound_counts"])


def plan_markdown(beats, fmt, tk, source):
    prof = tk["formats"][fmt]
    lines = [f"# Edit plan: {Path(source).name} ({fmt})", "",
             f"Format emphasis: {prof['emphasis']}", "",
             "Phases are a first guess: confirm or change each one. For each beat, answer the questions of the candidate "
             "tools; write only the tools that pass into the edit (scene, sfx, music, emphasis). Leaving a beat plain is "
             "a valid choice (calm over busy).", ""]
    if prof.get("premise_note"):
        lines += [f"Premise check: {prof['premise_note']}", ""]
    lines += ["## Throughout", ""]
    for t in tools_for(tk, fmt, "throughout"):
        lines.append(f"- [ ] **{t['id']}**: {t['ask']} ({evidence_text(t)})")
    lines += ["", "## Beats", "", "| # | phase (guess) | speaker | line | candidate tools | choice |", "| --- | --- | --- | --- | --- | --- |"]
    for b in beats:
        cands = [t["id"] for t in tools_for(tk, fmt, b["phase"])]
        pause = f" (pause {b['pause_before']} s before)" if b["pause_before"] else ""
        text = b["text"].replace("|", "/")
        lines.append(f"| {b['n']} | {b['phase']} | {b['speaker']} | {text}{pause} | {', '.join(cands)} | |")
    lines += ["", "## Tool questions for this format", ""]
    for t in tools_for(tk, fmt):
        if "throughout" in t["phases"]:
            continue
        lines += [f"- **{t['id']}** ({t['layer']}; {', '.join(t['phases'])}): {t['what']}",
                  f"  - ask: {t['ask']}", f"  - not when: {t['avoid_when']}", f"  - how: {t['how']}",
                  f"  - evidence: {evidence_text(t)}"]
    lines += ["", "Avoid in this format: " + "; ".join(prof["avoid"]), "", tk["sound_counts"]]
    return "\n".join(lines) + "\n"


def cmd_plan(a, tk):
    if a.format not in tk["formats"]:
        raise SystemExit(f"--format must be one of {list(tk['formats'])}")
    beats = guess_phases(read_beats(a.source))
    if not beats:
        raise SystemExit("No spoken lines found.")
    md = plan_markdown(beats, a.format, tk, a.source)
    out = Path(a.out) if a.out else ROOT / "jobs" / "plans" / (Path(a.source).stem + f".{a.format}.plan.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(md, encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps({"source": str(a.source), "format": a.format, "beats": beats}, indent=1),
                                        encoding="utf-8")
    print(f"{len(beats)} beats -> {out} (+ .json)")


def note(notes, tool, text, tk):
    t = next((x for x in tk["tools"] if x["id"] == tool), None)
    notes.append({"tool": tool, "note": text, "evidence": evidence_text(t) if t else ""})


def check_edit(edit, fmt, tk):
    """Advisory notes for an assemble edit; returns a list of {tool, note, evidence}."""
    notes = []
    prof = tk["formats"][fmt]
    scenes = edit.get("scenes", [])
    seconds = sum(float(s.get("seconds", 0)) for s in scenes)
    sfx = edit.get("sfx", [])
    if not edit.get("music"):
        note(notes, "music_bed", "No music bed: strong references all run one under the voice from the first second.", tk)
    if scenes and scenes[-1].get("kind") == "card" and float(scenes[-1].get("seconds", 0)) > 3:
        note(notes, "short_cta", f"The closing card lasts {scenes[-1]['seconds']} s; keep anything after the payoff to 3 s.", tk)
    if scenes and scenes[0].get("kind") == "card" and fmt != "story_time":
        note(notes, "stakes_hook", "The video opens on a card: check the first picture shows the stakes.", tk)
    if seconds and edit.get("sync") != "script":
        per_min = len(scenes) / (seconds / 60)
        obs = prof["observed"]["picture_changes_per_min"]
        if per_min > obs["bottom"] * 1.2:
            note(notes, "calm_over_busy", f"{per_min:.0f} scene changes a minute, above this format's bottom Shorts "
                 f"({obs['bottom']}); hits are calmer. (Scene count only; camera cuts inside a take add to it.)", tk)
    if seconds and sfx:
        per_min = len(sfx) / (seconds / 60)
        obs = prof["observed"].get("sfx_per_min")
        if obs and per_min > obs["bottom"] * 1.3:
            note(notes, "calm_over_busy", f"{per_min:.1f} effects a minute vs about {obs['top']} in this format's hits "
                 "(sound counts are low confidence: a direction, not a target). Check each one marks an edit moment.", tk)
    srcs = " ".join(str(s.get("src", "")) for s in sfx).lower()
    if fmt == "story_time" and re.search(r"meme|soundboard|vine|bruh", srcs):
        note(notes, "sfx_meme_joke", "Meme sounds in a story-time edit: story Shorts used almost none.", tk)
    if fmt == "story_time" and re.search(r"whoosh", srcs):
        note(notes, "sfx_whoosh_transition", "Whoosh in a story-time edit: keep it for a change of reality, not ordinary cuts.", tk)
    if len(edit.get("emphasis", [])) > 6:
        note(notes, "captions_synced", f"{len(edit['emphasis'])} emphasis words: at most one or two per caption page.", tk)
    if edit.get("hook") and len(edit["hook"].split()) > 12:
        note(notes, "stakes_hook", "The hook text is long; a muted viewer should get the stakes in about 2 s.", tk)
    return notes


def cmd_check(a, tk):
    edit = json.loads(Path(a.edit).read_text(encoding="utf-8"))
    fmt = a.format or PRESET_TO_FORMAT.get(edit.get("format", ""))
    if fmt not in tk["formats"]:
        raise SystemExit(f"Can't tell the format from preset {edit.get('format')!r}; pass --format {list(tk['formats'])}")
    notes = check_edit(edit, fmt, tk)
    print(f"{Path(a.edit).name} as {fmt}: {len(notes)} note(s) (advisory)")
    for n in notes:
        print(f"- {n['tool']}: {n['note']}\n    evidence: {n['evidence']}")


def merge_sfx(runs, tol=0.6, need=2):
    """Keep an effect only when at least `need` runs hear one within `tol` seconds (Gemini sound counts are unstable)."""
    events = sorted(((s["t"], i, s) for i, r in enumerate(runs) for s in r.get("sfx", []) if isinstance(s.get("t"), (int, float))),
                    key=lambda x: x[0])
    kept, used = [], set()
    for k, (t, i, s) in enumerate(events):
        if k in used:
            continue
        group = [(k, t, i, s)] + [(j, t2, i2, s2) for j, (t2, i2, s2) in enumerate(events)
                                  if j > k and j not in used and i2 != i and abs(t2 - t) <= tol]
        runs_in = {g[2] for g in group}
        if len(runs_in) >= need:
            chosen = {}
            for j, t2, i2, s2 in group:
                chosen.setdefault(i2, (j, t2, s2))
            used.update(j for j, _, _ in chosen.values())
            ts = [t2 for _, t2, _ in chosen.values()]
            s0 = dict(next(iter(chosen.values()))[2])
            s0["t"] = round(statistics.mean(ts), 2)
            s0["heard_in_runs"] = len(chosen)
            kept.append(s0)
    return kept


def review_summary(video_run, sound_runs, duration, fmt, tk):
    prof = tk["formats"][fmt]
    mins = max(duration, 1) / 60
    pics = video_run.get("pictures", [])
    sfx = merge_sfx([video_run] + sound_runs)
    s = {"format": fmt, "duration_s": duration, "picture_changes_per_min": round(len(pics) / mins, 1),
         "sfx_per_min": round(len(sfx) / mins, 1), "first_sfx_s": min((x["t"] for x in sfx), default=None),
         "picture_types": {}, "sfx": sfx, "notes": []}
    for p in pics:
        s["picture_types"][p.get("type")] = s["picture_types"].get(p.get("type"), 0) + 1
    obs = prof["observed"]["picture_changes_per_min"]
    if s["picture_changes_per_min"] > obs["bottom"] * 1.15:
        s["notes"].append(f"Busier than this format's bottom Shorts ({s['picture_changes_per_min']} vs {obs['bottom']} picture "
                          f"changes a minute; hits {obs['top']}). calm_over_busy (high confidence on pictures).")
    memes = sum(1 for p in pics if p.get("type") in ("meme_image", "meme_video_clip"))
    if fmt == "story_time" and memes:
        s["notes"].append(f"{memes} meme picture(s) in story time; story Shorts used almost none (high confidence).")
    cta = [b for b in video_run.get("beats", []) if b.get("beat") == "call_to_action"]
    if cta and duration - min(b.get("t", duration) for b in cta) > 3.5:
        s["notes"].append("The call to action runs longer than about 3 s (short_cta).")
    if not (video_run.get("music") or {}).get("present"):
        s["notes"].append("Gemini hears no music bed (music_bed).")
    for w in video_run.get("weak", []):
        s["notes"].append(f"Gemini first-viewer note: {w}")
    return s


def cmd_review(a, tk):
    sys.path[:0] = [str(ROOT / "research" / "tiktok-genre")]
    import gemini_watch as gw
    import research_common as rc
    if a.format not in tk["formats"]:
        raise SystemExit(f"--format must be one of {list(tk['formats'])}")
    video = Path(a.video).resolve()
    sent = video
    if video.stat().st_size > 19e6:  # inline requests are capped near 20 MB: send a small review copy
        sent = Path(tempfile.mkdtemp()) / "review.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(video), "-vf", "scale=540:-2", "-c:v", "libx264",
                        "-crf", "32", "-preset", "fast", "-c:a", "aac", "-b:a", "96k", str(sent)], check=True)
        if sent.stat().st_size > 19e6:
            raise SystemExit("Even the 540-wide review copy is over 19 MB; review a shorter cut.")
    key = rc.env_value("GEMINI_API_KEY")
    pick = {"id": video.stem, "file": str(sent)}

    def call(audio_only):
        raw, _ = rc.http(f"https://generativelanguage.googleapis.com/v1beta/models/{a.model}:generateContent",
                         headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                         data=json.dumps(gw.body_for(pick, 4, audio_only)).encode(), timeout=600)
        d = json.loads(raw)
        return json.loads("".join(x.get("text", "") for x in d["candidates"][0]["content"]["parts"]))

    video_run = call(False)
    sound_runs = [call(True) for _ in range(2)]
    duration = float(video_run.get("duration_s") or 60)
    s = review_summary(video_run, sound_runs, duration, a.format, tk)
    out = ROOT / "out" / "edit-reviews" / f"{video.stem}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"summary": s, "video_run": video_run, "sound_runs": sound_runs}, indent=1, ensure_ascii=False),
                   encoding="utf-8")
    print(f"{video.name} as {a.format}: {s['picture_changes_per_min']} picture changes/min, "
          f"{s['sfx_per_min']} effects/min heard in 2+ of 3 runs, first effect {s['first_sfx_s']} s")
    print("picture types: " + ", ".join(f"{k} {v}" for k, v in sorted(s["picture_types"].items(), key=lambda kv: -kv[1])))
    for n in s["notes"]:
        print(f"- {n}")
    print(f"Saved {out}. Advisory only; the owner's eye and ear decide.")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--toolkit", default=str(TOOLKIT))
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tools")
    t.add_argument("--format")
    t.add_argument("--phase")
    t.add_argument("--tool")
    p = sub.add_parser("plan")
    p.add_argument("source")
    p.add_argument("--format", required=True)
    p.add_argument("--out")
    c = sub.add_parser("check")
    c.add_argument("edit")
    c.add_argument("--format")
    r = sub.add_parser("review")
    r.add_argument("video")
    r.add_argument("--format", required=True)
    r.add_argument("--model", default="gemini-3.8-flash")
    a = ap.parse_args()
    tk = load_toolkit(a.toolkit)
    {"tools": cmd_tools, "plan": cmd_plan, "check": cmd_check, "review": cmd_review}[a.cmd](a, tk)


if __name__ == "__main__":
    main()
