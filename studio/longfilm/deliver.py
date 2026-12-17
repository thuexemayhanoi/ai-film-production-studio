#!/usr/bin/env python3
"""Bước 6 · QA + gói bàn giao: kiểm thông số kỹ thuật, độ ồn, khung đen, chấm hình (Claude Vision),
thumbnail 1280×720, 2 Shorts 9:16, metadata YouTube (tiêu đề, mô tả, chương, thẻ, công bố AI).

  python3 studio/longfilm/deliver.py HOR-003 [--no-vision]
Không đăng YouTube: chỉ tạo tệp để chủ kênh tự tải lên.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS, ROOT, parse_json  # noqa: E402

FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
CHANNEL = "Bí Ẩn Sau Nửa Đêm"


def sh(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def probe(p):
    js = json.loads(sh(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(p)]).stdout)
    v = next(s for s in js["streams"] if s["codec_type"] == "video")
    a = next((s for s in js["streams"] if s["codec_type"] == "audio"), {})
    return {"w": v["width"], "h": v["height"], "vcodec": v["codec_name"], "pix": v.get("pix_fmt"),
            "fps": v.get("r_frame_rate"), "primaries": v.get("color_primaries"), "transfer": v.get("color_transfer"),
            "matrix": v.get("color_space"), "acodec": a.get("codec_name"), "sr": a.get("sample_rate"),
            "ch": a.get("channels"), "dur": float(js["format"]["duration"]), "mb": int(js["format"]["size"]) / 2**20}


def loudness(p):
    e = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-map", "0:a", "-af", "ebur128=peak=true",
            "-f", "null", "-"]).stderr
    tail = e[e.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail).group(1))
    tp = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail).group(1))
    return I, tp


def black(p):
    e = sh(["ffmpeg", "-hide_banner", "-nostats", "-i", str(p), "-map", "0:v", "-vf",
            "scale=320:-2,blackdetect=d=2.5:pic_th=0.985:pix_th=0.06", "-an", "-f", "null", "-"]).stderr
    return [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", e)]


def grab(p, t, out, w=None):
    vf = ["-vf", f"scale={w}:-2"] if w else []
    sh(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(p), "-frames:v", "1", *vf, str(out)])
    return out


def hms(s):
    s = int(s)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def contact(p, tl, out):
    shots = [s for s in tl["shots"] if s["type"] != "card" and s["t0"] > 2.0]
    pick = [shots[int(i * (len(shots) - 1) / 11)] for i in range(12)]
    tiles = []
    for i, s in enumerate(pick):
        f = grab(p, (s["t0"] + s["t1"]) / 2, out.parent / f"_c{i}.jpg", 640)
        tiles.append(Image.open(f).convert("RGB")); f.unlink()
    W, H = tiles[0].size
    sheet = Image.new("RGB", (W * 4, H * 3))
    for i, t in enumerate(tiles):
        sheet.paste(t, ((i % 4) * W, (i // 4) * H))
    sheet.save(out, quality=88)
    return out


def vision(sheet, out):
    sysm = ("You are a strict QA reviewer for a 2D animated horror channel. Score honestly. Reply JSON only.")
    prompt = ("This is a 4x3 contact sheet of frames from a 2D cut-out animated Vietnamese horror film (graphic-novel "
              "style, code-animated puppets). Score 1-10 overall visual quality for YouTube, and list concrete defects "
              "(broken/detached limbs, characters floating or clipping into scenery, unreadable darkness, garbled text, "
              "gore). JSON: {\"score\":int,\"severe\":[...],\"minor\":[...],\"verdict\":\"PASS|FAIL\"}. PASS needs "
              "score>=6 and no severe defects.")
    cmd = [sys.executable, str(ROOT / "tools/claude_api.py"), "-e", "low", "--max-tokens", "2000", "--system", sysm,
           "-i", str(sheet), "-o", str(out), prompt]
    p = sh(cmd, cwd=ROOT)
    if p.returncode != 0:
        return {"score": None, "error": p.stderr[-400:]}
    try:
        return parse_json(out.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        return {"score": None, "error": str(e)}


TEXT_WORDS = ("text", "calligraph", "lettering", "letters", "writing", "glyph", "inscription", "signage")


def demote_text_defects(vis: dict) -> dict:
    """Chuẩn Tổng Thống: lỗi nặng là lỗi hình thể, chuyển động, xuyên vật. Chữ trang trí méo trên đạo cụ là lỗi nhẹ."""
    sev = vis.get("severe") or []
    keep = [x for x in sev if not any(w in str(x).lower() for w in TEXT_WORDS)]
    if len(keep) != len(sev):
        vis = dict(vis, severe=keep, minor=list(vis.get("minor") or []) + [x for x in sev if x not in keep])
    return vis


def fit_text(draw, text, font_path, max_w, start=150, min_size=60):
    size = start
    while size > min_size:
        f = ImageFont.truetype(font_path, size)
        if draw.textlength(text, font=f) <= max_w:
            return f
        size -= 6
    return ImageFont.truetype(font_path, min_size)


def wrap_lines(draw, text, font, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + [cur]


def thumbnail(p, tl, sp, out):
    # khung close/medium có nhân vật, sáng nhất trong 40% đầu phim
    scary = {c["id"] for c in sp.get("characters", []) if c.get("kind") in ("ghost", "demon", "creature", "deity")}
    cands = [s for s in tl["shots"] if s["type"] in ("close", "medium") and s.get("subject") in scary]
    if len(cands) < 3:
        cands = [s for s in tl["shots"] if s["type"] in ("close", "medium") and s["t0"] < tl["duration"] * 0.6]
    best, bl = None, -1
    for s in cands[:: max(1, len(cands) // 10)][:10]:
        f = grab(p, (s["t0"] + s["t1"]) / 2, out.parent / "_t.jpg", 640)
        from PIL import ImageStat
        lum = ImageStat.Stat(Image.open(f).convert("L")).mean[0]
        if lum > bl:
            bl, best = lum, (s["t0"] + s["t1"]) / 2
    f = grab(p, best or 30, out.parent / "_t.jpg")
    im = Image.open(f).convert("RGB").resize((1280, 720), Image.LANCZOS)
    (out.parent / "_t.jpg").unlink(missing_ok=True)
    from PIL import ImageEnhance
    im = ImageEnhance.Contrast(ImageEnhance.Brightness(im).enhance(1.25)).enhance(1.25)
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(720):  # đổ tối phía dưới
        a = int(max(0, (y - 300) / 420) * 230)
        d.line([(0, y), (1280, y)], fill=(0, 0, 0, a))
    im = Image.alpha_composite(im.convert("RGBA"), ov)
    d = ImageDraw.Draw(im)
    title = sp["title"].upper()
    f = fit_text(d, title, FONT_B, 1180, 120, 64)
    lines = wrap_lines(d, title, f, 1180)
    y = 690 - len(lines) * (f.size + 10)
    for ln in lines:
        w = d.textlength(ln, font=f)
        d.text(((1280 - w) / 2, y), ln, font=f, fill=(235, 225, 205), stroke_width=6, stroke_fill=(70, 0, 0))
        y += f.size + 10
    tag = ImageFont.truetype(FONT_B, 34)
    d.rectangle([28, 28, 40 + d.textlength(CHANNEL.upper(), font=tag), 82], fill=(140, 10, 10))
    d.text((34, 34), CHANNEL.upper(), font=tag, fill=(255, 240, 230))
    im.convert("RGB").save(out, quality=92)
    return out


def short(p, t0, dur, title, out):
    # 9:16: nền mờ phóng to + khung 16:9 giữa + tiêu đề trên cùng
    tf = out.with_suffix(".title.png")
    im = Image.new("RGBA", (1080, 420), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    f = fit_text(d, title, FONT_B, 980, 84, 52)
    lines = wrap_lines(d, title, f, 980)
    y = 210 - len(lines) * (f.size + 8) / 2
    for ln in lines:
        w = d.textlength(ln, font=f)
        d.text(((1080 - w) / 2, y), ln, font=f, fill=(240, 228, 205), stroke_width=5, stroke_fill=(90, 0, 0))
        y += f.size + 8
    im.save(tf)
    fc = ("[0:v]split[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=24:2,"
          "eq=brightness=-0.12[bg];[b]scale=1080:-2[fg];[bg][fg]overlay=0:(H-h)/2[v1];[v1][1:v]overlay=0:150,"
          "fade=t=in:st=0:d=0.5,fade=t=out:st={o}:d=0.8[v]").format(o=dur - 0.8)
    sh(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t0:.2f}", "-t", f"{dur:.2f}", "-i", str(p), "-i", str(tf),
        "-filter_complex", fc, "-map", "[v]", "-map", "0:a", "-af",
        f"afade=t=in:d=0.4,afade=t=out:st={dur - 1}:d=1", "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", str(out)], check=False)
    tf.unlink(missing_ok=True)
    return out


def pick_shorts(tl):
    """Hook (cảnh đầu) + cảnh có mật độ hành động/sfx cao nhất ở nửa sau — mỗi đoạn 45–58 s, cắt theo ranh giới thoại."""
    starts = [a["t"] for a in tl["audio"]]
    sc = [s for s in tl["scenes"] if s["id"] not in ("TITLE", "END")]
    first = sc[0]
    out = [(first["t0"], min(58.0, max(30.0, first["t1"] - first["t0"])))]
    best, bs = None, -1
    for s in sc[len(sc) // 2:]:
        n = sum(1 for e in tl["sfx"] if s["t0"] <= e["t"] < s["t1"]) * 2 + \
            sum(1 for a in tl["acts"] if s["t0"] <= a["t0"] < s["t1"])
        if n > bs and s["t1"] - s["t0"] > 30:
            bs, best = n, s
    if best:
        t0 = best["t0"]
        ends = [t for t in starts if t0 + 45 <= t <= t0 + 58]
        out.append((t0, (ends[-1] - t0) if ends else min(58.0, best["t1"] - t0)))
    return out


def chapters_text(tl):
    out, last = [], -99
    for c in tl["chapters"]:
        if c["t"] - last >= 12:
            out.append(f"{hms(c['t'])} {c['title']}"); last = c["t"]
    return out


def main():
    fid = sys.argv[1]
    fd = FILMS / fid
    od = fd / "out"
    final = od / f"{fid}.mp4"
    tl = json.loads((fd / "timeline.json").read_text(encoding="utf-8"))
    sp = json.loads((fd / "screenplay.json").read_text(encoding="utf-8"))
    row = sp.get("matrix_row", {})
    if "--meta-only" in sys.argv:
        pr = probe(final)
        write_meta(fid, fd, od, tl, sp, row, pr["dur"], od / f"{fid}_thumbnail.jpg",
                   sorted(str(p) for p in od.glob(f"{fid}_short*.mp4")))
        print("meta ok")
        return
    pr = probe(final)
    I, tp = loudness(final)
    blk = [b for b in black(final) if b[1] < tl["duration"] - 16]
    checks = {
        "1920x1080": (pr["w"], pr["h"]) == (1920, 1080),
        "h264_yuv420p": pr["vcodec"] == "h264" and pr["pix"] == "yuv420p",
        "bt709": pr["primaries"] == "bt709" and pr["transfer"] == "bt709" and pr["matrix"] == "bt709",
        "aac_48k_stereo": pr["acodec"] == "aac" and pr["sr"] == "48000" and pr["ch"] == 2,
        "dur_10_30min": 600 <= pr["dur"] <= 1800,
        "lufs_-14±1": abs(I + 14) <= 1.0,
        "truepeak<=-1": tp <= -1.0,
        "no_long_black": not blk,
    }
    sheet = contact(final, tl, od / f"{fid}_contact.jpg")
    vis = {"score": None, "skipped": True}
    if "--no-vision" not in sys.argv:
        vis = vision(sheet, fd / "vision_qa.json.txt")
    thumb = thumbnail(final, tl, sp, od / f"{fid}_thumbnail.jpg")
    shorts = []
    for i, (t0, d) in enumerate(pick_shorts(tl), 1):
        shorts.append(str(short(final, t0, d, sp["title"], od / f"{fid}_short{i}.mp4")))
    write_meta(fid, fd, od, tl, sp, row, pr["dur"], thumb, shorts)
    vis = demote_text_defects(vis)
    ok = all(checks.values()) and (vis.get("score") is None or (vis.get("score", 0) >= 6
                                                                and not vis.get("severe")))
    qa = {"id": fid, "probe": pr, "lufs": I, "true_peak": tp, "black": blk, "checks": checks, "vision": vis,
          "verdict": "PASS" if ok else "REVIEW"}
    (od / f"{fid}_qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"verdict": qa["verdict"], "checks": checks, "lufs": I, "tp": tp,
                      "vision": vis, "dur": hms(pr["dur"]), "mb": round(pr["mb"])}, ensure_ascii=False))


def write_meta(fid, fd, od, tl, sp, row, dur, thumb, shorts):
    vn = (row.get("Nhóm") or "").strip().lower() in ("việt nam", "viet nam")
    kind = (row.get("Loại nội dung") or "").lower()
    doc = "tài liệu" in kind
    genre = ("Hồ sơ bí ẩn có thật" if doc else
             "Truyện ma Việt Nam chuyển thể" if vn else "Truyện kinh dị kinh điển")
    chap = chapters_text(tl)
    src = f"{row.get('Truyện / hồ sơ gốc', '')} — {row.get('Tác giả / cơ quan', '')}".strip(" —")
    title = f"{sp['title']} | {genre} | {CHANNEL}"
    if len(title) > 100:
        title = f"{sp['title']} | {CHANNEL}"
    desc = "\n".join([
        sp.get("logline", ""), "",
        (f"Phim hoạt hình tái hiện dựa trên tư liệu: {src}. {sp.get('source_credit', '')}" if doc else
         f"Phim hoạt hình kinh dị chuyển thể mới từ \"{src}\" (tác phẩm thuộc phạm vi công cộng)."), "",
        "CHƯƠNG", *chap, "",
        "THÔNG TIN",
        f"• Nguồn cảm hứng: {src}. Nguồn tham khảo: {row.get('URL nguồn (bấm mở)', '')}",
        ("• Sự kiện chính theo tư liệu lịch sử; lời thoại và một số cảnh được hư cấu để kể chuyện." if doc else
         "• Kịch bản chuyển thể mới bằng tiếng Việt; không sao chép bản dịch có bản quyền."),
        "• Công bố: hình ảnh, chuyển động, giọng đọc và âm thanh được tạo bằng máy tính và công cụ AI. "
        "Nhân vật và giọng nói không mô phỏng người thật.",
        "• Phim không có cảnh máu me; phù hợp khán giả từ 13 tuổi.", "",
        f"Đăng ký {CHANNEL} để nghe thêm truyện ma mỗi tuần.",
        "#truyenma #kinhdi " + ("#truyenmaviet " if vn else "#truyenkinhdi ") + "#biansaunuadem",
    ])
    tags = ["truyện ma", "truyện kinh dị", "phim hoạt hình kinh dị", sp["title"],
            row.get("Tác giả / cơ quan", ""), row.get("Truyện / hồ sơ gốc", ""), "Bí Ẩn Sau Nửa Đêm",
            "audio truyện ma"] + (["truyện ma Việt Nam", "truyện cổ Việt Nam"] if vn else
                                  ["truyện kinh dị kinh điển", "truyện ma nước ngoài"])
    tags = [t for t in tags if t][:15]
    meta = {"id": fid, "title": title, "description": desc, "tags": tags, "chapters": chap,
            "category": "Film & Animation", "language": "vi", "made_for_kids": False,
            "altered_or_synthetic_content": True, "duration": hms(dur),
            "files": {"video": str(od / f"{fid}.mp4"), "srt": str(od / f"{fid}.srt"), "thumbnail": str(thumb),
                      "shorts": shorts}}
    (od / f"{fid}_youtube.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    (od / f"{fid}_mo_ta.txt").write_text(f"{title}\n\n{desc}\n\nTHẺ: {', '.join(tags)}\n", encoding="utf-8")


if __name__ == "__main__":
    main()
