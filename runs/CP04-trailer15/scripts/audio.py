"""Âm thanh cục bộ cho trailer CP04: thoại (Piper CLI, fallback espeak-ng), nhạc + SFX thủ tục, phụ đề SRT.

Không gọi API trả phí. Dùng:
  python audio.py --shots shots.json --work WORK [--piper-model vi.onnx]
Ghi: WORK/voice.wav, WORK/music.wav, WORK/sfx.wav, WORK/mix.wav, WORK/trailer.srt, WORK/audio.json
"""
import argparse
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy import signal

SR = 48000
ap = argparse.ArgumentParser()
ap.add_argument("--shots", required=True)
ap.add_argument("--work", required=True)
ap.add_argument("--piper-model", default="")
a = ap.parse_args()
W = Path(a.work); W.mkdir(parents=True, exist_ok=True)
spec = json.loads(Path(a.shots).read_text(encoding="utf-8"))
DUR = float(spec["format"]["duration"])
N = int(DUR * SR)
rng = np.random.default_rng(20261213)


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def read_wav(p):
    out = run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def write_wav(p, x, ch=1):
    x = np.clip(x, -1, 1)
    pcm = (x * 32767).astype("<i2")
    with wave.open(str(p), "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


# ---------- Thoại ----------
engine = None
voice = np.zeros(N, np.float32)
cues = []
for ln in spec["lines"]:
    raw = W / f"{ln['id']}_raw.wav"
    if a.piper_model and shutil.which("piper"):
        run(["piper", "--model", a.piper_model, "--output_file", str(raw), "--length_scale", "1.0",
             "--sentence_silence", "0.1"], input=ln["text"].encode("utf-8"))
        engine = "piper:" + Path(a.piper_model).name
    else:
        run(["espeak-ng", "-v", "vi", "-s", "150", "-w", str(raw), ln["text"]])
        engine = "espeak-ng:vi"
    x = read_wav(raw)
    # cắt lặng đầu/cuối
    nz = np.where(np.abs(x) > 0.01)[0]
    if len(nz):
        x = x[max(0, nz[0] - 480): nz[-1] + 2400]
    slot = float(ln["slot"])
    tempo = 1.0
    if len(x) / SR > slot:
        tempo = min(1.3, len(x) / SR / slot)
        tmp = W / f"{ln['id']}_fit.wav"
        write_wav(W / f"{ln['id']}_trim.wav", x)
        run(["ffmpeg", "-v", "error", "-y", "-i", str(W / f"{ln['id']}_trim.wav"), "-af", f"atempo={tempo:.4f}", str(tmp)])
        x = read_wav(tmp)
    x = x[: int(slot * SR)]
    # giọng trầm, ấm hơn: low-shelf nhẹ + nén mềm
    b, a_ = signal.butter(2, 90 / (SR / 2), "highpass")
    x = signal.lfilter(b, a_, x).astype(np.float32)
    x = np.tanh(x * 1.6) / np.tanh(1.6)
    x *= 0.9 / (np.max(np.abs(x)) + 1e-9)
    s0 = int(ln["at"] * SR)
    e0 = min(N, s0 + len(x))
    voice[s0:e0] += x[: e0 - s0]
    cues.append({"id": ln["id"], "start": ln["at"], "end": round(ln["at"] + (e0 - s0) / SR + 0.15, 3),
                 "text": ln["text"], "tempo": round(tempo, 3)})
for i in range(len(cues) - 1):
    cues[i]["end"] = min(cues[i]["end"], cues[i + 1]["start"] - 0.05)
cues[-1]["end"] = min(cues[-1]["end"], DUR - 0.05)

# ---------- Nhạc thủ tục (Rê thứ, drone + nhịp tim + pad) ----------
t = np.arange(N) / SR
music = np.zeros(N)
for f, g in [(36.71, 0.32), (73.42, 0.22), (110.0, 0.10)]:  # D1, D2, A2
    music += g * np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.11 * t))
chords = [(0, [146.83, 174.61, 220.0]), (3, [116.54, 146.83, 174.61]), (6, [130.81, 164.81, 196.0]),
          (9, [110.0, 138.59, 164.81]), (12, [146.83, 174.61, 220.0])]
pad = np.zeros(N)
for i, (st, fr) in enumerate(chords):
    en = chords[i + 1][0] if i + 1 < len(chords) else DUR
    m = (t >= st) & (t < en + 0.6)
    env = np.clip((t - st) / 0.8, 0, 1) * np.clip((en + 0.6 - t) / 0.6, 0, 1)
    for k, f in enumerate(fr):
        for det in (-0.6, 0.6):
            pad[m] += 0.05 * env[m] * np.sin(2 * np.pi * (f + det) * t[m] + k)
music += pad
# nhịp tim tăng dần (kick thấp)
bpm_t = 0.0
while bpm_t < DUR - 0.3:
    for off in (0.0, 0.28):
        s = int((bpm_t + off) * SR)
        L = int(0.35 * SR)
        if s + L >= N:
            break
        tt = np.arange(L) / SR
        hit = np.sin(2 * np.pi * (48 + 40 * np.exp(-tt * 25)) * tt) * np.exp(-tt * 9)
        music[s:s + L] += (0.5 if off == 0 else 0.32) * (0.5 + 0.5 * bpm_t / DUR) * hit
    bpm_t += max(0.55, 1.15 - bpm_t * 0.04)
music *= np.clip(t / 1.2, 0, 1) * np.clip((DUR - t) / 1.5, 0, 1)
music = (music / np.max(np.abs(music)) * 0.7).astype(np.float32)

# ---------- SFX thủ tục ----------
sfx = np.zeros(N)
noise = rng.standard_normal(N)
b, a_ = signal.butter(2, [120 / (SR / 2), 900 / (SR / 2)], "band")
waves = signal.lfilter(b, a_, noise) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.17 * t) ** 2)
storm_gain = np.clip((t - 8.8) / 0.4, 0, 1) * np.clip((12.2 - t) / 0.4, 0, 1)
sfx += waves * (0.10 + 0.25 * storm_gain) * (t > 2.9) * (t < 12.2)
for ev in spec["sfx"]:
    s = int(ev["at"] * SR)
    if ev["type"] == "boom":
        L = int(2.2 * SR); tt = np.arange(L) / SR
        x = np.sin(2 * np.pi * (32 + 50 * np.exp(-tt * 6)) * tt) * np.exp(-tt * 2.2) * 1.0
    elif ev["type"] == "whoosh":
        L = int(0.6 * SR); tt = np.arange(L) / SR
        nn = rng.standard_normal(L)
        bb, aa = signal.butter(2, [400 / (SR / 2), 4000 / (SR / 2)], "band")
        x = signal.lfilter(bb, aa, nn) * np.sin(np.pi * tt / 0.6) ** 2 * 0.6
        s = max(0, s - int(0.3 * SR))
    elif ev["type"] == "shimmer":
        L = int(2.5 * SR); tt = np.arange(L) / SR
        x = sum(np.sin(2 * np.pi * f * tt) * np.exp(-tt * (1.2 + i * 0.4)) for i, f in
                enumerate([1174.7, 1760.0, 2349.3, 2637.0, 3520.0])) * 0.08
        x *= np.clip(tt / 0.15, 0, 1)
    elif ev["type"] == "thunder":
        L = int(3.0 * SR); tt = np.arange(L) / SR
        nn = rng.standard_normal(L)
        bb, aa = signal.butter(3, 180 / (SR / 2), "low")
        x = signal.lfilter(bb, aa, nn) * (np.exp(-tt * 1.4) + 0.6 * np.exp(-((tt - 0.12) * 40) ** 2)) * 2.2
    else:
        continue
    e = min(N, s + len(x))
    sfx[s:e] += x[: e - s]
sfx = (sfx / (np.max(np.abs(sfx)) + 1e-9) * 0.8).astype(np.float32)

write_wav(W / "voice.wav", voice)
write_wav(W / "music.wav", music)
write_wav(W / "sfx.wav", sfx)

# Trộn: nhạc bị duck theo thoại (sidechaincompress), SFX đặt dưới thoại.
run(["ffmpeg", "-v", "error", "-y", "-i", str(W / "voice.wav"), "-i", str(W / "music.wav"), "-i", str(W / "sfx.wav"),
     "-filter_complex",
     "[0]asplit=2[v][sc];[1]volume=0.55[m];[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[md];"
     "[2]volume=0.5[s];[v]volume=1.0[vv];[vv][md][s]amix=inputs=3:normalize=0,"
     "pan=stereo|c0=c0|c1=c0,alimiter=limit=0.95[out]",
     "-map", "[out]", "-ar", str(SR), str(W / "mix.wav")])


def ts(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


srt = "".join(f"{i}\n{ts(c['start'])} --> {ts(c['end'])}\n{c['text']}\n\n" for i, c in enumerate(cues, 1))
(W / "trailer.srt").write_text(srt, encoding="utf-8")
(W / "audio.json").write_text(json.dumps({"tts_engine": engine, "cues": cues}, ensure_ascii=False, indent=1), encoding="utf-8")
print("AUDIO OK", engine)
