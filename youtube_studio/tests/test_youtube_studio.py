"""Kiểm thử module + end-to-end trên dữ liệu MẪU. Không gọi API YouTube, không đăng video.

    python3 -m pytest -q youtube_studio/tests
Mạng chỉ cần cho test research live (tự bỏ qua khi offline: YT_STUDIO_OFFLINE=1).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from youtube_studio import channels, matrix, pipeline  # noqa: E402
from youtube_studio.agents import analytics, growth, monetization, publishing, qa, research, script, seo  # noqa: E402
from youtube_studio.common import POLICY_FACTS, write_json  # noqa: E402
from youtube_studio.job import Job  # noqa: E402

OFFLINE = os.environ.get("YT_STUDIO_OFFLINE") == "1"


@pytest.fixture(scope="session")
def sample(tmp_path_factory):
    out = tmp_path_factory.mktemp("sample")
    subprocess.run([sys.executable, str(ROOT / "youtube_studio/tests/make_sample.py"), str(out)], check=True,
                   capture_output=True)
    return out


@pytest.fixture()
def iso(tmp_path, monkeypatch):
    """Cách ly: cache, bí mật và Matrix đều trong tmp."""
    monkeypatch.setenv("YT_STUDIO_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(channels, "SECRETS_HOME", tmp_path / "secrets")
    monkeypatch.setattr(matrix, "DEFAULT_PATH", tmp_path / "MATRIX.xlsx")
    return tmp_path


def make_job(dirp: Path, sample: Path, **over) -> Job:
    spec = {"job_id": dirp.name, "channel": "bianmakinhdi", "topic": "giếng làng", "title_hook": "Bảy Tiếng Gõ Đêm Rằm",
            "format": "long", "language": "vi", "video": str(sample / "long.mp4"),
            "transcript": str(sample / "transcript.srt"), "script": str(sample / "script.txt"), "target_seconds": 150,
            "assets_license": str(sample / "assets_license.json"), "analytics_csv": str(sample / "studio_table_data.csv"),
            "retention_csv": str(sample / "retention.csv"),
            "description_top": "Chuyện giếng làng bỏ hoang và bảy tiếng gõ mỗi đêm rằm.",
            "thumbnail_texts": ["BẢY TIẾNG GÕ"], "opening_warning_shown": True, "made_for_kids": False,
            "altered_content": True, "keyword": "giếng làng",
            "channel_stats": {"subs": 820, "uploads_90d": 24, "watch_hours_365d": 1250, "shorts_views_90d": 1_900_000}}
    spec.update(over)
    write_json(dirp / "job.json", {k: v for k, v in spec.items() if v is not None})
    return Job(dirp)


# ---------- cấu hình kênh / guard ----------
def test_all_channel_configs_valid():
    keys = channels.list_channels()
    assert {"bianmakinhdi", "phimtruyen2d3d", "englishbibo", "unit09", "thuexemay"} <= set(keys)
    for k in keys:
        c = channels.load(k)
        assert c["publish_enabled"] is False, "mặc định không cho đăng thật"
        assert c["channel_id"] is None or channels.CHANNEL_ID_RE.match(c["channel_id"])
    assert channels.load("englishbibo")["made_for_kids_default"] is True
    assert "1" in channels.load("bianmakinhdi")["forbidden_categories"]


def test_channel_config_rejects_secrets(tmp_path, monkeypatch):
    d = tmp_path / "ch"
    d.mkdir()
    (d / "x.json").write_text(json.dumps({**channels.load("unit09"), "key": "x", "api_key": "AIza..."}))
    monkeypatch.setattr(channels, "CHANNELS_DIR", d)
    with pytest.raises(channels.ChannelError):
        channels.load("x")


def test_guard_blocks_live_without_ids_and_wrong_channel():
    c = channels.load("bianmakinhdi")
    assert channels.guard(c, live=False)["ok"]
    g = channels.guard(c, live=True, confirm_handle="@bianmakinhdi", whoami={"channel_id": "UCxxxxxxxxxxxxxxxxxxxxxx"})
    assert not g["ok"] and any("publish_enabled" in r for r in g["reasons"])
    c2 = {**c, "publish_enabled": True, "channel_id": "UC" + "a" * 22}
    g2 = channels.guard(c2, live=True, confirm_handle="@bianmakinhdi", whoami={"channel_id": "UC" + "b" * 22})
    assert not g2["ok"] and any("đăng nhầm kênh" in r for r in g2["reasons"])
    g3 = channels.guard(c2, live=True, confirm_handle="@sai", whoami={"channel_id": "UC" + "a" * 22})
    assert not g3["ok"]
    g4 = channels.guard(c2, live=True, confirm_handle="@bianmakinhdi", whoami={"channel_id": "UC" + "a" * 22})
    assert g4["ok"]


# ---------- QA ----------
def test_qa_pass_on_clean_sample(sample, tmp_path, iso):
    r = qa.run(make_job(tmp_path / "j1", sample))
    assert r["status"] == "PASS", r
    v = r["video"]
    assert v["color_primaries"] == "bt709" and abs(v["lufs"] + 14) <= 1 and v["true_peak"] <= -1


def test_qa_fails_on_nc_license_kids_horror_and_missing_warning(sample, tmp_path, iso):
    r = qa.run(make_job(tmp_path / "j2", sample, assets_license=str(sample / "assets_license_bad.json"),
                        made_for_kids=True, opening_warning_shown=False))
    joined = " ".join(r["errors"])
    assert r["status"] == "FAIL"
    assert "thương mại" in joined and "made_for_kids" in joined and "cảnh báo" in joined


def test_qa_short_format(sample, tmp_path, iso):
    r = qa.run(make_job(tmp_path / "j3", sample, format="short", video=str(sample / "long.mp4")))
    assert any("Shorts phải dọc" in e for e in r["errors"])
    r2 = qa.run(make_job(tmp_path / "j4", sample, format="short", video=str(sample / "short.mp4")))
    assert r2["status"] in ("PASS", "WARN"), r2


def test_qa_duplicate_hash(sample, tmp_path, iso):
    j = make_job(tmp_path / "j5", sample)
    from youtube_studio.common import sha256_file
    r = qa.run(j, matrix_hashes={sha256_file(sample / "long.mp4")})
    assert any("trùng hash" in e for e in r["errors"])


# ---------- Script / Research / SEO ----------
def test_script_rules():
    r = script.analyse("Xin chào các bạn, hôm nay mình kể chuyện.", "vi", 60, True)
    assert any("lời chào" in e for e in r["errors"])
    r2 = script.analyse("Tại sao giếng làng có tiếng gõ mỗi đêm? " * 10, "vi", None, True)
    assert not r2["errors"]


def test_keyword_must_be_grounded():
    text = research.norm_text("Chuyện giếng làng bỏ hoang, tiếng gõ đêm rằm.")
    assert research.pick_keyword("giếng làng", ["giếng làng karaoke", "giếng làng bỏ hoang"], text) == "giếng làng bỏ hoang"
    assert research.pick_keyword("giếng làng", ["giếng làng karaoke"], text) == "giếng làng"
    assert research.classify_intent("giá thuê xe máy hà nội") == "transactional"
    assert research.classify_intent("phim ma việt nam") == "entertainment"


def test_seo_limits(sample, tmp_path, iso):
    j = make_job(tmp_path / "j6", sample, tags=["x" * 40] * 30)
    pipeline.run_stage(j, "research", offline=True)
    pipeline.run_stage(j, "qa")
    r = pipeline.run_stage(j, "seo")
    assert r["status"] in ("PASS", "WARN"), r
    assert len(r["title"]) <= 100 and len(r["description"].encode()) <= 5000
    assert sum(len(t) + 1 for t in r["tags"]) <= 500
    assert r["category_id"] == "24"  # không phải 1 (Phim và hoạt hình)
    desc = r["description"]
    assert desc.index("giếng làng") < desc.index("Phim có yếu tố kinh dị"), "từ khoá trước cảnh báo"
    assert "Video có sử dụng công cụ AI" in desc


# ---------- Publishing ----------
def test_publish_dry_run_and_live_blocked(sample, tmp_path, iso):
    j = make_job(tmp_path / "j7", sample)
    for st in ("research", "qa", "seo", "thumbnail"):
        pipeline.run_stage(j, st, **({"offline": True} if st == "research" else {}))
    r = pipeline.run_stage(j, "publish", force=True)
    assert r["status"] == "DRY_RUN", r
    plan = json.loads((j.dir / r["plan"]).read_text())
    assert plan["metadata"]["privacyStatus"] == "private"
    assert plan["metadata"]["selfDeclaredMadeForKids"] is False
    assert plan["quota"]["buckets"]["upload"] == 1
    live = pipeline.run_stage(j, "publish", force=True, live=True, confirm_channel="@bianmakinhdi")
    assert live["status"] == "BLOCKED" and live["mode"] == "live"


def test_next_slot_uses_channel_timezone():
    from datetime import datetime
    from zoneinfo import ZoneInfo
    c = channels.load("bianmakinhdi")
    t = publishing.next_slot(c, "short", after=datetime(2026, 12, 15, 20, 10, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")))
    assert t.startswith("2026-12-15T21:30") and t.endswith("+07:00")
    t2 = publishing.next_slot(c, "short", after=datetime(2026, 12, 15, 21, 10, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh")),
                              taken=set())
    assert t2.startswith("2026-12-16T20:00")


# ---------- Analytics / Growth / Monetization ----------
def test_analytics_csv_vietnamese_headers(sample):
    rows = analytics.read_studio_csv(sample / "studio_table_data.csv")
    assert len(rows) == 3 and rows[1]["ctr_pct"] == 1.4 and rows[1]["avd"] == 116
    s = analytics.summarize(rows)
    assert s["totals"]["views"] == 5420
    flagged = {f["video_id"] for f in s["flags"]}
    assert "SAMPLE002" in flagged and "SAMPLE003" not in flagged
    recs = growth.recommend(channels.load("bianmakinhdi"), s)
    assert recs[0]["priority"] == 1


def test_ypp_thresholds_switch_on_2027_02_01():
    before = monetization.thresholds(date(2027, 1, 31))["ads_revenue"]
    after = monetization.thresholds(date(2027, 2, 1))["ads_revenue"]
    assert (before["watch_hours_365d"], before["shorts_views_90d"]) == (4000, 10_000_000)
    assert (after["watch_hours_365d"], after["shorts_views_90d"]) == (8000, 20_000_000)
    p = monetization.progress({"subs": 600, "uploads_90d": 5, "watch_hours_365d": 3100, "shorts_views_90d": 0},
                              date(2026, 12, 15))
    assert p["fan_funding"]["eligible"] and not p["ads_revenue"]["eligible"]


# ---------- Matrix ----------
def test_matrix_upsert_keeps_manual_columns(sample, tmp_path, iso):
    j = make_job(tmp_path / "j8", sample)
    pipeline.run_stage(j, "research", offline=True)
    path = tmp_path / "M.xlsx"
    matrix.update([j], path)
    wb = load_workbook(path)
    ws = wb["MATRIX"]
    ws.cell(row=1, column=ws.max_column + 1, value="Ghi chú tay")
    ws.cell(row=2, column=ws.max_column, value="giữ lại")
    wb.save(path)
    r = matrix.update([j], path)
    assert r == {"path": str(path), "added": 0, "updated": 1, "rows": 1}
    ws = load_workbook(path)["MATRIX"]
    hdr = [c.value for c in ws[1]]
    for col in matrix.COLUMNS:
        assert col in hdr
    assert ws.cell(row=2, column=hdr.index("Ghi chú tay") + 1).value == "giữ lại"
    assert {"CHANNELS", "AGENTS", "SKILLS_LICENSES", "QUOTA_YPP"} <= set(load_workbook(path).sheetnames)


# ---------- vendored skills ----------
def test_vendored_skills_hashes_match():
    r = subprocess.run([sys.executable, str(ROOT / "youtube_studio/vendor/vendor_skills.py"), "--verify"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout


def test_vendored_skill_policy_header():
    for name in ("ultimate-youtube", "youtube-skill"):
        assert "CHÍNH SÁCH DỰ ÁN" in (ROOT / ".claude/skills" / name / "SKILL.md").read_text()
    assert not (ROOT / ".claude/skills/youtube-skill/scripts/upload_parts.py").exists()


# ---------- end-to-end ----------
@pytest.mark.skipif(OFFLINE, reason="cần mạng cho autocomplete YouTube")
def test_end_to_end_pipeline_and_cache(sample, tmp_path, iso):
    j = make_job(tmp_path / "e2e", sample, keyword=None)
    s1 = pipeline.run_all(j)
    st = {k: v["status"] for k, v in s1.items() if k != "matrix"}
    assert st["research"] == "PASS" and st["qa"] == "PASS" and st["script"] == "PASS"
    assert st["seo"] in ("PASS", "WARN") and st["thumbnail"] == "PASS" and st["shorts"] == "PASS"
    assert st["publish"] == "DRY_RUN" and st["analytics"] == "PASS" and st["monetization"] == "PASS"
    shorts = json.loads((j.dir / "out/shorts.json").read_text())["shorts"]
    assert shorts and all((j.dir / s["file"]).exists() for s in shorts)
    s2 = pipeline.run_all(Job(j.dir))
    assert all(v["cache_hit"] for k, v in s2.items() if k not in ("matrix", "publish"))
