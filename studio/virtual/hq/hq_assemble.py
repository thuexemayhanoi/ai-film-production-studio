#!/usr/bin/env python3
"""Ghép khung HQ thành clip giao: cắt tiếng/phụ đề từ bản phim engine đã đạt QA, master −14 LUFS, BT.709, rồi film_qa.

  python3 studio/virtual/hq/hq_assemble.py --frames DIR --from 408 --to 1128 --film-dir runs/VS04b-film-a60 \
      --out DIR/clip.mp4 [--size 1920x1080] [--grain 4]
Khung nhỏ hơn --size được phóng bằng lanczos (ghi rõ trong qa.json `upscale`), không giả là dựng gốc.
"""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"[assemble] lỗi: {' '.join(cmd[:6])}…\n{r.stderr[-1500:]}")
    return r


def srt_time(s):
    h, m, rest = s.split(":"); sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


def fmt(t):
    t = max(0.0, t); ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True); ap.add_argument("--from", dest="f0", type=int, required=True)
    ap.add_argument("--to", dest="f1", type=int, required=True); ap.add_argument("--film-dir", required=True)
    ap.add_argument("--out", required=True); ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--grain", type=int, default=4, help="độ hạt phim (0 = tắt)")
    ap.add_argument("--vignette", type=float, default=0.0, help="tối viền kiểu ống kính cũ (rad, vd. 0.5; 0 = tắt)")
    a = ap.parse_args()
    fd, out = Path(a.film_dir), Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    E0 = json.loads((fd / "gen" / "edl.json").read_text(encoding="utf-8")); fps = E0["fps"]; F = E0["format"]
    W, H = map(int, a.size.split("x"))
    miss = [f for f in range(a.f0, a.f1) if not (Path(a.frames) / f"hq_{f:06d}.png").exists()]
    if miss:
        sys.exit(f"[assemble] thiếu {len(miss)} khung, ví dụ {miss[:5]}")
    from PIL import Image
    sw, shh = Image.open(Path(a.frames) / f"hq_{a.f0:06d}.png").size
    t0, dur = a.f0 / fps, (a.f1 - a.f0) / fps
    # tiếng: cắt từ master đã duyệt của phim engine, master lại −14 LUFS (2 lượt loudnorm tuyến tính)
    src = fd / "out_final" / "master.wav"
    raw = out.with_name(out.stem + "_raw.wav")
    sh(["ffmpeg", "-y", "-v", "error", "-ss", f"{t0:.4f}", "-t", f"{dur:.4f}", "-i", str(src), "-ar", "48000", "-ac", "2", str(raw)])
    tp = F["true_peak"] - 0.8  # chừa chỗ cho AAC (mã hoá làm đỉnh thật tăng ~0,5 dB)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(raw), "-af",
                        f"loudnorm=I={F['lufs']}:TP={tp}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
    aud = out.with_name(out.stem + "_master.wav")
    sh(["ffmpeg", "-y", "-v", "error", "-i", str(raw), "-af",
        f"loudnorm=I={F['lufs']}:TP={tp}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
        f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
        f"aresample=192000,alimiter=limit={10 ** (tp / 20):.4f}:level=false:attack=1:release=60,aresample=48000", "-ar", "48000", str(aud)])
    # phụ đề: lấy các câu nằm trọn trong đoạn, dời mốc thời gian
    subs, edl_subs = [], []
    txt = (fd / "out_final" / "subtitles.srt").read_text(encoding="utf-8")
    for blk in re.split(r"\n\s*\n", txt.strip()):
        ls = blk.splitlines()
        if len(ls) < 3: continue
        s0, s1 = [srt_time(x.strip()) for x in ls[1].split("-->")]
        if s0 >= t0 and s1 <= t0 + dur:
            subs.append(f"{len(subs) + 1}\n{fmt(s0 - t0)} --> {fmt(s1 - t0)}\n" + "\n".join(ls[2:]))
    for s in E0.get("subtitles", []):
        if s["start_f"] >= a.f0 and s["end_f"] <= a.f1:
            edl_subs.append({**s, "start_f": s["start_f"] - a.f0, "end_f": s["end_f"] - a.f0})
    srt = out.with_suffix(".srt"); srt.write_text(unicodedata.normalize("NFC", "\n\n".join(subs) + "\n"), encoding="utf-8")
    vf = (f"scale={W}:{H}:flags=lanczos" + (f",vignette=angle={a.vignette}" if a.vignette else "")
          + (f",noise=alls={a.grain}:allf=t" if a.grain else "") + ",format=yuv420p")
    sh(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-start_number", str(a.f0),
        "-i", str(Path(a.frames) / "hq_%06d.png"), "-i", str(aud),
        "-vf", vf, "-r", str(fps), "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-frames:v", str(a.f1 - a.f0), str(out)])
    edl = {"schema": "studio.edl/1", "edit_id": out.stem, "film_id": E0.get("film_id"), "fps": fps,
           "frames": [0, a.f1 - a.f0], "format": {**F, "width": W, "height": H}, "subtitles": edl_subs,
           "source": {"film_dir": str(fd), "frames": [a.f0, a.f1], "render": f"{sw}x{shh}",
                      "upscale": None if (sw, shh) == (W, H) else f"{sw}x{shh} -> {W}x{H} lanczos"}}
    ep = out.with_suffix(".edl.json"); ep.write_text(json.dumps(edl, ensure_ascii=False, indent=1), encoding="utf-8")
    q = subprocess.run([sys.executable, str(ROOT / "studio/virtual/post/film_qa.py"), "--edl", str(ep), "--mp4", str(out),
                        "--srt", str(srt), "-o", str(out.with_name(out.stem + "_qa.json"))], capture_output=True, text=True)
    print(q.stdout.strip())
    qa = json.loads(out.with_name(out.stem + "_qa.json").read_text(encoding="utf-8"))
    qa["upscale"] = edl["source"]["upscale"]
    out.with_name(out.stem + "_qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=1), encoding="utf-8")
    raw.unlink(missing_ok=True)
    sys.exit(q.returncode)


if __name__ == "__main__":
    main()
