"""Âm thanh phim CP05 (chạy trên runner, không API Claude): thoại edge-tts (dự phòng Piper), nhạc + SFX thủ tục, SRT.
Dùng: python audio_film.py --film film.json --work WORK [--piper vi.onnx]
Ghi WORK/mix.wav, WORK/film.srt, WORK/spec.json (cho qa.py), WORK/audio.json
"""
import argparse
import asyncio, os
import json
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy import signal

SR = 48000
ap = argparse.ArgumentParser()
ap.add_argument("--film", required=True)
ap.add_argument("--work", required=True)
ap.add_argument("--piper", default="")
a = ap.parse_args()
W = Path(a.work); W.mkdir(parents=True, exist_ok=True)
film = json.loads(Path(a.film).read_text(encoding="utf-8"))
shots = film["shots"]
starts = np.cumsum([0] + [s["dur"] for s in shots])
DUR = float(starts[-1]); N = int(DUR * SR)
rng = np.random.default_rng(1833)
VOICES = {  # edge-tts: giọng, tốc độ, cao độ
    "narrator": ("vi-VN-NamMinhNeural", "-8%", "-6Hz"),
    "fisherman": ("vi-VN-NamMinhNeural", "-14%", "-16Hz"),
    "wife": ("vi-VN-HoaiMyNeural", "+2%", "-10Hz"),
    "fish": ("vi-VN-HoaiMyNeural", "-6%", "+8Hz"),
}


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


def read(p):
    out = run(["ffmpeg", "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]).stdout
    return np.frombuffer(out, dtype=np.float32).copy()


def write(p, x, ch=1):
    x = np.clip(x, -1, 1)
    with wave.open(str(p), "wb") as w:
        w.setnchannels(ch); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype("<i2").tobytes())


# ---------- Thoại ----------
lines = []
for si, s in enumerate(shots):
    for li, l in enumerate(s.get("lines", [])):
        lines.append({"id": f"{s['id']}_{li}", "t": float(starts[si] + l["at"]), "speaker": l["speaker"], "text": l["text"],
                      "shot_end": float(starts[si + 1])})
lines.sort(key=lambda x: x["t"])
engine = "edge-tts"


async def edge_all():
    import edge_tts
    for ln in lines:
        v, r, p = VOICES.get(ln["speaker"], VOICES["narrator"])
        out = W / f"{ln['id']}.mp3"
        for k in range(3):
            try:
                await asyncio.wait_for(edge_tts.Communicate(ln["text"], v, rate=r, pitch=p).save(str(out)), 40); break
            except Exception:
                await asyncio.sleep(2 + 3 * k)
        ln["raw"] = out
        if not out.exists() or out.stat().st_size < 1000:
            raise RuntimeError(f"edge-tts không tạo được {out.name}")


try:
    if os.environ.get("NO_EDGE"):
        raise RuntimeError("NO_EDGE")
    asyncio.run(edge_all())
    assert all(Path(l["raw"]).exists() and Path(l["raw"]).stat().st_size > 1000 for l in lines)
except Exception as e:  # dự phòng Piper cục bộ
    print("edge-tts lỗi, dùng Piper:", e)
    engine = "piper"
    use_piper = bool(a.piper) and Path(a.piper).exists() and shutil.which("piper")
    engine = "piper" if use_piper else "espeak-ng"
    for ln in lines:
        out = W / f"{ln['id']}.wav"
        if use_piper:
            run(["piper", "--model", a.piper, "--output_file", str(out)], input=ln["text"].encode("utf-8"))
        else:
            run(["espeak-ng", "-v", "vi", "-s", "145", "-w", str(out), ln["text"]])
        ln["raw"] = out

voice = np.zeros(N, np.float32)
for i, ln in enumerate(lines):
    x = read(ln["raw"])
    nz = np.where(np.abs(x) > 0.008)[0]
    if len(nz):
        x = x[max(0, nz[0] - 480): nz[-1] + 2400]
    nxt = lines[i + 1]["t"] - 0.15 if i + 1 < len(lines) else DUR - 1.0
    room = max(0.8, min(nxt, ln["shot_end"] + 1.2, DUR - 1.0) - ln["t"])
    tempo = 1.0
    if len(x) / SR > room:
        tempo = min(1.25, len(x) / SR / room)
        write(W / "tmp.wav", x)
        run(["ffmpeg", "-v", "error", "-y", "-i", str(W / "tmp.wav"), "-af", f"atempo={tempo:.4f}", str(W / "tmp2.wav")])
        x = read(W / "tmp2.wav")
    if ln["speaker"] == "fish":  # vang nhẹ như dưới nước
        d = int(0.045 * SR); y = x.copy(); y[d:] += 0.35 * x[:-d]; x = y
    if ln["speaker"] == "narrator":
        b, a_ = signal.butter(2, 120 / (SR / 2), "highpass"); x = signal.lfilter(b, a_, x)
    x = (x / (np.max(np.abs(x)) + 1e-9) * 0.9).astype(np.float32)
    s0 = int(ln["t"] * SR); e0 = min(N, s0 + len(x))
    voice[s0:e0] += x[: e0 - s0]
    ln.update(start=round(ln["t"], 3), end=round(ln["t"] + (e0 - s0) / SR + 0.2, 3), tempo=round(tempo, 3))
for i in range(len(lines) - 1):
    lines[i]["end"] = min(lines[i]["end"], lines[i + 1]["start"] - 0.05)

# ---------- Nhạc thủ tục theo cue mỗi shot ----------
t = np.arange(N) / SR
CUES = {  # (hợp âm Hz, cường độ pad, cường độ drone, nhịp tim)
    "calm": ([146.83, 220.0, 293.66], 0.05, 0.10, 0.0),
    "wonder": ([196.0, 246.94, 293.66, 392.0], 0.06, 0.08, 0.0),
    "tension": ([146.83, 174.61, 207.65], 0.05, 0.18, 0.35),
    "grand": ([130.81, 196.0, 261.63, 329.63], 0.07, 0.14, 0.2),
    "storm": ([110.0, 130.81, 155.56], 0.05, 0.30, 0.6),
    "silence": ([], 0.0, 0.03, 0.0),
}
music = np.zeros(N)
for si, s in enumerate(shots):
    fr, pg, dg, hb = CUES.get(s.get("music", "calm"), CUES["calm"])
    a0, a1 = starts[si], starts[si + 1]
    m = (t >= a0 - 1.0) & (t < a1 + 1.0)
    tt = t[m]
    env = np.clip((tt - (a0 - 1.0)) / 1.0, 0, 1) * np.clip(((a1 + 1.0) - tt) / 1.0, 0, 1)
    seg = dg * np.sin(2 * np.pi * 36.71 * tt) + 0.6 * dg * np.sin(2 * np.pi * 73.42 * tt + 0.4 * np.sin(0.7 * tt))
    for k, f in enumerate(fr):
        for det in (-0.7, 0.7):
            seg += pg * np.sin(2 * np.pi * (f + det) * tt + k) * (0.75 + 0.25 * np.sin(0.31 * tt + k))
    music[m] += seg * env
    if hb:
        bt = a0
        while bt < a1 - 0.3:
            s0 = int(bt * SR); L = int(0.35 * SR)
            if s0 + L < N:
                q = np.arange(L) / SR
                music[s0:s0 + L] += hb * np.sin(2 * np.pi * (46 + 40 * np.exp(-q * 25)) * q) * np.exp(-q * 9)
            bt += 0.9
fade = np.clip(t / 3.0, 0, 1) * np.clip((DUR - t) / 4.0, 0, 1)
music = (music * fade / (np.max(np.abs(music)) + 1e-9) * 0.7).astype(np.float32)

# ---------- SFX ----------
sfx = np.zeros(N)
noise = rng.standard_normal(N)
b, a_ = signal.butter(2, [120 / (SR / 2), 1000 / (SR / 2)], "band")
wavesbed = signal.lfilter(b, a_, noise)
bed_gain = np.zeros(N)
for si, s in enumerate(shots):
    g = 0.04 + 0.05 * s.get("sea_mood", 0) if s["set"] in ("shore", "sea", "hut") else 0.015
    i0, i1 = int(starts[si] * SR), int(starts[si + 1] * SR)
    bed_gain[i0:i1] = g
bed_gain = np.convolve(bed_gain, np.ones(SR) / SR, mode="same")
sfx += wavesbed * bed_gain * (0.6 + 0.4 * np.sin(2 * np.pi * 0.13 * t) ** 2)


def ev(kind, L):
    q = np.arange(int(L * SR)) / SR; n = rng.standard_normal(len(q))
    if kind == "thunder":
        bb, aa = signal.butter(3, 180 / (SR / 2), "low"); return signal.lfilter(bb, aa, n) * (np.exp(-q * 1.2) + 0.7 * np.exp(-((q - 0.1) * 40) ** 2)) * 2.0
    if kind == "splash":
        bb, aa = signal.butter(2, [300 / (SR / 2), 5000 / (SR / 2)], "band"); return signal.lfilter(bb, aa, n) * np.exp(-q * 6) * 0.8
    if kind == "shimmer":
        return sum(np.sin(2 * np.pi * f * q) * np.exp(-q * (1.0 + i * 0.4)) for i, f in enumerate([1174.7, 1760.0, 2349.3, 3520.0])) * 0.06
    if kind == "gong":
        return sum(np.sin(2 * np.pi * f * q) * np.exp(-q * d) for f, d in [(98, 0.6), (147, 0.9), (233, 1.4), (311, 2.0)]) * 0.25
    if kind in ("footsteps", "door", "creak"):
        out = np.zeros(len(q))
        for k in range(4 if kind == "footsteps" else 1):
            s0 = int(k * 0.45 * SR); L2 = int(0.12 * SR)
            if s0 + L2 < len(q):
                bb, aa = signal.butter(2, [150 / (SR / 2), 1500 / (SR / 2)], "band")
                out[s0:s0 + L2] += signal.lfilter(bb, aa, n[s0:s0 + L2]) * np.exp(-q[:L2] * 30) * 0.6
        return out
    if kind == "gulls":
        return np.sin(2 * np.pi * (1400 + 500 * np.sin(2 * np.pi * 3 * q)) * q) * np.exp(-q * 2.5) * 0.05
    if kind == "crowd":
        bb, aa = signal.butter(2, [250 / (SR / 2), 2000 / (SR / 2)], "band"); return signal.lfilter(bb, aa, n) * 0.08
    if kind in ("wind", "rain", "waves"):
        bb, aa = signal.butter(2, [200 / (SR / 2), 6000 / (SR / 2)] if kind == "rain" else [80 / (SR / 2), 700 / (SR / 2)], "band")
        return signal.lfilter(bb, aa, n) * np.sin(np.pi * q / L) * 0.25
    return np.zeros(len(q))


LEN = {"thunder": 3.0, "splash": 1.0, "shimmer": 2.5, "gong": 4.0, "footsteps": 2.0, "door": 0.6, "creak": 0.6,
       "gulls": 1.2, "crowd": 4.0, "wind": 5.0, "rain": 6.0, "waves": 5.0}
for si, s in enumerate(shots):
    for e in s.get("sfx", []):
        x = ev(e["type"], LEN.get(e["type"], 1.0)); s0 = int((starts[si] + e["at"]) * SR); e0 = min(N, s0 + len(x))
        if s0 < N:
            sfx[s0:e0] += x[: e0 - s0]
sfx = (sfx / (np.max(np.abs(sfx)) + 1e-9) * 0.8).astype(np.float32)

write(W / "voice.wav", voice); write(W / "music.wav", music); write(W / "sfx.wav", sfx)
run(["ffmpeg", "-v", "error", "-y", "-i", str(W / "voice.wav"), "-i", str(W / "music.wav"), "-i", str(W / "sfx.wav"),
     "-filter_complex",
     "[0]asplit=2[v][sc];[1]volume=0.5[m];[m][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=400[md];"
     "[2]volume=0.45[s];[v][md][s]amix=inputs=3:normalize=0,aecho=0.8:0.5:60:0.08,pan=stereo|c0=c0|c1=c0,alimiter=limit=0.95[out]",
     "-map", "[out]", "-ar", str(SR), str(W / "mix.wav")])


def ts(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


(W / "film.srt").write_text("".join(f"{i}\n{ts(l['start'])} --> {ts(l['end'])}\n{l['text']}\n\n" for i, l in enumerate(lines, 1)), encoding="utf-8")
spec = {"format": {"width": 1920, "height": 1080, "fps": 24, "duration": DUR}, "loudness_lufs": -14,
        "lines": [{"text": l["text"]} for l in lines], "sub_band": [330, 260], "srt_name": "film.srt", "mp4_name": "film.mp4"}
(W / "spec.json").write_text(json.dumps(spec, ensure_ascii=False, indent=1), encoding="utf-8")
(W / "audio.json").write_text(json.dumps({"tts_engine": engine, "lines": [{k: l[k] for k in ("id", "speaker", "start", "end", "tempo")} for l in lines]},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
print("AUDIO OK", engine, len(lines), "câu", f"{DUR:.1f}s")
