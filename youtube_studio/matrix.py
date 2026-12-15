"""YOUTUBE-GROWTH-MASTER-MATRIX.xlsx: tạo mới hoặc cập nhật (upsert theo Job ID), không xoá dòng cũ,
giữ nguyên cột người dùng tự thêm. Chỉ ghi bằng script (không chép tay số liệu).
"""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from . import channels as chmod
from .common import POLICY_FACTS, QUOTA_COST, ROOT, now_iso, read_json

DEFAULT_PATH = ROOT / "YOUTUBE-GROWTH-MASTER-MATRIX.xlsx"
COLUMNS = ["Job ID", "Channel key", "Channel ID", "Video ID", "Chủ đề", "Tiêu đề", "Ngôn ngữ", "Keyword",
           "Search intent", "Phong cách", "Định dạng", "Thời lượng (s)", "Kịch bản", "Render", "Thumbnail", "SEO",
           "QA", "Lịch đăng", "URL", "Views", "CTR (%)", "Retention (%)", "Watch time (h)", "Subscribers",
           "Checkpoint", "Video SHA256", "Cập nhật"]
STATUS_COLS = ["Kịch bản", "Render", "Thumbnail", "SEO", "QA"]
STATUSES = ["TODO", "PASS", "WARN", "FAIL", "BLOCKED", "SKIP", "DRY_RUN", "PUBLISHED"]
HEAD = PatternFill("solid", fgColor="1F2937")
COLORS = {"PASS": "C6F6D5", "PUBLISHED": "9AE6B4", "WARN": "FEFCBF", "DRY_RUN": "E9D8FD", "FAIL": "FED7D7",
          "BLOCKED": "FBD38D"}


def _header(ws, cols):
    for i, c in enumerate(cols, 1):
        cell = ws.cell(row=1, column=i, value=c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        ws.column_dimensions[get_column_letter(i)].width = max(10, min(40, len(c) + 6))
    ws.freeze_panes = "B2"


def _static_sheets(wb):
    for name in ["CHANNELS", "AGENTS", "SKILLS_LICENSES", "QUOTA_YPP"]:
        if name in wb.sheetnames:
            del wb[name]
    ws = wb.create_sheet("CHANNELS")
    cols = ["key", "name", "handle", "channel_id", "language", "category_id", "made_for_kids_default",
            "altered_content_default", "upload_slots", "publish_enabled", "topics", "notes"]
    _header(ws, cols)
    for k in chmod.list_channels():
        c = chmod.load(k)
        ws.append([str(c.get(x)) if isinstance(c.get(x), (dict, list)) else c.get(x) for x in cols])
    ws = wb.create_sheet("AGENTS")
    _header(ws, ["Agent", "Lệnh", "Công cụ dùng", "Đầu ra", "Cần mạng/token"])
    for row in AGENT_TABLE:
        ws.append(row)
    ws = wb.create_sheet("SKILLS_LICENSES")
    _header(ws, ["Nguồn", "SHA", "License", "Kết luận", "Vai trò / lý do"])
    vm = read_json(ROOT / "youtube_studio" / "vendor" / "VENDOR_MANIFEST.json", {})
    for s in vm.get("installed", []):
        ws.append([s["repo"] + " → .claude/skills/" + s["name"], s["sha"][:12], s["license"], "PASS · đã cài (project-local)", s["role"]])
    for s in vm.get("not_installed", []):
        ws.append([s["repo"], s["sha"][:12], s["license"], s["verdict"], s["why"]])
    ws = wb.create_sheet("QUOTA_YPP")
    _header(ws, ["Mục", "Giá trị", "Nguồn / ghi chú"])
    q = POLICY_FACTS["quota"]
    ws.append(["Quota đơn vị/ngày", q["daily_units"], q["source"]])
    ws.append(["videos.insert/ngày (bucket riêng)", q["upload_calls_per_day"], q["reset"]])
    ws.append(["search.list/ngày (bucket riêng)", q["search_calls_per_day"], ""])
    for m, (b, c) in QUOTA_COST.items():
        ws.append([f"Chi phí {m}", c, f"bucket {b}"])
    ws.append(["Project chưa audit", "chỉ upload PRIVATE", q["unaudited_project"]])
    y = POLICY_FACTS["ypp"]
    for tier in ("fan_funding", "ads_until_2027_02_01", "ads_from_2027_02_01"):
        ws.append([f"YPP {tier}", ", ".join(f"{k}={v:,}" for k, v in y[tier].items()), y["source"]])
    ws.append(["Ghi chú YPP", y["note"], "kiểm 2026-12-15"])


AGENT_TABLE = [
    ["Research", "research", "youtube-skill/suggest.py (+ultimate yt_trends khi có API key)", "out/research.json", "Mạng; API key tuỳ chọn"],
    ["Script", "script", "luật VI + yt-script hookscore/scriptcheck (EN)", "out/script.json", "Không"],
    ["QA", "qa", "ffprobe, loudnorm, blackdetect, freezedetect, assets_license", "out/qa.json", "Không"],
    ["Thumbnail", "thumbnail", "youtube_pack frames + thumbnail.py (Inter cho tiếng Việt) + yt-package/title.py", "out/thumbnail/*", "Không"],
    ["SEO", "seo", "ultimate yt_seo lint + youtube_pack build + yt-chapters", "out/seo/*", "Không"],
    ["Shorts", "shorts", "yt-shorts/shorts.py + FFmpeg 9:16, −14 LUFS, BT.709", "out/shorts/*.mp4", "Không"],
    ["Publishing", "publish", "ultimate yt_publish (dry-run mặc định) + channel guard", "out/publish/*", "Token ghi của đúng kênh khi --live"],
    ["Analytics", "analytics", "CSV YouTube Studio hoặc ultimate yt_analytics; yt-retention", "out/analytics.json", "CSV hoặc token đọc"],
    ["Growth", "growth", "luật từ số đo Analytics + Matrix", "out/growth.json", "Không"],
    ["Monetization", "monetization", "ngưỡng YPP (đổi 2027-02-01) + checklist chính sách", "out/monetization.json", "channel_stats"],
]


def row_from_job(job) -> dict:
    sp, ch = job.spec, job.channel
    r = {s: job.result(s) for s in ["research", "script", "qa", "thumbnail", "seo", "publish", "analytics"]}
    vid = (r["publish"] or {}).get("video_id") or sp.get("video_id")
    top = ((r["analytics"] or {}).get("top_videos") or [])
    a = next((x for x in top if vid and x.get("video_id") == vid), top[0] if len(top) == 1 else {})
    st = job.state.get("stages", {})
    done = [k for k, v in st.items() if v.get("status") in ("PASS", "WARN", "DRY_RUN", "PUBLISHED")]
    return {
        "Job ID": job.id, "Channel key": ch["key"], "Channel ID": ch.get("channel_id"), "Video ID": vid,
        "Chủ đề": sp.get("topic"), "Tiêu đề": (r["seo"] or {}).get("title") or sp.get("title"),
        "Ngôn ngữ": sp.get("language", ch["language"]), "Keyword": (r["seo"] or {}).get("keyword") or (r["research"] or {}).get("keyword"),
        "Search intent": (r["research"] or {}).get("search_intent"), "Phong cách": sp.get("style", ch.get("style")),
        "Định dạng": sp.get("format", "long"), "Thời lượng (s)": ((r["qa"] or {}).get("video") or {}).get("duration_s"),
        "Kịch bản": (r["script"] or {}).get("status", "TODO"), "Render": sp.get("render_status", "PASS" if job.path("video") and job.path("video").exists() else "TODO"),
        "Thumbnail": (r["thumbnail"] or {}).get("status", "TODO"), "SEO": (r["seo"] or {}).get("status", "TODO"),
        "QA": (r["qa"] or {}).get("status", "TODO"), "Lịch đăng": sp.get("schedule") or (read_json(job.out("publish", "publish_plan.json")) or {}).get("schedule_local"),
        "URL": (r["publish"] or {}).get("url"), "Views": a.get("views"), "CTR (%)": a.get("ctr_pct"),
        "Retention (%)": a.get("avp_pct"), "Watch time (h)": a.get("watch_hours"), "Subscribers": a.get("subscribers"),
        "Checkpoint": f"{len(done)}/{len(st)} stage OK; publish={(r['publish'] or {}).get('status', 'TODO')}",
        "Video SHA256": (r["qa"] or {}).get("video_sha256"), "Cập nhật": now_iso(),
    }


def update(jobs: list, path: Path | None = None) -> dict:
    path = Path(path or DEFAULT_PATH)
    if path.exists():
        wb = load_workbook(path)
        ws = wb["MATRIX"]
        cols = [c.value for c in ws[1]]
        for c in COLUMNS:  # thêm cột mới nếu thiếu, không xoá cột cũ
            if c not in cols:
                cols.append(c)
                ws.cell(row=1, column=len(cols), value=c)
        _header(ws, cols)
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "MATRIX"
        cols = list(COLUMNS)
        _header(ws, cols)
    idx = {ws.cell(row=i, column=1).value: i for i in range(2, ws.max_row + 1) if ws.cell(row=i, column=1).value}
    added = updated = 0
    for job in jobs:
        data = row_from_job(job)
        i = idx.get(data["Job ID"])
        if i is None:
            i = ws.max_row + 1
            idx[data["Job ID"]] = i
            added += 1
        else:
            updated += 1
        for c, v in data.items():
            if v is None and ws.cell(row=i, column=cols.index(c) + 1).value is not None:
                continue  # không xoá giá trị cũ bằng ô trống
            cell = ws.cell(row=i, column=cols.index(c) + 1, value=v)
            if c in STATUS_COLS + ["QA"] and v in COLORS:
                cell.fill = PatternFill("solid", fgColor=COLORS[v])
    ws.data_validations.dataValidation = []
    dv = DataValidation(type="list", formula1='"' + ",".join(STATUSES) + '"', allow_blank=True)
    ws.add_data_validation(dv)
    for c in STATUS_COLS:
        L = get_column_letter(cols.index(c) + 1)
        dv.add(f"{L}2:{L}5000")
    _static_sheets(wb)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return {"path": str(path), "added": added, "updated": updated, "rows": ws.max_row - 1}


def hashes(path: Path | None = None, exclude_job: str | None = None) -> set[str]:
    path = Path(path or DEFAULT_PATH)
    if not path.exists():
        return set()
    ws = load_workbook(path, read_only=True)["MATRIX"]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return set()
    h = rows[0].index("Video SHA256") if "Video SHA256" in rows[0] else None
    if h is None:
        return set()
    return {r[h] for r in rows[1:] if r[h] and r[0] != exclude_job}
