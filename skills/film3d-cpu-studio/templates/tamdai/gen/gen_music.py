"""Shared music bed for the A/B test (identical file in before and after): original comic motif, northern Vietnamese
pentatonic (F G A C D), physically modelled pipa + guqin from Lemo-Opuscar core/audio/pluck.py (CPU, no samples)."""
import os, sys, numpy as np, soundfile as sf
sys.path.insert(0, os.environ.get("LEMO_ROOT", os.path.expanduser("~/.film3d/lemo-opuscar"))); from core.audio import pluck as P
SR = P.SR if hasattr(P, "SR") else 48000; BPM = 104; B = 60 / BPM; DUR = 42.0
out = np.zeros(int((DUR + 3) * SR), np.float32)
def put(x, t, g):
    s = int(t * SR); e = min(len(out), s + len(x)); out[s:e] += x[:e - s] * g
motif = [("C5", 0, .5), ("D5", .5, .5), ("C5", 1, .25), ("A4", 1.25, .25), ("G4", 1.5, .5), ("A4", 2.5, .5), ("C5", 3, 1)]
answer = [("F4", 0, .5), ("G4", .5, .5), ("A4", 1, .5), ("C5", 1.5, .25), ("A4", 1.75, .25), ("G4", 2, 1), ("F4", 3, 1)]
bass = [("F2", 0), ("C3", 2)]
bar = 0
while bar * 4 * B < DUR:
    t0 = bar * 4 * B
    phrase = motif if bar % 2 == 0 else answer
    if bar % 4 != 3:                                   # every 4th bar: lead rests (space for the gag)
        for n, b, d in phrase: put(P.pluck("pipa", n, d * B + .3, vel=.55 + .1 * (b == 0)), t0 + b * B, .5)
    for n, b in bass: put(P.pluck("guqin", n, 2 * B + .6, vel=.5), t0 + b * B, .45)
    bar += 1
out = out[:int(DUR * SR)]; t = np.arange(len(out)) / SR
out *= np.minimum(1, np.minimum(t / 1.0, (DUR - t) / 2.0)).clip(0, 1)
out /= max(1e-6, np.abs(out).max()) / 0.8
sf.write(sys.argv[1], np.stack([out, out], 1), SR, subtype="PCM_24"); print("music", round(len(out) / SR, 2), "s", SR)
