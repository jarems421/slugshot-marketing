r"""Sound and graphics for "Potential Man" (video 1, 2026-11-28 batch).

  python jobs/meme/potential-man-audio.py

Writes to out/takes/pm/: siren.wav and splash.wav (original synthesis), crowd reactions (our Gemini crowd library),
music.wav (five sections cut to the picture: chill bed, training, silence, showdown, silence, victory) and the
overlay PNGs (the anti-huss alert card, the anime title card, the stat card). Times are video seconds of take pm1
(the hit's slow motion adds 1.78 s from 73.63).
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import crowd_audio  # noqa: E402
from sfx import RATE, decay, noise  # noqa: E402

OUT = ROOT / "out" / "takes" / "pm"
OUT.mkdir(parents=True, exist_ok=True)
FONT = str(ROOT / "assets" / "brand" / "Kalam-Bold.ttf")
FF = crowd_audio.ffmpeg()


def mono_save(path, x, peak=0.8):
    x = np.asarray(x, dtype=float)
    x = x / max(np.abs(x).max(), 1e-9) * peak
    crowd_audio.save(path, np.stack([x, x], axis=1), peak=peak, normalise=False)


# ---- original synthesis ----
def siren(seconds=1.15):
    t = np.arange(int(seconds * RATE)) / RATE
    f = np.where((t * 4) % 2 < 1, 960, 720)  # a two-tone alarm, four switches a second
    ph = 2 * np.pi * np.cumsum(f) / RATE
    x = np.sign(np.sin(ph)) * 0.35 + np.sin(ph) * 0.65
    return x * np.minimum(1, t / 0.02) * np.minimum(1, (seconds - t) / 0.05)


def splash(seconds=1.6):
    t = np.arange(int(seconds * RATE)) / RATE
    body = noise(t, 200, 5000) * decay(t, 0.004, 0.35)
    low = noise(t, 40, 300) * decay(t, 0.01, 0.25) * 1.4
    rng = np.random.default_rng(3)
    drops = np.zeros_like(t)
    for at in rng.uniform(0.15, 1.3, 14):
        i = int(at * RATE)
        n = int(0.05 * RATE)
        f = rng.uniform(900, 2200)
        tt = np.arange(n) / RATE
        drops[i:i + n] += np.sin(2 * np.pi * f * tt * (1 + 2 * tt)) * np.exp(-tt / 0.012) * rng.uniform(0.1, 0.3)
    return body + low + drops


mono_save(OUT / "siren.wav", siren(), 0.7)
mono_save(OUT / "splash.wav", splash(), 0.9)

# ---- crowd reactions (our Gemini crowd library, seeded) ----
for name, kind, n, secs, seed in (("gasp", "gasp", 9, 3.0, 11), ("gasp2", "gasp", 9, 3.0, 12), ("laugh", "laugh", 8, 4.0, 13),
                                  ("cheer", "cheer", 9, 4.5, 14), ("ooh", "ooh", 6, 3.0, 15)):
    crowd_audio.save(OUT / f"crowd_{name}.wav", crowd_audio.crowd(kind, n, secs, seed=seed, spread=0.25), peak=0.8)
crowd_audio.save(OUT / "crowd_run.wav", crowd_audio.murmur(3.5, density=7, seed=9, distance=0.2), peak=0.7)

# ---- music: five sections cut to the picture ----
M = ROOT / "assets" / "music"
SECTIONS = [  # file, start, end (video s), fade in, fade out
    (M / "M2a-cavern-sneak-chill-nature-subtle.wav", 3.0, 37.85, 0.3, 0.25),
    (M / "S01-upbeat-fun.mp3", 37.85, 53.55, 0.02, 0.6),
    (M / "S06-showdown.mp3", 55.33, 73.63, 0.02, 0.12),
    (M / "S07-victory.mp3", 80.43, 86.2, 0.02, 1.2),
]
inputs, chains = [], []
for i, (src, a, b, fi, fo) in enumerate(SECTIONS):
    inputs += ["-stream_loop", "-1", "-i", str(src)]
    d = b - a
    chains.append(f"[{i}:a]atrim=0:{d:.3f},asetpts=PTS-STARTPTS,aformat=sample_rates={RATE}:channel_layouts=stereo,"
                  f"afade=t=in:d={fi},afade=t=out:st={d - fo:.3f}:d={fo},adelay={int(a * 1000)}|{int(a * 1000)}[m{i}]")
mix = "".join(f"[m{i}]" for i in range(len(SECTIONS)))
graph = ";".join(chains) + f";{mix}amix=inputs={len(SECTIONS)}:normalize=0,apad=whole_dur=86.2[out]"
subprocess.run([FF, "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "[out]", "-t", "86.2", str(OUT / "music.wav")],
               check=True)

# ---- overlays (1080x1920 PNGs, composited over the picture in the edit) ----
W, H = 1080, 1920


def text(d, xy, s, size, fill, stroke=10, anchor="mm", sfill=(14, 10, 22)):
    f = ImageFont.truetype(FONT, size)
    d.text(xy, s, font=f, fill=fill, anchor=anchor, stroke_width=stroke, stroke_fill=sfill)


# the alert card: red frame and banner (flashed on and off in the edit), "HUSS HUSS HUSS" for the clip's gap
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rectangle([0, 0, W, H], fill=(210, 0, 20, 70))
for k in range(26):
    d.rectangle([k, k, W - 1 - k, H - 1 - k], outline=(255, 30, 40, 255 - k * 6))
d.rectangle([0, 330, W, 560], fill=(200, 0, 20, 235))
text(d, (W // 2, 445), "⚠  ALERT  ⚠", 150, (255, 255, 255), stroke=12)
img.save(OUT / "alert.png")
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
text(d, (W // 2, 860), "HUSS HUSS HUSS", 132, (255, 236, 90), stroke=14)
d.line([(110, 980), (970, 760)], fill=(230, 20, 30, 255), width=26)  # struck through
img.save(OUT / "huss.png")
# the anime title card
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.polygon([(0, 300), (W, 250), (W, 520), (0, 570)], fill=(14, 10, 30, 215))
d.line([(0, 300), (W, 250)], fill=(140, 180, 255, 255), width=8)
d.line([(0, 570), (W, 520)], fill=(140, 180, 255, 255), width=8)
text(d, (W // 2, 395), "POTENTIAL", 160, (235, 242, 255), stroke=12)
text(d, (W // 2, 500), "MAN", 120, (140, 180, 255), stroke=10)
img.save(OUT / "title.png")
# the stat card
img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle([170, 290, 910, 560], radius=36, fill=(14, 10, 30, 225), outline=(140, 180, 255, 255), width=6)
text(d, (W // 2, 370), "WINS: 0", 104, (255, 120, 120), stroke=8)
text(d, (W // 2, 480), "POTENTIAL: ∞", 104, (140, 220, 255), stroke=8)
img.save(OUT / "stats.png")
print("wrote", OUT)
