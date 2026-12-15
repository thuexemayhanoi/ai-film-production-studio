"""Cấu hình nhiều kênh + Channel Guard (chống đăng nhầm kênh).

Mỗi kênh: channels/<key>.json (công khai được, không chứa bí mật).
Token OAuth của kênh: ~/.youtube-studio/channels/<key>/ (ngoài repo), dùng làm YT_SKILL_HOME
cho ultimate-youtube, nên mỗi token chỉ điều khiển đúng một kênh.
"""
from __future__ import annotations

import re
from pathlib import Path

from .common import CHANNELS_DIR, SECRETS_HOME, read_json, run_tool

REQUIRED = ["key", "name", "language", "timezone", "category_id", "made_for_kids_default",
            "altered_content_default", "topics", "style", "upload_slots", "publish_enabled"]
CHANNEL_ID_RE = re.compile(r"^UC[A-Za-z0-9_-]{22}$")


class ChannelError(Exception):
    pass


def list_channels() -> list[str]:
    return sorted(p.stem for p in CHANNELS_DIR.glob("*.json") if not p.stem.startswith("_"))


def load(key: str) -> dict:
    p = CHANNELS_DIR / f"{key}.json"
    if not p.exists():
        raise ChannelError(f"Không có cấu hình kênh '{key}'. Có: {', '.join(list_channels())}")
    c = read_json(p)
    missing = [k for k in REQUIRED if k not in c]
    if missing:
        raise ChannelError(f"channels/{key}.json thiếu: {missing}")
    if c["key"] != key:
        raise ChannelError(f"channels/{key}.json có key='{c['key']}' không khớp tên tệp")
    for bad in ("token", "secret", "api_key", "refresh_token", "client_secret", "password"):
        if any(bad in k.lower() for k in c):
            raise ChannelError(f"channels/{key}.json chứa trường nhạy cảm '{bad}'; bí mật phải ở {SECRETS_HOME}")
    return c


def secrets_dir(key: str) -> Path:
    return SECRETS_HOME / "channels" / key


def auth_env(key: str) -> dict:
    """Môi trường cho ultimate-youtube: token riêng từng kênh."""
    d = secrets_dir(key)
    return {"YT_SKILL_HOME": str(d), "YT_REPORTS_DIR": str(d / "reports")}


def oauth_status(key: str) -> dict:
    d = secrets_dir(key)
    return {"secrets_dir": str(d), "exists": d.exists(),
            "client_secret": (d / "client_secret.json").exists(),
            "read_token": (d / "token_read.json").exists(),
            "write_token": (d / "token_write.json").exists()}


def guard(channel: dict, *, live: bool, confirm_handle: str | None = None, whoami: dict | None = None) -> dict:
    """Trả {'ok': bool, 'reasons': [...]}. Dry-run luôn được phép; live cần đủ mọi điều kiện."""
    reasons = []
    if not live:
        return {"ok": True, "mode": "dry-run", "reasons": []}
    if not channel.get("publish_enabled"):
        reasons.append("publish_enabled=false trong cấu hình kênh")
    cid = channel.get("channel_id") or ""
    if not CHANNEL_ID_RE.match(cid):
        reasons.append("channel_id chưa điền đúng dạng UC… (22 ký tự)")
    if confirm_handle != channel.get("handle"):
        reasons.append(f"--confirm-channel phải đúng handle {channel.get('handle')!r}")
    if whoami is None:
        r = run_tool("yt_auth", "whoami", "--write", env=auth_env(channel["key"]), timeout=60)
        whoami = r.get("data") if r.get("ok") else None
        if whoami is None:
            reasons.append("Không đọc được whoami bằng token ghi của kênh (chưa đăng nhập OAuth?)")
    if whoami and whoami.get("channel_id") != cid:
        reasons.append(f"Token đang điều khiển kênh {whoami.get('channel_id')} ≠ {cid}: chặn đăng nhầm kênh")
    return {"ok": not reasons, "mode": "live", "reasons": reasons, "whoami": whoami}
