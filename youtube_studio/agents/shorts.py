"""YouTube Shorts Agent: cắt Shorts 9:16 từ phim dài (theo transcript), hoặc kiểm Short độc lập.

Chọn đoạn bằng shorts.py (mở bằng ý mới, kết bằng câu trọn, hook). Cắt + dựng dọc bằng FFmpeg:
nền mờ phóng to + khung gốc ở giữa (không mất nội dung), loudnorm −14 LUFS, tag BT.709.
"""
from __future__ import annotations

import subprocess

from ..common import POLICY_FACTS, run_tool

VF = ("split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2,"
      "eq=brightness=-0.08[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,format=yuv420p,"
      "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709")


def cut(src, start: float, end: float, dst) -> subprocess.CompletedProcess:
    return subprocess.run([
        "ffmpeg", "-y", "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{end - start:.3f}",
        "-vf", VF, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "160k",
        "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-movflags", "+faststart", str(dst)], capture_output=True, text=True)


def run(job, top: int = 3, max_s: int | None = None, render: bool = True) -> dict:
    sp = job.spec
    if sp.get("format") == "short":
        return {"status": "SKIP", "notes": ["Video đã là Short độc lập: QA Agent kiểm định dạng dọc/thời lượng"]}
    vp, tp = job.path("video"), job.path("transcript")
    if not (vp and vp.exists() and tp and tp.exists()):
        return {"status": "SKIP", "notes": ["Cần video + transcript (.srt/.vtt/whisper .json) để tìm đoạn cắt"]}
    max_s = max_s or sp.get("shorts_max_seconds") or POLICY_FACTS["limits"]["shorts_safe_s"]
    r = run_tool("shorts", str(tp), "--top", str(top), "--max", str(max_s), "--json")
    data = r.get("data")
    if not r.get("ok") or data is None:
        return {"status": "FAIL", "errors": [f"shorts.py: {r.get('stderr', '')[-400:]}"]}
    cands = data if isinstance(data, list) else data.get("spans", data.get("candidates", []))
    made, errs = [], []
    for i, c in enumerate(cands[:top]):
        s, e = float(c["start"]), float(c["end"])
        item = {"rank": i + 1, "start": s, "end": e, "duration": round(e - s, 2),
                "first_line": c.get("first_line"), "last_line": c.get("last_line"), "score": c.get("score"),
                "flags": c.get("flags", [])}
        if render:
            dst = job.out("shorts", f"short-{i + 1:02d}.mp4")
            p = cut(vp, s, e, dst)
            if p.returncode:
                errs.append(f"FFmpeg short {i + 1}: {p.stderr[-300:]}")
            else:
                item["file"] = str(dst.relative_to(job.dir))
        made.append(item)
    st = "FAIL" if errs else ("PASS" if made else "WARN")
    return {"status": st, "errors": errs, "shorts": made, "max_seconds": max_s,
            "notes": ["Điểm hook của shorts.py dùng từ điển tiếng Anh: với tiếng Việt chỉ tin phần OPEN/CLOSE",
                      "Mỗi Short cần hook mới ở dòng đầu; dán link video gốc bằng tính năng 'Related video' trong Studio"]}
