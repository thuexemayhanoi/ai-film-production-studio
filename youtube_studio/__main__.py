"""CLI: python3 -m youtube_studio <lệnh>

  channels                         liệt kê kênh + trạng thái OAuth (không in bí mật)
  new JOB_DIR --channel K --topic "…" [--video f.mp4] [--format short|long]
  run JOB_DIR [--stages a,b] [--force] [--offline] [--matrix X.xlsx]   chạy pipeline, cập nhật Matrix
  stage JOB_DIR NAME [--force]     chạy một agent
  publish JOB_DIR [--live --confirm-channel @handle] mặc định dry-run
  matrix JOB_DIR [JOB_DIR…]        upsert vào YOUTUBE-GROWTH-MASTER-MATRIX.xlsx
  auth KÊNH [--write] [--manual]   đăng nhập OAuth cho đúng kênh (token ở ~/.youtube-studio/channels/KÊNH)
  doctor                           kiểm công cụ, skill vendored, OAuth, quota
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import channels, matrix, pipeline
from .common import POLICY_FACTS, TOOLS, write_json
from .job import Job


def p(o):
    print(json.dumps(o, ensure_ascii=False, indent=2, default=str))


def cmd_channels(a):
    rows = []
    for k in channels.list_channels():
        c = channels.load(k)
        rows.append({"key": k, "name": c["name"], "handle": c.get("handle"), "channel_id": c.get("channel_id"),
                     "publish_enabled": c["publish_enabled"], "oauth": channels.oauth_status(k)})
    p(rows)


def cmd_new(a):
    d = Path(a.job_dir)
    d.mkdir(parents=True, exist_ok=True)
    channels.load(a.channel)
    spec = {"job_id": d.name, "channel": a.channel, "topic": a.topic, "format": a.format}
    if a.video:
        spec["video"] = str(Path(a.video).resolve())
    if (d / "job.json").exists():
        sys.exit(f"{d}/job.json đã tồn tại: không ghi đè")
    write_json(d / "job.json", spec)
    p(spec)


def cmd_run(a):
    stages = a.stages.split(",") if a.stages else None
    p(pipeline.run_all(Job(Path(a.job_dir)), stages, force=a.force, offline=a.offline,
                       matrix_path=Path(a.matrix) if a.matrix else None))


def cmd_stage(a):
    p(pipeline.run_stage(Job(Path(a.job_dir)), a.name, force=a.force))


def cmd_publish(a):
    job = Job(Path(a.job_dir))
    p(pipeline.run_stage(job, "publish", force=True, live=a.live, confirm_channel=a.confirm_channel))
    matrix.update([job])


def cmd_matrix(a):
    p(matrix.update([Job(Path(d)) for d in a.job_dirs], Path(a.out) if a.out else None))


def cmd_auth(a):
    c = channels.load(a.channel)
    d = channels.secrets_dir(a.channel)
    d.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (d / "client_secret.json").exists():
        sys.exit(f"Đặt client_secret.json (OAuth Desktop) của Google Cloud vào {d} rồi chạy lại. Không đặt trong repo.")
    args = [sys.executable, "-I", str(TOOLS["yt_auth"]), "login"] + (["--write"] if a.write else []) + (["--manual"] if a.manual else [])
    subprocess.run(args, env={**__import__("os").environ, **channels.auth_env(a.channel)}, check=False)
    who = subprocess.run([sys.executable, "-I", str(TOOLS["yt_auth"]), "whoami"] + (["--write"] if a.write else []),
                         env={**__import__("os").environ, **channels.auth_env(a.channel)}, capture_output=True, text=True)
    print(who.stdout)
    if c.get("channel_id") and c["channel_id"] not in who.stdout:
        print(f"CẢNH BÁO: token vừa đăng nhập KHÔNG điều khiển {c['channel_id']} ({c['name']}). Chạy `revoke` và đăng nhập lại đúng kênh.")


def cmd_doctor(a):
    out = {"ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe")),
           "tools": {k: v.exists() for k, v in TOOLS.items()}}
    for mod in ("PIL", "openpyxl", "cv2", "googleapiclient", "google_auth_oauthlib"):
        try:
            __import__(mod)
            out[mod] = True
        except ImportError:
            out[mod] = False
    vm = subprocess.run([sys.executable, str(Path(__file__).parent / "vendor" / "vendor_skills.py"), "--verify"],
                        capture_output=True, text=True)
    out["vendor_verify"] = json.loads(vm.stdout or "{}")
    out["oauth"] = {k: channels.oauth_status(k) for k in channels.list_channels()}
    out["quota_facts"] = POLICY_FACTS["quota"]
    p(out)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="youtube_studio", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("channels").set_defaults(f=cmd_channels)
    n = sp.add_parser("new")
    n.add_argument("job_dir"); n.add_argument("--channel", required=True); n.add_argument("--topic", required=True)
    n.add_argument("--video"); n.add_argument("--format", default="long", choices=["long", "short"])
    n.set_defaults(f=cmd_new)
    r = sp.add_parser("run")
    r.add_argument("job_dir"); r.add_argument("--stages"); r.add_argument("--force", action="store_true")
    r.add_argument("--offline", action="store_true")
    r.add_argument("--matrix", help="Matrix khác (vd. dữ liệu mẫu), mặc định YOUTUBE-GROWTH-MASTER-MATRIX.xlsx")
    r.set_defaults(f=cmd_run)
    s = sp.add_parser("stage")
    s.add_argument("job_dir"); s.add_argument("name", choices=list(pipeline.RUNNERS)); s.add_argument("--force", action="store_true")
    s.set_defaults(f=cmd_stage)
    pb = sp.add_parser("publish")
    pb.add_argument("job_dir"); pb.add_argument("--live", action="store_true"); pb.add_argument("--confirm-channel")
    pb.set_defaults(f=cmd_publish)
    m = sp.add_parser("matrix")
    m.add_argument("job_dirs", nargs="+"); m.add_argument("--out"); m.set_defaults(f=cmd_matrix)
    au = sp.add_parser("auth")
    au.add_argument("channel"); au.add_argument("--write", action="store_true"); au.add_argument("--manual", action="store_true")
    au.set_defaults(f=cmd_auth)
    sp.add_parser("doctor").set_defaults(f=cmd_doctor)
    a = ap.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
