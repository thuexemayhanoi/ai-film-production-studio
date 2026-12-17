"""Log a partial visual review from contact sheets. This tool cannot grant production approval."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from qa_policy import CRITERIA, verdict
from evidence_report import HERE, ROOT, WORK, digest, get, verify


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("batch", type=int, choices=range(1,11))
    ap.add_argument("notes", type=Path, help="JSON mapping cast_id to [criterion, score, observation]")
    a = ap.parse_args()
    notes = get(a.notes)
    path = HERE/"CAST_REGISTRY.json"
    reg = get(path)
    record = get(HERE/"qa"/"cp09"/f"batch_{a.batch:02}.json")
    if record["sha256"] != digest(ROOT/record["sheet"]):
        ap.error("Sheet changed")
    actors = reg["actors"][5*a.batch-5:5*a.batch]
    if set(notes) != {x["cast_id"] for x in actors}:
        ap.error("Batch mismatch")
    when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    for actor, result in zip(actors,record["actors"],strict=True):
        cid = actor["cast_id"]
        if (cid, actor["actor_id"]) != (result["cast_id"], result["actor_id"]):
            ap.error("ID mismatch")
        for stage, rec in result["stages"].items():
            if verify(WORK/cid, stage) != rec:
                ap.error(f"Stale evidence: {cid}")
        key, n, defect = notes[cid]
        if key not in CRITERIA or type(n) != int or not 1 <= n <= 10 or not defect:
            ap.error(f"Invalid review: {cid}")
        scores = dict.fromkeys(CRITERIA)
        scores[key] = n
        review = dict(when=when, scores=scores, defects=[defect], evidence=record["sheet"],
                      video_sha256=result["stages"]["motion"]["hashes"]["motion.mp4"],
                      motion_reviewed=False, judge="Codex · Cycles + 10 khung trích từ MP4 + số đo 67 khung",
                      blockers=result["flags"])
        grade, fails = verdict(scores, review)
        review.update(fails=fails, grade=grade)
        previous = actor.get("qa") or {}
        if previous.get("cycles") and previous["video_sha256"]==review["video_sha256"]:
            continue  # A partial re-review cannot overwrite a full clip review.
        if all(previous.get(k)==v for k,v in review.items() if k != "when"):
            continue
        actor["qa"] = review
        actor["status"] = "QA_FAILED" if grade=="FAIL" else "BLOCKED"
        actor["history"].append([when,actor["status"]])
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(reg,ensure_ascii=False,indent=1))
    tmp.replace(path)


if __name__ == "__main__":
    main()
