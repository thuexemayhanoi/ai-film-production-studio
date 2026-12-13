"""QA trailer CP04: hình, tiếng, −14 LUFS, BT.709, phụ đề tiếng Việt đúng dấu. Ghi OUT/qa.json; exit 1 nếu FAIL."""
import argparse
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--shots", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()
OUT = Path(a.out)
spec = json.loads(Path(a.shots).read_text(encoding="utf-8"))
mp4 = OUT / spec.get("mp4_name", "trailer.mp4")
fmt = spec["format"]
rows = []


def row(name, ok, val, want):
    rows.append({"check": name, "result": "PASS" if ok else "FAIL", "value": val, "want": want})


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


pr = json.loads(sh(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(mp4)]).stdout)
v = next((s for s in pr["streams"] if s["codec_type"] == "video"), None)
au = next((s for s in pr["streams"] if s["codec_type"] == "audio"), None)
dur = float(pr["format"]["duration"])
row("video_stream", v is not None, v and v["codec_name"], "h264")
row("size", v and (v["width"], v["height"]) == (fmt["width"], fmt["height"]), v and f'{v["width"]}x{v["height"]}', f'{fmt["width"]}x{fmt["height"]}')
fps = v and eval(v["r_frame_rate"])
row("fps", v and abs(fps - fmt["fps"]) < 0.01, fps, fmt["fps"])
row("pix_fmt", v and v.get("pix_fmt") == "yuv420p", v and v.get("pix_fmt"), "yuv420p")
tags = v and {k: v.get(k) for k in ("color_primaries", "color_transfer", "color_space")}
row("bt709_tags", v and all(x == "bt709" for x in tags.values()), tags, "bt709 x3")
row("duration", abs(dur - fmt["duration"]) < 0.1, round(dur, 3), fmt["duration"])
row("audio_stream", au is not None, au and f'{au["codec_name"]} {au.get("channels")}ch', "aac")

vol = sh(["ffmpeg", "-nostats", "-i", str(mp4), "-af", "volumedetect", "-f", "null", "-"]).stderr
mv = float(re.search(r"mean_volume: (-?[\d.]+)", vol).group(1))
row("audio_not_silent", mv > -40, f"{mv} dB", "> -40 dB")
eb = sh(["ffmpeg", "-nostats", "-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"]).stderr
lufs = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", eb)[-1])
tp = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", eb)[-1])
row("loudness", abs(lufs - spec["loudness_lufs"]) <= 1.0, lufs, f'{spec["loudness_lufs"]} ±1 LUFS')
row("true_peak", tp <= -0.5, tp, "<= -0.5 dBTP")
bd = sh(["ffmpeg", "-nostats", "-i", str(mp4), "-vf", "blackdetect=d=0.5:pix_th=0.06", "-an", "-f", "null", "-"]).stderr
blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", bd)
row("no_black_gap_over_0.5s", not blacks, blacks, "none")

# Phụ đề: UTF-8, NFC, khớp đúng từng chữ với kịch bản, có dấu tiếng Việt.
raw = (OUT / spec.get("srt_name", "trailer.srt")).read_bytes()
txt = raw.decode("utf-8")
cues = re.findall(r"(\d\d:\d\d:\d\d,\d\d\d) --> (\d\d:\d\d:\d\d,\d\d\d)\n(.+?)\n\n", txt, re.S)
want = [l["text"] for l in spec["lines"]]
got = [c[2] for c in cues]
row("srt_utf8_nfc", unicodedata.is_normalized("NFC", txt), "NFC" if unicodedata.is_normalized("NFC", txt) else "not NFC", "NFC")
row("srt_text_matches_script", got == want, got, want)
marks = sorted({ch for ch in "".join(got) if unicodedata.decomposition(ch)})
row("vietnamese_diacritics_present", len(marks) >= 10, "".join(marks), ">= 10 ký tự có dấu")


def secs(s):
    h, m, r = s.split(":"); x, ms = r.split(",")
    return int(h) * 3600 + int(m) * 60 + int(x) + int(ms) / 1000


# Ảnh khung giữa mỗi câu thoại (để người/AI xem phụ đề), và kiểm tra vùng phụ đề có chữ sáng.
band = spec.get("sub_band", [430, 200])
frames = []
for i, (s0, s1, t) in enumerate(cues, 1):
    tm = (secs(s0) + secs(s1)) / 2
    png = OUT / f"sub_{i:02d}.png"
    sh(["ffmpeg", "-v", "error", "-y", "-ss", f"{tm:.2f}", "-i", str(mp4), "-frames:v", "1", str(png)])
    # Độ sáng tối đa ở dải dưới (nơi đặt phụ đề)
    st = sh(["ffmpeg", "-v", "info", "-i", str(png), "-vf", f"crop=iw:{band[1]}:0:ih-{band[0]},signalstats,metadata=print:key=lavfi.signalstats.YMAX",
             "-f", "null", "-"]).stderr
    ymax = re.findall(r"YMAX=([\d.]+)", st)
    frames.append({"cue": i, "t": round(tm, 2), "png": png.name, "ymax_band": float(ymax[-1]) if ymax else None})
row("subtitle_pixels_visible", all((f["ymax_band"] or 0) >= 200 for f in frames), [f["ymax_band"] for f in frames], "YMAX >= 200 ở dải phụ đề")

ok = all(r["result"] == "PASS" for r in rows)
res = {"file": mp4.name, "bytes": mp4.stat().st_size, "result": "PASS" if ok else "FAIL", "checks": rows, "subtitle_frames": frames}
(OUT / "qa.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
for r in rows:
    print(f'{r["result"]:4}  {r["check"]}: {r["value"]}')
print("QA", res["result"])
sys.exit(0 if ok else 1)
