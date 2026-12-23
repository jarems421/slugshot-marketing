"""Build the isolated marketing place from a snapshot of the game's integrated place.

  python roblox-native/tools/make_marketing_place.py [--source PATH]
  python roblox-native/tools/make_marketing_place.py --check     is the place behind the game, and do the patches
                                                                 still fit its latest build? Writes nothing.

1. Reads ../slugshot/build/SlugshotLobbyTraining.rbxlx (or --source) and tries every patch on it. If any no longer
   fits, all of the misfits are listed and nothing is written, so the last good place and snapshot stay a pair.
2. Saves that build as studio/SlugshotMarketing.source.rbxlx and writes studio/SlugshotMarketing.rbxlx with
   marketing-only patches:
   - SettingsStore.connect() always returns nil, "MarketingIsolated" (no DataStore access, ever);
   - ServerStorage.SlugshotMarketingMarker (StringValue) holding the token in studio/marker.json,
     plus ServerStorage.SlugshotMarketingProvenance (source hash and game commit).
Every patch must match an exact number of times or the build stops. Text-level edits only, so the
rest of the place (scripts, meshes, binary properties) is byte-for-byte the snapshot.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
STUDIO = HERE / "studio"
GAME = HERE.parent.parent / "slugshot"
DEFAULT_SOURCE = GAME / "build" / "SlugshotLobbyTraining.rbxlx"
MARKER_FILE = STUDIO / "marker.json"
OVERRIDES = STUDIO / "asset-overrides.json"
CONNECT = "function Store.connect(): (any, string?)\n"
ISOLATE = CONNECT + '\tdo return nil, "MarketingIsolated" end -- slugshot-marketing copy: DataStores disabled\n'
SERVER_STORAGE = '<Item class="ServerStorage" referent="'
# The lobby's look-only motion runs on its own clocks. Takes set workspace.FilmClock so it follows scene time instead:
# every pass and patch of a take then shows the drifting islands, and the shadows they cast, in the same place (owner,
# 2026-11-25: shadows "jittering, cut" between frames). Storm flashes and distant glints are random, so they pause in a
# frame-stepped take (workspace.FilmTimeScale set), and level-of-detail switches happen at one distance on every pass
# instead of depending on which way the camera last moved. Each edit: (module, old text, new text, times it appears).
FILM_CLOCK = '(workspace:GetAttribute("FilmClock") :: number?)'
STEPPED = 'workspace:GetAttribute("FilmTimeScale") ~= nil'
NOTE = " -- slugshot-marketing: takes drive the lobby's clock"
MODULE_EDITS = [
    ("HubMotion",
     "\tlocal t = os.clock() - gloopStarted\n\tif t < nextGloop or not HubDetail.inLobby() then\n",
     f"\tlocal film = {FILM_CLOCK}{NOTE}\n\tlocal t = film or (os.clock() - gloopStarted)\n"
     "\tif (not film and t < nextGloop) or not HubDetail.inLobby() then\n", 1),
    ("HubMotion",
     "\tnextGloop = t + (if low then LOW_MOVE_RATE else 0)\n",
     "\tnextGloop = if film then 0 else t + (if low then LOW_MOVE_RATE else 0)\n", 1),
    ("HubMotion",
     "\tlocal t = os.clock() - started\n",
     f"\tlocal film = {FILM_CLOCK}{NOTE}\n\tlocal t = film or (os.clock() - started)\n"
     "\tif film then\n\t\tnextSpiral, nextMove, nextPulse = 0, 0, 0\n\tend\n", 1),
    ("HubMotion",
     "\t\tnextSpiral = t + 1 / (if low then 20 else 30)\n",
     "\t\tnextSpiral = if film then 0 else t + 1 / (if low then 20 else 30)\n", 1),
    ("HubMotion",
     "\t\tnextMove = t + (if low then LOW_MOVE_RATE else 0)\n",
     "\t\tnextMove = if film then 0 else t + (if low then LOW_MOVE_RATE else 0)\n", 1),
    ("HubMotion",
     "\t\t\tflash(t)\n\t\t\tpulseStep(t)\n",
     "\t\t\tif not film then\n\t\t\t\tflash(t)\n\t\t\tend\n\t\t\tpulseStep(t)\n"
     "\t\t\tif film then\n\t\t\t\tnextPulse = 0\n\t\t\tend\n", 1),
    ("HubDetail", "local low = false\n", "local low = false\nlocal stepped = false -- slugshot-marketing: a frame-stepped take is filming\n", 1),
    ("HubDetail",
     "> LOD_RANGE + (if wasFar then -LOD_HYSTERESIS else LOD_HYSTERESIS)",
     "> LOD_RANGE + (if stepped then 0 elseif wasFar then -LOD_HYSTERESIS else LOD_HYSTERESIS)", 1),
    ("HubDetail", "(if detail.hidden then 0 else detail.hysteresis)", "(if detail.hidden or stepped then 0 else detail.hysteresis)", 2),
    ("HubDetail", "\t\t\tdistantGlint(camera, now)\n", "\t\t\tif not stepped then\n\t\t\t\tdistantGlint(camera, now)\n\t\t\tend\n", 1),
    ("HubDetail",
     "\tlocal now = os.clock()\n\tlocal inLobby = HubDetail.inLobby()\n",
     f"\tlocal now = os.clock()\n\tstepped = {STEPPED}\n\tif stepped then\n\t\tnextTwinkleUpdate, nextMeshUpdate = 0, 0\n\tend\n"
     "\tlocal inLobby = HubDetail.inLobby()\n", 1),
    # Tazerling's lobby sparks: the aura only; his forms already follow each shot's own TimeScale.
    ("TazerlingMotion",
     "\t\tlocal t = os.clock() % 3600\n\t\tlocal reveal",
     "\t\tlocal t = ((workspace:GetAttribute(\"FilmNow\") :: number?) or os.clock()) % 3600 -- slugshot-marketing\n\t\tlocal reveal", 1),
]


# The game's shot effects (impact sweep and chips, Floppy-style fall/wriggle/hop/burrow recovery, the transformation's
# glow fade) run on os.clock, Debris and TweenService. Takes are frame-stepped and slowed, so in the marketing copy they
# take their clock, lifetimes, tweens and randomness from SlugshotMarketing.FilmTime, which passes straight through to
# the real services outside a take (owner, 2026-11-26: reuse the game's impact and burrow in staged shots).
# RammstonePunchFx (2026-11-30): Shove Punch's meteor fist and clap in hero shots, slowed with the take.
# SlugIdle and SlugProps (2026-12-23): the slugs' own shivers, and the props they play with.
FILM_TIME_MODULES = ["ImpactFx", "FloppyRecovery", "SlugTransformation", "RammstonePunchFx", "SlugIdle", "SlugProps"]
FILM_TIME_HEADER = ('local FilmTime = (require :: any)(game:GetService("ReplicatedStorage"):WaitForChild("SlugshotMarketing")'
                    ':WaitForChild("FilmTime")) -- slugshot-marketing: takes run these effects on scene time\n')
FILM_TIME_EDITS = [("os.clock()", "FilmTime.now()"), ("Debris:AddItem(", "FilmTime.addItem("),
                   ("TweenService:Create(", "FilmTime.create("), ("Random.new()", "FilmTime.random")]
# Module-specific edits, each matched exactly once: the punch's clap ages by frame time (dt), which a frame-stepped,
# slowed take would race through; it ages by FilmTime.now() instead (os.clock outside a take, so the same in play).
FILM_TIME_EXTRA = {"RammstonePunchFx": [(
    "\tframe = RunService.RenderStepped:Connect(function(dt)\n\t\tage += dt\n",
    "\tlocal bornAt = FilmTime.now() - age\n\tframe = RunService.RenderStepped:Connect(function()\n"
    "\t\tage = FilmTime.now() - bornAt\n")]}


class Patches:
    """Applies the edits, noting every one that no longer fits so they can all be reported at once."""

    def __init__(self, text):
        self.text, self.misfits = text, []

    def swap(self, old, new, times, label):
        found = self.text.count(old)
        if found != times:
            self.misfits.append(f"{label}: expected {times}, found {found}")
        else:
            self.text = self.text.replace(old, new)

    def source(self, name):
        """(start, end) of a script's source in the place, or None (noted) unless the name is unique."""
        head = f'<string name="Name">{name}</string>'
        if self.text.count(head) != 1:
            self.misfits.append(f"{name}: expected one script of that name, found {self.text.count(head)}")
            return None
        start = self.text.index("<![CDATA[", self.text.index(head)) + len("<![CDATA[")
        return start, self.text.index("]]>", start)

    def edit(self, name, old, new, times):
        span = self.source(name)
        if not span:
            return
        src = self.text[span[0]:span[1]]
        if src.count(old) != times:
            self.misfits.append(f"{name}: expected {times} of `{old.strip().splitlines()[0].strip()}`, found {src.count(old)}")
            return
        self.text = self.text[:span[0]] + src.replace(old, new) + self.text[span[1]:]

    def film_time(self, name):
        for old, new in FILM_TIME_EXTRA.get(name, []):
            self.edit(name, old, new, 1)
        span = self.source(name)
        if not span:
            return
        src = self.text[span[0]:span[1]]
        first = src.index("\n") + 1  # after --!strict
        body = src[first:]
        if not any(old in body for old, _ in FILM_TIME_EDITS) and name not in FILM_TIME_EXTRA:
            self.misfits.append(f"{name}: nothing left that runs on the real clock; drop it from FILM_TIME_MODULES")
        for old, new in FILM_TIME_EDITS:
            body = body.replace(old, new)
        self.text = self.text[:span[0]] + src[:first] + FILM_TIME_HEADER + body + self.text[span[1]:]


def patch_game(text):
    """(patched text, misfits): the game's scripts isolated and put on film time."""
    p = Patches(text)
    p.swap(CONNECT, ISOLATE, 2, "SettingsStore.connect")
    for edit in MODULE_EDITS:
        p.edit(*edit)
    for name in FILM_TIME_MODULES:
        p.film_time(name)
    for service in ("ServerStorage", "ReplicatedStorage", "ServerScriptService"):
        if p.text.count(f'<Item class="{service}" referent="') != 1:
            p.misfits.append(f"expected exactly one {service}")
    if "SlugshotMarketing" in text:
        p.misfits.append("the source already carries marketing patches; start from a clean game build")
    return p.text, p.misfits


def game_state(source=None):
    """What the game build is: its hash, when it was made, the repo's commit and whether work was uncommitted."""
    source = Path(source or DEFAULT_SOURCE)
    git = lambda *args: subprocess.run(["git", "--no-optional-locks", "-C", str(GAME), *args], capture_output=True, text=True).stdout.strip()
    return {"source_sha256": sha256(source),
            "source_built_utc": datetime.fromtimestamp(source.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat(),
            "game_commit": git("rev-parse", "HEAD"), "game_uncommitted_files": len(git("status", "--porcelain").splitlines())}


def check(source):
    """Is the marketing place behind this game build, and would it still patch? 0 = up to date, 1 = behind, 2 = misfits."""
    state = game_state(source)
    prov = STUDIO / "provenance.json"
    built = json.loads(prov.read_text(encoding="utf-8")) if prov.exists() else {}
    current = built.get("source_sha256") == state["source_sha256"]
    print(f"game build   {state['source_built_utc']}  (commit {state['game_commit'][:7]}, {state['game_uncommitted_files']} uncommitted files)")
    print(f"our place    {built.get('built_utc', 'never built')}  (commit {built.get('game_commit', '?')[:7]})  "
          + ("up to date" if current else "BEHIND: run `ss roblox build`"))
    _, misfits = patch_game(source.read_text(encoding="utf-8"))
    print("patches      " + ("all fit" if not misfits else "DON'T FIT:\n  " + "\n  ".join(misfits)))
    return 2 if misfits else 0 if current else 1


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def marker_token():
    if MARKER_FILE.exists():
        return json.loads(MARKER_FILE.read_text(encoding="utf-8"))["token"]
    token = f"slugshot-marketing:{uuid.uuid4()}"
    MARKER_FILE.write_text(json.dumps({
        "token": token, "place_file": "SlugshotMarketing.rbxlx",
        "instance": "ServerStorage.SlugshotMarketingMarker",
        "created_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
    }, indent=1), encoding="utf-8")
    return token


class Refs:
    n = 0

    @classmethod
    def next(cls):
        cls.n += 1
        return f"mkt-{cls.n}"


def cdata(source):
    return "<![CDATA[" + source.replace("]]>", "]]]]><![CDATA[>") + "]]>"


def module(name, source, children=""):
    return (f'<Item class="ModuleScript" referent="{Refs.next()}"><Properties>'
            f'<string name="Name">{name}</string><ProtectedString name="Source">{cdata(source)}</ProtectedString>'
            f'</Properties>{children}</Item>\n')


def script(name, source):
    return (f'<Item class="Script" referent="{Refs.next()}"><Properties>'
            f'<string name="Name">{name}</string><ProtectedString name="Source">{cdata(source)}</ProtectedString>'
            f'</Properties></Item>\n')


def folder(name, children):
    return (f'<Item class="Folder" referent="{Refs.next()}"><Properties><string name="Name">{name}</string>'
            f'</Properties>{children}</Item>\n')


def package(directory, name):
    """A directory with init.luau becomes a ModuleScript whose children are the other .luau files."""
    init = (directory / "init.luau").read_text(encoding="utf-8")
    kids = "".join(module(p.stem, p.read_text(encoding="utf-8"))
                   for p in sorted(directory.glob("*.luau")) if p.name != "init.luau")
    return module(name, init, kids)


def runtime_xml(state):
    """ReplicatedStorage.SlugshotMarketing: Reel, Scene, Library and the validated scene specs."""
    sys.path.insert(0, str(Path(__file__).parent))
    import scene  # validates every spec or stops the build
    specs = scene.load_valid()
    runtime = HERE / "runtime"
    library = json.loads((HERE / "library" / "library.json").read_text(encoding="utf-8"))
    # Human face kit decal IDs (tools/faces.py, owner-approved upload): private, so kept in an ignored file.
    faces = STUDIO / "face-assets.json"
    if faces.exists():
        library["face_assets"] = json.loads(faces.read_text(encoding="utf-8"))
    library["source"] = {k: state[k] for k in ("source_sha256", "game_commit")}  # Scene.survey stamps what it read
    library = json.dumps(library)
    scenes = "".join(module(s["id"], f"return [==[{json.dumps(s)}]==]") for s in specs)
    # Cast: the RemoteFunction human actors use to ask the server (runtime/CastServer.server.luau) for rigs
    cast = f'<Item class="RemoteFunction" referent="{Refs.next()}"><Properties><string name="Name">Cast</string></Properties></Item>\n'
    body = (package(runtime / "vendor" / "Reel", "Reel") + package(runtime / "Scene", "Scene")
            + module("FilmTime", (runtime / "FilmTime.luau").read_text(encoding="utf-8"))
            + module("Library", f"return [==[{library}]==]") + folder("Scenes", scenes) + cast)
    return folder("SlugshotMarketing", body), [s["id"] for s in specs]


def string_value(ref, name, value):
    return (f'    <Item class="StringValue" referent="{ref}">\n      <Properties>\n'
            f'        <string name="Name">{name}</string>\n        <string name="Value">{value}</string>\n'
            f'      </Properties>\n    </Item>\n')


def provenance_source(source):
    """Record a portable source path when it is on the workspace drive."""
    resolved = source.resolve()
    try:
        return resolved.relative_to(HERE.parent, walk_up=True).as_posix()
    except ValueError:
        return str(resolved)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", help="use an existing snapshot instead of copying from the game build")
    ap.add_argument("--check", action="store_true", help="report only: is the place behind, do the patches still fit")
    a = ap.parse_args()
    snap = STUDIO / "SlugshotMarketing.source.rbxlx"
    source = Path(a.source) if a.source else DEFAULT_SOURCE
    if a.check:
        sys.exit(check(source))
    raw = source.read_bytes()  # one read: the snapshot and the place come from the same bytes even if the game rebuilds now
    state = game_state(source)
    state["source_sha256"] = hashlib.sha256(raw).hexdigest()
    text, misfits = patch_game(raw.decode("utf-8").replace("\r\n", "\n"))
    if misfits:
        raise SystemExit("the game changed and these patches no longer fit; nothing was written:\n  " + "\n  ".join(misfits))
    # Repaired slug textures (the game's tools/slugs/repair_textures.py): {old image id: new id}, kept in an ignored
    # file, as the IDs are private. Applies until the game's own build carries the new IDs.
    swapped = 0
    if OVERRIDES.exists():
        for old, new in json.loads(OVERRIDES.read_text(encoding="utf-8")).items():
            # whole-number matches: content links (rbxassetid://ID) and IDs in script source (Floppy's model is
            # loaded at runtime from `model = ID`)
            text, n = re.subn(rf"(?<!\d){old}(?!\d)", new, text)
            swapped += n

    i = text.find(SERVER_STORAGE)
    j = text.find("</Properties>\n", i) + len("</Properties>\n")
    commit = state["game_commit"]
    provenance = f"source=SlugshotLobbyTraining.rbxlx sha256={state['source_sha256']} game_commit={commit}"
    text = text[:j] + string_value("mkt-marker", "SlugshotMarketingMarker", marker_token()) + \
        string_value("mkt-provenance", "SlugshotMarketingProvenance", provenance) + text[j:]

    rs = '<Item class="ReplicatedStorage" referent="'
    k = text.find(rs)
    k = text.find("</Properties>\n", k) + len("</Properties>\n")
    xml, scene_ids = runtime_xml(state)
    text = text[:k] + xml + text[k:]

    sss = '<Item class="ServerScriptService" referent="'
    k = text.find("</Properties>\n", text.find(sss)) + len("</Properties>\n")
    text = text[:k] + script("SlugshotMarketingCast", (HERE / "runtime" / "CastServer.server.luau").read_text(encoding="utf-8")) + text[k:]

    out = STUDIO / "SlugshotMarketing.rbxlx"
    if source.resolve() != snap.resolve():
        snap.write_bytes(raw)
    out.write_text(text, encoding="utf-8", newline="\n")
    (STUDIO / "provenance.json").write_text(json.dumps({
        "built_utc": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "source": provenance_source(source), **state,
        "output_sha256": sha256(out),
        "patches": ["SettingsStore.connect -> MarketingIsolated (x2)", f"takes drive the lobby's clocks: {', '.join(dict.fromkeys(e[0] for e in MODULE_EDITS))}",
                    f"film time (SlugshotMarketing.FilmTime) in {', '.join(FILM_TIME_MODULES)}",
                    f"repaired slug textures: {swapped} reference(s) swapped (studio/asset-overrides.json)",
                    "ServerStorage marker + provenance",
                    "ReplicatedStorage.SlugshotMarketing runtime (Reel 4b810e9, Scene, Library, Scenes, Cast)",
                    "ServerScriptService.SlugshotMarketingCast (human actor rigs and emotes)"],
        "scenes": scene_ids,
    }, indent=1), encoding="utf-8")
    print(f"{out} built from {snap.name} (game {commit[:7]}); scenes {scene_ids}")


if __name__ == "__main__":
    main()
