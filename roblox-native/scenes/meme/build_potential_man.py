"""Builds roblox-native/scenes/meme/potential_man.json (video 1 of the 2026-11-28 batch, "Potential Man").
  python roblox-native/scenes/meme/build_potential_man.py
Times anchor to out/dialogue/potential-man. Sets (scouted 2026-11-28): the grove mountain's summit (Potential Man's rock),
the hub plaza (intro, the Floppy gag, the duel at the west edge over the whirlpool) and the grove floor (Goat Ku's
training). Owner's beats: intake in jobs/briefs/potential-man.md. Spec origin is the hub plaza (19, 0, 20); W() takes
world coordinates."""
import json
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
O = (19, 0, 20)
T, S = [], []


def W(x, y, z, yaw=0):
    return [round(x - O[0], 3), y, round(z - O[2], 3), yaw]


def b(time, actor, action, **kw):
    T.append({"time": time, "actor": actor, "action": action, **kw})


def shot(preset, until, **kw):
    S.append({"preset": preset, "until": until, **kw})


def early(time, by=0.05):  # shift a time or line anchor earlier
    if isinstance(time, (int, float)):
        return round(time - by, 3)
    m = re.match(r"^(L\d+(?:\.(?:start|end))?)([+-][0-9.]+)?$", time)
    return f"{m.group(1)}{float(m.group(2) or 0) - by:+.3f}"


def tp(time, actor, mark):  # off-camera reposition; finishes before the cut it hides behind
    b(early(time), actor, "move_to", mark=mark, duration=0.02)


# ---- marks (world coordinates) ----
marks = {
    "pk": W(136.9, 11.45, 0, 90),                   # sitting on the front edge of the rock in the grove pond, legs over the drop
    "mesa": W(148, 0, 0, 0),                        # a third-size copy of the spawn island's rock, floating in the pond
    "pi": W(7, 0, 1, 225),                          # plaza intro, facing the camera (south-east)
    "kid": W(15, 0, 1, 90), "kid_look": W(7, 1.8, 1), "pm_chest_i": W(7, 1.9, 1),
    "pm_down": W(4.4, 0, 1, -90),
    "pd": W(-27, 0, -24, -90), "pd_chest": W(-27, 1.9, -24), "gk": W(-13, 0, -24, 90), "gk_sky": W(-13, 48, -24, 90),
    "duel_c": W(-20, 0, -24), "fly_end": W(-68, -55.2, -27, -90), "gk_edge": W(-32.5, 0, -25, -90),
    "gk_push": W(121.5, 0.5, 13.5, -90), "gk_run_a": W(103, 1, 21, -90), "gk_run_b": W(120.5, 0.5, 15.5, -90), "gk_flop": W(122.8, 0.5, 14.8),
    "gk_hidden": W(118, 0.6, 30, 0),
    "shadow_hide": W(-4, -60, -12, 225), "shadow_intro": W(-1, 0, -8, 225),
    "shadow_low": W(-35, -70, -24, -90), "shadow_up": W(-35, -3, -24, -90),
    "ram_hide": W(-8, -60, -30), "ram_grin": W(-30.5, 0, -28.5, 200),
    "away": W(30, 1.8, 8), "lens_i": W(20, 2.5, 14),
}
# the hangout crowd (north of the duel) and their ring spots round the duel (radius 11, open to the camera and the void)
CROWD = ["kai", "raf", "mira", "juno", "nova", "egg_gojo", "egg_sukuna", "egg_vegeta", "dex"]
HOME = {"kai": (-22, -11), "raf": (-16, -7), "mira": (-10, -12), "juno": (-4, -7), "nova": (-25, -4),
        "egg_gojo": (-12, -2), "egg_sukuna": (-5, -15), "egg_vegeta": (-18, -15), "dex": (15, 1)}
for i, who in enumerate(CROWD):
    a = math.radians(50 + i * 22.5)
    x, z = -20 + 11 * math.sin(a), -24 + 11 * math.cos(a)
    yaw = math.degrees(math.atan2(-(-20 - x), -(-24 - z)))  # face the duel
    marks[f"ring_{who}"] = W(round(x, 2), 0, round(z, 2), round(yaw, 1))
    if who != "dex":
        hx, hz = HOME[who]
        marks[f"home_{who}"] = W(hx, 0, hz, (i * 47) % 360)

actors = {
    "potential_man": {"kind": "human", "human": "potential_man", "mark": "pk", "auto_look": False, "ground": False},
    "mesa": {"kind": "clone", "asset": "Workspace.HubArt.hub-rock", "mark": "mesa", "scale": 0.3, "ground": False, "outline": False},
    "goat_ku": {"kind": "human", "human": "goat_ku", "mark": "gk_push", "blaster": False, "loaded": "Rammstone"},
    "dex": {"kind": "human", "human": "dex", "mark": "kid", "blaster": True, "loaded": "Floppy", "auto_look": False},
    "shadow": {"kind": "slug", "species": "Inferno", "mark": "shadow_hide", "scale": 4.2, "silhouette": True,
               "ground": False, "auto_look": False, "fill": 0, "wheel": {"turns": [71.36], "above": 0.08}},
    "rammstone": {"kind": "slug", "species": "Rammstone", "mark": "ram_hide", "scale": 0.9, "ground": False, "auto_look": False},
}
for i, who in enumerate(CROWD[:-1]):
    actors[who] = {"kind": "human", "human": who, "mark": f"home_{who}", "phase": round(0.7 * i, 2), "auto_look": False}


def crowd(time, move=None, face=None, look=None, who=None, stagger=0.06, duration=None):
    for k, w in enumerate(who or CROWD):
        at = early(time, -k * stagger)  # nearest first, close together
        if look:
            b(at, w, "look", target=look)
        if move:
            b(at, w, "gesture", move=move, **({"duration": duration} if duration else {}))
        if face:
            b(at, w, "express", set=face, ease=0.15)


# ============ HOOK + INTRO: the summit ============
# L1-L2 the alert card sits over this: the mountain from the grove floor, a tiny figure on top.
shot("close_up", "L3.start", target="potential_man", size=7, side=11, eye=-1.5, headroom=0.6, fov=60)
b(0.0, "potential_man", "gesture", move="sit", duration=7.4)
b(0.0, "potential_man", "gesture", move="arms_crossed", duration=7.4)
b(0.0, "potential_man", "express", set={"squint": 2.0, "smirk": 0.7}, ease=0.05)
# L3 "In my town, there's a guy everyone calls... Potential Man." Low orbit round him on the rock.
shot("orbit_reveal", "L3.end+0.2", target="potential_man", radius=11, height=-1.0, **{"from": -55, "to": 15}, fov=50)

# ============ PLAZA: the claims ============
tp("L3.end+0.18", "potential_man", "pi")
b(early("L3.end+0.18"), "potential_man", "express", set={"squint": 0.45, "smirk": 0.7}, ease=0.02)
# L4 "He claims he's the strongest fighter in the WHOLE cavern." Wide: him posing, the town walking past.
shot("wide", "L4.end+0.2", target="potential_man", size=5.2, side=8, fov=46)
b("L4.start", "potential_man", "gesture", move="arms_crossed", duration=6.0)
for k, (who, dest) in enumerate((("kai", (-12, -5)), ("raf", (-24, -12)), ("juno", (-14, -14)), ("nova", (-6, -3)))):
    marks[f"walk_{who}"] = W(dest[0], 0, dest[1], 0)
    b(f"L4.start+{0.2 + 0.4 * k:.1f}", who, "move_to", mark=f"walk_{who}")
# L5 POTENTIAL "I haven't even used one percent." Eyes closed, straight to us.
shot("medium", "L5.end+0.2", target="potential_man", size=2.2, side=6, fov=40)
b("L5.start-0.2", "potential_man", "look", target="lens_i")
b("L5.start", "potential_man", "express", set={"squint": 2.0, "smirk": 0.9}, ease=0.2)
# L6 "And whenever he's losing, he says he'll summon his strongest slug." Him, then the camera finds the shadow.
shot("medium", "L6.start+2.25", target="potential_man", size=2.6, side=32, fov=40)
b("L6.start", "potential_man", "express", set={"squint": 0.5, "smirk": 0.6}, ease=0.3)
tp("L6.start+2.23", "shadow", "shadow_intro")
shot("push_in", "L6.end+0.2", target="shadow", from_size=1.7, size=1.15, side=0, eye=-0.35, headroom=0.05, fov=46)
tp("L6.end+0.18", "shadow", "shadow_hide")
# L7 POTENTIAL "If I summon it... it's over." Close, the sign.
shot("close_up", "L7.end+0.2", target="potential_man", size=1.6, side=16, fov=36)
b("L7.start", "potential_man", "gesture", move="hand_sign", duration=3.2)
b("L7.start", "potential_man", "express", set={"squint": 0.8, "smirk": 0.4, "angry": 0.3}, ease=0.3)
b("L7.start", "potential_man", "look", target="lens_i")
# L8 "Nobody. Has ever. Seen it." The town shrugs.
shot("wide", "L8.end+0.2", target="mira", size=4.2, side=20, fov=44)
for who in ("kai", "raf", "mira", "juno"):
    b("L8.start-0.6", who, "face", target="pi", duration=0.5)
    b("L8.start-0.1", who, "look", target="potential_man")
b("L8.start+0.9", "mira", "gesture", move="shrug", duration=1.4)
b("L8.start+1.0", "raf", "gesture", move="head_shake", duration=1.4)
b("L8.start+1.1", "kai", "gesture", move="shrug", duration=1.4)
b("L8.start+1.2", "juno", "gesture", move="tilt", duration=1.4)

# ============ The Floppy gag ============
b(early("L8.end+0.18"), "potential_man", "face", target="kid", duration=0.02)
b(early("L8.end+0.18"), "potential_man", "look", target="kid_look")
# L9 "Last week, a kid shot Floppy at him." Over the kid's shoulder.
shot("over_shoulder", "L9.end+0.25", **{"from": "potential_man"}, target="dex", shoulder=1, back=2.4, offset=1.3, eye=0.35, fov=50)
b("L9.start+0.2", "dex", "aim", target="pm_chest_i", duration=1.2)
b("L9.start+0.95", "dex", "shoot", slug="Floppy", target="pm_chest_i", speed=5.5)  # 8 studs: lands ~1.45 s later
# L10 "Seven damage. He went DOWN." Profile: the tap, then he goes down by himself.
shot("medium", "L10.end+0.25", target="potential_man", size=3.0, side=35, fov=42)
b("L10.start+0.05", "potential_man", "gesture", move="flinch", weight=0.5)
b("L10.start+0.1", "potential_man", "express", set={"react": 0.6, "smirk": 0}, ease=0.1)
b("L10.start+1.35", "potential_man", "move_to", mark="pm_down", gait="fly", duration=0.5, arc=0.6, tumble=86)
b("L10.start+1.35", "potential_man", "gesture", move="hands_up", weight=0.8, duration=0.5)
# L11 POTENTIAL "I let him win." Flat on his back, perfectly calm.
shot("close_up", "L11.end+0.25", target="potential_man", size=1.6, side=-80, eye=0.4, fov=38)
b("L11.start-0.2", "potential_man", "express", set={"react": 0, "squint": 0.5, "smirk": 0.8}, ease=0.3)
# L12 "The whole town is SICK of him." The town, fed up.
tp("L11.end+0.23", "potential_man", "pi")
shot("wide", "L12.end+0.2", target="raf", size=4.0, side=-15, fov=44)
b("L12.start", "mira", "gesture", move="facepalm", duration=1.6)
b("L12.start+0.15", "raf", "gesture", move="disagree", duration=1.5)
b("L12.start+0.3", "kai", "gesture", move="head_shake", duration=1.5)
b("L12.start+0.2", "juno", "express", set={"squint": 0.8, "smirk": 0}, ease=0.2)
# L13 POTENTIAL "Tell Goat Ku I'll fight him. Whenever." Hands in pockets, looking away.
shot("medium", "L13.end+0.25", target="potential_man", size=2.4, side=24, fov=40)
b("L13.start-0.1", "potential_man", "gesture", move="hands_pockets", duration=3.8)
b("L13.start", "potential_man", "look", target="away")
b("L13.start", "potential_man", "express", set={"squint": 0.6, "smirk": 1.0}, ease=0.3)

# ============ TRAINING ============
tp("L13.end+0.23", "potential_man", "pk")
b(early("L13.end+0.23"), "potential_man", "express", set={"squint": 2.0, "smirk": 0.7}, ease=0.02)
b(early("L13.end+0.23"), "potential_man", "look", target="none")
b(early("L13.end+0.23"), "potential_man", "gesture", move="sit", duration=16)
b(early("L13.end+0.23"), "potential_man", "gesture", move="arms_crossed", duration=16)
# L14 "So Goat Ku trained. A thousand push-ups. Every single day." Split: him resting up top, Goat Ku below.
shot("split", "L14.end+0.25", views=[
    {"preset": "medium", "target": "potential_man", "size": 2.6, "side": 20, "fov": 40},
    {"preset": "medium", "target": "goat_ku", "size": 2.8, "side": 60, "eye": 0.8, "headroom": 0.5, "fov": 42}])
b("L14.start-0.4", "goat_ku", "gesture", move="pushup", duration=5.0)
b("L14.start-0.4", "goat_ku", "express", set={"angry": 0.4, "smile": 0.2}, ease=0.2)
# L15 "Potential Man trained too. He sat on a rock." The mountain from below; "With his eyes closed." close.
shot("close_up", "L15.start+2.95", target="potential_man", size=6, side=-18, eye=-1.3, headroom=0.5, fov=58)
shot("close_up", "L15.end+0.25", target="potential_man", size=1.5, side=12, fov=34)
# L16 "Goat Ku ran laps round the entire cavern until his legs gave up." Running, then flat on his face.
tp("L15.end+0.23", "goat_ku", "gk_run_a")
shot("follow", "L16.start+3.05", target="goat_ku", offset=[11, 4, 5], look=[0, 0.6, -2], fov=50)
b("L16.start", "goat_ku", "move_to", mark="gk_run_b", gait="run", speed=8.5)
b("L16.start", "goat_ku", "express", set={"angry": 0.5, "smile": 0.4, "open": 0.4}, ease=0.2)
shot("medium", "L16.end+0.25", target="goat_ku", size=2.8, side=60, eye=0.5, fov=44)
b("L16.start+3.15", "goat_ku", "move_to", mark="gk_flop", gait="fly", duration=0.45, arc=0.5, tumble=-84)
b("L16.start+3.6", "goat_ku", "express", set={"squint": 2.0, "angry": 0, "open": 0.6}, ease=0.2)
# L17 "Potential Man visualised winning." Eyes closed, the smirk grows.
shot("push_in", "L17.end+0.25", target="potential_man", from_size=2.0, size=1.3, side=-10, fov=34)
b("L17.start+0.8", "potential_man", "express", set={"smirk": 1.0, "smile": 0.5}, ease=0.8)

# ============ THE DUEL ============
tp("L17.end+0.23", "potential_man", "pd")
tp("L17.end+0.23", "goat_ku", "gk_sky")
b(early("L17.end+0.23"), "potential_man", "express", set={"squint": 0.5, "smirk": 0.6, "smile": 0}, ease=0.02)
b(early("L17.end+0.23"), "potential_man", "look", target="none")
b(early("L17.end+0.23"), "goat_ku", "express", set={"squint": 0, "open": 0, "smile": 0.8, "angry": 0}, ease=0.02)
for who in CROWD[:-1]:
    tp("L17.end+0.23", who, f"home_{who}")
tp("L17.end+0.23", "dex", "home_dex_n")
marks["home_dex_n"] = W(-1, 0, -12, 200)
# L18 "Then, one day, Goat Ku LANDED." Side-on: Potential Man left, Goat Ku drops in on the right.
shot("wide", "L18.end+0.25", target="potential_man", size=4.5, side=180, eye=0.4, fov=50)  # from behind him: side-on two-shots don't fit 9:16
b("L18.start+1.25", "goat_ku", "move_to", mark="gk", gait="fly", duration=0.42, arc=0)
b("L18.start+1.67", "goat_ku", "gesture", move="land", weight=1.0)
b("L18.start+1.0", "potential_man", "look", target="gk_sky")
b("L18.start+1.7", "potential_man", "look", target="goat_ku")
crowd("L18.start+1.75", move="disbelief", face={"open": 0.8, "smile": 0}, look="goat_ku", stagger=0.05)
# L19 GOATKU "Hey! You're the strong guy, right? Let's fight!"
shot("medium", "L19.end+0.25", target="goat_ku", size=2.4, side=30, fov=40)
b("L19.start", "goat_ku", "gesture", move="wave", mask="upper", duration=1.2)
b("L19.start", "goat_ku", "look", target="potential_man")
b("L19.start", "goat_ku", "express", set={"smile": 1.0, "open": 0}, ease=0.2)
b("L19.start+2.1", "goat_ku", "gesture", move="cheer", duration=1.0)
# L20 "The whole town ran to watch." Everyone runs to a ring round them.
shot("wide", "L20.end+0.25", target="goat_ku", size=9, side=-20, eye=1.2, fov=50)
for k, who in enumerate(CROWD):
    b(f"L20.start-{0.25 - 0.03 * k:.2f}", who, "move_to", mark=f"ring_{who}", gait="run")
    b(f"L20.start+1.9", who, "look", target="duel_c")
crowd("L20.start", face={"open": 0.3, "smile": 0.5})
# L21 POTENTIAL "Fine. You've forced me... to summon... my strongest slug."
shot("close_up", "L21.start+3.4", target="potential_man", size=1.8, side=28, fov=36)
b("L21.start", "potential_man", "look", target="goat_ku")
b("L21.start", "potential_man", "express", set={"squint": 0.6, "smirk": 1.0}, ease=0.3)
shot("push_in", "L21.end+0.2", target="potential_man", from_size=3.2, size=1.7, side=20, eye=-0.25, fov=38)
b("L21.start+3.45", "potential_man", "gesture", move="hand_sign", duration=8.4)
b("L21.start+3.5", "potential_man", "express", set={"angry": 0.4, "squint": 1.0}, ease=0.4)
b("L21.start+0.5", "goat_ku", "equip")
b("L21.start+0.5", "goat_ku", "look", target="potential_man")
# L22 "The shadow rose. The wheel turned..." Over Goat Ku's shoulder: the shadow climbs out of the void behind him.
tp("L21.end+0.18", "shadow", "shadow_low")
shot("over_shoulder", "L22.end+0.2", **{"from": "goat_ku"}, target="potential_man", shoulder=1, back=2.8, offset=1.7, eye=0.3, fov=52)
b("L22.start", "shadow", "move_to", mark="shadow_up", duration=1.4)
crowd("L22.start+0.4", move="cower", face={"open": 0.7, "smile": 0}, look="shadow", who=CROWD[:6])
b("L22.start+0.6", "goat_ku", "look", target="shadow")
b("L22.start+0.6", "goat_ku", "express", set={"smile": 0.6, "react": 0.3}, ease=0.3)
# L23 GOATKU "Go, Rammstone!" fires.
shot("medium", "L23.end+0.1", target="goat_ku", size=2.4, side=35, fov=42)
b("L23.start-0.4", "goat_ku", "aim", target="pd_chest", duration=1.2)
b("L23.start-0.3", "goat_ku", "look", target="potential_man")
b("L23.start+0.35", "goat_ku", "shoot", slug="Rammstone", target="pd_chest", speed=14)  # 14 studs: lands 1.0 s later
HIT = 72.40 + 0.35 + 1.0
# the hit, side-on, in slow motion; he folds and flies off the island
shot("over_shoulder", HIT + 0.95, **{"from": "goat_ku"}, target="potential_man", shoulder=1, back=3.5, offset=1.4, eye=0.4, fov=55, shake=0.2)
b(HIT, "potential_man", "gesture", move="flinch", weight=1.0)
b(HIT, "potential_man", "express", set={"react": 1.0, "smirk": 0, "squint": 0, "open": 1.0, "angry": 0}, ease=0.05)
b(HIT + 0.03, "potential_man", "move_to", mark="fly_end", gait="fly", duration=2.1, arc=7, tumble=-360)
b(HIT + 0.05, "shadow", "move_to", mark="shadow_low", duration=0.02)  # gone the instant he's hit
crowd(HIT + 0.1, move="disbelief", face={"open": 0.9, "smile": 0}, look="potential_man", stagger=0.03)
# the long fall into the whirlpool, from the island's edge
shot("static_wide", HIT + 2.45, target="fly_end", distance=29, height=50, fov=52)
SPLASH = HIT + 0.03 + 2.1
T.append({"time": SPLASH, "cue": {"type": "vfx", "effect": "burst", "actor": "potential_man"}})
# L24 "He's still in the water." From above: him in the glowing water, still smug.
tp("L24.start-0.3", "goat_ku", "gk_edge")
tp("L24.start-0.3", "rammstone", "ram_grin")
shot("close_up", "L24.end+0.2", target="potential_man", size=2.2, side=0, eye=0.8, fov=40)
b("L24.start-0.25", "potential_man", "express", set={"react": 0, "open": 0, "squint": 0.6, "smirk": 0.7}, ease=0.3)
b("L24.start-0.25", "potential_man", "look", target="lens_i")
# L25 GOATKU "Bye bye!" At the edge, waving down; Rammstone grins beside him.
shot("close_up", "L25.end+0.3", target="goat_ku", size=3.0, side=-15, eye=-0.45, fov=42)
b("L25.start-0.1", "goat_ku", "gesture", move="wave", mask="upper", duration=1.4)
b("L25.start-0.1", "goat_ku", "look", target="fly_end")
b("L25.start-0.3", "rammstone", "look", target="camera")
b("L25.start", "rammstone", "express", set={"react": 1, "smile": 1}, ease=0.2)
# L26 "Goat Ku trained." The ring cheers; "Potential Man just... had potential." Him in the water, blinking.
tp("L26.start", "rammstone", "ram_hide")
shot("wide", "L26.start+1.95", target="goat_ku", size=6, side=40, eye=0.5, fov=50)
crowd("L26.start", move="cheer", face={"smile": 1, "open": 0.5}, look="goat_ku", who=CROWD[:6])
crowd("L26.start+0.1", move="laugh", face={"smile": 1, "open": 0.5}, look="goat_ku", who=CROWD[6:])
b("L26.start+0.2", "goat_ku", "gesture", move="hands_up", duration=1.6)
shot("close_up", "L26.end+1.2", target="potential_man", size=1.8, side=8, eye=0.6, fov=36)
b("L26.start+2.6", "potential_man", "express", set={"smirk": 0.9, "squint": 0.7}, ease=0.4)

# nudged off cracks to the nearest clean floor (tools/floormap.py standable), world x, z
FIX = {"home_egg_gojo": (-12.0, 1.0), "home_kai": (-21.8, -10.6), "home_raf": (-15.5, -7.0),
       "ram_hide": (-8.0, -28.5), "ring_dex": (-28.4, -34.1), "ring_egg_vegeta": (-24.0, -35.5), "ring_nova": (-14.4, -32.4),
       "walk_kai": (-12.5, -5.9), "walk_raf": (-23.8, -11.6), "ram_grin": (-32.2, -27.5)}
for k, (x, z) in FIX.items():
    m = marks[k]
    marks[k] = W(x, m[1], z, m[3] if len(m) > 3 else 0)

spec = {
    "id": "potential_man",
    "note": "video 1, 2026-11-28 batch: Potential Man meme parody (owner's idea and beats); summit -> plaza -> grove -> duel over the whirlpool",
    "format": "vertical",
    "truth": {"mode": "staged_fiction", "source": "staged_runtime", "gameplay_mechanics": "fictional", "match_outcome": "n/a",
              "label": "Fictional story"},
    "dialogue": "out/dialogue/potential-man/dialogue.json",
    "set": {"kind": "place", "origin": list(O), "yaw": 0},
    "marks": marks, "actors": actors,
    "ambient": {"seed": 28, "clear": ["pi", "kid", "pd", "gk", "duel_c"], "clear_radius": 4,
                "groups": [{"zone": [-15, -42, 5, -28], "people": 0, "slugs": 4, "activities": ["stroll"]},
                           {"zone": [-6, -38, 6, -26], "people": 2, "slugs": 1, "activities": ["show_off"], "until": "L17.end"}]},
    "slowmo": [{"from": HIT - 0.12, "until": HIT + 0.55, "rate": 0.25, "ramp": 0.06}],
    "shots": S, "timeline": T,
    "capture": {"ui": "hidden", "sample": 0.5},
}
out = ROOT / "roblox-native" / "scenes" / "meme" / "potential_man.json"
out.write_text(json.dumps(spec, indent=1), encoding="utf-8")
print(out, len(S), "shots", len(T), "beats")
