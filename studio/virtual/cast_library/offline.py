"""CP09 CPU-only queue. No network, no API, no edits to the registry or earlier QA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
HQ = HERE.parent / "hq"
GIB = 1024**3
CORRECTIONS = {"A05":"fit_cuff.py","A10":"fit_waist.py",
               **dict.fromkeys(("D13","A19","B02","C03","C05","C06","C07"),"fit_costume.py")}


def correction_current(cid, record):
    if cid not in CORRECTIONS:
        return "refit" not in record
    return record.get("refit") == sha(HQ/CORRECTIONS[cid])



def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def limit(name, default):
    try:
        return int((Path("/sys/fs/cgroup") / name).read_text().split()[0])
    except (ValueError, OSError):
        return default


def queue(tasks, jobs):
    # One process per actor. Reserve 2 GiB plus 1.5x measured peak per new worker.
    active = {}
    reserve = 3 * GIB
    memory = limit("memory.max", os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE"))
    cpus = min(len(os.sched_getaffinity(0)), max(1, limit("cpu.max", 100000*jobs)//100000))
    capacity = min(jobs, cpus)
    failed = []
    free = sorted(os.sched_getaffinity(0))[:cpus]
    cores = {}
    while active or tasks:
        room = memory - limit("memory.current", 0) - min(memory//5, 2*GIB)
        pending_rss = sum(max(0, reserve-peak) for *_,peak in active.values())
        if tasks and not active and room < reserve:
            raise SystemExit("Not enough memory for one Blender worker. Resume when more RAM is free.")
        if tasks and free and len(active) < capacity and room >= reserve + pending_rss:
            cmd, dest, key, outputs = tasks.pop(0)
            logfile = dest.with_suffix(".log")
            with logfile.open("w") as log:
                assigned = free[:max(1,cpus//capacity)]
                del free[:len(assigned)]
                child = subprocess.Popen(["taskset", "-c", ",".join(map(str, assigned))] + cmd,
                                         stdout=log, stderr=subprocess.STDOUT)
                cores[child] = assigned
            active[child] = (cmd, dest, key, outputs, time.monotonic(), 0)
            print("start", dest, "jobs", len(active), flush=True)
        for child, (cmd, dest, key, outputs, start, peak) in list(active.items()):
            try:
                rss = int(Path(f"/proc/{child.pid}/statm").read_text().split()[1])*os.sysconf("SC_PAGE_SIZE")
                peak = max(peak, rss)
                active[child] = cmd, dest, key, outputs, start, peak
                reserve = max(reserve, int(peak*1.5))
            except (OSError, IndexError):
                pass
            rc = child.poll()
            if rc is None:
                continue
            del active[child]
            free.extend(cores.pop(child))
            if rc or not all(p.exists() and p.stat().st_size for p in outputs) or "Skipping target" in dest.with_suffix(".log").read_text():
                if rc == -9 and capacity > 1:
                    capacity -= 1
                    tasks.append((cmd, dest, key, outputs))
                    continue
                failed.append(str(dest))
                print("ERROR", dest, rc, flush=True)
                continue
            record = dict(key=key, seconds=round(time.monotonic()-start, 2), peak_bytes=peak,
                          hashes={p.name: sha(p) for p in outputs}, api_usd=0, api_vnd=0)
            tmp = dest.with_suffix(".tmp")
            tmp.write_text(json.dumps(record, indent=2))
            tmp.replace(dest)
            print("done", dest, record["seconds"], flush=True)
        time.sleep(.35)
    if failed:
        raise SystemExit(failed)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=["build", "still", "motion", "export"])
    parser.add_argument("--ids", nargs="+")
    parser.add_argument("--jobs", type=int, default=4)
    a = parser.parse_args()
    actors = json.loads((HERE/"CAST_REGISTRY.json").read_text())["actors"]
    ids = {x["cast_id"]:x["actor_id"] for x in actors}
    if a.jobs < 1 or set(a.ids or []) - ids.keys():
        parser.error("Invalid job count or cast ID")
    assets = Path(os.environ["STUDIO_ASSETS"]).resolve()
    work = Path(os.environ["CAST_WORK"]).resolve()
    src = Path(os.environ["MH_SYSASSETS"])
    py = os.environ["BPY"]
    specs = json.loads((HQ/"cast_hq.json").read_text())["actors"]
    flags = {k:v for k,v in os.environ.items() if k.startswith("HQ_")}
    flags["bpy"] = subprocess.check_output([py, "-c", "import bpy; print(bpy.app.version_string)"], text=True)
    paths = [p for root in (src, assets/"tex"/"rough_linen") for p in root.rglob("*") if p.is_file()]
    inputs = {str(p):sha(p) for p in sorted(paths)}
    tasks = []
    for cid in dict.fromkeys(a.ids or ids):
        aid = ids[cid]
        out = work / cid
        out.mkdir(parents=True, exist_ok=True)
        blend = assets/"actors"/(aid+".blend")
        scripts = ["mh_actor", "morph_math", "hair_strands", "facial_hair"]
        def digest(args):
            data = [specs[aid], flags, inputs, [sha(HQ/(n+".py")) for n in scripts], args]
            return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
        cmd = [py, str(HQ/"mh_actor.py"), aid]
        outputs = [blend]
        build_key = digest(cmd)
        if a.stage != "build":
            rec = out/"build.json"
            if not rec.exists() or not blend.exists():
                parser.error(f"Build required: {cid}")
            cached = json.loads(rec.read_text())
            if cached["key"] != build_key or cached["hashes"][blend.name] != sha(blend):
                parser.error(f"Stale build: {cid}")
            if not correction_current(cid, cached):
                parser.error(f"Run build and refit.py before rendering {cid}")
            scripts.extend(["hq_rig", "expressions"])
            if a.stage == "still":
                scripts.append("actor_sheet")
                shots = ["face_neutral", "face_viseme_aa", "body_day", "face_night_fear"]
                cmd = [py, str(HQ/"actor_sheet.py"), aid, "--out", str(out), "--shots", ",".join(shots),
                       "--samples", "3", "--res", "416x234"]
                outputs = [out/f"{aid}_{s}.png" for s in shots]
            elif a.stage == "export":
                scripts.extend(["motion_probe", "actions", "robe", "export_cast"])
                dest_dir = Path(os.environ["CAST_EXPORT"]).resolve()
                cmd = [py, str(HQ/"export_cast.py"), aid, str(out), str(dest_dir)]
                flags["metrics"] = sha(out/"metrics.json")
                flags["motion"] = sha(out/"motion.mp4")
                outputs = [dest_dir/(cid+".blend")]
            else:
                scripts.extend(["motion_probe", "actions","robe"])
                cmd = [py, str(HQ/"motion_probe.py"), aid, str(out)]
                outputs = [out/"motion.mp4", out/"metrics.json"]
            flags["blend"] = sha(blend)
        dest = out/(a.stage+".json")
        key = digest(cmd)
        for key_name in ("blend","metrics","motion"):
            flags.pop(key_name, None)
        if dest.exists():
            data = json.loads(dest.read_text())
            # A raw build may be resumed at refit. A changed correction must
            # start from the original unmodified mesh, never a prior refit.
            refit_ok = a.stage != "build" or "refit" not in data or correction_current(cid, data)
            if refit_ok and data["key"] == key and all(p.exists() and sha(p) == data["hashes"].get(p.name) for p in outputs):
                continue
        tasks.append((cmd, dest, key, outputs))
    queue(tasks, a.jobs)


if __name__ == "__main__":
    main()
