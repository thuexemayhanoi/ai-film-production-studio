"""YouTube Script Agent: hook, nhịp giữ chân, độ dài theo thời lượng, CTA.

Tiếng Anh: thêm hookscore.py + scriptcheck.py (utillayer). Tiếng Việt: luật đo được bằng code
(hookscore chỉ có danh sách từ tiếng Anh nên không dùng điểm của nó cho câu tiếng Việt).
"""
from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path

from ..common import nfc, parse_srt, run_tool

WPS = {"vi": 2.6, "en": 2.5}  # từ/giây khi đọc kể chuyện (ước lượng, chỉnh theo voice bible)
FILLER_OPEN = ["xin chào", "chào mừng", "chào các bạn", "hello", "hey guys", "welcome back", "hôm nay mình"]
CURIOSITY = ["?", "bí mật", "không ai", "tại sao", "vì sao", "điều gì", "sự thật", "cuối cùng", "nếu",
             "why", "what if", "secret", "never", "nobody"]
CTA = ["đăng ký", "subscribe", "bình luận", "comment", "xem tiếp", "watch next", "chia sẻ"]


def load_text(p: Path) -> str:
    raw = p.read_text(encoding="utf-8")
    if p.suffix == ".json":
        d = json.loads(raw)
        raw = d.get("text") or "\n\n".join(s.get("text", "") for s in d.get("scenes", d.get("shots", [])))
    return nfc(raw)


def analyse(text: str, lang: str, target_s: float | None, is_short: bool, spoken_s: float | None = None) -> dict:
    words = text.split()
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    sentences = [s for s in re.split(r"(?<=[.!?…])\s+", text) if s.strip()]
    hook = sentences[0] if sentences else ""
    hw = hook.split()
    wps = WPS.get(lang, 2.5)
    est = spoken_s if spoken_s else len(words) / wps  # có transcript => thời lượng nói đo thật
    issues, warns = [], []
    low = hook.lower()
    if any(low.startswith(f) for f in FILLER_OPEN):
        issues.append("Câu mở đầu là lời chào: vào thẳng tình huống/câu hỏi trong 3 giây đầu")
    if len(hw) > (12 if is_short else 25):
        warns.append(f"Hook dài {len(hw)} từ (~{len(hw)/wps:.1f}s); Shorts nên ≤ 12 từ, video dài ≤ 25 từ")
    if not any(c in low for c in CURIOSITY):
        warns.append("Hook chưa mở vòng tò mò (câu hỏi, bí mật, hậu quả)")
    if target_s:
        lo, hi = target_s * 0.85, target_s * 1.10
        if not lo <= est <= hi:
            issues.append(f"Độ dài đọc ước tính {est:.0f}s ngoài khoảng {lo:.0f}–{hi:.0f}s cho đích {target_s:.0f}s")
    long_sent = [s for s in sentences if len(s.split()) > 28]
    if long_sent:
        warns.append(f"{len(long_sent)} câu > 28 từ: khó đọc TTS và khó theo dõi")
    if not is_short and est > 120:
        step = 75 * wps
        gaps = []
        for i in range(0, len(words), int(step)):
            chunk = " ".join(words[i:i + int(step)]).lower()
            if not any(c in chunk for c in CURIOSITY):
                gaps.append(round(i / wps))
        if gaps:
            warns.append(f"Thiếu điểm ngắt nhịp (câu hỏi/twist) quanh giây {gaps[:6]}: mỗi 60–90s nên có một")
    cta_pos = [i for i, s in enumerate(sentences) if any(c in s.lower() for c in CTA)]
    if cta_pos and cta_pos[0] < max(2, len(sentences) // 5):
        warns.append("CTA xuất hiện quá sớm: đặt sau khi đã trao giá trị")
    return {"words": len(words), "paragraphs": len(paras), "sentences": len(sentences),
            "est_seconds": round(est, 1), "duration_source": "transcript" if spoken_s else f"ước lượng {wps} từ/giây", "hook": hook, "hook_words": len(hw), "errors": issues, "warnings": warns}


def run(job) -> dict:
    p = job.path("script")
    if not p or not p.exists():
        return {"status": "SKIP", "notes": ["Không có 'script' trong job.json"]}
    lang = job.spec.get("language", job.channel["language"])
    is_short = job.spec.get("format") == "short"
    text = load_text(p)
    spoken = None
    tp = job.path("transcript")
    if tp and tp.exists() and tp.suffix == ".srt":
        cues = parse_srt(tp)
        spoken = (cues[-1]["end"] - cues[0]["start"]) if cues else None
    res = analyse(text, lang, job.spec.get("target_seconds"), is_short, spoken)
    if lang == "en":
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(text)
        hs = run_tool("hookscore", "--hook", res["hook"], "--json")
        sc = run_tool("scriptcheck", f.name, "--json")
        res["hookscore"] = hs.get("data")
        res["scriptcheck"] = sc.get("data")
        Path(f.name).unlink(missing_ok=True)
    res["status"] = "FAIL" if res["errors"] else ("WARN" if res["warnings"] else "PASS")
    return res
