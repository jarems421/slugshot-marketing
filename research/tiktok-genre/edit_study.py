"""Paired edit study: compare each channel's top and bottom Shorts on the features gemini_watch reports.

  python research/tiktok-genre/edit_study.py RESULTS_DIR META.json [--calibration CAL.csv] [--out report.md]

META.json lists the paired videos ({video_id, format, tier, channel_id, channel, views, duration_s}).
For every feature, each channel gives one difference (mean of its top 3 minus mean of its bottom 3); the
differences are tested with a Wilcoxon signed-rank test across channels, with Benjamini-Hochberg correction
over all features. Per format there are only a few channels, so only the direction count is reported.
Gemini-reported features are P4: treat a "significant" result as a strong lead, not a fact.
"""
import argparse
import collections
import csv
import json
import statistics
import sys
from pathlib import Path

from scipy.stats import spearmanr, wilcoxon

PIC_TYPES = ["story_scene_new_angle", "story_scene_continuation", "literal_illustration", "proof_gameplay",
             "ui_or_screenshot", "real_world_footage", "meme_image", "meme_video_clip", "reaction_cam",
             "emoji_or_sticker", "character_closeup", "detail_closeup", "text_card", "stat_or_number_graphic",
             "blur_or_tease", "black_or_static", "logo_or_end_card"]
PURPOSES = ["illustrate_line", "prove_claim", "land_joke", "heighten_emotion", "build_tension", "reveal", "tease",
            "show_reaction", "transition", "call_to_action", "continue_story"]
EDITS = ["cut", "punch_in", "zoom_out", "slow_zoom", "whip", "shake", "flash", "freeze", "speed_ramp", "overlay",
         "transition_effect"]
SFX_CATS = ["transition", "impact", "ui_text", "reward", "meme", "emotion_sting", "diegetic_game", "foley", "silence_hit"]
SYNC = ["cut", "picture_pop", "text_pop", "spoken_word", "on_screen_action", "beat", "none"]


def load(results):
    out = {}
    for p in Path(results).glob("*.json"):
        r = json.loads(p.read_text(encoding="utf-8"))
        if "raw" not in r:
            out[p.stem] = r
    return out


def features(r, duration):
    mins = max(duration, 1) / 60
    pics, sfx = r.get("pictures", []), r.get("sfx", [])
    f = {"pictures_per_min": len(pics) / mins, "sfx_per_min": len(sfx) / mins}
    for name, values, key, src in (("pic", PIC_TYPES, "type", pics), ("purpose", PURPOSES, "purpose", pics),
                                   ("edit", EDITS, "edit", pics)):
        for v in values:
            f[f"{name}:{v}_per_min"] = sum(1 for x in src if x.get(key) == v) / mins
    for v in SFX_CATS:
        f[f"sfx:{v}_per_min"] = sum(1 for x in sfx if x.get("category") == v) / mins
    for v in SYNC:
        f[f"sfx_sync:{v}_share"] = sum(1 for x in sfx if x.get("synced_to") == v) / len(sfx) if sfx else 0
    f["sfx_over_voice_share"] = sum(1 for x in sfx if x.get("level_vs_voice") == "over") / len(sfx) if sfx else 0
    f["emotional_pictures_share"] = sum(1 for x in pics if (x.get("emotion") or "none") != "none") / len(pics) if pics else 0
    ts = [x.get("t") for x in sfx if isinstance(x.get("t"), (int, float))]
    f["first_sfx_s"] = min(ts) if ts else duration
    tp = [x.get("t") for x in pics if isinstance(x.get("t"), (int, float)) and x.get("t") > 0.2]
    f["first_picture_change_s"] = min(tp) if tp else duration
    m = r.get("music") or {}
    f["music_present"] = 1.0 if m.get("present") else 0.0
    f["music_changes"] = len(m.get("changes", []))
    f["music_stops"] = sum(1 for c in m.get("changes", []) if c.get("what") in ("stops", "drops out"))
    c = r.get("captions") or {}
    f["captions_present"] = 1.0 if c.get("present") else 0.0
    f["emoji_in_captions"] = 1.0 if c.get("emoji_in_captions") else 0.0
    v = r.get("voice") or {}
    f["words_per_second"] = float(v.get("words_per_second") or 0)
    f["loop_seamless"] = 1.0 if (r.get("loop") or {}).get("seamless") else 0.0
    f["duration_s"] = duration
    return f


def bh(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    q, prev = [0.0] * len(ps), 1.0
    for rank, i in reversed(list(enumerate(order, 1))):
        prev = min(prev, ps[i] * len(ps) / rank)
        q[i] = prev
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("results")
    ap.add_argument("meta")
    ap.add_argument("--calibration")
    ap.add_argument("--out")
    a = ap.parse_args()
    res = load(a.results)
    meta = json.loads(Path(a.meta).read_text(encoding="utf-8"))
    lines = []
    say = lines.append

    rows = []
    for m in meta:
        r = res.get("yt_" + m["video_id"])
        if r:
            rows.append((m, r, features(r, float(m["duration_s"] or r.get("duration_s") or 60))))
    say(f"Paired videos analysed: {len(rows)} of {len(meta)}")
    by_chan = collections.defaultdict(lambda: {"top": [], "bottom": []})
    for m, _, f in rows:
        by_chan[(m["format"], m["channel"])][m["tier"]].append(f)
    chans = {k: v for k, v in by_chan.items() if v["top"] and v["bottom"]}
    keys = sorted(rows[0][2])
    diffs = {k: [] for k in keys}
    fmt_of = []
    for (fmt, ch), v in chans.items():
        fmt_of.append(fmt)
        for k in keys:
            diffs[k].append(statistics.mean(f[k] for f in v["top"]) - statistics.mean(f[k] for f in v["bottom"]))
    tests = []
    for k in keys:
        d = diffs[k]
        nz = [x for x in d if abs(x) > 1e-9]
        p = wilcoxon(nz).pvalue if len(nz) >= 6 else 1.0
        tests.append((k, p, d))
    qs = bh([t[1] for t in tests])
    say(f"\n## All formats: {len(chans)} channels, top 3 minus bottom 3 (Wilcoxon, BH-corrected q)\n")
    say("| Feature | Top mean | Bottom mean | Channels top > bottom | p | q |")
    say("| --- | --- | --- | --- | --- | --- |")
    allf = {t: [f for m, _, f in rows if m["tier"] == t] for t in ("top", "bottom")}
    for (k, p, d), q in sorted(zip(tests, qs), key=lambda x: x[0][1]):
        if p > 0.2:
            continue
        tm = statistics.mean(f[k] for f in allf["top"])
        bm = statistics.mean(f[k] for f in allf["bottom"])
        say(f"| {k} | {tm:.2f} | {bm:.2f} | {sum(x > 0 for x in d)}/{len(d)} | {p:.3f} | {q:.3f} |")

    say("\n## Per format: direction counts (channels where top > bottom), means top / bottom\n")
    focus = [k for k, p, _ in sorted(tests, key=lambda t: t[1])[:20]]
    for fmt in sorted(set(fmt_of)):
        idx = [i for i, f in enumerate(fmt_of) if f == fmt]
        ft = [f for m, _, f in rows if m["format"] == fmt and m["tier"] == "top"]
        fb = [f for m, _, f in rows if m["format"] == fmt and m["tier"] == "bottom"]
        say(f"\n### {fmt} ({len(idx)} channels)\n")
        for k in dict.fromkeys(focus + ["sfx_per_min", "pictures_per_min"]):
            up = sum(diffs[k][i] > 0 for i in idx)
            say(f"- {k}: {up}/{len(idx)} up; {statistics.mean(f[k] for f in ft):.2f} vs {statistics.mean(f[k] for f in fb):.2f}")

    say("\n## What the pictures and sounds are, per format (all paired videos)\n")
    for fmt in sorted(set(fmt_of)):
        rs = [r for m, r, _ in rows if m["format"] == fmt]
        pt = collections.Counter(p.get("type") for r in rs for p in r.get("pictures", []))
        pp = collections.Counter(p.get("purpose") for r in rs for p in r.get("pictures", []))
        pe = collections.Counter(p.get("emotion") for r in rs for p in r.get("pictures", []) if (p.get("emotion") or "none") != "none")
        sc = collections.Counter(s.get("category") for r in rs for s in r.get("sfx", []))
        ss = collections.Counter((s.get("sound") or "").lower() for r in rs for s in r.get("sfx", []))
        mm = collections.Counter(s.get("meme_name") for r in rs for s in r.get("sfx", []) if (s.get("meme_name") or "none").lower() not in ("none", "unknown"))
        sm = collections.Counter((s.get("category"), s.get("marks")) for r in rs for s in r.get("sfx", []))
        tp = collections.Counter((p.get("type"), p.get("purpose")) for r in rs for p in r.get("pictures", []))
        say(f"\n### {fmt}\n")
        say("- picture types: " + ", ".join(f"{k} {v}" for k, v in pt.most_common(10)))
        say("- picture purposes: " + ", ".join(f"{k} {v}" for k, v in pp.most_common(8)))
        say("- type → purpose: " + ", ".join(f"{a}→{b} {v}" for (a, b), v in tp.most_common(10)))
        say("- emotions: " + ", ".join(f"{k} {v}" for k, v in pe.most_common(10)))
        say("- sound categories: " + ", ".join(f"{k} {v}" for k, v in sc.most_common()))
        say("- category → what it marks: " + ", ".join(f"{a}→{b} {v}" for (a, b), v in sm.most_common(12)))
        say("- sounds: " + ", ".join(f"{k} {v}" for k, v in ss.most_common(15)))
        say("- named meme sounds: " + (", ".join(f"{k} {v}" for k, v in mm.most_common(12)) or "none"))
        memes = [p.get("shows") for r in rs for p in r.get("pictures", []) if p.get("type") in ("meme_image", "meme_video_clip", "reaction_cam")]
        say(f"- meme pictures ({len(memes)}): " + "; ".join((m or "")[:60] for m in memes[:12]))

    if a.calibration:
        cal = {c["id"]: c for c in csv.DictReader(open(a.calibration, encoding="utf-8"))}
        pairs = []
        for k, r in res.items():
            if k.startswith("cal_") and k[4:] in cal:
                c = cal[k[4:]]
                dur = float(c["dur"])
                pairs.append((float(c["cuts_per_min"]), len(r.get("pictures", [])) / (dur / 60), c["tier"], k))
        if pairs:
            rho = spearmanr([p[0] for p in pairs], [p[1] for p in pairs]).statistic if len(pairs) > 2 else float("nan")
            ratio = statistics.mean(p[1] / p[0] for p in pairs if p[0])
            say(f"\n## Calibration: Gemini picture changes vs measured cuts ({len(pairs)} In My World videos)\n")
            say(f"Gemini reports {ratio:.2f}× the measured cut rate on average; Spearman rho {rho:.2f}.")
            for m_, g, t, k in pairs:
                say(f"- {k} {t}: measured {m_:.1f}/min, Gemini {g:.1f}/min")
    text = "\n".join(lines)
    if a.out:
        Path(a.out).write_text(text, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
