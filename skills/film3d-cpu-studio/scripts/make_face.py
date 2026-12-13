"""Merge per-line face-curves/1 files (3d-animator lipsync.py) with an idle layer into one film-length face-curves file.

usage: python make_face.py <beats.py dir> <film dir> <out.json>
Idle layer between lines: emotion holds from beats.FACE (same ARKit values the before-version keys), blinks timed by the
emotion's blink range, small eye saccades, and the look-left / look-right glances matched to the body blocking.
Lines: crossfaded in over 0.15 s so speech curves own the face while a line plays.
"""
import json, math, os, random, sys
import numpy as np

bdir, fdir, out = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, bdir); import beats as B
FPS = 60; N = int(B.DUR * FPS) + 1; t = np.arange(N) / FPS
EMO = {"puzzled": {"browOuterUp": .50, "browDown": .35, "eyeSquint": .18, "browInnerUp": .15},
       "nervous": {"browInnerUp": .45, "mouthSmile": .14, "mouthStretch": .12, "mouthPress": .12},
       "hushed": {"browInnerUp": .20, "eyeWide": .08, "mouthPress": .06, "browDown": .05},
       "excited": {"browOuterUp": .35, "browInnerUp": .30, "eyeWide": .22, "mouthSmile": .22},
       "smirk": {"mouthSmile": .22, "cheekSquint": .12, "eyeSquint": .08},
       "stunned": {"browInnerUp": .55, "eyeWide": .30, "browOuterUp": .25, "mouthFrown": .10},
       "weak": {"browInnerUp": .40, "eyeSquint": .15, "mouthFrown": .15}}
BLINK = {"puzzled": (2.5, 4.0), "nervous": (1.5, 2.5), "hushed": (2.5, 4.0), "excited": (2.0, 3.5), "smirk": (2.6, 4.5),
         "stunned": (4.0, 7.0), "weak": (2.5, 4.5)}
SIDED = {"browOuterUp", "browDown", "eyeSquint", "eyeWide", "mouthSmile", "mouthStretch", "mouthPress", "cheekSquint", "mouthFrown"}

def expand(d):
    o = {}
    for k, v in d.items():
        if k in SIDED: o[k + "Left"] = v; o[k + "Right"] = v
        else: o[k] = v
    return o

lines = {}
for lid, t0 in B.LINES:
    p = os.path.join(fdir, "face", f"{lid}.json")
    if os.path.exists(p): lines[lid] = (t0, json.load(open(p)))
names = set()
for _, d in lines.values(): names |= set(d["curves"])
for e in EMO.values(): names |= set(expand(e))
names |= {"eyeBlinkLeft", "eyeBlinkRight", "eyeYaw", "eyePitch", "headPitch", "headYaw", "headRoll"}
C = {n: np.zeros(N) for n in sorted(names)}

# 1. emotion holds with 0.35 s smooth transitions
holds = sorted(B.FACE)
for i, (h0, emo) in enumerate(holds):
    h1 = holds[i + 1][0] if i + 1 < len(holds) else B.DUR + 1
    vals = expand(EMO[emo])
    w = np.clip((t - h0) / 0.35, 0, 1) * np.clip((h1 - t) / 0.35 + 1, 0, 1)
    w = w * w * (3 - 2 * w)
    for n in C:
        if n in vals: C[n] = C[n] * (1 - w) + vals[n] * w
        elif n not in ("eyeYaw", "eyePitch", "headPitch", "headYaw", "headRoll", "eyeBlinkLeft", "eyeBlinkRight"): C[n] = C[n] * (1 - w)

def emo_at(x):
    e = holds[0][1]
    for h0, em in holds:
        if x >= h0: e = em
    return e

# 2. idle blinks and saccades (deterministic), suppressed inside lines (lines carry their own)
speech = np.zeros(N, bool)
for lid, (t0, d) in lines.items():
    speech |= (t >= t0 - 0.1) & (t <= t0 + d["duration"] + 0.1)
rnd = random.Random(7); x = 0.6; blinks = []
while x < B.DUR - 0.3:
    if not speech[int(x * FPS)]: blinks.append(x)
    lo, hi = BLINK[emo_at(x)]; x += rnd.uniform(lo, hi)
for b in blinks:   # 0.06 s close, 0.04 s hold, 0.12 s open
    for i in range(N):
        dt = t[i] - b
        v = 1 - abs(dt) / 0.06 if -0.06 <= dt <= 0 else (1.0 if dt <= 0.04 else max(0, 1 - (dt - 0.04) / 0.12))
        if -0.06 <= dt <= 0.16: C["eyeBlinkLeft"][i] = max(C["eyeBlinkLeft"][i], v); C["eyeBlinkRight"][i] = max(C["eyeBlinkRight"][i], v)
yaw = np.zeros(N); pitch = np.zeros(N); x = 0.3; cur = (0.0, 0.0)
while x < B.DUR:
    tgt = (rnd.uniform(-6, 6), rnd.uniform(-4, 2)); a = int(x * FPS); b = min(N, a + 3)
    yaw[a:] = tgt[0]; pitch[a:] = tgt[1]; x += rnd.uniform(0.7, 1.8)
# glances that lead the head turn by ~4 frames (eyes move first): look_l at 9.8 s, look_r at 10.6 s, door at 25.6 s
for g0, g1, yv in ((9.65, 10.45, 18), (10.45, 11.2, -18), (25.45, 28.7, -22)):
    m = (t >= g0) & (t < g1); yaw[m] = yv; pitch[m] = 0
def smooth(v, k=4): return np.convolve(v, np.ones(k) / k, "same")
C["eyeYaw"] = np.where(speech, C["eyeYaw"], smooth(yaw)); C["eyePitch"] = np.where(speech, C["eyePitch"], smooth(pitch))

# 3. lines: crossfade their curves in (speech owns the face while it plays)
for lid, (t0, d) in lines.items():
    fps = d["fps"]; lead = d["lead_in"]; tc = np.arange(len(next(iter(d["curves"].values())))) / fps - lead + t0
    w = np.clip((t - tc[0]) / 0.15, 0, 1) * np.clip((tc[-1] - t) / 0.15, 0, 1)
    for n, arr in d["curves"].items():
        v = np.interp(t, tc, np.asarray(arr, float), left=0, right=0)
        C[n] = C[n] * (1 - w) + v * w

res = {"format": "face-curves/1", "generator": "CP03 make_face.py (lipsync.py lines + idle layer)", "id": "film", "fps": FPS,
       "lead_in": 0.0, "duration": B.DUR, "frames": N, "curves": {n: [round(float(v), 4) for v in a] for n, a in C.items()},
       "shape_curves": [n for n in C if n not in ("eyeYaw", "eyePitch", "headPitch", "headYaw", "headRoll")],
       "angle_curves": ["eyeYaw", "eyePitch", "headPitch", "headYaw", "headRoll"],
       "lines": {lid: {"t0": t0, "qa": d.get("qa"), "emotion": d.get("emotion", {}).get("name")} for lid, (t0, d) in lines.items()},
       "idle_blinks": len(blinks)}
json.dump(res, open(out, "w"))
print(json.dumps({"curves": len(C), "frames": N, "idle_blinks": len(blinks), "lines": {k: v["emotion"] for k, v in res["lines"].items()}}))
