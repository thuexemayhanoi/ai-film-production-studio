#!/usr/bin/env python3
"""Kiểm tra rối nhân vật trước khi dựng: lắp mỗi nhân vật ở 4 tư thế (đứng, nói + quay đầu, chỉ tay + bước,
giơ tay), ghép thành tờ, nhờ Claude Vision chỉ ra nhân vật hỏng (đầu rời cổ, tay rời vai, mặt lệch...).
Nhân vật hỏng được vẽ lại một lần bằng art.py --only ... --redo. Bắt lỗi ở đây rẻ hơn dựng lại cả phim.

  python3 studio/longfilm/artqa.py HOR-027 [--no-redo]
Ghi art/artqa.json.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import render  # noqa: E402
from write import FILMS, ROOT, parse_json  # noqa: E402

FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
POSES = {
    "stand": {},
    "talk": {"head": 10, "jaw": 1.0, "arm_near": -6},
    "point": {"arm_near": 62, "arm_far": -14, "leg_far": 18, "leg_near": -18},
    "raise": {"arm_near": 75, "arm_far": 68, "head": 8},
}


def light_film(fid: str):
    f = render.Film.__new__(render.Film)
    f.fd = FILMS / fid
    f.sp = json.loads((f.fd / "screenplay.json").read_text(encoding="utf-8"))
    f.chars = {c["id"]: c for c in f.sp["characters"]}
    f.hscale = {cid: render.char_height(c) for cid, c in f.chars.items()}
    f.rigs = {}
    for cid in f.chars:
        p = f.fd / "art/chars" / cid / "rig.json"
        if p.exists():
            f.rigs[cid] = json.loads(p.read_text())
    f._grain = f._vig = None
    return f


def pose_dict(over: dict, ghost: bool, aura: bool) -> dict:
    ang = {p: 0.0 for p in ("arm_far", "arm_near", "leg_far", "leg_near", "head")}
    for k, v in over.items():
        if k in ang:
            ang[k] = float(v)
    return {"x": 0, "y_off": 0, "facing": 1, "ang": ang, "jaw": float(over.get("jaw", 0.0)), "blink": 0.0,
            "alpha": 1.0, "rot": 0.0, "visible": True, "ghost": ghost, "aura": aura, "legsq": 1.0}


def sheet(fid: str) -> tuple[Path, list[str]]:
    film = light_film(fid)
    ids = [c for c in film.chars if c in film.rigs]
    cw, ch = 420, 420
    im = Image.new("RGB", (cw * len(POSES), ch * len(ids)), (58, 58, 66))
    d = ImageDraw.Draw(im)
    font = ImageFont.truetype(FONT, 20)
    for r, cid in enumerate(ids):
        rig = film.rigs[cid]
        k = 360 / (rig["full_bbox"][3] - rig["full_bbox"][1])
        c = film.chars[cid]
        for j, (name, over) in enumerate(POSES.items()):
            got = render.draw_char(film, cid, pose_dict(over, c.get("kind") == "ghost", c.get("kind") == "deity"),
                                   k, (1.0, 1.0, 1.0))
            if not got:
                continue
            spr, foot = got
            x0, y0 = j * cw + cw // 2 - int(foot[0]), r * ch + 400 - int(foot[1])
            im.paste(spr, (x0, y0), spr)
        d.text((8, r * ch + 6), cid, fill=(255, 230, 120), font=font)
    out = film.fd / "art" / "artqa_sheet.jpg"
    im.save(out, quality=88)
    return out, ids


def ask(sheet_path: Path, ids: list[str], out: Path) -> dict:
    sysm = "You are a strict rigging QA reviewer for 2D cut-out puppets. Reply JSON only."
    prompt = ("Each row is one cut-out puppet (its ID is written top-left) shown in 4 poses: standing, talking with "
              "the jaw open and the head turned, pointing while stepping, both arms raised. Flag puppets with defects "
              "a viewer would notice in a film: head floating above the neck or a gap between head and torso; an "
              "arm detached or offset from the shoulder/sleeve; a jaw/mouth piece that leaves a hole, sits off the "
              "face or shows a hard seam across the face; stray lines, straps or strokes crossing the face; facial "
              "features scrambled, smeared or misplaced (eyes, nose, mustache in the wrong place); a malformed or "
              "bald-looking skull where hair should be; legs detached from the hips; parts stacked in the wrong order. "
              "Do NOT flag: small or simple hands, flat graphic style, stiffness, costume design choices, ghost "
              "translucency. IDs: " + ", ".join(ids) + ". JSON: {\"bad\":[{\"id\":\"...\",\"problem\":\"...\"}]} "
              "(empty list if all are fine).")
    cmd = [sys.executable, str(ROOT / "tools/claude_api.py"), "-e", "low", "--max-tokens", "1500", "--system", sysm,
           "-i", str(sheet_path), "-o", str(out), prompt]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT)
    if p.returncode != 0:
        return {"bad": [], "error": p.stderr[-300:]}
    try:
        js = parse_json(out.read_text(encoding="utf-8"))
        js["bad"] = [b for b in js.get("bad", []) if b.get("id") in ids]
        return js
    except Exception as e:  # noqa: BLE001
        return {"bad": [], "error": str(e)}


def main():
    fid = sys.argv[1]
    redo = "--no-redo" not in sys.argv
    fd = FILMS / fid
    sp, ids = sheet(fid)
    res = ask(sp, ids, fd / "art" / "artqa.raw.txt")
    report = {"round1": res}
    bad = [b["id"] for b in res.get("bad", [])]
    if bad and redo:
        notes = {b["id"]: b.get("problem", "") for b in res.get("bad", [])}
        (fd / "art" / "redo_notes.json").write_text(json.dumps(notes, ensure_ascii=False, indent=1), encoding="utf-8")
        r = subprocess.run([sys.executable, str(Path(__file__).parent / "art.py"), fid, "--only", *bad, "--redo",
                            "--jobs", "3"], cwd=ROOT)
        report["redrawn"] = bad
        report["redraw_rc"] = r.returncode
        sp, ids = sheet(fid)   # tờ mới để lưu hồ sơ; không vẽ lại lần hai
    (fd / "art" / "artqa.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
