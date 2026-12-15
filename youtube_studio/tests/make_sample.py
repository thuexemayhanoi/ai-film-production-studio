#!/usr/bin/env python3
"""Tạo dữ liệu MẪU cho kiểm thử end-to-end (không phải số liệu kênh thật).

    python3 youtube_studio/tests/make_sample.py OUT_DIR

Sinh: video dài 150 s 1280x720 (24 fps, BT.709, −14 LUFS), Short 9:16 40 s, transcript SRT tiếng Việt,
kịch bản, assets_license.json, CSV Analytics/Retention kiểu YouTube Studio (đánh dấu SAMPLE).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FONT = ROOT / ".claude" / "skills" / "youtube-skill" / "fonts" / "Inter.ttf"

LINES = [
    (0.0, 5.5, "Tại sao chiếc giếng làng bỏ hoang suốt bốn mươi năm lại có tiếng gõ mỗi đêm rằm?"),
    (6.5, 13.0, "Ông Tư là người cuối cùng còn nhớ đêm cái giếng bị lấp."),
    (14.0, 22.0, "Ông kể rằng tiếng gõ không đến từ đáy giếng, mà từ phía sau bức tường gạch cũ."),
    (23.5, 31.0, "Người trong làng gọi đó là lời nhắc của những người chưa được đưa về nhà."),
    (34.0, 41.5, "Năm ấy lũ lớn, cả xóm Đê mất liên lạc với thị trấn ba ngày liền."),
    (42.5, 50.0, "Khi nước rút, người ta tìm thấy một chiếc đèn dầu vẫn còn ấm bên miệng giếng."),
    (51.0, 58.5, "Không ai nhận chiếc đèn, và cũng không ai dám thổi tắt nó."),
    (62.0, 69.5, "Nhưng điều gì đã khiến cả làng quyết định lấp giếng chỉ sau một đêm?"),
    (70.5, 78.0, "Câu trả lời nằm trong cuốn sổ ghi chép của thầy giáo làng."),
    (79.0, 87.0, "Trong đó ông viết rằng tiếng gõ luôn đủ bảy lần, không hơn không kém."),
    (90.5, 98.0, "Bảy là số người đã đi qua đê đêm lũ và không bao giờ trở về."),
    (99.0, 107.5, "Từ đó đến nay, mỗi đêm rằm, dân làng vẫn thắp bảy nén nhang bên bờ tường."),
    (111.0, 118.5, "Và đêm qua, lần đầu tiên sau bốn mươi năm, người ta chỉ đếm được sáu tiếng gõ."),
    (119.5, 127.0, "Vậy người thứ bảy đã đi đâu?"),
    (130.0, 138.0, "Nếu muốn nghe phần tiếp theo của câu chuyện giếng làng, hãy đăng ký kênh."),
    (139.0, 146.0, "Hẹn gặp lại vào đêm rằm tới, khi tiếng gõ bắt đầu."),
]


def ts(s: float) -> str:
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{int(h):02d}:{int(m):02d}:{sec:06.3f}".replace(".", ",")


def ffmpeg(*args):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error", *args], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr)


def video(out: Path, w: int, h: int, dur: float, label: str):
    # Hình tổng hợp thay cảnh mỗi 12 s (khác nhau để chọn khung thumbnail); tiếng = tone theo câu thoại.
    vf = (f"drawtext=fontfile={FONT}:text='{label}':fontsize={h//14}:fontcolor=white:x=(w-tw)/2:y=h*0.08:"
          "box=1:boxcolor=black@0.5,"
          f"hue=h=t*25:s=1.2,format=yuv420p,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709")
    beeps = "+".join(f"between(t,{a},{b})*0.35*sin(2*PI*(220+40*{i%5})*t)" for i, (a, b, _) in enumerate(LINES) if a < dur)
    ffmpeg("-f", "lavfi", "-i", f"testsrc2=s={w}x{h}:r=24:d={dur}",
           "-f", "lavfi", "-i", f"aevalsrc='{beeps}':s=48000:d={dur}",
           "-vf", vf, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k",
           "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
           "-movflags", "+faststart", "-shortest", str(out))


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    srt = "\n".join(f"{i+1}\n{ts(a)} --> {ts(b)}\n{t}\n" for i, (a, b, t) in enumerate(LINES))
    (out / "transcript.srt").write_text(srt, encoding="utf-8")
    (out / "script.txt").write_text(
        "\n\n".join(" ".join(t for a, b, t in LINES[i:i + 4]) for i in range(0, len(LINES), 4)), encoding="utf-8")
    video(out / "long.mp4", 1280, 720, 150, "SAMPLE - Gieng lang dem ram")
    video(out / "short.mp4", 1080, 1920, 40, "SAMPLE SHORT")
    (out / "assets_license.json").write_text(json.dumps({"assets": [
        {"id": "video-synthetic", "license": "original", "path": "long.mp4"},
        {"id": "tone-audio", "license": "original"},
        {"id": "font-inter", "license": "OFL-1.1", "credit": "Inter (rsms/inter)"},
        {"id": "voice-vieneu-v3-turbo", "license": "Apache-2.0", "credit": "VieNeu-TTS"},
    ], "ai_tools": ["VieNeu-TTS v3 Turbo (Apache-2.0)"], "sample": True}, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "assets_license_bad.json").write_text(json.dumps({"assets": [
        {"id": "music-x", "license": "CC-BY-NC-4.0"}, {"id": "voice-y", "license": "unknown"}]}), encoding="utf-8")
    (out / "studio_table_data.csv").write_text(
        "Nội dung,Tiêu đề video,Thời gian xuất bản video,Thời lượng,Số lượt xem,Thời gian xem (giờ),Số người đăng ký,"
        "Số lần hiển thị,Tỷ lệ nhấp của số lần hiển thị (%),Thời lượng xem trung bình,Tỷ lệ phần trăm đã xem trung bình (%)\n"
        "Total,,,,5420,310.0,41,98000,3.18,,\n"
        "SAMPLE001,[SAMPLE] Giếng làng đêm rằm,\"Dec 1, 2026\",146,3100,180.2,30,52000,5.2,0:03:30,42.1\n"
        "SAMPLE002,[SAMPLE] Bảy tiếng gõ,\"Dec 3, 2026\",612,1900,120.5,11,40000,1.4,0:01:56,19.0\n"
        "SAMPLE003,[SAMPLE] Đèn dầu bên giếng,\"Dec 5, 2026\",58,420,9.8,0,6000,2.3,0:00:40,69.0\n",
        encoding="utf-8")
    (out / "retention.csv").write_text("Video position (%),Absolute audience retention (%)\n" + "\n".join(
        f"{p},{max(8, 100 - p * 0.6 - (25 if p > 40 else 0) - (8 if p > 2 else 0)):.1f}" for p in range(0, 101, 2)),
        encoding="utf-8")
    print(json.dumps({"out": str(out), "files": sorted(p.name for p in out.iterdir())}, ensure_ascii=False))


if __name__ == "__main__":
    main()
