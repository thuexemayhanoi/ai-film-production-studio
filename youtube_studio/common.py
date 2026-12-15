"""Tiện ích dùng chung: đường dẫn, gọi công cụ vendored, ffprobe, quota, ngưỡng YPP.

Không gọi LLM. Mọi số liệu chính sách có nguồn và ngày kiểm trong POLICY_FACTS.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / ".claude" / "skills"
CHANNELS_DIR = ROOT / "channels"
CACHE_DIR = Path(os.environ.get("YT_STUDIO_CACHE", ROOT / ".runtime" / "yt-cache"))
# Token/API key luôn ngoài repo. Mỗi kênh một thư mục => một token OAuth/kênh.
SECRETS_HOME = Path(os.environ.get("YT_STUDIO_HOME", Path.home() / ".youtube-studio")).expanduser()

TOOLS = {
    "hookscore": SKILLS / "yt-script" / "hookscore.py",
    "scriptcheck": SKILLS / "yt-script" / "scriptcheck.py",
    "title": SKILLS / "yt-package" / "title.py",
    "retention": SKILLS / "yt-retention" / "retention.py",
    "shorts": SKILLS / "yt-shorts" / "shorts.py",
    "chapters": SKILLS / "yt-chapters" / "chapters.py",
    "deadair": SKILLS / "yt-edit" / "deadair.py",
    "pack": SKILLS / "youtube-skill" / "scripts" / "youtube_pack.py",
    "thumbnail": SKILLS / "youtube-skill" / "scripts" / "thumbnail.py",
    "suggest": SKILLS / "youtube-skill" / "scripts" / "suggest.py",
    "yt_seo": SKILLS / "ultimate-youtube" / "scripts" / "yt_seo.py",
    "yt_publish": SKILLS / "ultimate-youtube" / "scripts" / "yt_publish.py",
    "yt_auth": SKILLS / "ultimate-youtube" / "scripts" / "yt_auth.py",
    "yt_analytics": SKILLS / "ultimate-youtube" / "scripts" / "yt_analytics.py",
    "yt_reporting": SKILLS / "ultimate-youtube" / "scripts" / "yt_reporting.py",
    "yt_trends": SKILLS / "ultimate-youtube" / "scripts" / "yt_trends.py",
}

# Đã kiểm ngày 2026-12-15. Nguồn ghi trong LICENSES/ARCHITECTURE.
POLICY_FACTS = {
    "quota": {
        "source": "developers.google.com/youtube/v3/determine_quota_cost (cập nhật 2026-12-03)",
        "daily_units": 10_000,
        "search_calls_per_day": 100,   # bucket riêng
        "upload_calls_per_day": 100,   # videos.insert, bucket riêng
        "reset": "00:00 giờ Thái Bình Dương",
        "unaudited_project": "Project chưa qua audit chỉ upload được video PRIVATE",
    },
    "ypp": {
        "source": "youtube.com/yt/partners, support.google.com/youtube/answer/72851, blog.google (thay đổi 2027)",
        "fan_funding": {"subs": 500, "uploads_90d": 3, "watch_hours_365d": 3_000, "shorts_views_90d": 3_000_000},
        "ads_until_2027_02_01": {"subs": 1_000, "watch_hours_365d": 4_000, "shorts_views_90d": 10_000_000},
        "ads_from_2027_02_01": {"subs": 1_000, "watch_hours_365d": 8_000, "shorts_views_90d": 20_000_000},
        "change_date": "2027-02-01",
        "note": "Giờ xem Shorts không tính vào giờ xem long-form; video private/unlisted/xoá không tính.",
    },
    "limits": {"title_chars": 100, "description_bytes": 5000, "tags_chars": 500,
               "hashtags_max": 15, "thumb_max_bytes": 2 * 1024 * 1024, "thumb_size": [1280, 720],
               "shorts_max_s": 180, "shorts_safe_s": 60},
}

QUOTA_COST = {  # bucket, đơn vị
    "videos.insert": ("upload", 1), "search.list": ("search", 1), "videos.list": ("units", 1),
    "videos.update": ("units", 50), "thumbnails.set": ("units", 50), "playlistItems.insert": ("units", 50),
    "captions.insert": ("units", 400), "channels.list": ("units", 1),
}


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s or "")


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", nfc(s).replace("đ", "d").replace("Đ", "D"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "x"


def sha256_file(p: Path, limit: int | None = None) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def hash_obj(o: Any) -> str:
    return hashlib.sha256(json.dumps(o, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def read_json(p: Path, default: Any = None) -> Any:
    p = Path(p)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(p: Path, data: Any) -> Path:
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return p


def run_tool(name: str, *args: str, env: dict | None = None, timeout: int = 600,
             parse_json: bool = True) -> dict:
    """Chạy một script vendored bằng `python3 -I` (cách ly sys.path). Không bao giờ raise."""
    script = TOOLS[name]
    cmd = [sys.executable, "-I", str(script), *map(str, args)]
    e = {**os.environ, **(env or {})}
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=e, cwd=script.parent)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "cmd": cmd[2:]}
    out = {"ok": r.returncode == 0, "rc": r.returncode, "stderr": r.stderr[-2000:]}
    if parse_json:
        try:
            out["data"] = json.loads(r.stdout)
        except json.JSONDecodeError:
            out["stdout"] = r.stdout[-4000:]
    else:
        out["stdout"] = r.stdout
    return out


def ffprobe(path: Path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "ffprobe failed")
    return json.loads(r.stdout)


def loudness(path: Path) -> dict:
    """EBU R128 bằng loudnorm (đo, không ghi)."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return {}
    d = json.loads(m.group(0))
    return {"lufs": float(d["input_i"]), "true_peak": float(d["input_tp"]), "lra": float(d["input_lra"])}


def parse_tc(t: str | float | int) -> float:
    if isinstance(t, (int, float)):
        return float(t)
    parts = [float(x) for x in str(t).replace(",", ".").split(":")]
    s = 0.0
    for x in parts:
        s = s * 60 + x
    return s


def fmt_tc(s: float) -> str:
    s = int(round(s))
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def parse_srt(path: Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8-sig")
    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l for l in block.splitlines() if l.strip()]
        for i, l in enumerate(lines):
            m = re.match(r"(\S+)\s*-->\s*(\S+)", l)
            if m:
                cues.append({"start": parse_tc(m.group(1)), "end": parse_tc(m.group(2)),
                             "text": nfc(" ".join(lines[i + 1:]))})
                break
    return cues


def today() -> date:
    return date.fromisoformat(os.environ.get("YT_STUDIO_TODAY", date.today().isoformat()))
