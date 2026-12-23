r"""The huss alert: one standalone emergency-broadcast clip, put in front of any video (owner, 2026-12-01).

History. v1 (a takeover card over the grove): the alarm "sounds like a fire alarm ... a sharp screech", the huss was
the soundboard clip, and it should be "a Roblox avatar saying 'This is not...' with stuff around it". v2 (Kai to camera,
our narrator's voice, broadcast graphics, a soft hi-lo siren) was "a lot better", but "the alarm sounds shit again ...
not punchy enough, but I don't want it to be sharp", "the narrator's voice just seems very dead and flat", and "you
don't need to keep doing the Potential Man. Just do a separate clip of just the alarm ... the same clip every time".

v3:
- the picture is Kai presenting the alert to camera (scene roblox-native/scenes/meme/pm_alert.json, filmed live as
  take pm_alert_v02), lip-synced to the narrator's voice (cast ANCHOR, jobs/dialogue/pm-alert.txt), now performed with
  real panic (three Gemini takes a line, the liveliest kept; a blind check rated it 8/10 for emotion against v2's 4);
- the broadcast graphics frame him (no game name: the reveal lock is on): hazard stripes, an EMERGENCY ALERT header, a lower-third bar that slams from
  "THIS IS NOT A HUSS VIDEO" to "SIT DOWN.", a ticker, and a red edge pulse on the alarm's hits;
- the alarm is a low two-tone klaxon: rounded brass-like chords (triangle and saw, filtered under 1.8 kHz, so no
  screech) on an 808 sub and a punch transient on every hit, so it lands hard without being shrill;
- it is its own master, not spliced into another video: drop it in front of anything.

  python jobs/meme/huss-alert.py

Writes out/takes/huss_alert/ (klaxon, picture, mix) and exports/SS_<date>_SKIT_HussAlert_Intro_V<next>_MASTER.mp4,
registered on the dashboard. Signs are drawn as shapes, never font glyphs.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import crowd_audio  # noqa: E402
from sfx import RATE  # noqa: E402

FF = crowd_audio.ffmpeg()
W, H, FPS = 1080, 1920, 30
OUT = ROOT / "out" / "takes" / "huss_alert"
TAKE = ROOT / "out" / "takes" / "pm_alert_v02.mp4"
VOICE = ROOT / "out" / "dialogue" / "pm-alert" / "dialogue.json"
IMPACT = "C:/Windows/Fonts/impact.ttf"
BAHN = "C:/Windows/Fonts/bahnschrift.ttf"
RED, YELLOW, WHITE, INK = (214, 10, 30), (255, 210, 63), (255, 255, 255), (12, 8, 16)


def font(path, size):
    return ImageFont.truetype(path, size)


def lowpass(x, hz, poles=2):
    a = math.exp(-2 * math.pi * hz / RATE)
    for _ in range(poles):
        y = np.empty_like(x)
        acc = 0.0
        for i, v in enumerate(x):
            acc = (1 - a) * v + a * acc
            y[i] = acc
        x = y
    return x


def load(path):
    raw = subprocess.run([FF, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    x = np.frombuffer(raw, np.float32).astype(np.float64)
    return x / np.max(np.abs(x))


HITS = [0.0, 0.38, 0.76, 1.14]  # the klaxon's four hits (the red edge pulses on them)


def klaxon():
    """A low two-tone klaxon: A and G chords (root an octave under the voice), each hit a rounded brass-like blare
    (triangle and detuned saw, filtered before and after a soft drive, so nothing above ~1.8 kHz), an 808 sub that
    drops into the note, and a low-passed punch transient (CC0 impactPunch_heavy_000)."""
    punch = lowpass(load(ROOT / "assets" / "sfx" / "library" / "impacts" / "impactPunch_heavy_000.wav"), 2500)

    def tri(f, t):
        ph = f * t
        return 2 * np.abs(2 * (ph - np.floor(ph + 0.5))) - 1

    def saw(f, t):
        ph = f * t
        return 2 * (ph - np.floor(ph + 0.5))

    def hit(dur, chord):
        t = np.arange(int(dur * RATE)) / RATE
        x = sum(0.25 * (saw(f * 0.995, t) + saw(f * 1.005, t)) + 0.75 * tri(f, t) for f in chord) / len(chord)
        x = x * np.minimum(1, t / 0.004) * np.clip((dur - t) / 0.09, 0, 1)
        x = lowpass(np.tanh(1.4 * lowpass(x, 1300)) / np.tanh(1.4), 1800)
        st = np.arange(int(min(dur + 0.25, 0.8) * RATE)) / RATE
        sub = np.tanh(1.5 * np.sin(2 * np.pi * np.cumsum(48 + 90 * np.exp(-st / 0.025)) / RATE) * np.exp(-st / 0.3))
        y = np.zeros(max(len(x), len(sub)))
        y[: len(x)] += 0.9 * x
        y[: len(sub)] += 0.85 * sub
        y[: len(punch)] += 0.45 * punch[: len(y)]
        return y

    high, low = (55, 110, 130.8, 164.8), (49, 98, 116.5, 146.8)
    parts = [hit(0.3, high), hit(0.3, low), hit(0.3, high), hit(0.8, low)]
    out = np.zeros(int(2.2 * RATE))
    for at, x in zip(HITS, parts):
        i = int(at * RATE)
        out[i:i + len(x)] += x[: len(out) - i]
    return out / np.max(np.abs(out)) * 0.89


def warning(d, cx, cy, size, fill=YELLOW, ink=INK):
    h = size * math.sqrt(3) / 2
    d.polygon([(cx, cy - h * 0.62), (cx + size / 2, cy + h * 0.38), (cx - size / 2, cy + h * 0.38)], fill=fill, outline=ink,
              width=max(3, size // 14))
    d.rounded_rectangle([cx - size * 0.05, cy - h * 0.30, cx + size * 0.05, cy + h * 0.08], radius=size * 0.04, fill=ink)
    d.ellipse([cx - size * 0.06, cy + h * 0.15, cx + size * 0.06, cy + h * 0.27], fill=ink)


def stripes(d, y0, y1, shift):
    d.rectangle([0, y0, W, y1], fill=INK)
    step = 60
    for x in range(-2 * step + int(shift) % (2 * step), W + 2 * step, 2 * step):
        d.polygon([(x, y1), (x + step, y1), (x + step + (y1 - y0), y0), (x + (y1 - y0), y0)], fill=YELLOW)


def centred(d, y, s, f, fill, stroke=8, dx=0):
    d.text((W // 2 + dx, y), s, font=f, fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=INK)


def overlay(i, sit_at):
    t = i / FPS
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # red edge flashing on the klaxon's hits, then a slow breath
    since = min((t - h for h in HITS if t >= h), default=9.0)
    pulse = max(math.exp(-since / 0.18) if t < 2.0 else 0.0, 0.35 + 0.35 * math.cos(2 * math.pi * 0.6 * t))
    for k in range(36):
        d.rectangle([k, k, W - 1 - k, H - 1 - k], outline=(230, 20, 40, int((150 - k * 4) * pulse)))
    stripes(d, 0, 70, i * 6)
    stripes(d, H - 70, H, -i * 6)
    # header (drops in over the first 0.2 s)
    drop = int(max(0.0, 1 - t / 0.2) * -260)
    d.rectangle([0, 150 + drop, W, 330 + drop], fill=RED + (240,))
    d.rectangle([0, 150 + drop, W, 160 + drop], fill=WHITE + (255,))
    d.rectangle([0, 320 + drop, W, 330 + drop], fill=WHITE + (255,))
    centred(d, 240 + drop, "EMERGENCY ALERT", font(IMPACT, 104), WHITE, stroke=6)
    warning(d, 86, 240 + drop, 104)
    warning(d, W - 86, 240 + drop, 104)
    d.text((W // 2, 370 + drop), "E M E R G E N C Y   B R O A D C A S T   S Y S T E M", font=font(BAHN, 32),
           fill=(240, 232, 236, 235), anchor="mm")
    # lower third: slides in at 0.7 s; "SIT DOWN." slams in with the line
    if t >= 0.7:
        slide = int(max(0.0, 1 - (t - 0.7) / 0.18) * W)
        y0, y1 = 1390, 1560
        d.rectangle([-slide, y0, W - slide, y1], fill=INK + (235,))
        d.rectangle([-slide, y0, 120 - slide, y1], fill=RED + (255,))
        warning(d, 60 - slide, (y0 + y1) // 2, 84)
        if t < sit_at:
            d.text((150 - slide, (y0 + y1) // 2 - 28), "BREAKING", font=font(BAHN, 38), fill=(255, 80, 80, 255), anchor="lm")
            d.text((150 - slide, (y0 + y1) // 2 + 26), "THIS IS NOT A HUSS VIDEO", font=font(IMPACT, 74), fill=WHITE + (255,),
                   anchor="lm")
        else:
            k = min(1.0, (t - sit_at) / 0.1)
            size = int(120 * (1.4 - 0.4 * k))
            shake = int(np.random.default_rng(i).integers(-8, 9)) if t - sit_at < 0.25 else 0
            d.text((150 + (W - 150) // 2 - 75 + shake, (y0 + y1) // 2), "SIT DOWN.", font=font(IMPACT, size),
                   fill=WHITE + (255,), anchor="mm", stroke_width=6, stroke_fill=INK)
    # ticker
    d.rectangle([0, 1650, W, 1730], fill=INK + (235,))
    d.rectangle([0, 1650, W, 1655], fill=RED + (255,))
    d.rectangle([0, 1725, W, 1730], fill=RED + (255,))
    unit = "THIS IS NOT A HUSS VIDEO   //   REPEAT   //   "
    tf = font(IMPACT, 52)
    span = d.textlength(unit, font=tf)
    d.text((-((i * 14) % span), 1690), unit * 5, font=tf, fill=(255, 80, 80, 255), anchor="lm")
    return img


def glitch(rgb, i):
    if i >= 3:
        return rgb
    rng = np.random.default_rng(i)
    out = rgb.copy()
    out[:, :, 0] = np.roll(rgb[:, :, 0], 12, axis=1)
    out[:, :, 2] = np.roll(rgb[:, :, 2], -12, axis=1)
    for _ in range(5):
        y, h = int(rng.integers(0, H - 60)), int(rng.integers(12, 60))
        out[y:y + h] = np.roll(out[y:y + h], int(rng.integers(-50, 50)), axis=1)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    lines = json.loads(VOICE.read_text(encoding="utf-8"))["lines"]
    sit_at = lines[1]["start"]
    raw = subprocess.run([FF, "-v", "error", "-i", str(TAKE), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    bg = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32)
    n = len(bg)
    silent = OUT / "picture.mp4"
    enc = subprocess.Popen([FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", str(silent)], stdin=subprocess.PIPE)
    for i in range(n):
        ov = np.asarray(overlay(i, sit_at), dtype=np.float32)
        a = ov[:, :, 3:4] / 255.0
        enc.stdin.write(glitch(np.clip(bg[i] * (1 - a) + ov[:, :, :3] * a, 0, 255).astype(np.uint8), i).tobytes())
    enc.stdin.close()
    enc.wait()
    # sound: the narrator's alert over the klaxon, mixed (and levelled to -14 LUFS) by the normal mixer
    k = klaxon()
    crowd_audio.save(OUT / "klaxon.wav", np.stack([k, k], axis=1), peak=0.89, normalise=False)
    voice = VOICE.with_name("dialogue.wav")
    mix = OUT / "mix.wav"
    seconds = n / FPS
    subprocess.run([sys.executable, str(ROOT / "scripts" / "audio.py"), "mix", str(mix), "--narration", str(voice),
                    "--sfx", f"{OUT / 'klaxon.wav'}@0@-5", "--length", f"{seconds:.3f}"], check=True, capture_output=True)
    exports = ROOT / "exports"
    old = sorted(exports.glob("SS_*_SKIT_HussAlert_Intro_V*_MASTER.mp4"))
    ver = int(old[-1].stem.split("_V")[-1].split("_")[0]) + 1 if old else 1
    stamp = __import__("datetime").date.today().strftime("%Y%m%d")
    master = exports / f"SS_{stamp}_SKIT_HussAlert_Intro_V{ver:02d}_MASTER.mp4"
    subprocess.run([FF, "-v", "error", "-y", "-i", str(silent), "-i", str(mix), "-filter_complex",
                    f"[1:a]apad,atrim=0:{seconds:.3f},aresample=48000,alimiter=limit=0.84:level=false[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", str(master)], check=True)
    sys.path.insert(0, str(ROOT / "scripts"))
    import assemble
    edit = {"concept": "HussAlert", "title": "Huss alert intro", "language": "en", "label": "",
            "_about": "Standalone emergency-broadcast intro (jobs/meme/huss-alert.py): Kai, the narrator's voice, a low "
                      "klaxon; the same clip goes in front of any video."}
    print("wrote", master)
    print(assemble.dashboard_register(edit, master, "SKIT", notes=edit["_about"]))


if __name__ == "__main__":
    main()
