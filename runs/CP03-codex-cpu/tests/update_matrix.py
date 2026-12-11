"""Append CP03 results while verifying historical worksheet cell data."""
import argparse
import csv
import json
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

RUN = Path(__file__).resolve().parents[1]
CP02 = "CP02_RUNTIME"


def add_table(sheet, columns, rows, widths):
    sheet.append(columns)
    for row in rows:
        sheet.append(row)
    sheet.freeze_panes = "C2"
    sheet.auto_filter.ref = sheet.dimensions
    for index, width in enumerate(widths, 1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    for cell in sheet[1]:
        cell.fill = PatternFill("solid", fgColor="183249")
        cell.font = Font(bold=True, color="FFFFFF")
        cell.alignment = Alignment(vertical="center", wrap_text=True)
    sheet.row_dimensions[1].height = 30
    colors = {"PASS": "DDF0E4", "FAIL": "FCE3E3", "BLOCKED": "FFF1D4"}
    for index, row in enumerate(sheet.iter_rows(min_row=2), 2):
        sheet.row_dimensions[index].height = 41
        for cell in row:
            color = colors.get(str(cell.value))
            if color:
                cell.fill = PatternFill("solid", fgColor=color)
            cell.alignment = Alignment(vertical="center", wrap_text=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("matrix", type=Path)
    args = parser.parse_args()
    book = load_workbook(args.matrix)
    baseline = [name for name in book.sheetnames if not name.startswith("CP03_")]
    previous = [(name, list(book[name].values)) for name in baseline]
    legacy = {row[2]: row[6] for row in list(book[CP02].values)[1:]}
    for name in list(book.sheetnames):
        if name in ("CP03_RUNTIME", "CP03_BENCHMARK", "CP03_ENV"):
            del book[name]

    with (RUN / "qa/results.csv").open(encoding="utf-8", newline="") as source:
        results = list(csv.DictReader(source))
    assert set(legacy).issubset({row["repo"] for row in results})
    add_table(book.create_sheet("CP03_RUNTIME"),
              ["Công cụ / Repo", "CP02", "CP03 runtime", "CP03 QA / triển khai", "Bản đã dùng", "Bằng chứng / điều kiện"],
              ([item["repo"], legacy.get(item["repo"], "Ngoài bảng CP02"), item["runtime"],
                item["qa"], item["version"], item["evidence"]] for item in results),
              [41, 29, 19, 36, 27, 75])

    with (RUN / "qa/benchmarks.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    add_table(book.create_sheet("CP03_BENCHMARK"),
              ["Công cụ", "Phép thử", "Giây nội dung", "Giây xử lý", "RSS tối đa MiB", "Bằng chứng"],
              ([row["tool"], row["test"], float(row["media_s"]) if row["media_s"] else None,
                float(row["wall_s"]) if row["wall_s"] else None,
                round(int(row["rss_kib"]) / 1024, 2) if row["rss_kib"] else None, row["evidence"]] for row in rows),
              [26, 44, 19, 17, 19, 52])

    env = json.loads((RUN / "qa/environment.json").read_text(encoding="utf-8"))
    add_table(book.create_sheet("CP03_ENV"), ["Mục", "Giá trị"], env.items(), [36, 80])
    temporary = args.matrix.with_suffix(".cp03.tmp.xlsx")
    book.save(temporary)
    checked = load_workbook(temporary, read_only=True)
    for name, values in previous:
        assert list(checked[name].values) == values, name
    assert checked["CP03_RUNTIME"].max_row == len(results) + 1
    assert checked["CP03_BENCHMARK"].max_row == len(rows) + 1
    checked.close()
    temporary.replace(args.matrix)


if __name__ == "__main__":
    main()
