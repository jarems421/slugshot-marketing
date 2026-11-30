"""Gemini watching pass: a timed edit breakdown (cuts, zooms, captions, sound effects, music) of short videos.

  python research/tiktok-genre/gemini_watch.py PICKS.json [--cap-usd 3] [--model gemini-3.8-flash] [--fps 4]

PICKS.json is a list of {"id", "label", and either "youtube" (a video ID) or "file" (a local .mp4 under 20 MB)}.
--audio-only sends a local file's soundtrack with the sound part of the prompt; --run-tag writes a repeat run to its
own folder so runs can be compared.
YouTube videos are watched by public link; local files are sent inline. Low media resolution keeps the token
count down at 4 frames/s. One JSON per video goes to data/local/research/creative/edit-study/<model>-<prompt version>/.
Gemini-reported (P4): timings are to the nearest ~0.25 s, and meme sound names are its guess.
"""
import argparse
import base64
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts")]
import research_common as rc  # noqa: E402

USD_IN, USD_OUT = 2.5 / 1e6, 15.0 / 1e6  # conservative Pro-tier estimates; actual billing may be lower
PROMPT_VERSION = "v2"
PROMPT = """You are a short-form video editor studying exactly how this video is edited. Watch it and listen closely.
Report only what is actually there, with times in seconds from the start. Return JSON only, in this shape:
{"summary": "<one sentence: what the video is>",
 "format": "story_time|devlog|game_promo|prank|skit|rant|news|tutorial|showcase|other",
 "duration_s": s,
 "hook": {"t_end": s, "picture": "<what is on screen>", "words": "<first spoken or written words>", "device": "<question|claim|stakes|mystery|shock image|relatable POV|action in progress|other>", "why_it_holds": "<one sentence>"},
 "beats": [{"t": s, "beat": "hook|setup|escalation|turn|reveal|payoff|punchline|call_to_action|loop", "what": "<one line>", "emotion": "<the feeling the moment is going for>"}],
 "pictures": [{"t": s, "dur": s,
   "edit": "cut|punch_in|zoom_out|slow_zoom|whip|shake|flash|freeze|speed_ramp|overlay|split_screen|transition_effect",
   "type": "story_scene_new_angle|story_scene_continuation|literal_illustration|proof_gameplay|ui_or_screenshot|real_world_footage|meme_image|meme_video_clip|reaction_cam|emoji_or_sticker|character_closeup|detail_closeup|text_card|stat_or_number_graphic|map_or_diagram|before_after|blur_or_tease|black_or_static|logo_or_end_card|other",
   "shows": "<what exactly is shown; name the meme or template if it is a known one>",
   "purpose": "illustrate_line|prove_claim|land_joke|heighten_emotion|build_tension|reveal|tease|show_reaction|transition|call_to_action|continue_story",
   "relation_to_line": "literal|ironic|exaggeration|contrast|callback|reaction|none",
   "emotion": "<shock, hype, sadness, fear, cringe, smug, confusion, awe, wholesome, absurd, tension, relief, or none>"}],
 "captions": {"present": true|false, "style": "<font, colour, outline, position>", "words_per_caption": n, "emphasis": "<how key words are marked>", "emoji_in_captions": true|false, "other_text": "<any other on-screen text>"},
 "voice": {"kind": "creator|tts|characters|none", "tone": "<e.g. hype, deadpan, storyteller, whisper>", "pace": "slow|steady|fast", "words_per_second": n},
 "music": {"present": true|false, "description": "<genre, mood, known track if recognisable>", "level_vs_voice": "much quieter|quieter|equal|louder",
   "changes": [{"t": s, "what": "starts|stops|drops out|switches track|swells|ducks|beat drop|slows", "why": "<the moment it marks>"}]},
 "sfx": [{"t": s,
   "category": "transition|impact|ui_text|reward|meme|emotion_sting|diegetic_game|foley|silence_hit",
   "sound": "<precise: whoosh, riser, reverse cymbal, boom, bass drop, cinematic hit, punch, pop, click, typing, notification ding, chime, cash register, level-up, vine boom, bruh, record scratch, sad violin, metal pipe, oof, windows error, anime wow, laugh track, crickets, airhorn, fart, heartbeat, horror sting, gasp, glass break, etc.>",
   "meme_name": "<well-known meme sound or 'none'>",
   "synced_to": "cut|picture_pop|text_pop|spoken_word|on_screen_action|beat|none",
   "on_screen": "<what is shown at that moment>",
   "marks": "transition|reveal|impact|joke|punchline|number_or_text|emphasis_on_word|turn|tension|emotion|ui_action|reward",
   "emotion": "<the feeling it adds, or none>",
   "level_vs_voice": "under|equal|over"}],
 "loop": {"seamless": true|false, "how": "<how the last moment leads into the first, or 'no'>"},
 "retention_devices": ["<concrete devices that keep people watching, with times>"],
 "works": ["<what is done well in the edit, specific>"],
 "weak": ["<what is weak or would make viewers swipe, specific>"]}
List every distinct visual change and every distinct sound effect (not speech, not the steady music bed).
Classify each with the listed values only. Do not invent sounds or pictures that are not there."""


SOUND_PROMPT = """You are a short-form video sound designer studying this video's audio. Listen closely.
Report only what is actually there, with times in seconds from the start. Return JSON only, in this shape:
""" + PROMPT[PROMPT.index(' "music"'):PROMPT.index(' "loop"')].rstrip().rstrip(",").join(["{", "}"]) + """
List every distinct sound effect (not speech, not the steady music bed). Classify each with the listed values only.
Do not invent sounds that are not there."""


def body_for(pick, fps, audio_only=False):
    if audio_only:
        mp3 = Path(tempfile.mkdtemp()) / "audio.mp3"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", pick["file"], "-vn", "-ac", "1", "-b:a", "64k", str(mp3)],
                       check=True)
        data = base64.b64encode(mp3.read_bytes()).decode()
        return {"contents": [{"role": "user", "parts": [{"inline_data": {"mime_type": "audio/mp3", "data": data}},
                                                        {"text": SOUND_PROMPT}]}],
                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2, "maxOutputTokens": 32000}}
    meta = {"video_metadata": {"fps": fps}}
    if pick.get("youtube"):
        media = {"file_data": {"file_uri": f"https://www.youtube.com/watch?v={pick['youtube']}"}, **meta}
    else:
        data = Path(pick["file"]).read_bytes()
        media = {"inline_data": {"mime_type": "video/mp4", "data": base64.b64encode(data).decode()}, **meta}
    return {"contents": [{"role": "user", "parts": [media, {"text": PROMPT}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2,
                                 "mediaResolution": "MEDIA_RESOLUTION_LOW", "maxOutputTokens": 32000}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("picks")
    ap.add_argument("--cap-usd", type=float, default=3.0)
    ap.add_argument("--model", default="gemini-3.8-flash")
    ap.add_argument("--fps", type=float, default=4)
    ap.add_argument("--audio-only", action="store_true", help="local files only: send just the soundtrack with the sound prompt")
    ap.add_argument("--run-tag", default="", help="suffix for a separate output folder, e.g. rep2 for a repeatability run")
    a = ap.parse_args()
    key = rc.env_value("GEMINI_API_KEY")
    tag = ("-audio" if a.audio_only else "") + (f"-{a.run_tag}" if a.run_tag else "")
    out = rc.DATA / "creative" / "edit-study" / f"{a.model}-{PROMPT_VERSION}{tag}"
    out.mkdir(parents=True, exist_ok=True)
    spent = sum(json.loads(p.read_text(encoding="utf-8")).get("_est_usd", 0) for p in out.glob("*.json"))
    for pick in json.loads(Path(a.picks).read_text(encoding="utf-8")):
        dest = out / f"{pick['id']}.json"
        if dest.exists():
            continue
        if spent >= a.cap_usd:
            print("cap reached; stopping")
            break
        try:
            raw, _ = rc.http(f"https://generativelanguage.googleapis.com/v1beta/models/{a.model}:generateContent",
                             headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                             data=json.dumps(body_for(pick, a.fps, a.audio_only)).encode(), timeout=600)
        except rc.HttpError as e:
            print(f"{pick['id']}: failed ({e.status} {e.reason})", flush=True)
            continue
        d = json.loads(raw)
        u = d.get("usageMetadata", {})
        cost = u.get("promptTokenCount", 0) * USD_IN + (u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)) * USD_OUT
        spent += cost
        text = "".join(x.get("text", "") for x in d["candidates"][0]["content"]["parts"])
        try:
            res = json.loads(text)
        except json.JSONDecodeError:
            res = {"raw": text}
        res.update(_pick=pick, _model=a.model, _fps=a.fps, _usage=u, _est_usd=round(cost, 5))
        dest.write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"{pick['id']} {pick.get('label', '')[:40]} | pictures {len(res.get('pictures', res.get('visual_changes', [])))} sfx {len(res.get('sfx', []))}"
              f" | tokens {u.get('promptTokenCount', 0)} | est ${cost:.4f} (total ${spent:.3f})", flush=True)


if __name__ == "__main__":
    main()
