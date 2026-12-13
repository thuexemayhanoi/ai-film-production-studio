"""Emit film_before.json in the existing cine3d/blender schema (unchanged workflow: Rhubarb lips, keyed face holds, static/linear cameras)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__)); import beats as B
EMO = {  # ARKit holds (same preset values the after-version uses as its emotion layer)
 "puzzled": {"browOuterUp": .50, "browDown": .35, "eyeSquint": .18, "browInnerUp": .15},
 "nervous": {"browInnerUp": .45, "mouthSmile": .14, "mouthStretch": .12, "mouthPress": .12},
 "hushed":  {"browInnerUp": .20, "eyeWide": .08, "mouthPress": .06, "browDown": .05},
 "excited": {"browOuterUp": .35, "browInnerUp": .30, "eyeWide": .22, "mouthSmile": .22},
 "smirk":   {"mouthSmile": .22, "cheekSquint": .12, "eyeSquint": .08},
 "stunned": {"browInnerUp": .55, "eyeWide": .30, "browOuterUp": .25, "mouthFrown": .10},
 "weak":    {"browInnerUp": .40, "eyeSquint": .15, "mouthFrown": .15},
}
SIDED = {"browOuterUp", "browDown", "eyeSquint", "eyeWide", "mouthSmile", "mouthStretch", "mouthPress", "cheekSquint", "mouthFrown"}
ALL = sorted({k for e in EMO.values() for k in e})
def keys(emo):
    out = {}
    for k in ALL:
        v = EMO.get(emo, {}).get(k, 0.0)
        if k in SIDED: out[k + "Left"] = v; out[k + "Right"] = v
        else: out[k] = v
    return out
def target(t):
    if t == "head": return {"bone": "head", "off": [0, 0, 0.04]}
    if t == "chest": return {"bone": "spine02", "off": [0, 0, 0.12]}
    return t
dur = json.load(open("voices/dur.json"))
film = {"fps": 24, "duration": B.DUR,
        "set": {"name": "apartment_night", "args": {"letter_img": "page.png"}},
        "actor": {"blend": "thaydo.blend", "prefix": "thaydo", "base_pose": "sit_desk"},
        "acting": [{"t": t, "pose": B.P[n]} for t, n in B.ACT],
        "face": [{"t": t, "keys": keys(e)} for t, e in B.FACE],
        "lines": [{"t": t, "lips": f"lips/{i}.json", "gain": 0.85} for i, t in B.LINES if i.startswith("t")],
        "blink": {"seed": 7, "every": [2.4, 4.6]}, "breath": 0.012,
        "shots": [], "render": {"w": 540, "h": 960, "samples": 24, "threshold": 0.03, "bounces": 4},
        "render_draft": {"w": 270, "h": 480, "samples": 12}}
for s in B.SHOTS:
    sh = {"t0": s["t0"], "t1": s["t1"], "from": s["frm"], "to": target(s["to"]), "lens": s["lens"], "fstop": s["fstop"]}
    if "move_to" in s: sh["from2"] = s["move_to"]; sh["to2"] = target(s["to"])
    film["shots"].append(sh)
json.dump(film, open("film_before.json", "w"), ensure_ascii=False, indent=1)
print("before:", len(film["acting"]), "acting keys,", len(film["face"]), "face keys,", len(film["lines"]), "lines,", len(film["shots"]), "shots")
