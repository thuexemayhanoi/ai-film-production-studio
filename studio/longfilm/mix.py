#!/usr/bin/env python3
"""Bước 5 · Âm thanh: thoại + nền môi trường + nhạc u tối + SFX tổng hợp (numpy, không tài sản ngoài)
→ master −14 LUFS / −1,5 dBTP → ghép vào video → MP4 + SRT.

  python3 studio/longfilm/mix.py HOR-003
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS  # noqa: E402

SR = 48000
RNG = np.random.default_rng(1234)


def band(x, lo, hi):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    m = np.ones_like(f)
    if lo:
        m *= 1 / (1 + (lo / np.maximum(f, 1)) ** 4)
    if hi:
        m *= 1 / (1 + (f / hi) ** 4)
    return np.fft.irfft(X * m, len(x)).astype(np.float32)


def pink(n):
    X = np.fft.rfft(RNG.standard_normal(n))
    f = np.fft.rfftfreq(n, 1 / SR)
    X /= np.sqrt(np.maximum(f, 20))
    y = np.fft.irfft(X, n)
    return (y / (np.abs(y).max() + 1e-9)).astype(np.float32)


def norm(x, peak=0.9):
    return (x / (np.abs(x).max() + 1e-9) * peak).astype(np.float32)


def lfo(n, hz, phase=0.0, depth=0.5):
    t = np.arange(n) / SR
    return (1 - depth + depth * (0.5 + 0.5 * np.sin(2 * np.pi * hz * t + phase))).astype(np.float32)


def env(n, a, d):
    t = np.arange(n) / SR
    return (np.minimum(1, t / max(a, 1e-4)) * np.exp(-np.maximum(0, t - a) / d)).astype(np.float32)


# ───────── nền môi trường (vòng 30 s) ─────────
def amb_loop(kind, sec=30):
    n = SR * sec
    if kind == "wind":
        x = band(pink(n), 150, 900) * lfo(n, 0.07, depth=0.7) * lfo(n, 0.23, 1.0, 0.3)
    elif kind in ("rain", "storm"):
        x = band(RNG.standard_normal(n).astype(np.float32), 900, 9000) * 0.6 + band(pink(n), 80, 400) * 0.4
        if kind == "storm":
            x += band(pink(n), 120, 700) * lfo(n, 0.09, depth=0.8) * 0.8
    elif kind in ("river", "sea"):
        x = band(pink(n), 60, 1800) * lfo(n, 0.11 if kind == "sea" else 0.3, depth=0.5)
    elif kind == "forest_night":
        x = band(pink(n), 60, 500) * 0.5
        t = np.arange(n) / SR
        chirp = np.sin(2 * np.pi * 4600 * t) * (np.sin(2 * np.pi * 15 * t) > 0.6) * (np.sin(2 * np.pi * 0.37 * t) > 0)
        x = x + 0.12 * chirp.astype(np.float32)
    elif kind == "temple":
        x = band(pink(n), 50, 300) * 0.5
        b = bell(220, 6.0) * 0.25
        x[SR * 4:SR * 4 + len(b)] += b[: n - SR * 4]
    elif kind == "underworld":
        t = np.arange(n) / SR
        x = band(pink(n), 20, 120) * 1.2 + 0.25 * (np.sin(2 * np.pi * 41 * t) * np.sin(2 * np.pi * 41.7 * t)).astype(np.float32)
        x *= lfo(n, 0.05, depth=0.5)
    elif kind == "crowd":
        x = band(RNG.standard_normal(n).astype(np.float32), 300, 2200) * lfo(n, 4.1, depth=0.4) * lfo(n, 0.2, depth=0.4)
    elif kind == "snow":
        x = band(pink(n), 400, 2500) * lfo(n, 0.05, depth=0.6) * 0.7
    elif kind == "indoor":
        x = band(pink(n), 40, 220) * 0.6
    else:  # silence = phòng rất nhỏ
        x = band(pink(n), 40, 200) * 0.15
    x = norm(x, 0.5)
    fade = SR
    x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    return x


def tile(loop, n):
    out = np.zeros(n, np.float32)
    step = len(loop) - SR
    for i in range(0, n, step):
        seg = loop[: min(len(loop), n - i)]
        out[i:i + len(seg)] += seg
    return out


# ───────── nhạc nền theo không khí (vòng 64 s) ─────────
def music_loop(mood, kind, sec=64):
    n = SR * sec
    t = np.arange(n) / SR
    if kind == "silence":
        return np.zeros(n, np.float32)
    base = {"calm": 110, "tense": 98, "dread": 73.4, "terror": 69.3, "sad": 87.3, "awe": 82.4}.get(mood, 82.4)
    if kind == "sorrow" or mood == "sad":
        ratios = [1, 1.2, 1.5, 2.0, 2.4]
    elif mood in ("dread", "terror"):
        ratios = [1, 1.059, 1.5, 1.587, 2.0, 2.12]
    else:
        ratios = [1, 1.5, 2, 2.37]
    x = np.zeros(n, np.float32)
    for i, r in enumerate(ratios):
        f = base * r
        amp = 0.5 / (1 + i * 0.6)
        x += amp * (np.sin(2 * np.pi * f * t) + 0.5 * np.sin(2 * np.pi * f * 1.003 * t + i)).astype(np.float32) \
             * lfo(n, 0.03 + 0.017 * i, i * 1.7, 0.7)
    x += 0.25 * band(pink(n), base * 2, base * 8) * lfo(n, 0.04, depth=0.8)
    if kind == "pulse" or mood == "terror":
        bpm = 64 if mood != "terror" else 84
        beat = np.zeros(n, np.float32)
        k = thump(0.35)
        for s in np.arange(0, sec, 60 / bpm):
            i = int(s * SR)
            beat[i:i + len(k)] += k[: n - i]
        x += 0.9 * beat
    if kind == "ritual":
        d = np.zeros(n, np.float32)
        k = thump(0.6, 70)
        for s in np.arange(0, sec, 2.0):
            i = int(s * SR); d[i:i + len(k)] += k[: n - i]
        x += 1.1 * d
    x = norm(x, 0.5)
    fade = SR * 2
    x[:fade] *= np.linspace(0, 1, fade); x[-fade:] *= np.linspace(1, 0, fade)
    return x


# ───────── SFX ─────────
def thump(dur=0.3, f0=55):
    n = int(SR * dur)
    t = np.arange(n) / SR
    f = f0 * (1 + 1.5 * np.exp(-t * 30))
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)).astype(np.float32)


def bell(f0=220, dur=4.0):
    n = int(SR * dur)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f0 * r * t) * np.exp(-t * dcy)
            for r, a, dcy in [(1, 1, 0.9), (2.76, 0.5, 1.6), (5.4, 0.3, 2.6), (8.93, 0.15, 4.0), (0.5, 0.4, 0.6)])
    return norm(x.astype(np.float32) * np.minimum(1, t / 0.005), 0.8)


def sfx(cue):
    n1 = lambda s: int(SR * s)
    if cue == "thunder":
        n = n1(5); x = band(RNG.standard_normal(n).astype(np.float32), 20, 900) * env(n, 0.02, 1.4)
        x += band(pink(n), 20, 120) * env(n, 0.3, 2.2) * 1.5
        return norm(x, 0.95)
    if cue == "door":
        n = n1(1.2); t = np.arange(n) / SR
        f = 380 + 160 * np.sin(2 * np.pi * 0.9 * t) + 40 * RNG.standard_normal(n).cumsum() / np.sqrt(np.arange(1, n + 1))
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 37 * t))) * env(n, 0.1, 0.6)
        return norm(band(x.astype(np.float32), 200, 3000), 0.6)
    if cue in ("bell", "temple_bell"):
        return bell(260 if cue == "bell" else 180, 5.0)
    if cue == "gong":
        n = n1(6); t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * 90 * r * t) * np.exp(-t * (0.4 + r * 0.15)) for r in (1, 1.48, 2.11, 2.9, 3.6, 4.4))
        return norm(x.astype(np.float32) * (1 - np.exp(-t * 40)), 0.9)
    if cue == "footsteps":
        x = np.zeros(n1(2.4), np.float32)
        for i in range(4):
            k = band(RNG.standard_normal(n1(0.12)).astype(np.float32), 80, 900) * env(n1(0.12), 0.003, 0.04)
            j = int(i * 0.55 * SR); x[j:j + len(k)] += k
        return norm(x, 0.6)
    if cue == "wind_gust":
        n = n1(3); return norm(band(pink(n), 200, 1400) * np.sin(np.pi * np.arange(n) / n) ** 2, 0.7)
    if cue == "fire":
        n = n1(4); x = band(pink(n), 60, 500) * 0.5
        idx = RNG.integers(0, n - 200, 120)
        for i in idx:
            x[i:i + 150] += RNG.standard_normal(150).astype(np.float32) * np.exp(-np.arange(150) / 25) * RNG.uniform(0.2, 1)
        return norm(x * np.sin(np.pi * np.arange(n) / n), 0.6)
    if cue == "water":
        n = n1(1.6); return norm(band(RNG.standard_normal(n).astype(np.float32), 500, 6000) * env(n, 0.01, 0.35), 0.6)
    if cue == "chains":
        x = np.zeros(n1(1.8), np.float32)
        for i in range(7):
            k = bell(RNG.uniform(1800, 3200), 0.25); j = int(RNG.uniform(0, 1.5) * SR); x[j:j + len(k)] += k
        return norm(x, 0.5)
    if cue == "whoosh":
        n = n1(1.4); t = np.arange(n) / SR
        x = band(RNG.standard_normal(n).astype(np.float32), 300, 3000) * np.sin(np.pi * t / t[-1]) ** 3
        return norm(x, 0.6)
    if cue == "heartbeat":
        x = np.zeros(n1(3.2), np.float32)
        for b in range(4):
            for o, a in ((0, 1.0), (0.22, 0.7)):
                k = thump(0.25, 48) * a; j = int((b * 0.8 + o) * SR); x[j:j + len(k)] += k
        return norm(x, 0.8)
    if cue == "drum":
        return norm(thump(0.8, 60) + band(RNG.standard_normal(n1(0.8)).astype(np.float32), 100, 800) * env(n1(0.8), 0.002, 0.08), 0.9)
    if cue == "knock":
        x = np.zeros(n1(1.2), np.float32)
        for i in range(3):
            k = band(RNG.standard_normal(n1(0.08)).astype(np.float32), 150, 1500) * env(n1(0.08), 0.001, 0.02)
            j = int(i * 0.3 * SR); x[j:j + len(k)] += k
        return norm(x, 0.7)
    if cue == "glass":
        a = bell(1900, 1.5); b = bell(2630, 1.2); a[:len(b)] += b * 0.6
        return norm(a, 0.5)
    if cue == "horse":
        x = np.zeros(n1(2.5), np.float32)
        for i in range(12):
            k = thump(0.09, 90) * 0.7; j = int((i * 0.2 + (0.05 if i % 3 == 1 else 0)) * SR); x[j:j + len(k)] += k
        return norm(x, 0.7)
    if cue == "crow":
        x = np.zeros(n1(1.6), np.float32)
        for i in range(3):
            n = n1(0.28); t = np.arange(n) / SR
            k = np.sign(np.sin(2 * np.pi * (700 - 300 * t / t[-1]) * t)) * env(n, 0.02, 0.1)
            k = band(k.astype(np.float32), 400, 3000); j = int(i * 0.45 * SR); x[j:j + len(k)] += k
        return norm(x, 0.45)
    return np.zeros(n1(0.2), np.float32)


def read_wav(p):
    with wave.open(str(p)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    if sr != SR:
        idx = np.arange(0, len(x), sr / SR)
        x = np.interp(idx, np.arange(len(x)), x).astype(np.float32)
    return x


def add(dst, x, t, g=1.0):
    i = int(t * SR)
    if i >= len(dst):
        return
    seg = x[: len(dst) - i]
    dst[i:i + len(seg)] += seg * g


def srt_time(s):
    h, r = divmod(s, 3600); m, r = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(r):02d},{int(round((r - int(r)) * 1000)):03d}"


def wrap2(text, width=48):
    if len(text) <= width:
        return text
    words, a = text.split(), ""
    for w in words:
        if len(a) + len(w) + 1 > len(text) / 2 and a:
            break
        a += (" " if a else "") + w
    return a + "\n" + text[len(a):].strip()


def mux(fid, fd):
    final = fd / "out" / f"{fid}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(fd / "video.mp4"), "-i", str(fd / "master.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart", str(final)], check=True)
    # giới hạn gửi tệp trong chat là 400 MiB: phim quá 380 MiB được nén lại (CRF 24, tối đa 6 Mb/s), giữ tag BT.709
    if final.stat().st_size > 380 * 2**20:
        tmp = final.with_name(final.stem + ".tmp.mp4")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(final), "-map", "0", "-c:v", "libx264",
                        "-preset", "medium", "-crf", "24", "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p",
                        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "copy",
                        "-movflags", "+faststart", str(tmp)], check=True)
        tmp.replace(final)
    return final


def main():
    fid = sys.argv[1]
    fd = FILMS / fid
    if "--mux-only" in sys.argv:
        print(json.dumps({"final": str(mux(fid, fd))}))
        return
    tl = json.loads((fd / "timeline.json").read_text(encoding="utf-8"))
    lines = {L["id"]: L for L in json.loads((fd / "lines.json").read_text(encoding="utf-8"))}
    n = int((tl["duration"] + 0.5) * SR)
    dia = np.zeros(n, np.float32)
    srt, k = [], 1
    for a in tl["audio"]:
        x = read_wav(fd / "audio" / f"{a['id']}.wav")
        add(dia, x, a["t"], 1.0)
        t1 = a["t"] + len(x) / SR
        # tách phụ đề dài thành nhiều mục theo dấu câu, chia thời gian theo số chữ
        txt = lines[a["id"]]["text"]
        parts = [p.strip() for p in re.split(r"(?<=[.!?…;:])\s+", txt) if p.strip()]
        tot = sum(len(p) for p in parts) or 1
        cur = a["t"]
        for p in parts:
            d = (t1 - a["t"]) * len(p) / tot
            srt.append(f"{k}\n{srt_time(cur)} --> {srt_time(cur + d)}\n{wrap2(p)}\n"); k += 1
            cur += d
    # thoại → đường bao để hạ nhạc
    hop = SR // 50
    e = np.sqrt(np.convolve(dia[: len(dia) // hop * hop].reshape(-1, hop).__pow__(2).mean(1), np.ones(15) / 15, "same"))
    active = np.clip(e / 0.02, 0, 1)
    duck = 1 - 0.65 * np.repeat(active, hop)
    duck = np.pad(duck, (0, n - len(duck)), constant_values=1).astype(np.float32)
    amb = np.zeros(n, np.float32)
    mus = np.zeros(n, np.float32)
    amb_cache, mus_cache = {}, {}
    for s in tl["scenes"]:
        i0, i1 = int(s["t0"] * SR), min(n, int(s["t1"] * SR) + SR)
        L = i1 - i0
        if L <= 0:
            continue
        ak = s["ambience"]
        if ak not in amb_cache:
            amb_cache[ak] = amb_loop(ak)
        seg = tile(amb_cache[ak], L)
        f = min(SR, L // 3)
        seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        amb[i0:i1] += seg
        mk = (s["mood"], s["music"])
        if mk not in mus_cache:
            mus_cache[mk] = music_loop(*mk)
        seg = tile(mus_cache[mk], L)
        f = min(SR * 2, L // 3)
        seg[:f] *= np.linspace(0, 1, f); seg[-f:] *= np.linspace(1, 0, f)
        if s["id"] == "TITLE":
            seg *= 1.6
        mus[i0:i1] += seg
    fx = np.zeros(n, np.float32)
    for ev in tl["sfx"]:
        add(fx, sfx(ev["cue"]), ev["t"], 1.0)
    for c in tl["cards"]:
        if c["kind"] in ("title", "chapter"):
            add(fx, sfx("whoosh" if c["kind"] == "chapter" else "gong"), c["t0"], 0.6)
    L_ = dia + 0.10 * mus * duck + 0.12 * amb * (1 - 0.35 * (1 - duck)) + 0.35 * fx
    amb_r = np.roll(amb, 1200)
    R_ = dia + 0.10 * mus * duck + 0.12 * amb_r * (1 - 0.35 * (1 - duck)) + 0.35 * fx
    st = np.stack([L_, R_], 1)
    st = st / (np.abs(st).max() + 1e-9) * 0.7
    raw = fd / "mix.wav"
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((st * 32767).astype(np.int16).tobytes())
    # loudnorm 2 lượt
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af",
                        "loudnorm=I=-14:TP=-2.0:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    js = json.loads(p.stderr[p.stderr.rindex("{"):p.stderr.rindex("}") + 1])
    af = ("loudnorm=I=-14:TP=-2.0:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:"
          "measured_thresh={input_thresh}:offset={target_offset}:linear=true,aresample=48000").format(**js)
    master = fd / "master.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", af, "-ar", "48000", str(master)],
                   check=True)
    (fd / "out").mkdir(exist_ok=True)
    (fd / "out" / f"{fid}.srt").write_text("\n".join(srt), encoding="utf-8")
    final = mux(fid, fd) if (fd / "video.mp4").exists() else None
    print(json.dumps({"final": str(final), "master": str(master), "srt_items": k - 1}))


if __name__ == "__main__":
    main()
