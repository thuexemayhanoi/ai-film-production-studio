#!/usr/bin/env python3
"""Sinh tài liệu thư viện diễn viên từ CAST_REGISTRY.json (không sửa registry):
CAST_BIBLE.md, profiles/<ID>.md, CAST_MASTER_MATRIX.xlsx (CAST, QA_SCORES, BATCHES, API_COST).

    python3 studio/virtual/cast_library/gen_docs.py
"""
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REG = json.load(open(HERE / "CAST_REGISTRY.json"))
CRIT = ["khuon_mat", "hinh_the", "da_vat_lieu", "mat", "toc", "trang_phuc", "bieu_cam", "khau_hinh",
        "chuyen_dong", "tuong_tac_dao_cu", "anh_sang_ngay_dem", "nhat_quan", "kha_nang_kinh_di"]
CRIT_VI = ["Khuôn mặt", "Hình thể", "Da & vật liệu", "Mắt", "Tóc", "Trang phục", "Biểu cảm", "Khẩu hình",
           "Chuyển động", "Tương tác đạo cụ", "Ánh sáng ngày/đêm", "Nhất quán giữa cảnh", "Khả năng đóng kinh dị"]
GROUP = {"A": "Người dân", "B": "Trẻ em, thiếu niên", "C": "Nghề nghiệp, dân gian", "D": "Ma, thực thể (hư cấu)"}


def look(a):
    h = a["hq"]; o = h.get("outfit", {}); sh = o.get("shirt", {}); tr = o.get("trousers", {})
    parts = []
    if h.get("mh_clothes"):
        parts.append("bộ MakeHuman " + ", ".join(h["mh_clothes"]))
    elif sh:
        parts.append(f"áo {sh.get('style', '')} {sh.get('color', '')}, gấu {sh.get('hem', '')}, tay {sh.get('sleeve', '')}")
        parts.append("không quần (vạt dài)" if tr.get("length") == "none" else f"quần {tr.get('color', '')} {tr.get('length', '')}")
    if h.get("shoes"):
        parts.append("giày " + h["shoes"])
    elif a["group"] != "D" and not h.get("mh_clothes"):
        parts.append("chân đất")
    if h.get("hat"):
        parts.append("nón lá")
    return "; ".join(parts)


def score_str(q):
    s = (q or {}).get("scores") or {}
    return " · ".join(f"{CRIT_VI[i]} {s.get(c) if s.get(c) is not None else '—'}" for i, c in enumerate(CRIT))


def profile(a):
    h = a["hq"]; v = a["voice"]; q = a.get("qa") or {}
    L = [f"# {a['cast_id']} · {a['name']}", "",
         f"- **ID phim (actor_id):** `{a['actor_id']}`" + (" (đang dùng trong phim, không đổi)" if a.get("legacy_film_id") else ""),
         f"- **Nhóm:** {a['group']} · {GROUP[a['group']]}",
         f"- **Giới / tuổi / cao / dáng:** {'Nam' if a['sex'] == 'M' else 'Nữ'} · {a['age']} · {a['height_m']} m · {a['build']}",
         f"- **Vai / nghề:** {a['role']}", f"- **Tính cách:** {a['persona']}",
         f"- **Trạng thái:** {a['status']}" + (" · spec khoá (phim HQ đang dùng)" if a.get("spec_locked") else ""), "",
         "## Ngoại hình (HQ, MakeHuman CC0)",
         f"- Da: `{h.get('skin')}` · mắt `{h.get('eye_mat', 'brown')}` · lông mày `{h.get('eyebrows')}` · tóc `{h.get('hair', 'không')}`",
         f"- Macro: {json.dumps(h.get('macro', {}), ensure_ascii=False)}",
         f"- Khuôn mặt riêng: {len(h.get('modifiers', {}))} modifier sinh tất định từ `{a['cast_id']}` (không sao chép mặt người thật)",
         f"- Trang phục: {look(a)}"]
    if h.get("fx"):
        L.append(f"- Hiệu ứng ma: {json.dumps(h['fx'], ensure_ascii=False)}")
    L += ["", "## Giọng (khoá cho mọi phim)",
          f"- VieNeu v3 Turbo (Apache-2.0), preset **{v['preset']}**, chỉnh cao độ {v['pitch_semitones']:+.1f} nửa cung, "
          f"hậu kỳ `{v['post']}`, seed {v['seed']}. Giọng tổng hợp, không bắt chước người thật.", "",
          "## Phiên bản",
          f"- Diễn tập: {a['variants']['rehearsal']}", f"- HQ: `{a['variants']['hq']}` (ngoài Git)", "",
          "## QA gần nhất", f"- Lúc: {q.get('when', '—')} · Người chấm: {q.get('judge', '—')}",
          f"- Điểm: {score_str(q)}",
          "- Quy tắc: mọi tiêu chí ≥ 7, không lấy trung bình; tiêu chí chưa chấm được (—) tính là chưa đạt."]
    if q.get("defects"):
        L += ["- Lỗi Vision nêu:"] + [f"  - {d}" for d in q["defects"]]
    if q.get("evidence"):
        L.append(f"- Ảnh bằng chứng: `{q['evidence']}`")
    L += ["", "## Lịch sử"] + [f"- {t} · {s}" for t, s in a.get("history", [])]
    return "\n".join(L) + "\n"


def bible():
    acts = REG["actors"]
    from collections import Counter
    st = Counter(a["status"] for a in acts)
    L = ["# CAST BIBLE · Thư viện 50 diễn viên 3D HQ (STUDIO-01)", "",
         "Sinh tự động bởi `gen_docs.py` từ `CAST_REGISTRY.json`. Không sửa tay; sửa `build_registry.py` rồi chạy lại.", "",
         f"Trạng thái: " + ", ".join(f"{k} {v}" for k, v in sorted(st.items())), "",
         "Nguyên tắc: mặt riêng cho từng người (modifier tất định theo ID, không nhân bản một mặt rồi đổi màu áo); "
         "tuổi, giới, dáng thể hiện bằng macro + modifier; trang phục nông thôn Bắc Bộ (áo bà ba, áo dài rộng, nón lá); "
         "ma và thực thể là hư cấu; giọng VieNeu khoá theo người, không giả giọng người thật.", ""]
    for g in "ABCD":
        L += [f"## Nhóm {g} · {GROUP[g]}", "", "| ID | ID phim | Tên | Giới | Tuổi | Dáng | Vai | Giọng | Trạng thái |",
              "|---|---|---|---|---|---|---|---|---|"]
        for a in acts:
            if a["group"] != g:
                continue
            v = a["voice"]
            L.append(f"| [{a['cast_id']}](profiles/{a['cast_id']}.md) | `{a['actor_id']}` | {a['name']} | {a['sex']} | {a['age']} | "
                     f"{a['build']} | {a['role']} | {v['preset']} {v['pitch_semitones']:+.1f} | {a['status']} |")
        L.append("")
    return "\n".join(L)


def api_stats():
    try:
        out = subprocess.run([sys.executable, str(ROOT / "tools/claude_api.py"), "--stats"], capture_output=True, text=True, timeout=60).stdout
        return json.loads(out)
    except Exception:
        return {}


def xlsx():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); ws = wb.active; ws.title = "CAST"
    ws.append(["cast_id", "actor_id", "tên", "nhóm", "giới", "tuổi", "cao_m", "dáng", "vai", "tính cách", "giọng", "cao độ",
               "da", "tóc", "lông mày", "giày", "trang phục", "trạng thái", "spec khoá", "ảnh QA"])
    for a in REG["actors"]:
        h = a["hq"]
        ws.append([a["cast_id"], a["actor_id"], a["name"], a["group"], a["sex"], a["age"], a["height_m"], a["build"], a["role"],
                   a["persona"], a["voice"]["preset"], a["voice"]["pitch_semitones"], h.get("skin"), h.get("hair", ""),
                   h.get("eyebrows"), h.get("shoes", ""), look(a), a["status"], a.get("spec_locked", False),
                   (a.get("qa") or {}).get("evidence", "")])
    q = wb.create_sheet("QA_SCORES")
    q.append(["cast_id", "lúc", "trạng thái"] + CRIT_VI + ["min", "đạt (mọi tiêu chí ≥7)"])
    red = PatternFill("solid", fgColor="F4CCCC"); green = PatternFill("solid", fgColor="D9EAD3")
    for a in REG["actors"]:
        s = (a.get("qa") or {}).get("scores") or {}
        vals = [s.get(c) for c in CRIT]
        ok = bool(s) and all(v is not None and v >= 7 for v in vals)
        nums = [v for v in vals if v is not None]
        q.append([a["cast_id"], (a.get("qa") or {}).get("when", ""), a["status"]] + vals + [min(nums) if nums else None, ok])
        for i, v in enumerate(vals):
            if v is not None:
                q.cell(q.max_row, 4 + i).fill = green if v >= 7 else red
    b = wb.create_sheet("BATCHES")
    b.append(["lô", "lúc", "diễn viên", "pass", "fail", "ghi chú Vision", "render_s"])
    for d in sorted((HERE / "qa").glob("*/qa.json")):
        j = json.load(open(d))
        va = (j.get("vision") or {}).get("actors", [])
        ok = [r["cast_id"] for r in va if all((r.get("scores") or {}).get(c) is not None and r["scores"][c] >= 7 for c in CRIT)]
        b.append([j.get("batch"), j.get("when"), ", ".join(r["cast_id"] for r in va), len(ok), len(va) - len(ok),
                  (j.get("vision") or {}).get("batch_notes", ""), json.dumps(j.get("render_s", {}))])
    c = wb.create_sheet("API_COST")
    st = api_stats()
    c.append(["phạm vi", "lượt gọi", "token vào", "token ra", "cache đọc", "cache ghi", "USD"])
    for k, v in [("tổng", st.get("total", {}))] + sorted((st.get("by_day") or {}).items()):
        c.append([k, v.get("calls"), v.get("in"), v.get("out"), v.get("cache_read"), v.get("cache_write"), v.get("usd")])
    bud = st.get("budget", {})
    c.append([]); c.append(["ngân sách tổng", bud.get("total_usd"), "còn", bud.get("left_total")])
    for sh in wb.worksheets:
        for cell in sh[1]:
            cell.font = Font(bold=True)
        sh.freeze_panes = "A2"
    wb.save(HERE / "CAST_MASTER_MATRIX.xlsx")


def main():
    (HERE / "profiles").mkdir(exist_ok=True)
    for a in REG["actors"]:
        (HERE / "profiles" / f"{a['cast_id']}.md").write_text(profile(a))
    (HERE / "CAST_BIBLE.md").write_text(bible())
    xlsx()
    print(f"[docs] {len(REG['actors'])} hồ sơ, CAST_BIBLE.md, CAST_MASTER_MATRIX.xlsx")


if __name__ == "__main__":
    main()
