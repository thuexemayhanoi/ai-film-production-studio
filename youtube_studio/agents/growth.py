"""YouTube Growth Agent: đề xuất chiến lược theo số đo của từng kênh (luật, không đoán).

Mỗi đề xuất ghi rõ số liệu kích hoạt. Không hứa thứ hạng/lượt xem. Không tăng tương tác giả.
"""
from __future__ import annotations

from ..common import read_json


def recommend(channel: dict, analytics: dict, matrix_rows: list[dict] | None = None) -> list[dict]:
    recs = []
    tot = analytics.get("totals") or {}
    flags = analytics.get("flags") or []
    ctr = tot.get("ctr_pct_weighted")
    if ctr is not None and ctr < 3:
        recs.append({"priority": 1, "area": "Đóng gói", "evidence": f"CTR gộp {ctr}%",
                     "action": "Viết lại tiêu đề + thumbnail cho 3 video nhiều hiển thị nhất; A/B bằng Test & Compare"})
    weak_ctr = [f for f in flags if any(x.startswith("CTR") for x in f["flags"])]
    if weak_ctr and not (ctr is not None and ctr < 3):
        recs.append({"priority": 1, "area": "Đóng gói (từng video)",
                     "evidence": "; ".join(f"{f['video_id']}" for f in weak_ctr[:5]) + " CTR < 2%",
                     "action": "Đổi thumbnail/tiêu đề riêng các video này; giữ nguyên video đang thắng"})
    weak_ret = [f for f in flags if any("Tỷ lệ xem" in x for x in f["flags"])]
    if weak_ret:
        recs.append({"priority": 1, "area": "Giữ chân", "evidence": f"{len(weak_ret)} video < 30% thời lượng xem",
                     "action": "Đưa tình huống/câu hỏi lên 3 giây đầu; cắt phần giới thiệu; xem điểm rơi bằng retention.py"})
    if tot.get("views", 0) and tot.get("subscribers", 0) / max(tot["views"], 1) < 0.002:
        recs.append({"priority": 2, "area": "Chuyển đổi sub", "evidence": f"{tot.get('subscribers')} sub / {tot.get('views')} view",
                     "action": "Làm series có số tập, màn hình kết thúc trỏ tập kế; playlist theo series"})
    slots = channel.get("upload_slots", {})
    if not (slots.get("long") or slots.get("shorts")):
        recs.append({"priority": 2, "area": "Lịch đăng", "evidence": "Chưa có khung giờ đăng trong cấu hình kênh",
                     "action": "Chốt 1 khung giờ cố định và giữ ít nhất 8 tuần để đo"})
    if slots.get("shorts") and not slots.get("long"):
        recs.append({"priority": 3, "area": "Phễu Shorts → video dài", "evidence": "Kênh chỉ có lịch Shorts",
                     "action": "Gắn 'Related video' từ mỗi Short tới 1 video dài; giờ xem Shorts không tính vào 4.000/8.000 giờ YPP"})
    if matrix_rows:
        pending = [r for r in matrix_rows if r.get("SEO") != "PASS" or r.get("QA") != "PASS"]
        if pending:
            recs.append({"priority": 3, "area": "Vận hành", "evidence": f"{len(pending)} video trong Matrix chưa PASS QA/SEO",
                         "action": "Xử lý hàng đợi trước khi sản xuất thêm"})
    if not recs:
        recs.append({"priority": 9, "area": "Theo dõi", "evidence": "Chưa có tín hiệu bất thường hoặc thiếu dữ liệu",
                     "action": "Thu thập ≥ 28 ngày số liệu rồi chạy lại"})
    return sorted(recs, key=lambda r: r["priority"])


def run(job) -> dict:
    an = job.result("analytics")
    if an.get("status") != "PASS":
        return {"status": "BLOCKED", "errors": ["Cần Analytics PASS (CSV Studio hoặc token đọc)"],
                "recommendations": recommend(job.channel, {})}
    return {"status": "PASS", "recommendations": recommend(job.channel, an),
            "rules": "Không mua view/sub, không trao đổi tương tác, không bot bình luận (vi phạm chính sách YouTube)."}
