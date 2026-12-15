"""Điều phối: Research → (Master Matrix) → Script → [Storyboard/Production/Render: hệ thống phim CP01–CP06]
→ QA → Thumbnail → YouTube SEO → Shorts → Publish (dry-run) → Analytics → Growth/Monetization → Matrix.

Mỗi stage có cache theo hash đầu vào (job.json, cấu hình kênh, hash tệp). Chạy lại không đổi = 0 việc lặp.
"""
from __future__ import annotations

import time

from . import matrix
from .agents import analytics, growth, monetization, publishing, qa, research, script, seo, shorts, thumbnail
from .job import Job

RUNNERS = {
    "research": research.run, "script": script.run, "qa": qa.run, "thumbnail": thumbnail.run, "seo": seo.run,
    "shorts": shorts.run, "publish": publishing.run, "analytics": analytics.run, "growth": growth.run,
    "monetization": monetization.run,
}
ORDER = ["research", "script", "qa", "seo", "thumbnail", "shorts", "publish", "analytics", "growth", "monetization"]
DEPENDS = {"seo": ["research", "qa"], "thumbnail": ["seo"], "publish": ["qa", "seo", "thumbnail"], "growth": ["analytics"]}


def run_stage(job: Job, stage: str, force: bool = False, **opts) -> dict:
    extra = {"opts": {k: v for k, v in opts.items() if isinstance(v, (str, int, float, bool, type(None)))},
             "deps": {d: job.state["stages"].get(d, {}).get("input_hash") for d in DEPENDS.get(stage, [])}}
    if stage == "qa":
        opts.setdefault("matrix_hashes", matrix.hashes(opts.pop("matrix_path", None), exclude_job=job.id))
    h = job.input_hash(stage, extra)
    if not force and stage != "publish":
        c = job.cached(stage, h)
        if c:
            return c
    t0 = time.time()
    try:
        res = RUNNERS[stage](job, **opts)
    except Exception as e:  # ghi lỗi thật, không nuốt
        res = {"status": "FAIL", "errors": [f"{type(e).__name__}: {e}"]}
    res["elapsed_s"] = round(time.time() - t0, 2)
    return job.save(stage, res, h)


def run_all(job: Job, stages: list[str] | None = None, force: bool = False, offline: bool = False,
            update_matrix: bool = True, matrix_path=None) -> dict:
    summary = {}
    for st in stages or ORDER:
        opts = {"offline": offline} if st == "research" else ({"matrix_path": matrix_path} if st == "qa" else {})
        r = run_stage(job, st, force=force, **opts)
        summary[st] = {"status": r.get("status"), "cache_hit": r.get("cache_hit", False), "elapsed_s": r.get("elapsed_s"),
                       "errors": r.get("errors", [])[:3]}
    if update_matrix:
        summary["matrix"] = matrix.update([job], matrix_path)
    return summary
