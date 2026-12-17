#!/usr/bin/env python3
"""Sinh tài liệu thư viện diễn viên từ CAST_REGISTRY.json (không sửa registry):
CAST_BIBLE.md, profiles/<ID>.md, CAST_MASTER_MATRIX.xlsx (CAST, QA_SCORES, BATCHES, API_COST).

    python3 studio/virtual/cast_library/gen_docs.py
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REG = json.load(open(HERE / "CAST_REGISTRY.json"))
from qa_policy import CRITERIA as CRIT, GRADES, RULE, verdict
CRIT_VI = ["Khuôn mặt", "Hình thể", "Da & vật liệu", "Mắt", "Tóc", "Trang phục", "Biểu cảm", "Khẩu hình",
           "Chuyển động", "Tương tác đạo cụ", "Ánh sáng ngày/đêm", "Nhất quán giữa cảnh", "Khả năng đóng kinh dị"]
GROUP = {"A": "Người dân", "B": "Trẻ em, thiếu niên", "C": "Nghề nghiệp, dân gian", "D": "Ma, thực thể (hư cấu)"}


def look(a):
    h = a["hq"]; o = h.get("outfit", {}); sh = o.get("shirt", {}); tr = o.get("trousers", {})
    parts = []
    if h.get("mh_clothes"):
        parts.append("bộ MakeHuman " + ", ".join(h["mh_clothes"]))
    elif sh:
        parts.append(f"áo {sh.get('style', '')} {sh.get('color', '')}, gấu {sh.get('hem', 'hip')}, tay {sh.get('sleeve', 'long')}")
        parts.append("không quần (vạt dài)" if tr.get("length") == "none" else f"quần {tr.get('color', '')} {tr.get('length', 'long')}")
    if h.get("shoes"):
        parts.append("giày " + h["shoes"])
    elif a["group"] != "D" and not h.get("mh_clothes"):
        parts.append("chân đất")
    if h.get("hat"):
        parts.append({"non_la": "nón lá","khan_van":"khăn vấn","khan_xep":"khăn xếp"}.get(h["hat"],h["hat"]))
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
          "- " + RULE]
    if q.get("defects"):
        L += ["- Lỗi ghi nhận:" if q.get("video_sha256") else "- Lỗi Vision nêu:"] + [f"  - {d}" for d in q["defects"]]
    if q.get("video_sha256"):
        L += [f"- Video kiểm tra: `$CAST_WORK/{a['cast_id']}/motion.mp4` · SHA256 `{q['video_sha256']}`",
              ("- Phạm vi CP10 · " + q["scope"] + ". Chưa đồng bộ với câu thoại có âm thanh."
               if q.get("revision")=="CP10" else "- CP09 chỉ chấm các tiêu chí đã thấy đủ bằng chứng.")]
    if q.get("cycles"):
        L += [f"- Đã xem đủ {q['cycles']['frames']} khung Cycles trong `$CAST_WORK/{a['cast_id']}/cycles.mp4`.",
              f"- Bảng ảnh Cycles `{q['cycles']['sheet']}`"]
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
         RULE, "",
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
    q.append(["cast_id", "lúc", "trạng thái"] + CRIT_VI + ["min", "đạt", "xếp loại", "video SHA256"])
    red = PatternFill("solid", fgColor="F4CCCC"); green = PatternFill("solid", fgColor="D9EAD3")
    for a in REG["actors"]:
        s = (a.get("qa") or {}).get("scores") or {}
        vals = [s.get(c) for c in CRIT]
        review = a.get("qa") or {}
        grade, _ = verdict(s, review)
        ok = grade in GRADES.values()
        nums = [v for v in vals if v is not None]
        q.append([a["cast_id"], (a.get("qa") or {}).get("when", ""), a["status"]] + vals + [min(nums) if nums else None, ok, grade, review.get("video_sha256")])
        for i, v in enumerate(vals):
            if v is not None:
                q.cell(q.max_row, 4 + i).fill = green if v >= 7 else (PatternFill("solid", fgColor="FFE699") if v == 6 else red)
    screen = wb.create_sheet("CP10")
    screen.append(["cast_id", "actor_id", "kết luận", "nhận xét", "khung", "đáy thấp nhất mm", "bước cổ chân tối đa mm",
                   "cách ghế min mm", "chạm min mm", "cờ hình học", "build s", "ảnh s", "video s", "RSS đỉnh MiB", "SHA256 mp4", "bảng ảnh", "khung Cycles đã xem", "SHA256 Cycles", "xuyên nút max mm", "phạm vi"])
    from openpyxl.styles import Alignment
    for a in REG["actors"]:
        review = a.get("qa") or {}
        if review.get("revision")!="CP10":
            screen.append([a["cast_id"], a["actor_id"], "Chờ duyệt"])
            continue
        path = ROOT / review["evidence"]
        data = json.loads(path.with_suffix(".json").read_text())
        item = next(x for x in data["actors"] if x["cast_id"] == a["cast_id"])
        perf = item["stages"]
        mm = item["mm"]
        if perf["motion"]["hashes"]["motion.mp4"] != review["video_sha256"]:
            raise ValueError("Review must match clip")
        screen.append([a["cast_id"],a["actor_id"],verdict(review["scores"], review)[0]," ".join(review["defects"]),
                       item["frames"],mm["floor_min"],mm["ankle_max_step"],mm["seat_min"],mm["touch_min"],", ".join(item["flags"]),
                       *[perf[k]["seconds"] for k in ("build","still","motion")],
                       round(max(k["peak_bytes"] for k in perf.values())/2**20),review["video_sha256"],review["evidence"],
                       review.get("cycles",{}).get("frames"),review.get("cycles",{}).get("sha256"),mm["switch_max"],review["scope"]])
        screen.cell(screen.max_row,4).alignment = Alignment(wrap_text=True)
        screen.row_dimensions[screen.max_row].height = 120 if review.get("cycles") else 45
    for sh in (screen, q, ws):
        sh.auto_filter.ref = sh.dimensions
        for col in sh.columns:
            sh.column_dimensions[col[0].column_letter].width = min(70,max(len(str(c.value or "")) for c in col)+3)
    b = wb.create_sheet("BATCHES")
    b.append(["lô", "lúc", "diễn viên", "pass", "fail", "ghi chú Vision", "render_s"])
    for d in sorted((HERE / "qa").glob("*/qa.json")):
        j = json.load(open(d))
        va = (j.get("vision") or {}).get("actors", [])
        ok = [r["cast_id"] for r in va if verdict(r.get("scores") or {}, r)[0] in GRADES.values()]
        b.append([j.get("batch"), j.get("when"), ", ".join(r["cast_id"] for r in va), len(ok), len(va) - len(ok),
                  (j.get("vision") or {}).get("batch_notes", ""), json.dumps(j.get("render_s", {}))])
    for i in range(0,len(REG["actors"]),5):
        group=REG["actors"][i:i+5]
        completed=[a for a in group if (a.get("qa") or {}).get("revision")=="CP10"]
        if not completed:
            continue
        items=json.loads((ROOT / completed[0]["qa"]["evidence"]).with_suffix(".json").read_text())["actors"]
        b.append(["CP10-%02d"%(i//5+1),max(a["qa"]["when"] for a in completed),
                  ", ".join(a["cast_id"] for a in completed),sum(a["status"]=="QA_PASS" for a in completed),
                  sum(a["status"]=="QA_FAILED" for a in completed),"4 ảnh Cycles và 67 khung OpenGL mỗi người",
                  round(sum(t["seconds"] for x in items for t in x["stages"].values()),2)])
    c = wb.create_sheet("API_COST")
    # A new cloud machine has no historical ledger. Do not erase the CP08 cost sheet.
    from openpyxl import load_workbook
    old = HERE / "CAST_MASTER_MATRIX.xlsx"
    if old.exists():
        with old.open("rb") as source:
            prior = load_workbook(source)
            archive = wb.create_sheet("CP08_SCORES")
            for row in prior["CP08_SCORES" if "CP08_SCORES" in prior else "QA_SCORES"].values:
                archive.append(row[:18])
            archive.cell(1,18).value = "đạt (mọi tiêu chí ≥7)"
            for label in ("CP09","CP09_SCORES"):
                archive = wb.create_sheet(label)
                for row in prior[label if label in prior else "QA_SCORES"].values:
                    archive.append(row)
            for row in prior["API_COST"].values:
                c.append(row)
    else:
        c.append(["phạm vi", "USD"])
        c.append(["CP09 offline", 0])
    if "CP10 offline" not in [row[0] for row in c.values]:
        c.append(["CP10 offline",0])
    rules = wb.create_sheet("QA_POLICY")
    rules.append(["CP10", "Quy tắc"])
    rules.append(["1–5", "FAIL"])
    for n, grade in GRADES.items():
        rules.append([n, grade])
    rules.append(["Điều kiện", RULE])
    rules.append(["Phạm vi", "D08 và D09 là vai câm. Đánh giá giữ kín mắt và miệng, cử chỉ đầu khi thử chuyển động mặt."])
    rules.append(["Giới hạn", "Không xác nhận khớp tiếng. Cần duyệt riêng ánh sáng, trang phục và đạo cụ từng cảnh phim."])
    rules.column_dimensions["B"].width = 95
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
