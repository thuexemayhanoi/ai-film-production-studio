"""Word timings for Vietnamese TTS lines without ASR: one word = one syllable = one energy peak.

usage: python vi_syllable_words.py <line.wav> "<script text>" <words.json>
Writes [{"w", "t0", "t1"}] for lipsync.py --words. Method: 10 ms RMS envelope -> voiced spans -> pick the (N-1)
deepest valleys (>= 70 ms apart) as syllable boundaries, pauses count first. Works for monosyllabic scripts
(Vietnamese); for English/Russian use whisper word timestamps instead.
"""
import json, re, sys
import numpy as np, soundfile as sf

wav, text, out = sys.argv[1], sys.argv[2], sys.argv[3]
words = [w for w in re.findall(r"[^\s.,!?;:…\"'()\[\]-]+", re.sub(r"\[[^\]]*\]", " ", text))]
a, sr = sf.read(wav, always_2d=True); a = a.mean(1); hop = sr // 100
env = np.array([np.sqrt(np.mean(a[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(len(a) // hop)])
env = np.convolve(env, np.ones(3) / 3, "same"); thr = 0.12 * env.max(); voiced = env > thr
idx = np.flatnonzero(voiced); first, last = int(idx[0]), int(idx[-1])
# candidate boundaries: local minima inside [first, last], scored by depth relative to neighbouring peaks
cand = []
for i in range(first + 3, last - 3):
    if env[i] <= env[i - 1] and env[i] <= env[i + 1]:
        lp, rp = env[max(first, i - 15):i].max(), env[i + 1:min(last, i + 16)].max()
        depth = min(lp, rp) - env[i] + (1.0 if not voiced[i] else 0.0) * env.max()   # pauses first
        cand.append((depth, i))
cand.sort(reverse=True); chosen = []
for d, i in cand:
    if len(chosen) == len(words) - 1: break
    if all(abs(i - j) >= 7 for j in chosen): chosen.append(i)
chosen.sort(); bounds = [first] + chosen + [last + 1]
if len(bounds) - 1 != len(words):   # fallback: even split of the voiced span
    bounds = list(np.linspace(first, last + 1, len(words) + 1).astype(int))
res = []
for k, w in enumerate(words):
    s, e = bounds[k], bounds[k + 1]
    v = np.flatnonzero(voiced[s:e]); s2, e2 = (s + int(v[0]), s + int(v[-1]) + 1) if len(v) else (s, e)
    res.append({"w": w, "t0": round(s2 / 100, 3), "t1": round(e2 / 100, 3)})
json.dump(res, open(out, "w"), ensure_ascii=False); print(json.dumps({"words": len(words), "boundaries_found": len(chosen), "fallback": len(chosen) != len(words) - 1}))
