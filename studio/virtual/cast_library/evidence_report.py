"""Verify both kinds of evidence before review. Never infer artistic scores from a successful render."""
import argparse
import hashlib
import math
import json
import os
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
WORK = Path(os.environ["CAST_WORK"])
ROOT = HERE.parents[2]
STILLS = ["face_neutral", "face_viseme_aa", "face_night_fear", "body_day"]
SAMPLES = [1, 8, 11, 19, 22, 32, 46, 56, 60, 66]
EXPECTED = {"stand": 5, "walk": 12, "run": 8, "sit": 15, "touch": 11, "face": 16}


def get(p):
    return json.loads(p.read_text())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(folder, stage):
    record = get(folder/(stage+".json"))
    for name, sha in record["hashes"].items():
        path = (Path(os.environ["STUDIO_ASSETS"])/"actors" if stage == "build" else folder)/name
        if digest(path) != sha:
            raise ValueError(f"Invalid hash: {path}")
    return record


def row(actor):
    cid, aid = actor["cast_id"], actor["actor_id"]
    folder = WORK/cid
    records = {k:verify(folder,k) for k in ("build","still","motion")}
    film = folder/"motion.mp4"
    video = get(folder/"metrics.json")
    frames = video.pop("frames")
    if [(r["action"],r["frame"]) for r in frames] != [(k,i) for k,n in EXPECTED.items() for i in range(n)]:
        raise ValueError(f"Missing actions: {cid}")
    raw = subprocess.check_output(["ffmpeg","-loglevel","error","-xerror","-threads","1","-i",str(film),
        "-vf","scale=176:176","-f","rawvideo","-pix_fmt","rgb24","pipe:1"])
    size = 176*176*3
    if len(raw) != len(frames)*size:
        raise ValueError(f"Wrong length: {cid}")
    cp10 = get(folder/"metrics.json").get("frames",[])[40].get("switch_penetration_mm") is not None
    sheet = Image.new("RGB",(1744,272) if cp10 else (2416,240),(23,29,39))
    label = ImageDraw.Draw(sheet)
    for i,name in enumerate(STILLS):
        with Image.open(folder/(aid+"_"+name+".png")) as im:
            if im.size != ((256,256) if cp10 else (416,234)):
                raise ValueError(f"Unexpected still resolution: {cid}")
            if cp10:
                if i<3:
                    sheet.paste(im.convert('RGB').resize((176,176)), (176*i,45))
                else:
                    sheet.paste(im.convert('RGB').crop((64,0,192,256)), (528,12))
                label.text((176*i+4,13 if i<3 else 0),f"{cid} {name}",fill="#ffdda1")
            else:
                sheet.paste(im.convert("RGB").crop((96,5,320,229)),(224*i,16))
                label.text((224*i+5,1), f"{cid}  {name}", fill="#ffdda1")
    for i,n in enumerate(range(67) if cp10 else SAMPLES):
        frame = Image.frombytes("RGB",(176,176),raw[n*size:(n+1)*size])
        if cp10:
            sheet.paste(frame.resize((64,64)),(656+64*(i%17),8+64*(i//17)))
        else:
            x = 896+i*152
            sheet.paste(frame.crop((12,0,164,176)),(x,40))
            label.text((x+3,12), f"{frames[n]['action']}   #{n}",fill="white")
    for f in frames:
        values = [f["floor_mm"],f["ankle_step_mm"]]
        if f['action']=='touch':
            values.append(f["target_mm"])
            if cp10:
                values.append(f["switch_penetration_mm"])
        if "seat_mm" in f:
            values.append(f["seat_mm"])
        if not all(math.isfinite(v) for v in values):
            raise ValueError(f"Nonfinite metric: {cid}")
    mm = dict(floor_min=min(r["floor_mm"] for r in frames),
              ankle_max_step=max(r["ankle_step_mm"] for r in frames),
              seat_min=min((r["seat_mm"] for r in frames if "seat_mm" in r),default=None),
              touch_min=min(r["target_mm"] for r in frames if "target_mm" in r))
    flags = []
    if cp10:
        mm["switch_max"] = max(r["switch_penetration_mm"] for r in frames if r['action']=='touch')
        if mm["switch_max"]>3:
            flags.append("switch")
        label.text((5,233), "    ".join(f"{k} = {v} mm" for k,v in mm.items()), fill="#ffdda1")
        label.text((5,251)," | ".join(f"{k}: {v}" for k,v in EXPECTED.items()),fill="white")
    if mm["floor_min"] < -3:
        flags.append("floor")
    if mm["seat_min"] is None or not -3 <= mm["seat_min"] <= 10:
        flags.append("seat")
    if mm["ankle_max_step"] > 20:
        flags.append("ankle")
    if mm["touch_min"] > 10:
        flags.append("finger")
    return sheet, dict(cast_id=cid, actor_id=aid, mm=mm, flags=flags, video=video, frames=len(frames), stages=records)


def batch(n):
    actors = get(HERE/"CAST_REGISTRY.json")["actors"][(n-1)*5:n*5]
    cp10 = 'switch_penetration_mm' in get(WORK/actors[0]['cast_id']/'metrics.json')["frames"][40]
    directory = HERE/"qa"/("cp10" if cp10 else "cp09")
    directory.mkdir(exist_ok=True)
    sheet = Image.new("RGB",(1744,1360) if cp10 else (2416,1200))
    report = []
    for i,a in enumerate(actors):
        strip, entry = row(a)
        if strip.width!=sheet.width:
            raise ValueError("Mixed revisions")
        sheet.paste(strip,(0,strip.height*i))
        report.append(entry)
        print(entry["cast_id"], entry["mm"], entry["flags"])
    path = directory/f"batch_{n:02}.jpg"
    sheet.save(path, quality=91)
    data = dict(schema="studio.cast.evidence/1", sheet=str(path.relative_to(ROOT)), sha256=digest(path),
                samples=list(range(67)) if cp10 else SAMPLES, frames_per_action=EXPECTED, actors=report)
    path.with_suffix(".json").write_text(json.dumps(data,indent=1,ensure_ascii=False)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("batches", nargs="+", type=int, choices=range(1,11))
    for number in parser.parse_args().batches:
        batch(number)
