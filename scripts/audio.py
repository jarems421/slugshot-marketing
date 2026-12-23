r"""Voiceover clean-up and mixing with FFmpeg.

  tidy IN OUT   high-pass, optional denoise, shorten long pauses (keeps a short breath), optional
                speed-up, gentle compression, level to about -16 LUFS
  mix  OUT --narration VO [--music BED] [--sfx file@seconds ...]
                music loops under the voice and ducks while it speaks; SFX land at set times;
                the result (about -14 LUFS) goes to `ss vertical --narration` or `ss render --narration`

  .\ss audio tidy media\vo\raw.wav media\vo\clean.wav --denoise --speed 1.08
  .\ss audio mix media\vo\mixed.wav --narration media\vo\clean.wav --music assets\music\bed.mp3 --sfx assets\sfx\whoosh.wav@2.4

Only use music and SFX you have rights to (see assets\LICENSES.csv). For trending sounds,
add them in each platform's app instead of baking them in.
"""
import argparse
import json
import subprocess
from pathlib import Path


def run(cmd):
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *cmd], check=True)


def tidy(a):
    chain = ["highpass=f=80"]
    if a.denoise:
        chain.append("afftdn=nf=-25")
    # Pauses longer than --max-pause are cut down to --keep-pause; shorter ones are left alone.
    chain.append(f"silenceremove=start_periods=1:start_threshold={a.threshold}dB:start_silence=0.05:"
                 f"stop_periods=-1:stop_duration={a.max_pause}:stop_threshold={a.threshold}dB:stop_silence={a.keep_pause}")
    if a.speed != 1:
        chain.append(f"atempo={a.speed}")
    chain += ["acompressor=threshold=-20dB:ratio=3:attack=5:release=80:makeup=2",
              "loudnorm=I=-16:TP=-1.5:LRA=9", "aresample=48000"]
    run(["-i", a.input, "-af", ",".join(chain), "-ac", "1", a.output])
    print(a.output)


def mix(a):
    inputs = ["-i", a.narration]
    count = 1
    # The mix runs to the video's end (owner, 2026-12-01: "the music cuts off even though the video is still playing"):
    # amix stops with the voice, so the voice is padded to the video length and the bed fades out on the last frames.
    pad = f",apad=whole_dur={a.length}" if a.length else ""
    graph = [f"[0:a]aresample=48000{pad},asplit=2[voice][key]"]
    layers = ["[voice]"]
    if a.music:
        inputs += ["-stream_loop", "-1", "-i", a.music]
        count += 1
        # Every bed is levelled to -16 LUFS first, so music_db means the same for any track. Gentle ducking: the old 10:1
        # duck held beds about 13 dB under narration that fills ~90% of an In My World video, inaudible on a phone
        # (owner, 2026-11-26: "I can only hear the narrator"). Measured with music_db -6: about 9 dB under the voice.
        # The voice sits on a clean bed (owner, 2026-12-01: "doesn't sound like a clean overlay ... some sort of
        # interface between them"): a 20 ms / 250 ms duck pumped the bed on every syllable. Now the duck rides phrases
        # (slow attack, long release, gentle ratio) and the bed is carved where speech lives instead.
        graph.append(f"[1:a]aresample=48000,loudnorm=I=-16:TP=-2:LRA=11,volume={a.music_db}dB,"
                     "equalizer=f=2500:t=o:w=1.5:g=-4"
                     + (f",afade=t=out:st={max(a.length - 2.5, 0):.3f}:d=2.5" if a.length else "") + "[bed]")
        graph.append("[key]highpass=f=90,lowpass=f=5000[keyf]")
        graph.append("[bed][keyf]sidechaincompress=threshold=0.04:ratio=2:attack=180:release=1400:knee=4[ducked]")
        layers.append("[ducked]")
    else:
        graph.append("[key]anullsink")
    for i, spec in enumerate(a.sfx or []):
        parts = spec.split("@")  # file@seconds or file@seconds@dB
        path, at = parts[0], parts[1]
        db = float(parts[2]) if len(parts) > 2 else a.sfx_db
        inputs += ["-i", path]
        ms = int(float(at) * 1000)
        graph.append(f"[{count}:a]aresample=48000,volume={db}dB,adelay={ms}|{ms}[sfx{i}]")
        layers.append(f"[sfx{i}]")
        count += 1
    graph.append(f"{''.join(layers)}amix=inputs={len(layers)}:duration=first:normalize=0,aresample=48000[out]")
    raw = Path(a.output).with_name(Path(a.output).stem + "_raw.wav")
    run([*inputs, "-filter_complex", ";".join(graph), "-map", "[out]", str(raw)])
    # Loudness to -14 LUFS with one fixed gain (two-pass, linear): single-pass loudnorm rode the gain of the whole mix,
    # so the bed breathed between lines.
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(raw), "-af",
                            "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                           capture_output=True, text=True).stderr
    m = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
    run(["-i", str(raw), "-af", f"loudnorm=I=-14:TP=-1.5:LRA=11:linear=true:measured_I={m['input_i']}:"
         f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
         f"offset={m['target_offset']},aresample=48000", a.output])
    raw.unlink(missing_ok=True)
    print(a.output)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("tidy")
    t.add_argument("input")
    t.add_argument("output")
    t.add_argument("--denoise", action="store_true", help="for mic recordings with hiss or room noise")
    t.add_argument("--speed", type=float, default=1.0, help="1.05-1.15 is plenty; check it on a phone")
    t.add_argument("--max-pause", type=float, default=0.35)
    t.add_argument("--keep-pause", type=float, default=0.15)
    t.add_argument("--threshold", type=float, default=-45)
    m = sub.add_parser("mix")
    m.add_argument("output")
    m.add_argument("--narration", required=True)
    m.add_argument("--music")
    m.add_argument("--music-db", type=float, default=-6, help="bed gain after levelling to -16 LUFS; -6 sits about 9 dB under the voice")
    m.add_argument("--sfx", nargs="*", help="file@seconds[@dB]")
    m.add_argument("--sfx-db", type=float, default=-6)
    m.add_argument("--length", type=float, help="video length in seconds: the mix runs to it and the bed fades out at the end")
    a = ap.parse_args()
    Path(a.output).parent.mkdir(parents=True, exist_ok=True)
    {"tidy": tidy, "mix": mix}[a.cmd](a)


if __name__ == "__main__":
    main()
