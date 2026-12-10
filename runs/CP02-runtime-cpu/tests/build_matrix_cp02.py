"""Thêm các sheet CP02_* vào MASTER_MATRIX.xlsx mà KHÔNG sửa sheet CP01.
Chạy lại an toàn: chỉ thay chính các sheet CP02_*.
Dùng: python3 build_matrix_cp02.py <MASTER_MATRIX.xlsx> <cp02_data.json> <benchmarks.jsonl>"""
import json
import sys

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

xlsx, data_path, bench_path = sys.argv[1:4]
data = json.load(open(data_path, encoding="utf-8"))
wb = openpyxl.load_workbook(xlsx)
before = {ws.title: ws.max_row for ws in wb.worksheets if not ws.title.startswith("CP02_")}

HEAD = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1F3A5F")
STATUS_FILL = {
    "PASS": "C6EFCE", "PASS-REF": "DDEBF7", "CAUTION": "FFEB9C", "BLOCKED": "F4CCCC", "FAIL": "E06666", "PARTIAL": "FCE4D6",
}


def sheet(name, header, rows, widths):
    if name in wb.sheetnames:
        del wb[name]
    ws = wb.create_sheet(name)
    ws.append(header)
    for c in ws[1]:
        c.font, c.fill = HEAD, HEAD_FILL
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            key = str(c.value or "").split(" ")[0]
            if c.column_letter in data.get("status_cols", {}).get(name, []) and key in STATUS_FILL:
                c.fill = PatternFill("solid", fgColor=STATUS_FILL[key])
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    return ws


sheet("CP02_RUNTIME", data["runtime_header"], data["runtime_rows"], data["runtime_widths"])

bench_rows = []
for line in open(bench_path, encoding="utf-8"):
    b = json.loads(line)
    bench_rows.append([b["tool"], b["label"], "OK" if b["rc"] == 0 else f"rc={b['rc']}", b["wall"], b["max_rss_mb"], b["cpu"], b["ts"]])
sheet("CP02_BENCHMARK", ["Công cụ", "Phép thử", "Kết quả", "Thời gian (m:ss)", "RSS tối đa MiB", "CPU %", "Thời điểm"],
      bench_rows, [14, 60, 10, 14, 14, 9, 26])
sheet("CP02_PIPELINE", data["pipeline_header"], data["pipeline_rows"], data["pipeline_widths"])
sheet("CP02_SECURITY", data["security_header"], data["security_rows"], data["security_widths"])
sheet("CP02_ENV", ["Mục", "Giá trị"], data["env_rows"], [34, 110])

wb.save(xlsx)
after = {ws.title: ws.max_row for ws in openpyxl.load_workbook(xlsx).worksheets if not ws.title.startswith("CP02_")}
assert before == after, f"Sheet CP01 bị thay đổi: {before} vs {after}"
print("OK: giữ nguyên", list(before), "| thêm", [n for n in wb.sheetnames if n.startswith("CP02_")])
