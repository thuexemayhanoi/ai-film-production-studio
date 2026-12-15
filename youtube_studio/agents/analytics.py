"""YouTube Analytics Agent: impressions, CTR, views, watch time, AVD, retention, subscribers.

Nguồn 1 (không cần API): CSV "Table data" xuất từ YouTube Studio (tiêu đề cột Anh hoặc Việt).
Nguồn 2: YouTube Analytics API qua ultimate-youtube (token đọc của đúng kênh). Không có token → BLOCKED.
Retention: CSV "Audience retention" → retention.py tìm điểm rơi.
"""
from __future__ import annotations

import csv
import re

from .. import channels
from ..common import nfc, parse_tc, run_tool

COLS = {
    "video_id": ["content", "nội dung", "video"],
    "title": ["video title", "tiêu đề video"],
    "published": ["video publish time", "thời gian xuất bản video"],
    "duration_s": ["duration", "thời lượng"],
    "views": ["views", "số lượt xem", "lượt xem"],
    "watch_hours": ["watch time (hours)", "thời gian xem (giờ)"],
    "subscribers": ["subscribers", "số người đăng ký", "người đăng ký"],
    "impressions": ["impressions", "số lần hiển thị"],
    "ctr_pct": ["impressions click-through rate (%)", "tỷ lệ nhấp của số lần hiển thị (%)"],
    "avd": ["average view duration", "thời lượng xem trung bình"],
    "avp_pct": ["average percentage viewed (%)", "tỷ lệ phần trăm đã xem trung bình (%)"],
}


def _num(v: str) -> float | None:
    v = (v or "").strip().replace(" ", "")
    if not v:
        return None
    if ":" in v:
        return parse_tc(v)
    v = v.replace("%", "")
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", v):  # 1.234,5 kiểu Việt
        v = v.replace(".", "").replace(",", ".")
    else:
        v = v.replace(",", "")
    try:
        return float(v)
    except ValueError:
        return None


def read_studio_csv(path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return []
    header = {nfc(h).strip().lower(): h for h in rows[0].keys()}
    m = {k: next((header[c] for c in cands if c in header), None) for k, cands in COLS.items()}
    out = []
    for r in rows:
        if (r.get(m["video_id"] or "", "") or "").strip().lower() in ("total", "tổng", "tổng cộng"):
            continue
        d = {}
        for k, col in m.items():
            if col is None:
                continue
            d[k] = (r[col] or "").strip() if k in ("video_id", "title", "published") else _num(r[col])
        out.append(d)
    return out


def summarize(rows: list[dict]) -> dict:
    def s(k):
        return sum(r.get(k) or 0 for r in rows)
    imp, views = s("impressions"), s("views")
    tot = {"videos": len(rows), "views": views, "watch_hours": round(s("watch_hours"), 2),
           "subscribers": s("subscribers"), "impressions": imp,
           "ctr_pct_weighted": round(sum((r.get("ctr_pct") or 0) * (r.get("impressions") or 0) for r in rows) / imp, 2) if imp else None}
    flags = []
    for r in rows:
        f = []
        if r.get("impressions", 0) and r.get("impressions") >= 1000 and (r.get("ctr_pct") or 0) < 2.0:
            f.append("CTR < 2% với ≥ 1.000 hiển thị: đóng gói (tiêu đề/thumbnail) yếu")
        if r.get("avp_pct") is not None and r["avp_pct"] < 30 and (r.get("duration_s") or 999) > 60:  # Short lặp vòng: bỏ qua
            f.append("Tỷ lệ xem TB < 30%: hook/nhịp mở đầu yếu")
        if r.get("views") and r.get("subscribers") is not None and r["views"] >= 1000 and r["subscribers"] <= 0:
            f.append("≥ 1.000 view nhưng 0 sub: thiếu lời mời/series tiếp")
        if f:
            flags.append({"video_id": r.get("video_id"), "title": r.get("title"), "flags": f})
    top = sorted(rows, key=lambda r: -(r.get("views") or 0))[:10]
    return {"totals": tot, "top_videos": top, "flags": flags}


def run(job) -> dict:
    out = {}
    csvp = job.path("analytics_csv")
    if csvp and csvp.exists():
        rows = read_studio_csv(csvp)
        out = {"source": "studio_csv", **summarize(rows)}
    else:
        st = channels.oauth_status(job.channel["key"])
        if st["read_token"]:
            r = run_tool("yt_analytics", "overview", "--days", "28", env=channels.auth_env(job.channel["key"]), timeout=300)
            out = {"source": "analytics_api", "api": r.get("data") or r.get("stderr", "")[-400:]}
        else:
            return {"status": "BLOCKED", "errors": [f"Không có analytics_csv và chưa có token đọc ở {st['secrets_dir']}"],
                    "how_to": "YouTube Studio → Analytics → Advanced mode → Export (CSV) → đặt đường dẫn vào job.json 'analytics_csv'; "
                              "hoặc `python3 -m youtube_studio auth <kênh>` để đăng nhập OAuth (token lưu ngoài repo)."}
    rp = job.path("retention_csv")
    if rp and rp.exists():
        args = [str(rp), "--json"]
        tp = job.path("transcript")
        if tp and tp.exists():
            args += ["--transcript", str(tp)]
        dur = (job.result("qa").get("video") or {}).get("duration_s")
        if dur:
            args += ["--duration", str(int(dur))]
        out["retention"] = run_tool("retention", *args).get("data")
    return {"status": "PASS", **out}
