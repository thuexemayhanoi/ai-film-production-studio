"""YouTube Research Agent: cụm từ người dùng thật sự gõ, search intent, đối thủ (nếu có API key).

Nguồn: autocomplete công khai của YouTube (suggest.py, miễn phí, ~10 request/lần) có cache 7 ngày.
Đối thủ/top video chỉ chạy khi có YOUTUBE_API_KEY (1/100 lượt search.list mỗi ngày).
"""
from __future__ import annotations

import os
import re
import tempfile
import time
from pathlib import Path

from ..common import CACHE_DIR, hash_obj, nfc, read_json, run_tool, write_json

TTL = 7 * 86400
INTENT_RULES = [  # (intent, từ khoá) — thứ tự ưu tiên
    ("transactional", ["giá", "thuê", "mua", "bán", "đặt", "book", "price", "rent", "buy", "cheap", "rẻ"]),
    ("local", ["gần", "ở hà nội", "hà nội", "near me", "quận", "phố"]),
    ("informational", ["cách", "là gì", "tại sao", "vì sao", "how", "why", "what", "hướng dẫn", "kinh nghiệm",
                       "luật", "thủ tục", "bao nhiêu"]),
    ("entertainment", ["phim", "truyện", "ma", "kinh dị", "hài", "cổ tích", "hoạt hình", "story", "horror",
                       "funny", "cartoon", "shorts"]),
]


def classify_intent(phrase: str, default: str = "informational") -> str:
    p = f" {nfc(phrase).lower()} "
    for intent, words in INTENT_RULES:
        if any(f" {w} " in p or p.strip().startswith(w) for w in words):
            return intent
    return default


def suggestions(topic: str, lang: str, country: str, offline: bool, deep: bool = False) -> dict:
    key = hash_obj({"t": nfc(topic).lower(), "l": lang, "c": country, "d": deep})
    cp = CACHE_DIR / "research" / f"{key}.json"
    cached = read_json(cp)
    if cached and (offline or time.time() - cached.get("_ts", 0) < TTL):
        return {**cached, "source": "cache"}
    if offline:
        return {"topic": topic, "suggestions": [], "source": "offline-no-cache"}
    with tempfile.TemporaryDirectory() as td:
        args = [topic, "--lang", lang, "--country", country, "--out", td] + (["--deep"] if deep else [])
        r = run_tool("suggest", *args, parse_json=False, timeout=120)
        data = read_json(Path(td) / "suggestions.json")
    if not data:
        return {"topic": topic, "suggestions": [], "source": "error", "error": r.get("stderr", "")[-300:]}
    data["_ts"] = time.time()
    write_json(cp, data)
    return {**data, "source": "live"}


def corpus(job) -> str:
    """Nội dung thật của video (kịch bản, transcript, mô tả do người viết) để neo từ khoá."""
    parts = [job.spec.get(k, "") for k in ("topic", "description_top", "description_body", "title_hook")]
    for k in ("script", "transcript"):
        p = job.path(k)
        if p and p.exists():
            parts.append(p.read_text(encoding="utf-8", errors="ignore"))
    return norm_text(" ".join(parts))


def norm_text(t: str) -> str:
    return " ".join(re.sub(r"[^\w\s]", " ", nfc(t).lower()).split())


def grounded(phrase: str, text: str) -> bool:
    return bool(text) and f" {norm_text(phrase)} " in f" {text} "


def pick_keyword(topic: str, phrases: list[str], text: str = "") -> str:
    """Cụm cụ thể nhất chứa đủ từ của chủ đề VÀ xuất hiện nguyên văn trong nội dung video
    (không hứa điều video không có). Không có nội dung để neo => giữ nguyên chủ đề."""
    words = set(nfc(topic).lower().split())
    ok = [p for p in phrases if words <= set(nfc(p).lower().split()) and grounded(p, text)]
    return max(ok, key=lambda p: (len(p.split()) <= 6, len(p.split())), default=nfc(topic).lower())


def run(job, offline: bool = False, deep: bool = False) -> dict:
    sp, ch = job.spec, job.channel
    topic = sp.get("topic") or sp.get("keyword")
    if not topic:
        return {"status": "FAIL", "errors": ["job.json thiếu 'topic'"]}
    lang = sp.get("language", ch["language"])
    country = ch.get("country", "VN")
    s = suggestions(topic, lang, country, offline, deep)
    phrases = [x["phrase"] for x in s.get("suggestions", [])]
    text = corpus(job)
    keyword = sp.get("keyword") or pick_keyword(topic, phrases, text)
    competitors = None
    if os.environ.get("YOUTUBE_API_KEY") and not offline:
        r = run_tool("yt_trends", "search", keyword, "--max", "10", timeout=120)
        competitors = r.get("data") if r.get("ok") else {"error": r.get("stderr", "")[-300:]}
    status = "PASS" if phrases or sp.get("keyword") else "WARN"
    return {
        "status": status,
        "topic": topic, "language": lang, "country": country,
        "keyword": keyword, "search_intent": sp.get("search_intent") or classify_intent(keyword, ch.get("default_intent", "informational")),
        "related": [{"phrase": p, "intent": classify_intent(p), "grounded": grounded(p, text)} for p in phrases[:30]],
        "suggest_source": s.get("source"),
        "competitors": competitors or "BLOCKED: cần YOUTUBE_API_KEY (miễn phí) để xem top video/đối thủ",
        "quota_used": {"search.list": 1} if competitors else {},
        "notes": ["Thứ tự gợi ý là của YouTube, không phải lượng tìm kiếm."],
    }
