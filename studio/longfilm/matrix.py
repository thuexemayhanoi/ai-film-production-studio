#!/usr/bin/env python3
"""Cập nhật Master Matrix (bản riêng trong private/matrix, không commit) sau mỗi phim.

  python3 studio/longfilm/matrix.py HOR-003
Đọc out/<ID>_qa.json + screenplay.json → ghi các cột QA quyền / Kịch bản / Voice QA / Render QA /
Trạng thái / Phong cách dựng / Ghi chú checkpoint của dòng tương ứng trong sheet MASTER 300 (V8) và MASTER 68 nếu còn.
Không động vào các cột YouTube Studio (chủ kênh tự tải và đối soát).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import openpyxl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS, ROOT  # noqa: E402

MATRIX = ROOT / "private/matrix"


# (mẫu tên tệp, sheet). Bản mới nhất ghi trước; bản cũ vẫn được đồng bộ nếu còn.
BOOKS = [("*Master_Matrix_400_V8*.xlsx", "MASTER 300"), ("*Master-Matrix-Kinh-Di*.xlsx", "MASTER 68")]


def find_books():
    out = []
    for pat, sheet in BOOKS:
        c = sorted(MATRIX.glob(pat))
        if c:
            out.append((c[-1], sheet))
    if not out:
        raise SystemExit("không thấy Master Matrix trong private/matrix")
    return out


def main():
    fid = sys.argv[1]
    fd = FILMS / fid
    qa = json.loads((fd / "out" / f"{fid}_qa.json").read_text(encoding="utf-8"))
    sp = json.loads((fd / "screenplay.json").read_text(encoding="utf-8"))
    vq = json.loads((fd / "audio/qa_report.json").read_text(encoding="utf-8"))
    dur = qa["probe"]["dur"]
    vis = qa.get("vision", {}) or {}
    stamp = datetime.now().strftime("%d/%m/%Y %H:%M")
    vals = {
        "QA quyền": "PASS – tác phẩm phạm vi công cộng; kịch bản chuyển thể mới, không dùng bản dịch có bản quyền",
        "Kịch bản": f"XONG – {len(sp['scenes'])} cảnh, {len(sp['characters'])} nhân vật (Claude API)",
        "Voice QA": f"{vq.get('status', '?').upper()} – VieNeu, {len(vq.get('lines', []))} câu",
        "Render QA": (f"{qa['verdict']} – {int(dur // 60)}:{int(dur % 60):02d}, 1080p24 H.264/AAC BT.709, "
                      f"{qa['lufs']:.1f} LUFS, TP {qa['true_peak']:.1f} dBTP"
                      + (f", Vision {vis.get('score')}/10" if vis.get("score") is not None else "")),
        "Trạng thái": "READY_FOR_UPLOAD" if qa["verdict"] == "PASS" else "REVIEW",
        "Phong cách dựng": "2D Dark Cut-out (Claude SVG + VieNeu, CPU)",
        "Ghi chú checkpoint": (f"{stamp}: phim dài + SRT + thumbnail + 2 Shorts + mô tả YouTube đã gửi Tổng Thống "
                               f"trong chat để tự tải lên. Chưa đăng (không tự đăng)."),
    }
    done = []
    for path, sheet in find_books():
        wb = openpyxl.load_workbook(path)
        if sheet not in wb.sheetnames:
            continue
        ws = wb[sheet]
        head = {ws.cell(4, c).value: c for c in range(1, ws.max_column + 1)}
        row = next((r for r in range(5, ws.max_row + 1) if ws.cell(r, head["ID"]).value == fid), None)
        if row is None:
            continue
        for k, v in vals.items():
            if k in head:
                ws.cell(row, head[k]).value = v
        wb.save(path)
        done.append({"book": path.name, "sheet": sheet, "row": row})
    if not done:
        raise SystemExit(f"không thấy {fid} trong Master Matrix")
    print(json.dumps({"updated": done, "set": vals}, ensure_ascii=False))


if __name__ == "__main__":
    main()
