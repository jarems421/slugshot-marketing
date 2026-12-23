r"""High-quality recording of the marketing Studio window (Windows Graphics Capture through FFmpeg `gfxcapture`).

  python roblox-native/tools/rec.py start media/takes/<take>.mkv     (blocks; run it in the background)
  python roblox-native/tools/rec.py stop

Why: Studio's own video_capture encodes the viewport at about 6 Mbps (fine detail smears), stops at 30 s and loses
its files when play restarts. This records only the Studio window whose title names SlugshotMarketing (not the
screen: other windows on top are not captured), without the cursor, near-lossless (NVENC QP 10, 4:2:0, when the GPU
has it; else x264 CRF 8 4:4:4; SS_REC_ENCODER=x264 forces the CPU), for as long as the take runs. Scene.film shows a magenta calibration card first, so `take.py film` crops to the viewport.
"""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STOP = ROOT / "capture" / "rec.stop"
TITLE = "SlugshotMarketing.*Roblox Studio"


def nvenc():
    out = subprocess.run(["ffmpeg", "-hide_banner", "-encoders"], capture_output=True, text=True).stdout
    return "h264_nvenc" in out


def start(out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    STOP.parent.mkdir(parents=True, exist_ok=True)
    STOP.unlink(missing_ok=True)
    grab = f"gfxcapture=window_title='{TITLE}':capture_cursor=0:max_framerate=60"
    # A live take renders at ~57 fps. CPU x264 4:4:4 kept up with frame-stepped takes (~15 fps) but dropped whole
    # seconds of a live one (lobby tour v3, 2026-12-01: 852 of 2246 frames missing); NVENC after copying each frame to
    # main memory and back still fell to ~13 fps in the heaviest shots. The GPU's encoder now reads the captured
    # textures directly (4:2:0, like the masters).
    if os.environ.get("SS_REC_ENCODER", "nvenc") == "nvenc" and nvenc():
        enc = ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "constqp", "-qp", "10"]
    else:
        grab += ",hwdownload,format=bgra,format=yuv444p"
        enc = ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "8"]
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-filter_complex", grab, *enc, str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    print(f"recording {out}", flush=True)
    while proc.poll() is None and not STOP.exists():
        time.sleep(0.2)
    if proc.poll() is None:
        proc.stdin.write(b"q")
        proc.stdin.flush()
        proc.wait(timeout=60)
    STOP.unlink(missing_ok=True)
    print(f"stopped {out} (exit {proc.returncode})", flush=True)
    return proc.returncode


def stop():
    STOP.parent.mkdir(parents=True, exist_ok=True)
    STOP.write_text("stop")
    print("stop requested")


if __name__ == "__main__":
    if sys.argv[1:2] == ["start"] and len(sys.argv) > 2:
        sys.exit(start(sys.argv[2]))
    elif sys.argv[1:2] == ["stop"]:
        stop()
    else:
        print(__doc__)
