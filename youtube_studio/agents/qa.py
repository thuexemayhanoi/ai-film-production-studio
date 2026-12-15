"""YouTube QA Agent: kỹ thuật video/âm thanh, giấy phép tài sản, khai báo bắt buộc, trùng lặp.

Chỉ PASS khi đo được. Thiếu dữ liệu bắt buộc => FAIL (không giả định).
"""
from __future__ import annotations

import re
import subprocess
from fractions import Fraction

from ..common import ffprobe, loudness, read_json, sha256_file

ALLOWED_LICENSES = {"original", "owned", "cc0", "cc0-1.0", "public-domain", "mit", "apache-2.0", "ofl-1.1",
                    "cc-by-4.0", "cc-by-3.0", "bsd-3-clause", "youtube-audio-library"}
BLOCKED_HINTS = ("nc", "noncommercial", "non-commercial", "nd", "unknown", "")


def detect(path, filt: str) -> list[str]:
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vf", filt, "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return re.findall(r"(black_start:\S+ black_end:\S+ black_duration:\S+|freeze_start: \S+|freeze_duration: \S+)",
                      r.stderr)


def check_video(path, is_short: bool, loud_target: float = -14.0) -> tuple[dict, list, list]:
    errs, warns = [], []
    pr = ffprobe(path)
    v = next((s for s in pr["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in pr["streams"] if s["codec_type"] == "audio"), None)
    dur = float(pr["format"]["duration"])
    info = {"duration_s": round(dur, 2), "size_mb": round(int(pr["format"]["size"]) / 1_048_576, 1)}
    if not v:
        return info, ["Không có luồng hình"], warns
    w, h = int(v["width"]), int(v["height"])
    rate = v.get("avg_frame_rate", "0/0")
    fps = float(Fraction(rate)) if rate not in ("0/0", "") else 0.0
    info.update({"vcodec": v["codec_name"], "width": w, "height": h, "fps": round(fps, 3),
                 "pix_fmt": v.get("pix_fmt"), "color_primaries": v.get("color_primaries"),
                 "color_transfer": v.get("color_transfer"), "color_space": v.get("color_space")})
    if v["codec_name"] not in ("h264", "hevc", "vp9", "av1"):
        errs.append(f"Codec hình {v['codec_name']} không phải H.264/HEVC/VP9/AV1")
    if v.get("pix_fmt") not in ("yuv420p", "yuvj420p", None):
        warns.append(f"pix_fmt {v.get('pix_fmt')}: YouTube khuyến nghị yuv420p")
    if not (v.get("color_primaries") == "bt709" and v.get("color_space") in ("bt709", None)):
        errs.append("Chưa tag BT.709 (quy tắc studio: master phải tag BT.709)")
    if is_short:
        if h <= w:
            errs.append(f"Shorts phải dọc hoặc vuông ({w}x{h})")
        if dur > 180:
            errs.append(f"Shorts dài {dur:.0f}s > 180s")
        elif dur > 60:
            warns.append(f"Shorts {dur:.0f}s > 60s: hợp lệ nhưng ít được đẩy hơn bản ≤ 60s với kênh mới (theo dõi số liệu)")
    else:
        if min(w, h) < 720:
            warns.append(f"Độ phân giải {w}x{h} < 720p")
    if fps and not 23.9 <= fps <= 60.1:
        warns.append(f"FPS {fps} ngoài 24–60")
    if not a:
        errs.append("Không có luồng âm thanh")
    else:
        info["acodec"] = a["codec_name"]
        info["sample_rate"] = int(a.get("sample_rate", 0))
        L = loudness(path)
        info.update(L)
        if L:
            if abs(L["lufs"] - loud_target) > 1.0:
                errs.append(f"Loudness {L['lufs']:.1f} LUFS lệch > 1 LU so với {loud_target}")
            if L["true_peak"] > -1.0:
                errs.append(f"True peak {L['true_peak']:.1f} dBTP > −1.0")
    blacks = [x for x in detect(path, "blackdetect=d=0.5:pix_th=0.10") if x.startswith("black_start")]
    if blacks:
        warns.append(f"{len(blacks)} đoạn đen ≥ 0,5s: {blacks[:3]}")
    freezes = [x for x in detect(path, "freezedetect=n=0.003:d=2") if x.startswith("freeze_start")]
    if freezes:
        warns.append(f"{len(freezes)} đoạn đứng hình ≥ 2s")
    return info, errs, warns


def check_licenses(job) -> tuple[dict, list, list]:
    p = job.path("assets_license")
    if not p or not p.exists():
        return {}, ["Thiếu assets_license (danh sách tài sản + giấy phép): không thể xác nhận bản quyền"], []
    d = read_json(p)
    assets = d.get("assets", d if isinstance(d, list) else [])
    bad = []
    for x in assets:
        lic = str(x.get("license", "")).strip().lower()
        if lic not in ALLOWED_LICENSES or any(lic == b or f"-{b}" in lic for b in BLOCKED_HINTS if b):
            bad.append(f"{x.get('id') or x.get('path')}: '{x.get('license')}'")
    attrib = [x for x in assets if str(x.get("license", "")).lower().startswith("cc-by") and not x.get("credit")]
    errs = [f"Giấy phép không được dùng thương mại hoặc chưa rõ: {bad}"] if bad else []
    warns = [f"{len(attrib)} tài sản CC-BY thiếu dòng ghi công (credit)"] if attrib else []
    return {"assets": len(assets), "ai_tools": d.get("ai_tools", [])}, errs, warns


def run(job, matrix_hashes: set | None = None) -> dict:
    sp, ch = job.spec, job.channel
    errs, warns, info = [], [], {}
    for k in ("made_for_kids", "altered_content"):
        if k not in sp and f"{k}_default" not in ch:
            errs.append(f"Chưa khai báo {k}")
    mfk = sp.get("made_for_kids", ch["made_for_kids_default"])
    if ch.get("warning_text") and mfk:
        errs.append("Kênh kinh dị không thể đặt made_for_kids=true")
    vp = job.path("video")
    if not vp or not vp.exists():
        errs.append("Thiếu tệp video")
    else:
        vi, e, w = check_video(vp, sp.get("format") == "short")
        info["video"] = vi
        errs += e
        warns += w
        info["video_sha256"] = sha256_file(vp)
        if matrix_hashes and info["video_sha256"] in matrix_hashes:
            errs.append("Video trùng hash với một video đã có trong Master Matrix (tránh đăng lặp)")
    li, e, w = check_licenses(job)
    info["licenses"] = li
    errs += e
    warns += w
    if ch.get("warning_text") and not sp.get("opening_warning_shown", False):
        errs.append("Phim kinh dị phải mở đầu bằng câu cảnh báo của kênh (đặt opening_warning_shown=true sau khi kiểm)")
    return {"status": "FAIL" if errs else ("WARN" if warns else "PASS"), "errors": errs, "warnings": warns, **info}
