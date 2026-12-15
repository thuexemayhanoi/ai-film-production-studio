"""YouTube SEO Agent: tiêu đề, mô tả, chapters, tags, hashtag, danh mục, khai báo.

Không bịa: mọi câu trong mô tả lấy từ job.json (người viết) hoặc transcript; agent chỉ sắp xếp,
chèn từ khoá, kiểm giới hạn. Kiểm bằng 2 bộ công cụ độc lập: yt_seo.py lint (ultimate) và
youtube_pack.py build (youtube-skill).
"""
from __future__ import annotations

import tempfile
from pathlib import Path

from ..common import POLICY_FACTS, fmt_tc, nfc, parse_srt, read_json, run_tool, slug, write_json


def make_titles(job, keyword: str) -> list[str]:
    sp, ch = job.spec, job.channel
    if sp.get("titles"):
        return [nfc(t) for t in sp["titles"]]
    hook = nfc(sp.get("title_hook") or sp.get("topic", ""))
    kw_cap = keyword[:1].upper() + keyword[1:]
    out = []
    for t in ch.get("title_templates", ["{keyword} | {hook}"]):
        s = t.format(keyword=kw_cap, hook=hook).strip(" |–-")
        if s and s not in out:
            out.append(s)
    return out


def chapters_from(job, duration: float | None) -> list[list[str]]:
    sp = job.spec
    if sp.get("chapters"):
        return sp["chapters"]
    tp = job.path("transcript")
    if not tp or not tp.exists() or (duration or 0) < 120:
        return []
    r = run_tool("chapters", str(tp), "--json")
    data = r.get("data") or {}
    rows = data.get("chapters") or []
    cues = parse_srt(tp) if tp.suffix == ".srt" else []
    res = []
    for c in rows:
        t = float(c.get("start", c.get("t", 0)))
        # Tên chương = câu đầu tiên của đoạn (từ transcript thật), cắt ngắn; người duyệt sửa lại.
        first = next((q["text"] for q in cues if q["start"] >= t - 0.01), c.get("title", ""))
        res.append([fmt_tc(t), " ".join(first.split()[:7])])
    return res


def description(job, keyword: str, chapters: list, hashtags: list[str]) -> str:
    sp, ch = job.spec, job.channel
    # Dòng đầu = câu có từ khoá (hiện trong kết quả tìm kiếm); cảnh báo kênh kinh dị đứng ngay sau.
    parts = [nfc(sp.get("description_top") or "").strip()]
    if ch.get("warning_text"):
        parts.append(ch["warning_text"])
    if sp.get("description_body"):
        parts.append(nfc(sp["description_body"]))
    if chapters:
        parts.append("\n".join(f"{t} {name}" for t, name in chapters))
    if sp.get("credits"):
        parts.append("Ghi công: " + "; ".join(sp["credits"]))
    if sp.get("altered_content", ch["altered_content_default"]):
        parts.append(sp.get("ai_disclosure_line") or "Video có sử dụng công cụ AI để tạo hình ảnh/giọng đọc.")
    if hashtags:
        parts.append(" ".join(hashtags))
    return "\n\n".join(p for p in parts if p)


def tags_for(job, keyword: str, related: list[str]) -> list[str]:
    tags, total = [], 0
    for t in [keyword, *job.spec.get("tags", []), *related]:
        t = nfc(t).strip().lower()
        if not t or t in tags:
            continue
        cost = len(t) + (2 if " " in t else 0) + 1
        if total + cost > POLICY_FACTS["limits"]["tags_chars"]:
            break
        tags.append(t)
        total += cost
        if len(tags) >= 15:
            break
    return tags


def run(job) -> dict:
    sp, ch = job.spec, job.channel
    rs = job.result("research")
    keyword = nfc(sp.get("keyword") or rs.get("keyword") or sp.get("topic", "")).lower()
    # Chỉ gắn tag xuất hiện trong nội dung thật (tag lạc đề = metadata gây hiểu lầm, vi phạm chính sách spam).
    related = [x["phrase"] for x in rs.get("related", []) if x.get("grounded") and x["phrase"] != keyword][:10]
    qa = job.result("qa")
    duration = (qa.get("video") or {}).get("duration_s")
    titles = make_titles(job, keyword)
    hashtags = (sp.get("hashtags") or ch.get("hashtags") or [])[:3]
    if sp.get("format") == "short" and "#shorts" not in [h.lower() for h in hashtags]:
        hashtags = hashtags[:2] + ["#shorts"]
    chs = chapters_from(job, duration)
    desc = description(job, keyword, chs, hashtags)
    tags = tags_for(job, keyword, related)
    errs, warns = [], []
    if keyword not in nfc(sp.get("description_top") or "").lower():
        warns.append(f"Câu đầu mô tả (description_top) chưa chứa từ khoá '{keyword}'")
    if chs and not sp.get("chapters"):
        warns.append("Tên chương lấy 7 từ đầu của đoạn: biên tập lại trước khi đăng")
    if ch["category_id"] in ch.get("forbidden_categories", []):
        errs.append(f"Danh mục {ch['category_id']} bị cấm cho kênh này")
    if len(desc.encode()) > POLICY_FACTS["limits"]["description_bytes"]:
        errs.append("Mô tả > 5000 byte")
    for t in titles:
        if len(t) > POLICY_FACTS["limits"]["title_chars"]:
            errs.append(f"Tiêu đề > 100 ký tự: {t}")
        if any(c in t for c in "<>"):
            errs.append(f"Tiêu đề chứa < hoặc > (YouTube từ chối): {t}")
    lint = {}
    with tempfile.TemporaryDirectory() as td:
        dp = Path(td) / "desc.txt"
        dp.write_text(desc, encoding="utf-8")
        args = ["lint", "--title", titles[0], "--description", f"@{dp}", "--tags", ",".join(tags), "--keyword", keyword]
        if duration:
            args += ["--duration", str(int(duration))]
        if sp.get("format") == "short":
            args.append("--short")
        lint = run_tool("yt_seo", *args).get("data") or {}
    for issue in lint.get("issues", lint.get("findings", [])) if isinstance(lint, dict) else []:
        lvl = str(issue.get("level", issue.get("severity", ""))).upper()
        (errs if lvl == "ERROR" else warns).append(f"yt_seo: {issue.get('message', issue)}")
    upload = {
        "video": str(job.path("video")) if job.path("video") else "",
        "phrase": keyword, "titles": titles,
        "description": {"top": desc.split("\n\n")[0], "body": "\n\n".join(desc.split("\n\n")[1:]), "links": [],
                        "hashtags": []},
        "chapters": chs, "tags": tags, "category": ch["category_id"],
        "made_for_kids": sp.get("made_for_kids", ch["made_for_kids_default"]),
        "altered_content": sp.get("altered_content", ch["altered_content_default"]),
        "privacy": sp.get("privacy", ch.get("default_privacy", "private")),
    }
    if sp.get("schedule"):
        upload["schedule"] = sp["schedule"]
    out = job.out("seo")
    out.mkdir(parents=True, exist_ok=True)
    write_json(out / "upload.json", upload)
    pack = {}
    if upload["video"] and Path(upload["video"]).exists():
        r = run_tool("pack", "build", str(out / "upload.json"), "--out", str(out / "pack"), parse_json=False, timeout=300)
        pack = read_json(out / "pack" / "manifest.json") or {"error": r.get("stderr", "")[-400:]}
        for w_ in pack.get("warnings", []) if isinstance(pack, dict) else []:
            warns.append(f"youtube_pack: {w_}")
        if r.get("rc") not in (0, None):
            errs.append(f"youtube_pack build lỗi: {r.get('stderr', '')[-300:]}")
    return {"status": "FAIL" if errs else ("WARN" if warns else "PASS"), "errors": errs, "warnings": warns,
            "keyword": keyword, "title": titles[0], "title_variants": titles, "description": desc, "tags": tags,
            "hashtags": hashtags, "chapters": chs, "category_id": ch["category_id"],
            "default_language": sp.get("language", ch["language"]), "lint_score": lint.get("score") if isinstance(lint, dict) else None,
            "slug": slug(titles[0]), "upload_json": str((out / "upload.json").relative_to(job.dir))}
