"""Verify the current reviews and package offline, excluding raw sources, credentials and logs."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from zipfile import ZipFile, ZIP_STORED

from openpyxl import load_workbook
from evidence_report import HERE, ROOT, WORK, digest, get, verify
from qa_policy import verdict


def make_reel(out, clips):
    with tempfile.TemporaryDirectory() as temp:
        listing = Path(temp)/"cast.ffconcat"
        chapters = Path(temp)/"cast.ffmetadata"
        lines = [";FFMETADATA1"]
        files = ["ffconcat version 1.0"]
        for i,(actor, path) in enumerate(clips):
            files.append("file '"+str(path.resolve()).replace("'","'\\''")+"'")
            lines.extend(["[CHAPTER]","TIMEBASE=1/10",f"START={67*i}",f"END={67*(i+1)}",
                          "title="+actor["cast_id"]+" - "+actor["actor_id"]])
        listing.write_text("\n".join(files)+"\n")
        chapters.write_text("\n".join(lines)+"\n")
        subprocess.run(["ffmpeg","-loglevel","error","-xerror","-y","-safe","0","-i",listing,
                        "-i",chapters,"-map","0:v","-map_chapters","1","-c:v","copy",
                        "-movflags","+faststart",out],check=True)
    probe = json.loads(subprocess.check_output(["ffprobe","-v","error","-count_frames","-select_streams","v",
        "-show_entries","stream=nb_read_frames,duration:chapter=id","-of","json",out]))
    v = probe["streams"][0]
    if int(v["nb_read_frames"])!=67*len(clips) or len(probe["chapters"])!=len(clips) or abs(float(v["duration"])-6.7*len(clips))>.01:
        raise ValueError("Reel mismatch")
    print("reel",v,len(probe["chapters"]),"chapters")


def package(dest):
    dest.mkdir(exist_ok=True,parents=True)
    registry = HERE/"CAST_REGISTRY.json"
    matrix = HERE/"CAST_MASTER_MATRIX.xlsx"
    actors = get(registry)["actors"]
    wb = load_workbook(matrix, read_only=True)
    rows = list(wb["CP10"].values)[1:]
    wb.close()
    if len(actors)!=50 or len(set(a["actor_id"] for a in actors))!=50 or len(set(a["cast_id"] for a in actors))!=50:
        raise ValueError("Wrong cast")
    qa, blends, clips, manifest = {}, {}, [], []
    for actor,cells in zip(actors,rows,strict=True):
        cid, aid, review = actor["cast_id"], actor["actor_id"], actor["qa"]
        folder = WORK/cid
        sheet = ROOT/review["evidence"]
        report = sheet.with_suffix(".json")
        group = get(report)
        rec = next(x for x in group["actors"] if x["cast_id"]==cid)
        grade = verdict(review["scores"],review)[0]
        if (digest(sheet)!=group["sha256"] or rec["actor_id"]!=aid or rec["frames"]!=67
                or cells[:3]!=(cid,aid,grade) or cells[14]!=review["video_sha256"]
                or review["video_sha256"]!=rec["stages"]["motion"]["hashes"]["motion.mp4"]):
            raise ValueError(f"Review mismatch {cid}")
        for stage in ("build","still","motion"):
            if verify(folder, stage)!=rec["stages"][stage]:
                raise ValueError(f"Stale {stage} for {cid}")
        for stage in ("still","motion"):
            for name in rec["stages"][stage]["hashes"]:
                qa[f"{cid}/{name}"] = folder/name
        if (review.get("revision")!="CP10" or review["sheet_sha256"]!=group["sha256"]
                or not review["motion_reviewed"] or group["samples"]!=list(range(67))):
            raise ValueError(f"Incomplete CP10 review {cid}")
        notes=report.with_name(report.name.replace("batch_", "notes_"))
        record=get(notes)
        if (record["reviewed_sha256"]!=group["sha256"] or record["actors"][cid]["scores"]!=review["scores"]
                or review["blockers"]!=rec["flags"] or grade!=review["grade"]):
            raise ValueError(f"Stale CP10 grade {cid}")
        qa[notes.name]=notes
        qa[sheet.name] = sheet
        qa[report.name] = report
        clips.append((actor,folder/"motion.mp4"))
        path = Path(os.environ["CAST_EXPORT"])/(cid+".blend")
        export = get(folder/"export.json")
        match = re.search(r"\[export\] "+cid+r" 67 frames ([.0-9]+) mm max drift",(folder/"export.log").read_text())
        if not match or digest(path)!=export["hashes"][path.name] or float(match[1])>.1:
            raise ValueError(f"Bad export {cid}")
        if "cycles" in review:
            item = review["cycles"]
            film, still = folder/"cycles.mp4", ROOT/item["sheet"]
            if (digest(film) != item["sha256"] or digest(still) != item["sheet_sha256"]
                    or item["blend_sha256"] != export["hashes"][path.name]):
                raise ValueError(f"Stale Cycles evidence {cid}")
            qa[f"{cid}/cycles.mp4"] = film
            qa[still.name] = still
        blends[path.name] = path
        manifest.append(dict(cast_id=cid,actor_id=aid,grade=grade,mp4=review["video_sha256"],
                             blend=export["hashes"][path.name],max_drift_mm=float(match[1]),seconds=export["seconds"]))
    manifest_file = dest/"CP10-manifest.json"
    manifest_file.write_text(json.dumps(manifest,indent=2)+"\n")
    for filelist,name in [(qa,"CP10-QA.zip"),(blends,"CP10-Blender.zip")]:
        out = dest/name
        with ZipFile(out,"w",compression=ZIP_STORED) as z:
            for arc,path in filelist.items():
                z.write(path,arc)
            for p in (registry,matrix,manifest_file,HERE/"CP10.md"):
                z.write(p,p.name)
        with ZipFile(out) as z:
            if z.testzip() is not None:
                raise ValueError("Invalid archive")
        print(out,out.stat().st_size)
    make_reel(dest/"CP10-motion.mp4",clips)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination",type=Path)
    package(parser.parse_args().destination)
