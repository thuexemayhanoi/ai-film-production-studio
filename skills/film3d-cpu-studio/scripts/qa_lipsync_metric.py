"""Lip-sync data check: how well mouth opening follows the voice, per line, before (Rhubarb shapes) vs after (lipsync.py).

usage: python qa_lipsync_metric.py <film dir> <out.json>
Measures the animation data that drives the face (not rendered pixels):
  r      Pearson correlation of mouth opening with the voice RMS envelope (60 fps, 50 ms window)
  lag    frame offset (60 fps) that maximises r, searched in +-8 frames; 0-2 frames early is the target (mouth leads sound)
  closed share of voiced frames where the mouth is almost shut (< 0.08): high values read as mumbling
"""
import json, os, sys
import numpy as np, soundfile as sf
D = sys.argv[1]; sys.path.insert(0, os.path.join(D, "gen")); import beats as B
FPS = 60
OPEN = {"A": 0.0, "B": 0.2, "C": 0.45, "D": 1.0, "E": 0.6, "F": 0.3, "G": 0.15, "H": 0.4, "X": 0.0}  # Rhubarb shape -> jaw opening

def rms(wav):
    a, sr = sf.read(wav, always_2d=True); a = a.mean(1); hop = sr // FPS; w = int(0.05 * sr)
    n = len(a) // hop; return np.array([np.sqrt(np.mean(a[max(0, i * hop - w // 2):i * hop + w // 2] ** 2) + 1e-12) for i in range(n)])

def corr_lag(x, y):
    best = (-2, 0)
    for lag in range(-8, 9):
        if lag >= 0: a, b = x[lag:], y[:len(y) - lag]
        else: a, b = x[:lag], y[-lag:]
        n = min(len(a), len(b)); a, b = a[:n], b[:n]
        if n > 10 and a.std() > 1e-6 and b.std() > 1e-6:
            r = float(np.corrcoef(a, b)[0, 1])
            if r > best[0]: best = (r, lag)
    return best

face = json.load(open(os.path.join(D, "face", "film_face.json")))
jaw = np.asarray(face["curves"]["jawOpen"]) + 0.5 * np.asarray(face["curves"].get("mouthLowerDownLeft", 0))
res = {}
for lid, t0 in B.LINES:
    if not lid.startswith("t"): continue
    env = rms(os.path.join(D, "voices", f"{lid}.wav")); n = len(env)
    s = int(round(t0 * FPS)); after = jaw[s:s + n]
    cues = json.load(open(os.path.join(D, "lips", f"{lid}.json")))["mouthCues"]
    before = np.zeros(n)
    for c in cues: before[int(c["start"] * FPS):int(c["end"] * FPS)] = OPEN.get(c["value"], 0)
    k = 3; before = np.convolve(before, np.ones(k) / k, "same")      # render_film blends ~0.06 s between shapes
    voiced = env > 0.25 * env.max()
    out = {}
    for name, m in (("before_rhubarb", before), ("after_lipsync", after)):
        r, lag = corr_lag(m, env)
        out[name] = {"r": round(r, 3), "lag_frames_60fps": lag, "closed_share_voiced": round(float(np.mean(m[voiced] < 0.08)), 3)}
    res[lid] = out
mean = {k: round(float(np.mean([v[k]["r"] for v in res.values()])), 3) for k in ("before_rhubarb", "after_lipsync")}
res["_mean_r"] = mean
json.dump(res, open(sys.argv[2], "w"), indent=1); print(json.dumps(res))
