"""YouTube Publishing Agent: kế hoạch đăng, lịch theo khung giờ kênh, quota, channel guard.

Mặc định DRY-RUN: tạo publish_plan.json + gọi `yt_publish.py upload` không --confirm (chỉ xem trước).
LIVE chỉ khi: --live, --confirm-channel đúng handle, publish_enabled, channel_id hợp lệ,
whoami của token ghi khớp channel_id, QA = PASS, SEO không FAIL, và có approval.json của chủ kênh.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from .. import channels
from ..common import POLICY_FACTS, QUOTA_COST, read_json, run_tool, write_json


def next_slot(ch: dict, fmt: str, after: datetime | None = None, taken: set[str] | None = None) -> str | None:
    slots = ch.get("upload_slots", {}).get("shorts" if fmt == "short" else "long") or []
    if not slots:
        return None
    tz = ZoneInfo(ch["timezone"])
    now = (after or datetime.now(tz)).astimezone(tz)
    taken = taken or set()
    for d in range(0, 60):
        day = (now + timedelta(days=d)).date()
        for s in sorted(slots):
            hh, mm = map(int, s.split(":"))
            t = datetime(day.year, day.month, day.day, hh, mm, tzinfo=tz)
            if t > now + timedelta(minutes=30) and t.isoformat() not in taken:
                return t.isoformat()
    return None


def quota_plan(has_thumb: bool, has_playlist: bool, has_captions: bool) -> dict:
    calls = {"videos.insert": 1, "channels.list": 1}
    if has_thumb:
        calls["thumbnails.set"] = 1
    if has_playlist:
        calls["playlistItems.insert"] = 1
    if has_captions:
        calls["captions.insert"] = 1
    b = {"units": 0, "upload": 0, "search": 0}
    for m, n in calls.items():
        bucket, cost = QUOTA_COST[m]
        b[bucket] += cost * n
    q = POLICY_FACTS["quota"]
    return {"calls": calls, "buckets": b, "max_videos_per_day_by_units": q["daily_units"] // max(1, b["units"]),
            "max_uploads_per_day": q["upload_calls_per_day"], "source": q["source"], "note": q["unaudited_project"]}


def run(job, live: bool = False, confirm_channel: str | None = None, taken_slots: set[str] | None = None) -> dict:
    sp, ch = job.spec, job.channel
    seo, qa, th = job.result("seo"), job.result("qa"), job.result("thumbnail")
    errs, warns = [], []
    if qa.get("status") not in ("PASS", "WARN"):
        errs.append(f"QA = {qa.get('status') or 'chưa chạy'}: không đăng")
    if seo.get("status") not in ("PASS", "WARN"):
        errs.append(f"SEO = {seo.get('status') or 'chưa chạy'}: không đăng")
    fmt = sp.get("format", "long")
    schedule = sp.get("schedule") or next_slot(ch, fmt, taken=taken_slots)
    if not schedule:
        warns.append(f"Kênh chưa có khung giờ cho định dạng '{fmt}': video sẽ ở PRIVATE, chủ kênh tự đặt lịch")
    privacy = "private" if schedule else sp.get("privacy", ch.get("default_privacy", "private"))
    thumb = None
    if th.get("options"):
        pick = sp.get("thumbnail_pick", "a")
        thumb = next((o["file"] for o in th["options"] if o["file"].endswith(f"thumb-{pick}.jpg")), th["options"][0]["file"])
    playlist = (ch.get("playlists") or {}).get(sp.get("playlist", ""), None)
    captions = job.path("captions")
    meta = {
        "title": seo.get("title"), "description": seo.get("description"), "tags": seo.get("tags", []),
        "categoryId": seo.get("category_id", ch["category_id"]), "privacyStatus": privacy,
        "defaultLanguage": seo.get("default_language"), "defaultAudioLanguage": sp.get("audio_language", ch["language"]),
        "selfDeclaredMadeForKids": sp.get("made_for_kids", ch["made_for_kids_default"]),
        "containsSyntheticMedia": sp.get("altered_content", ch["altered_content_default"]),
    }
    if schedule:
        meta["publishAt"] = datetime.fromisoformat(schedule).astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")
    plan = {"channel": ch["key"], "channel_handle": ch.get("handle"), "video": str(job.path("video") or ""),
            "metadata": meta, "thumbnail": str(job.dir / thumb) if thumb else None, "playlist_id": playlist,
            "captions": str(captions) if captions else None, "schedule_local": schedule,
            "quota": quota_plan(bool(thumb), bool(playlist), bool(captions))}
    plan_path = write_json(job.out("publish", "publish_plan.json"), plan)
    write_json(job.out("publish", "metadata.json"), {k: v for k, v in {
        "title": meta["title"], "description": meta["description"], "tags": ",".join(meta["tags"]),
        "category": meta["categoryId"], "privacy": meta["privacyStatus"], "publish_at": meta.get("publishAt"),
        "language": meta["defaultLanguage"], "audio_language": meta["defaultAudioLanguage"]}.items() if v})
    g = channels.guard(ch, live=live, confirm_handle=confirm_channel)
    approval = read_json(job.dir / "approval.json") or {}
    if live and not approval.get("approved_by_owner"):
        errs.append("Thiếu approval.json {approved_by_owner: true, video_sha256} do chủ kênh xác nhận")
    if live and approval and approval.get("video_sha256") != qa.get("video_sha256"):
        errs.append("approval.json không khớp hash video đã QA")
    if errs or not g["ok"]:
        return {"status": "BLOCKED" if live else ("FAIL" if errs else "DRY_RUN"), "errors": errs + g["reasons"],
                "warnings": warns, "plan": str(plan_path.relative_to(job.dir)), "guard": g, "mode": g["mode"]}
    args = ["upload", plan["video"], "--metadata", str(job.out("publish", "metadata.json"))]
    args.append("--made-for-kids" if meta["selfDeclaredMadeForKids"] else "--not-made-for-kids")
    args += ["--synthetic-media", "yes" if meta["containsSyntheticMedia"] else "no"]
    if thumb:
        args += ["--thumbnail", plan["thumbnail"]]
    if playlist:
        args += ["--playlist", playlist]
    if live:
        args.append("--confirm")
    r = run_tool("yt_publish", *args, env=channels.auth_env(ch["key"]), timeout=3600)
    res = r.get("data") or {"stdout": r.get("stdout"), "stderr": r.get("stderr")}
    write_json(job.out("publish", "yt_publish_result.json"), res)
    status = ("PUBLISHED" if live and r.get("ok") and isinstance(res, dict) and res.get("video_id") else
              "DRY_RUN" if not live and r.get("ok") else "FAIL")
    return {"status": status, "errors": [] if r.get("ok") else [r.get("stderr", "")[-400:]], "warnings": warns,
            "plan": str(plan_path.relative_to(job.dir)), "mode": g["mode"], "yt_publish": res,
            "video_id": res.get("video_id") if isinstance(res, dict) else None,
            "url": f"https://youtu.be/{res['video_id']}" if isinstance(res, dict) and res.get("video_id") else None}
