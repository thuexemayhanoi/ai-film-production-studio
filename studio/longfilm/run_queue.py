#!/usr/bin/env python3
"""Chạy tuần tự hàng đợi phim, bỏ qua bước đã xong (theo tệp đầu ra), dừng khi chạm trần ngân sách API.

  python3 studio/longfilm/run_queue.py HOR-015 HOR-034 ... [--budget 78]
Bước: write → art → voice → timeline → render → mix → deliver → matrix.
Không đăng YouTube; chỉ tạo gói bàn giao trong private/films/<ID>/out.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS, ROOT  # noqa: E402

PY = sys.executable
LF = ROOT / "studio/longfilm"


def spent():
    p = ROOT / ".claude_api/ledger.jsonl"
    return sum(json.loads(l)["usd"] for l in p.read_text().splitlines() if l.strip()) if p.exists() else 0.0


def run(args, log):
    t = time.time()
    with open(log, "a") as f:
        f.write(f"\n$ {' '.join(map(str, args))}\n"); f.flush()
        rc = subprocess.run([PY, *map(str, args)], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT).returncode
    print(f"  {' '.join(map(str, args[:2]))} rc={rc} {time.time() - t:.0f}s", flush=True)
    if rc:
        raise SystemExit(f"lỗi ở {args}; xem {log}")


def film(fid, budget):
    fd = FILMS / fid
    fd.mkdir(parents=True, exist_ok=True)
    log = fd / "queue.log"
    print(f"== {fid} (đã chi {spent():.2f} USD)", flush=True)
    if not (fd / "screenplay.json").exists():
        if spent() > budget - 1.0:
            raise SystemExit("chạm trần ngân sách trước bước kịch bản")
        run([LF / "write.py", fid], log)
    if not (fd / "art/art_contact.jpg").exists():
        if spent() > budget - 3.0:
            raise SystemExit("chạm trần ngân sách trước bước vẽ")
        run([LF / "art.py", fid, "--jobs", "4"], log)
    if not (fd / "art/artqa.json").exists() and spent() < budget - 1.0:
        run([LF / "artqa.py", fid], log)   # kiểm rối trước khi dựng; vẽ lại nhân vật hỏng một lần
    if not (fd / "audio/dur.json").exists():
        run([LF / "plan.py", "voice", fid], log)
    if not (fd / "timeline.json").exists():
        run([LF / "plan.py", "timeline", fid], log)
    if not (fd / "video.mp4").exists():
        run([LF / "render.py", fid, "--jobs", "4", "--chunk", "720"], log)
    if not (fd / "out" / f"{fid}.mp4").exists():
        run([LF / "mix.py", fid], log)
    if not (fd / "out" / f"{fid}_qa.json").exists():
        run([LF / "deliver.py", fid], log)
    if (fd / "out" / f"{fid}_youtube.json").exists() and not (fd / "out" / f"{fid}_seo.json").exists():
        run([LF / "seo_pack.py", fid], log)
    run([LF / "matrix.py", fid], log)
    qa = json.loads((fd / "out" / f"{fid}_qa.json").read_text(encoding="utf-8"))
    print(f"  => {fid} {qa['verdict']} vision={qa.get('vision', {}).get('score')}", flush=True)
    (fd / "out" / "READY").write_text(qa["verdict"])


def main():
    budget = 78.0
    ids = []
    it = iter(sys.argv[1:])
    for a in it:
        if a == "--budget":
            budget = float(next(it))
        else:
            ids.append(a)
    for fid in ids:
        try:
            film(fid, budget)
        except SystemExit as e:
            # lỗi một bước của một phim không làm dừng cả hàng chờ; dừng ngân sách thì vẫn dừng hẳn
            if str(e).startswith("lỗi ở"):
                print(f"  => {fid} FAIL ({e}); bỏ qua, sang phim kế", flush=True)
                continue
            raise


if __name__ == "__main__":
    main()
