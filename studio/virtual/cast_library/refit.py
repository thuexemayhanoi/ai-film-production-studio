"""Apply one corrective pass to the matching cached build. Run after offline.py build."""
import json
from pathlib import Path
import os
import subprocess
import time
from offline import sha, HQ, HERE, CORRECTIONS


def refit(cid):
    actors = json.loads((HERE/"CAST_REGISTRY.json").read_text())["actors"]
    aid = next(a["actor_id"] for a in actors if a["cast_id"]==cid)
    rec = Path(os.environ["CAST_WORK"])/cid/"build.json"
    blend = Path(os.environ["STUDIO_ASSETS"])/"actors"/(aid+".blend")
    data = json.loads(rec.read_text())
    script = HQ/CORRECTIONS[cid]
    if sha(blend) != data["hashes"][blend.name]:
        raise ValueError("Stale input")
    if data.get("refit") == sha(script):
        return
    if "refit" in data:
        raise ValueError("Rebuild from unmodified spec first")
    start = time.monotonic()
    subprocess.run([os.environ["BPY"], str(script), aid], check=True)
    data.update(refit=sha(script), refit_seconds=round(time.monotonic()-start,2))
    data["hashes"][blend.name] = sha(blend)
    tmp = rec.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,indent=2))
    tmp.replace(rec)


if __name__ == "__main__":
    for cid in CORRECTIONS:
        if (Path(os.environ["CAST_WORK"])/cid/"build.json").is_file():
            refit(cid)
