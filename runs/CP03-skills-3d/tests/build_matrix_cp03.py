"""Thêm các sheet CP03_* vào MASTER_MATRIX.xlsx, KHÔNG sửa sheet CP01/CP02 (script tự kiểm số dòng trước/sau).
Chạy lại an toàn: chỉ thay chính các sheet CP03_*.
Dùng: python3 build_matrix_cp03.py <MASTER_MATRIX.xlsx> <cp03_data.json> <benchmarks.jsonl>"""
import json, sys
import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

xlsx, data_path, bench_path = sys.argv[1:4]
data = json.load(open(data_path, encoding="utf-8"))
wb = openpyxl.load_workbook(xlsx)
before = {ws.title: (ws.max_row, ws.max_column) for ws in wb.worksheets if not ws.title.startswith("CP03_")}
HEAD, HEAD_FILL = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1F3A5F")
FILL = {"PASS": "C6EFCE", "PASS-INSTALL": "C6EFCE", "PASS-REF": "DDEBF7", "BLOCKED": "F4CCCC", "FAIL": "E06666",
        "PARTIAL": "FCE4D6", "CAUTION": "FFEB9C", "BETTER": "C6EFCE", "SAME": "FFEB9C", "WORSE": "F4CCCC"}

def sheet(name, header, rows, widths, status_cols=()):
    if name in wb.sheetnames: del wb[name]
    ws = wb.create_sheet(name); ws.append(header)
    for c in ws[1]: c.font, c.fill = HEAD, HEAD_FILL; c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows: ws.append(r)
    for i, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
            k = str(c.value or "").split(" ")[0]
            if c.column_letter in status_cols and k in FILL: c.fill = PatternFill("solid", fgColor=FILL[k])
    ws.freeze_panes = "A2"

sheet("CP03_AUDIT", ["#", "Repository", "Commit", "Giấy phép", "Quyết định", "Vai trò", "Đã chép", "Kiểm thử thật", "Lý do / an toàn"],
      data["audit"], [5, 42, 10, 26, 22, 28, 10, 40, 70], status_cols=("E",))
sheet("CP03_CATALOG", ["Lane", "Việc", "Mở trước", "Byte mở", "Chạy", "Nguồn"], data["catalog"], [18, 40, 60, 10, 60, 30])
sheet("CP03_AB_QA", ["Hạng mục", "Phép đo", "Trước (workflow hiện tại)", "Sau (CP03)", "Kết luận", "Bằng chứng"],
      data["ab"], [22, 40, 34, 34, 12, 40], status_cols=("E",))
rows = []
for line in open(bench_path, encoding="utf-8"):
    b = json.loads(line); rows.append([b["label"], b["wall_s"], b["cpu_pct"], b["max_rss_mib"], b["rc"], b["at"]])
sheet("CP03_BENCH", ["Phép thử", "Thời gian s", "CPU %", "RSS tối đa MiB", "Mã thoát", "Thời điểm"], rows, [34, 12, 8, 14, 9, 28])
sheet("CP03_ROLLOUT", ["Bước", "Phạm vi", "Điều kiện", "Trạng thái"], data["rollout"], [8, 40, 60, 22])
after = {ws.title: (ws.max_row, ws.max_column) for ws in wb.worksheets if not ws.title.startswith("CP03_")}
assert before == after, "sheet cũ bị thay đổi"
wb.save(xlsx); print("ok", [s for s in wb.sheetnames if s.startswith("CP03_")], "old sheets unchanged:", len(before))
