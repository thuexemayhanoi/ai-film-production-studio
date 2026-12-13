"""CP03 mix: dialogue-first mix with earshot SFX synced to the blocking, envelope ducking, gag drop-outs, -14 LUFS master.

usage: python mix_cp03.py <mix.json> <out.wav>
mix.json: {"dur", "voices": [{"wav", "t", "pan"}], "music": {"wav", "gain_db", "duck_db", "dropouts": [[t0, t1], ...]},
           "ambience": {"wav", "gain_db", "duck_db"}, "sfx": [{"wav", "t", "gain_db", "pan", "room"}]}
Rules used (vendor/skills/craft-references …/sound-design-foley + audio-mixing-mastering, earshot SKILL.md):
one SFX per visual event, synced to the frame; voice owns the centre; music ducks on the real voice envelope
(80 ms attack, 350 ms release), not on fixed line boxes; silence before a punchline is a sound decision.
"""
import json, subprocess, sys, re
import numpy as np, soundfile as sf
from scipy.signal import resample_poly, fftconvolve

SR = 48000
M = json.load(open(sys.argv[1])); OUT = sys.argv[2]; N = int(M["dur"] * SR)

def load(p):
    a, sr = sf.read(p, dtype="float32", always_2d=True)
    if sr != SR: a = resample_poly(a, SR, sr, axis=0).astype(np.float32)
    return a.mean(1)

def db(x): return 10 ** (x / 20)

def place(bus, x, t, gain=1.0, pan=0.0):
    s = int(round(t * SR)); e = min(N, s + len(x))
    if e <= s: return
    l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
    bus[s:e, 0] += x[:e - s] * gain * l * 1.414; bus[s:e, 1] += x[:e - s] * gain * r * 1.414

def env_follow(x, att=0.08, rel=0.35):
    a = np.abs(x); k = int(0.02 * SR); a = np.convolve(a, np.ones(k) / k, "same")
    ca, cr = np.exp(-1 / (att * SR / 64)), np.exp(-1 / (rel * SR / 64)); d = a[::64]; o = np.zeros_like(d); v = 0.0
    for i, s in enumerate(d): c = ca if s > v else cr; v = c * v + (1 - c) * s; o[i] = v
    return np.repeat(o, 64)[:len(x)]

voice = np.zeros((N, 2), np.float32)
for v in M["voices"]: place(voice, load(v["wav"]), v["t"], 1.0, v.get("pan", 0))
venv = env_follow(voice.mean(1)); venv /= max(1e-6, np.percentile(venv, 99)); duck_w = np.clip(venv * 3, 0, 1)

def bed(spec):
    x = load(spec["wav"]); reps = int(np.ceil(N / len(x))); x = np.tile(x, reps)[:N]
    return np.stack([x, x], 1) * db(spec["gain_db"])

mus = bed(M["music"]); g = 1 - duck_w * (1 - db(-M["music"]["duck_db"]))
t = np.arange(N) / SR; drop = np.ones(N, np.float32)
for a, b in M["music"].get("dropouts", []):     # music stops for the gag, comes back softly
    m = (t >= a) & (t < b); drop[m] = 0.0
    ramp_in = (t >= b) & (t < b + 0.6); drop[ramp_in] = (t[ramp_in] - b) / 0.6
    ramp_out = (t >= a - 0.08) & (t < a); drop[ramp_out] = (a - t[ramp_out]) / 0.08
mus *= (g * drop)[:, None]
amb = bed(M["ambience"]) * (1 - duck_w * (1 - db(-M["ambience"]["duck_db"])))[:, None]

# small-room early reflections for foley glue (synthetic 0.22 s IR, deterministic)
rng = np.random.default_rng(5); L = int(0.22 * SR); ir = rng.standard_normal(L) * np.exp(-np.arange(L) / (0.05 * SR)); ir[0] = 1.0; ir /= np.abs(ir).sum() / 2
fx = np.zeros((N, 2), np.float32)
for s in M["sfx"]:
    x = load(s["wav"])
    if s.get("room", 0) > 0: x = (1 - s["room"]) * x + s["room"] * fftconvolve(x, ir)[:len(x) + L // 2][:len(x)]
    place(fx, x, s["t"], db(s.get("gain_db", -12)), s.get("pan", 0))

mix = voice * db(-3) + mus + amb + fx
peak = np.abs(mix).max(); mix = mix / max(1.0, peak / 0.97)
raw = OUT.replace(".wav", "_raw.wav"); sf.write(raw, mix, SR, subtype="FLOAT")
j = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", raw, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                   capture_output=True, text=True).stderr
m1 = json.loads(j[j.rindex("{"):j.rindex("}") + 1])
af = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={m1['input_i']}:measured_TP={m1['input_tp']}:measured_LRA={m1['input_lra']}"
      f":measured_thresh={m1['input_thresh']}:offset={m1['target_offset']}:linear=true,aresample=48000")
subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", raw, "-af", af, "-ar", "48000", OUT], check=True)
q = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", OUT, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
I = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", q)[-1]); TP = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", q)[-1])
print(json.dumps({"lufs": I, "true_peak": TP, "sfx": len(M["sfx"]), "voices": len(M["voices"]), "dropouts": M["music"].get("dropouts", [])}))
