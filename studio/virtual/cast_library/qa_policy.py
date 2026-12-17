"""CP09. Missing evidence can block a release, never generate a positive grade."""
import re

CRITERIA = ["khuon_mat", "hinh_the", "da_vat_lieu", "mat", "toc", "trang_phuc", "bieu_cam", "khau_hinh",
            "chuyen_dong", "tuong_tac_dao_cu", "anh_sang_ngay_dem", "nhat_quan", "kha_nang_kinh_di"]
RULE = ("Lấy điểm thấp nhất trong 13 tiêu chí. 1–5 FAIL, 6 PASS BASIC nếu chỉ còn lỗi thẩm mỹ nhẹ, "
        "7 PASS PRODUCTION, 8–9 HIGH QUALITY, 10 PREMIUM. Lỗi nghiêm trọng luôn FAIL. "
        "Thiếu ảnh, video đã duyệt hoặc điểm thì không cấp PASS.")
GRADES = {6: "PASS BASIC", 7: "PASS PRODUCTION", 8: "HIGH QUALITY", 9: "HIGH QUALITY", 10: "PREMIUM"}


def verdict(scores, review=None):
    q = review or {}
    valid = {k: scores.get(k) for k in CRITERIA if type(scores.get(k)) is int and 1 <= scores[k] <= 10}
    low = [k for k, n in valid.items() if n < 6]
    missing = [k for k in CRITERIA if k not in valid]
    if low or q.get("blockers") or q.get("severity") == "major":
        return "FAIL", low + missing + list(q.get("blockers") or [])
    if not q.get("evidence"):
        missing.append("still")
    if not re.fullmatch(r"[0-9a-fA-F]{64}", str(q.get("video_sha256", ""))) or q.get("motion_reviewed") is not True:
        missing.append("video")
    if q.get("severity") not in ("none", "cosmetic") or (q.get("defects") and q.get("severity") == "none"):
        missing.append("severity")
    if missing:
        return "BLOCKED", missing
    return GRADES[min(valid.values())], []
