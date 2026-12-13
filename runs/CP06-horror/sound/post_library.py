#!/usr/bin/env python3
"""CP06 · Hậu kỳ thư viện: không gian (IR tổng hợp), chuẩn loudness theo loại, true peak, Opus + manifest.

Dùng: python3 post_library.py --lib LIBDIR
Ra:   LIBDIR/ogg/<id>.ogg (Opus 48 kHz stereo), LIBDIR/manifest.json, LIBDIR/qa_library.json
"""
import argparse, hashlib, json, re, subprocess
from pathlib import Path
import numpy as np
from scipy.signal import fftconvolve
import soundfile as sf

SR = 48000
# Mục tiêu loudness theo vai trò trong mix (LUFS tích hợp). Nền thấp để không lấn thoại.
TARGET = {"bed": -26.0, "sfx": -22.0, "hit": -18.0}
AMB_TARGET = -30.0
SPACE = {  # (RT60 s, wet)
    "none": (0.0, 0.0), "room": (0.45, 0.18), "hall": (1.8, 0.28), "temple": (3.2, 0.35), "outdoor": (0.9, 0.12)}


def ir(rt60, seed):
    rng = np.random.default_rng(seed)
    n = int(SR * rt60 * 1.2)
    t = np.arange(n) / SR
    env = np.exp(-6.91 * t / rt60)
    l, r = rng.standard_normal(n) * env, rng.standard_normal(n) * env
    pre = int(0.012 * SR)  # khoảng trễ trước phản xạ
    out = np.zeros((n + pre, 2)); out[pre:, 0], out[pre:, 1] = l, r
    return out / np.sqrt((out ** 2).sum() / 2)


def measure(path):
    p = subprocess.run(["ffmpeg", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    s = p.stderr[p.stderr.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+|-inf)", s).group(1)) if re.search(r"I:\s+(-?[\d.]+)", s) else -70.0
    pk = re.search(r"Peak:\s+(-?[\d.]+|-inf)", s)
    return I, (float(pk.group(1)) if pk and pk.group(1) != "-inf" else -99.0)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--lib", required=True); a = ap.parse_args()
    lib = Path(a.lib).resolve(); raw, wav, ogg = lib / "raw", lib / "wav", lib / "ogg"
    wav.mkdir(exist_ok=True); ogg.mkdir(exist_ok=True)
    cues = json.loads((lib / "cues.json").read_text())
    man, fails = [], []
    for k, c in enumerate(cues):
        x, sr = sf.read(raw / f"{c['id']}.wav", always_2d=True); assert sr == SR
        x = np.nan_to_num(x.astype(np.float64))
        rt, wet = SPACE[c["space"]]
        if wet > 0:
            h = ir(rt, k)
            y = np.stack([fftconvolve(x[:, i], h[:, i])[: len(x)] for i in range(2)], 1)
            x = x * (1 - wet) + y * wet
        f = int(0.01 * SR); x[:f] *= np.linspace(0, 1, f)[:, None]; x[-f * 5:] *= np.linspace(1, 0, f * 5)[:, None]
        x = x / (np.abs(x).max() + 1e-9) * 0.5
        tmp = wav / f"{c['id']}.pre.wav"; sf.write(tmp, x.astype(np.float32), SR, subtype="FLOAT")
        I0, _ = measure(tmp)
        tgt = AMB_TARGET if c["cat"] == "ambience" else TARGET[c["level"]]
        gain = tgt - I0
        out = wav / f"{c['id']}.wav"
        for _ in range(5):  # bù gain lặp: limiter làm hụt loudness ở cue có đỉnh nhọn
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp), "-af",
                            f"volume={gain:.2f}dB,alimiter=limit=0.79:attack=2:release=50:level=false",
                            "-c:a", "pcm_s24le", str(out)], check=True)
            I, pk = measure(out)
            if abs(I - tgt) <= 0.5:
                break
            gain += (tgt - I) * 1.1
        tmp.unlink()
        o = ogg / f"{c['id']}.ogg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out), "-c:a", "libopus", "-b:a", "128k", "-vbr", "on", str(o)], check=True)
        rms_db = 20 * np.log10(np.sqrt((sf.read(out)[0] ** 2).mean()) + 1e-12)
        ok = (abs(I - tgt) <= 1.5) and pk <= -1.0 and rms_db > -60
        if not ok:
            fails.append({"id": c["id"], "I": I, "target": tgt, "peak": pk})
        man.append({"id": c["id"], "cat": c["cat"], "tags": c["tags"], "dur": c["dur"], "space": c["space"], "level": c["level"],
                    "lufs": I, "peak_dbfs": pk, "target_lufs": tgt, "file": f"ogg/{c['id']}.ogg",
                    "sha256_ogg": hashlib.sha256(o.read_bytes()).hexdigest(), "source": "SuperCollider NRT (synthdefs.scd) · tự tổng hợp",
                    "license": "Tài sản gốc của studio — dùng thương mại tự do (không dùng mẫu âm thanh bên ngoài)"})
        print(f"{k+1:3d}/180 {c['id']:28s} I={I:6.1f} (đích {tgt}) peak={pk:5.1f} {'OK' if ok else 'FAIL'}", flush=True)
    by = {}
    for m in man:
        by[m["cat"]] = by.get(m["cat"], 0) + 1
    qa = {"total": len(man), "by_category": by, "folk_vietnam": sum("vietnam" in m["tags"] for m in man),
          "fails": fails, "pass": len(man) == 180 and not fails}
    (lib / "manifest.json").write_text(json.dumps(man, ensure_ascii=False, indent=1))
    (lib / "qa_library.json").write_text(json.dumps(qa, ensure_ascii=False, indent=1))
    print(json.dumps(qa, ensure_ascii=False))


if __name__ == "__main__":
    main()
