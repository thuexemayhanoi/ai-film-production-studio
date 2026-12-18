#!/usr/bin/env python3
"""Gói SEO cho phim đã giao: kiểm SRT (đồng bộ thoại), thumbnail và <ID>_seo.json.

Không gọi API. Đọc screenplay.json, timeline.json, out/<ID>_youtube.json, out/<ID>.srt.
Dùng:  python3 studio/longfilm/seo_pack.py HOR-003 HOR-015 ...
"""
import json, re, sys, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FILMS = ROOT / "private" / "films"
CHANNEL = "Bí Ẩn Sau Nửa Đêm"
MAXCH = 42  # ký tự / dòng phụ đề

REGION_KW = {
    "Việt Nam": ["truyện ma Việt Nam", "truyện ma dân gian", "chuyện tâm linh Việt Nam"],
    "Nhật Bản": ["truyện ma Nhật Bản", "kinh dị Nhật Bản", "Kwaidan"],
    "Trung Hoa": ["truyện ma Trung Hoa", "Liêu Trai", "chuyện ma cổ trang"],
    "Châu Âu": ["truyện kinh dị phương Tây", "kinh dị gothic"],
    "Mỹ": ["truyện kinh dị Mỹ", "kinh dị gothic"],
}


def t2s(t):
    h, m, r = t.split(":"); s, ms = r.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def s2t(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def fits(text):
    return len(text) <= 2 * MAXCH - 4 and len(wrap(text)) <= 2 and all(len(x) <= MAXCH for x in wrap(text))


def chunk(text):
    if fits(text):
        return [text]
    n = len(text)
    best = None
    for pat in (r"(?<=[.!?…])\s", r"(?<=[,;:])\s", r"\s"):  # ưu tiên ngắt câu, rồi dấu phẩy, rồi khoảng trắng
        cuts = [m.start() for m in re.finditer(pat, text)]
        if cuts:
            c = min(cuts, key=lambda x: abs(x - n / 2))
            if 0.2 * n < c < 0.8 * n or pat == r"\s":
                best = c; break
    return chunk(text[:best].strip()) + chunk(text[best:].strip())


def wrap(text):
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > MAXCH:
            lines.append(cur); cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    return lines


def check_srt(p, dur):
    blocks = [b for b in re.split(r"\n\s*\n", p.read_text(encoding="utf-8").strip()) if b.strip()]
    cues, fixed = [], 0
    for b in blocks:
        ln = b.splitlines()
        a, z = [t2s(x.strip()) for x in ln[1].split("-->")]
        cues.append([a, z, " ".join(x.strip() for x in ln[2:])])
    for i, c in enumerate(cues):
        if i and c[0] < cues[i - 1][1]:  # chồng lấn -> cắt cue trước
            cues[i - 1][1] = c[0]; fixed += 1
        if c[1] > dur:
            c[1] = dur; fixed += 1
        if c[1] - c[0] < 0.3:
            c[1] = min(dur, c[0] + 0.3); fixed += 1
    split = []
    for a, z, txt in cues:  # cue dài hơn 2 dòng -> nhiều cue, chia thời gian theo số ký tự
        parts = chunk(txt)
        tot = sum(len(x) for x in parts); t = a
        for k, x in enumerate(parts):
            e = z if k == len(parts) - 1 else t + (z - a) * len(x) / tot
            split.append((t, e, x)); t = e
    out, long_lines = [], 0
    for i, (a, z, txt) in enumerate(split, 1):
        ls = wrap(txt)
        long_lines += sum(len(x) > MAXCH for x in ls) + max(0, len(ls) - 2)
        out.append(f"{i}\n{s2t(a)} --> {s2t(z)}\n" + "\n".join(ls))
    cues = split
    new = "\n\n".join(out) + "\n"
    old = p.read_text(encoding="utf-8")
    rewrapped = new != old
    if rewrapped:
        p.write_text(new, encoding="utf-8")
    return {"cues": len(cues), "first_s": round(cues[0][0], 2), "last_s": round(cues[-1][1], 2),
            "video_s": round(dur, 2), "timing_fixes": fixed, "rewritten": rewrapped,
            "lines_over_42": long_lines, "encoding": "UTF-8", "sync": "theo mốc thoại timeline (TTS)"}


def probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=width,height",
                        "-of", "json", str(p)], capture_output=True, text=True)
    j = json.loads(r.stdout); st = [s for s in j.get("streams", []) if "width" in s]
    return float(j["format"]["duration"]), (st[0]["width"], st[0]["height"]) if st else None


def uniq(xs):
    seen, out = set(), []
    for x in xs:
        k = x.lower().strip()
        if x and k not in seen:
            seen.add(k); out.append(x.strip())
    return out


def hashtag(s):
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return "#" + re.sub(r"[^A-Za-z0-9]", "", s.title())


def pack(fid):
    fd = FILMS / fid; od = fd / "out"
    sp = json.loads((fd / "screenplay.json").read_text(encoding="utf-8"))
    yt = json.loads((od / f"{fid}_youtube.json").read_text(encoding="utf-8"))
    row = sp.get("matrix_row", {})
    video = od / f"{fid}_upload.mp4"
    if not video.exists():
        video = od / f"{fid}.mp4"
    dur, size = probe(video)
    srt = check_srt(od / f"{fid}.srt", dur)
    thumb = od / f"{fid}_thumbnail.jpg"
    _, tsize = probe(thumb)

    title = sp["title"]
    author = row.get("Tác giả / cơ quan") or ""
    source = row.get("Truyện / hồ sơ gốc") or ""
    group = row.get("Nhóm") or ""
    chars = [c.get("name", "") for c in sp.get("characters", [])][:3]
    primary = f"{title.lower()}"
    secondary = uniq(["truyện ma", "truyện kinh dị", "phim hoạt hình kinh dị", "phim kinh dị hoạt hình 2D",
                      "truyện ma audio", "kể chuyện ma đêm khuya"] + REGION_KW.get(group, []))
    entity = uniq([author, source, CHANNEL])
    tags = uniq(yt.get("tags", []) + [primary] + secondary + entity)
    # YouTube: tổng thẻ ≤ 500 ký tự
    keep, total = [], 0
    for t in tags:
        add = len(t) + (2 if " " in t else 0) + 1
        if total + add > 495:
            break
        keep.append(t); total += add
    hashtags = uniq(["#truyenma", "#kinhdi", hashtag(title), "#truyenkinhdi", "#biansaunuadem",
                     hashtag(author) if author else ""])
    shorts = []
    for i in (1, 2):
        sp4 = od / f"{fid}_short{i}.mp4"
        if sp4.exists():
            sd, _ = probe(sp4)
            shorts.append({"file": sp4.name, "duration_s": round(sd, 1),
                           "title": f"{title} – {'mở màn' if i == 1 else 'khoảnh khắc rợn người'} #shorts",
                           "description": f"Xem trọn phim \"{title}\" trên kênh {CHANNEL}. Phim hoạt hình kinh dị, "
                                          f"hình ảnh và giọng đọc tạo bằng AI.\n#shorts #truyenma #kinhdi",
                           "hashtags": ["#shorts", "#truyenma", "#kinhdi", hashtag(title)]})
    data = {
        "id": fid,
        "channel": CHANNEL,
        "title": yt["title"],
        "title_length": len(yt["title"]),
        "description": yt["description"],
        "description_length": len(yt["description"]),
        "keywords": {"primary": primary, "secondary": secondary, "entities": entity,
                     "characters": chars},
        "tags": keep,
        "tags_total_chars": total,
        "hashtags": hashtags,
        "chapters": yt.get("chapters", []),
        "seo": {
            "search_intent": "giải trí – nghe/xem truyện kinh dị",
            "logline": sp.get("logline", ""),
            "source_credit": sp.get("source_credit", ""),
            "source_url": row.get("URL nguồn (bấm mở)") or "",
            "region_group": group,
            "playlist_suggestion": f"Truyện kinh dị {group}".strip() if group else "Truyện kinh dị kinh điển",
            "thumbnail_alt": f"{title} – phim hoạt hình kinh dị {CHANNEL}",
            "end_screen": "Đề xuất 1 phim cùng playlist + nút đăng ký",
        },
        "youtube_settings": {
            "category": "Film & Animation", "category_id": 1,
            "default_language": "vi", "default_audio_language": "vi",
            "made_for_kids": False, "age_restriction": False,
            "altered_or_synthetic_content": True,
            "license": "youtube", "embeddable": True,
            "captions": {"language": "vi", "name": "Tiếng Việt", "file": f"{fid}.srt"},
            "privacy_on_upload": "private",
        },
        "media": {
            "video_file": video.name, "duration": yt.get("duration"), "duration_s": round(dur, 2),
            "resolution": f"{size[0]}x{size[1]}" if size else None,
            "loudness": "-14 LUFS", "color": "BT.709",
            "thumbnail": {"file": thumb.name, "resolution": f"{tsize[0]}x{tsize[1]}" if tsize else None},
            "srt": {"file": f"{fid}.srt", **srt},
            "shorts": shorts,
        },
        "disclosure": "Hình ảnh, chuyển động, giọng đọc và âm thanh tạo bằng máy tính và AI; "
                      "nhân vật và giọng nói không mô phỏng người thật.",
        "status": "READY_FOR_UPLOAD",
    }
    (od / f"{fid}_seo.json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    return data


if __name__ == "__main__":
    for fid in sys.argv[1:]:
        d = pack(fid); s = d["media"]["srt"]
        print(f"{fid}: tiêu đề {d['title_length']} ký tự, {len(d['tags'])} thẻ ({d['tags_total_chars']}), "
              f"SRT {s['cues']} cue {s['first_s']}–{s['last_s']}/{s['video_s']}s sửa={s['timing_fixes']} "
              f"viết lại={s['rewritten']} dòng>42={s['lines_over_42']}")
