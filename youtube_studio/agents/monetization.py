"""YouTube Monetization Agent: theo dõi ngưỡng YPP (có mốc đổi 2027-02-01) + rủi ro chính sách.

Ngưỡng ở common.POLICY_FACTS (kiểm 2026-12-15). Số liệu kênh lấy từ job.json 'channel_stats'
hoặc Analytics; thiếu số => BLOCKED, không đoán.
"""
from __future__ import annotations

from datetime import date

from ..common import POLICY_FACTS, today


def thresholds(on: date) -> dict:
    y = POLICY_FACTS["ypp"]
    ads = y["ads_from_2027_02_01"] if on >= date.fromisoformat(y["change_date"]) else y["ads_until_2027_02_01"]
    return {"fan_funding": y["fan_funding"], "ads_revenue": ads}


def progress(stats: dict, on: date) -> dict:
    t = thresholds(on)
    out = {}
    for tier, req in t.items():
        rows = {}
        for k, need in req.items():
            have = stats.get(k)
            rows[k] = {"have": have, "need": need, "pct": round(100 * have / need, 1) if have is not None else None}
        subs_ok = (stats.get("subs") or 0) >= req["subs"]
        uploads_ok = "uploads_90d" not in req or (stats.get("uploads_90d") or 0) >= req["uploads_90d"]
        path_ok = ((stats.get("watch_hours_365d") or 0) >= req["watch_hours_365d"] or
                   (stats.get("shorts_views_90d") or 0) >= req["shorts_views_90d"])
        out[tier] = {"eligible": subs_ok and uploads_ok and path_ok, "metrics": rows}
    return out


POLICY_CHECKS = [
    ("Nội dung lặp/hàng loạt", "Video làm hàng loạt bằng AI phải có giá trị riêng (kịch bản gốc, giọng/nhân vật nhất quán, khác biệt rõ giữa các tập); tránh mẫu lặp chỉ đổi chữ."),
    ("Khai báo AI", "Bật 'Altered or synthetic content' khi có người/cảnh tả thực do AI tạo (containsSyntheticMedia)."),
    ("Made for kids", "Kênh trẻ em khai báo made_for_kids=true; tắt bình luận/quảng cáo cá nhân hoá; doanh thu thấp hơn là bình thường."),
    ("Bản quyền", "Chỉ nhạc/SFX/giọng/hình có giấy phép thương mại (QA Agent kiểm assets_license)."),
    ("Thân thiện nhà quảng cáo", "Kinh dị: tránh máu me cận cảnh ở 7 giây đầu và thumbnail; có cảnh báo đầu phim."),
    ("Tương tác giả", "Không mua view/sub/like, không sub4sub, không bot bình luận."),
]


def run(job) -> dict:
    stats = job.spec.get("channel_stats")
    on = today()
    t = thresholds(on)
    res = {"as_of": on.isoformat(), "thresholds": t, "change_note": f"Từ {POLICY_FACTS['ypp']['change_date']}: kênh mới cần "
           f"{POLICY_FACTS['ypp']['ads_from_2027_02_01']['watch_hours_365d']} giờ xem hoặc "
           f"{POLICY_FACTS['ypp']['ads_from_2027_02_01']['shorts_views_90d']:,} lượt xem Shorts (90 ngày) để chia sẻ doanh thu quảng cáo",
           "policy_checklist": [{"item": a, "rule": b} for a, b in POLICY_CHECKS], "source": POLICY_FACTS["ypp"]["source"]}
    if job.channel.get("made_for_kids_default"):
        res["policy_checklist"].insert(0, {"item": "Kênh trẻ em", "rule": "Không có Memberships/Supers trên video made for kids."})
    if not stats:
        return {"status": "BLOCKED", "errors": ["Thiếu channel_stats (subs, watch_hours_365d, shorts_views_90d, uploads_90d)"], **res}
    return {"status": "PASS", "progress": progress(stats, on), **res}
