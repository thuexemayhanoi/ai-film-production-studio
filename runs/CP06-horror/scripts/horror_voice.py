"""CP06 · Lồng tiếng phim kinh dị bằng VieNeu-TTS v3 Turbo (preset, Apache-2.0) + hậu kỳ theo delivery.

Dùng: python3 horror_voice.py --screenplay out/screenplay.json --out DIR [--fps 24]
Ra:   DIR/dialogue.wav (48 kHz stereo, đúng độ dài phim), DIR/segments.json ([[t0,t1],...]),
      DIR/lines.json (thời điểm tuyệt đối, giọng, delivery), DIR/film.srt, DIR/scenes.json (đầu vào horror_score)
Chỉ dùng giọng preset v3 Turbo; không clone giọng. Không gọi API trả phí.
"""
import argparse, json, subprocess, tempfile, unicodedata
from pathlib import Path

import numpy as np
import soundfile as sf

SR = 48000
CAST = {"chong": "Phạm Tuyên", "ma": "Đoan Trang"}  # nam trung niên Bắc / nữ Bắc tự nhiên (tránh trùng tên LoRA NC "ngoc-huyen")
# hậu kỳ (ffmpeg -af) theo cách nói; whisper = thì thầm sát tai, shaky = run giọng
POST = {
    "normal": "highpass=f=70,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120",
    "whisper": "highpass=f=260,lowpass=f=7500,afftdn=nf=-30,acompressor=threshold=-28dB:ratio=4:attack=3:release=90,"
               "aecho=0.6:0.5:38|71:0.22|0.12,volume=1.6",
    "shaky": "highpass=f=80,tremolo=f=7.5:d=0.18,vibrato=f=6:d=0.12,atempo=0.94,"
             "acompressor=threshold=-22dB:ratio=3:attack=5:release=100",
}
PAN = {"chong": 0.0, "ma": -0.25}


def ff(src, dst, af):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-af", af + ",aresample=48000", "-ac", "1", str(dst)], check=True)


def srt_time(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int(round((s - int(s)) * 1000)):03d}"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--screenplay", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--threads", type=int, default=2); a = ap.parse_args()
    sp = json.loads(Path(a.screenplay).read_text()); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    from vieneu import Vieneu
    tts = Vieneu(mode="v3turbo", backend="onnx", precision="fp32", threads=a.threads)
    presets = {name for _, name in tts.list_preset_voices()}
    for v in CAST.values():
        assert v in presets, f"thiếu preset {v}"
    total = sum(s["dur"] for s in sp["shots"]); N = int(round(total * SR))
    mix = np.zeros((N, 2), np.float32); lines, segs, scenes = [], [], []
    tmp = Path(tempfile.mkdtemp()); t0 = 0.0; k = 0
    for sh in sp["shots"]:
        ev = [dict(e) for e in sh.get("events", [])]
        scenes.append({"id": sh["id"], "start": round(t0, 3), "dur": sh["dur"], "mood": sh["mood"],
                       "location": sh.get("location", "indoor"), "events": ev})
        for ln in sh.get("lines", []):
            k += 1; text = unicodedata.normalize("NFC", ln["text"]); who = ln["speaker"]; dl = ln.get("delivery", "normal")
            wav = tts.infer(text, voice=CAST[who], temperature=0.7)
            raw = tmp / f"l{k}.wav"; sf.write(raw, np.asarray(wav, np.float32), 24000)
            post = tmp / f"l{k}p.wav"; ff(raw, post, POST.get(dl, POST["normal"]))
            y, _ = sf.read(post, dtype="float32")
            # chuẩn hoá đỉnh thoại về -3 dBFS (loudnorm cuối cùng làm ở master)
            y = y / max(1e-6, np.abs(y).max()) * 10 ** (-3 / 20)
            start = t0 + ln["at"]; i0 = int(start * SR); n = min(len(y), N - i0)
            # câu không được tràn sang shot sau quá 0,6 s
            end_shot = t0 + sh["dur"]
            if start + len(y) / SR > end_shot + 0.6:
                print(f"WARN {sh['id']} câu dài {len(y)/SR:.2f}s vượt shot")
            p = PAN[who]; gl, gr = np.cos((p + 1) * np.pi / 4), np.sin((p + 1) * np.pi / 4)
            mix[i0:i0 + n, 0] += y[:n] * gl * 1.41; mix[i0:i0 + n, 1] += y[:n] * gr * 1.41
            t1 = start + n / SR; segs.append([round(start, 3), round(t1, 3)])
            lines.append({"shot": sh["id"], "speaker": who, "voice": CAST[who], "delivery": dl, "text": text,
                          "start": round(start, 3), "end": round(t1, 3)})
            print(f"{sh['id']} {who:5s} {dl:7s} {start:6.2f}-{t1:6.2f}  {text}")
        t0 += sh["dur"]
    peak = np.abs(mix).max()
    if peak > 0.95:
        mix *= 0.95 / peak
    sf.write(out / "dialogue.wav", mix, SR, subtype="PCM_24")
    (out / "segments.json").write_text(json.dumps(segs))
    (out / "lines.json").write_text(json.dumps(lines, ensure_ascii=False, indent=1))
    (out / "scenes.json").write_text(json.dumps({"duration": round(total, 3), "scenes": scenes}, ensure_ascii=False, indent=1))
    srt = []
    for i, l in enumerate(lines, 1):
        srt.append(f"{i}\n{srt_time(l['start'])} --> {srt_time(max(l['end'], l['start'] + 1.6))}\n{l['text']}\n\n")
    (out / "film.srt").write_text("".join(srt), encoding="utf-8")
    print("VOICE OK", len(lines), "câu", round(total, 2), "s")


if __name__ == "__main__":
    main()
