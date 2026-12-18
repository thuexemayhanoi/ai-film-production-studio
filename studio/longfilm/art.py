#!/usr/bin/env python3
"""Bước 2 · Mỹ thuật: Claude vẽ nhân vật thành rối cắt khớp (SVG) và phông nền nhiều lớp (SVG), rồi rasterize.

  python3 studio/longfilm/art.py HOR-003 [--only ID ...] [--redo]

Đầu ra private/films/<ID>/art/:
  chars/<CID>.svg, chars/<CID>/<part>.png + rig.json (pivot, bbox theo px ở thang RIG_SCALE)
  locs/<LID>.svg,  locs/<LID>/<layer>.png (2304×1296) + floor.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS, ROOT, call_claude  # noqa: E402

SVG_NS = "http://www.w3.org/2000/svg"
ALLOWED = {"svg", "g", "path", "circle", "ellipse", "polygon", "polyline", "line", "rect", "defs",
           "linearGradient", "radialGradient", "stop"}
ALLOWED_ATTR = {"d", "cx", "cy", "r", "rx", "ry", "x", "y", "x1", "y1", "x2", "y2", "width", "height", "points",
                "fill", "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "fill-opacity",
                "stroke-opacity", "transform", "id", "offset", "stop-color", "stop-opacity", "gradientUnits",
                "fx", "fy", "viewBox", "xmlns", "fill-rule", "stroke-dasharray", "gradientTransform", "data-pivot"}
PARTS = ["arm_far", "leg_far", "leg_near", "body", "head", "jaw", "eyes_shut", "arm_near"]
RIG_SCALE = 2.4          # px trên 1 đơn vị viewBox nhân vật (1000 → 2400 px): đủ nét cho cận cảnh
BG_W, BG_H = 2304, 1296  # 1,2 × 1080p: dư để máy quay trôi/zoom
LAYERS = ["sky", "far", "mid", "near"]

STYLE = ("Dark 2D animation style for an adult horror film: graphic-novel / dark anime cel shading, flat fills in "
         "3-4 value steps per material, strong dark contour lines (stroke #0b0a0c, width 3-6, round joins), deep "
         "cold shadows, a warm or eerie rim light on the edge facing the light source, desaturated palette with "
         "one accent colour. Realistic adult proportions (head about 1/7.5 of height), expressive but not cute, "
         "not chibi, no gore.")

CHAR_SYSTEM = f"""You are a lead character designer and cut-out animation rigger. You draw with SVG.
Draw ONE character as an animation PUPPET whose separate parts a program rotates around their joints.
{STYLE}
Hard rules:
- Output only one <svg> element. viewBox="0 0 1000 1000", no width/height, TRANSPARENT background, no ground,
  no scenery, no text.
- Full body, three-quarter view FACING RIGHT, standing, feet on the line y=960, centered at x=500, about 820-880
  units tall (taller for giants/deities). Neutral rest pose: arms hanging slightly away from the body, legs straight.
- Top-level groups ONLY, in this exact back-to-front order:
  arm_far, leg_far, leg_near, body, head, jaw, eyes_shut, arm_near.
  arm_far/leg_far are the far-side limbs (a bit darker). body = torso, hips and the upper part of long robes
  (long robes/skirts: put the robe in body and make legs mostly feet + lower robe edge).
  head = skull, hair, hat, ears, eyes, eyebrows, nose, UPPER lip. jaw = chin, lower lip, lower teeth area, beard
  below the mouth line; at rest the mouth is closed. eyes_shut = closed eyelids exactly covering the open eyes
  (shown only when blinking). Ghost/faceless beings still need all groups (jaw and eyes_shut may be tiny).
- Every top-level group is <g id="PART" data-pivot="X Y">: the joint in viewBox units (shoulder for arms, hip for
  legs, neck base for head, the jaw hinge below the ear for jaw, centre of the eyes for eyes_shut, centre of mass for
  body). No transform attribute on top-level groups.
- NECK: draw the neck (and collar) inside the body group, rising up to the jaw line; the head's lower edge overlaps
  the top of the neck by at least 25 units. Never a thin stick neck, never a gap between head and torso.
- Joints survive rotation of +-30 degrees: each limb/head extends 30-45 units past its pivot INTO the body with a
  rounded end, and the body has filled area around each joint, so no gap opens.
- Allowed elements: g, path, circle, ellipse, polygon, polyline, line, rect, defs, linearGradient, radialGradient,
  stop. No filter, mask, clipPath, pattern, text, image, use, style, script.
- Clean, confident shapes, readable silhouette, about 60-140 shapes, under 22000 characters."""

LOC_SYSTEM = f"""You are a background painter for a dark 2D animated horror film. You paint with SVG.
Paint ONE location as a 16:9 background split into parallax layers.
{STYLE}
Hard rules:
- Output only one <svg> element. viewBox="0 0 1920 1080", no width/height, no text: scrolls, signs, banners and tablets carry only abstract blank shapes or simple stripes, never letters, glyphs or calligraphy.
- Exactly four top-level groups in this order: <g id="sky"> (opaque, fills the whole canvas: sky or far wall / ceiling),
  <g id="far"> (distant silhouettes), <g id="mid"> (the main set: buildings, trees, furniture, floor),
  <g id="near"> (a few foreground framing elements ONLY near the left/right edges (x<330 or x>1590) or the very
  bottom, partly transparent space everywhere else).
- Actors will be composited standing with feet at y≈990 anywhere between x=460 and x=1460: keep that area readable
  (floor/ground visible from y=860 to 1080, no big objects in front of x 460..1460 above the floor, the wall/scene
  behind them less detailed and darker than the edges). Perspective with eye level around y=560.
- Light comes from the light source named in the brief; render atmosphere with large low-opacity shapes (mist bands,
  light shafts, glow halos using radialGradient). Night scenes stay dark but readable (sky not pure black).
- Allowed elements: g, path, circle, ellipse, polygon, polyline, line, rect, defs, linearGradient, radialGradient,
  stop. No filter, mask, clipPath, pattern, text, image, use, style, script.
- Rich but efficient: about 120-260 shapes, under 30000 characters."""


def clean_svg(svg: str, viewbox: str) -> str:
    m = re.search(r"<svg[\s\S]*</svg>", svg)
    if not m and "<svg" in svg:
        body = svg[svg.index("<svg"):]
        body = body[:max(body.rfind("/>") + 2, body.rfind("</g>") + 4, body.rfind("</defs>") + 7)]
        opened = len(re.findall(r"<g[\s>]", body)) - body.count("</g>")
        if body.count("<defs") > body.count("</defs>"):
            body += "</defs>"
        body += "</g>" * max(0, opened) + "</svg>"
        m = re.search(r"<svg[\s\S]*</svg>", body)
    if not m:
        raise ValueError("không có SVG")
    ET.register_namespace("", SVG_NS)
    root = ET.fromstring(m.group(0))
    tag = lambda e: e.tag.split("}")[-1]

    def walk(e):
        for c in list(e):
            if tag(c) not in ALLOWED:
                e.remove(c)
                continue
            for k in list(c.attrib):
                kk = k.split("}")[-1]
                if kk not in ALLOWED_ATTR or ("url(" in c.attrib[k] and not c.attrib[k].strip().startswith("url(#")):
                    del c.attrib[k]
            walk(c)
    for k in list(root.attrib):
        if k.split("}")[-1] not in ALLOWED_ATTR:
            del root.attrib[k]
    root.set("viewBox", viewbox)
    root.attrib.pop("width", None)
    root.attrib.pop("height", None)
    walk(root)
    return ET.tostring(root, encoding="unicode")


def unwrap_parts(root):
    """Nhóm bọc ngoài không id (vd <g stroke=...>) chứa các bộ phận → đưa bộ phận lên gốc, kế thừa thuộc tính."""
    changed = True
    while changed:
        changed = False
        for i, c in enumerate(list(root)):
            if c.tag.split("}")[-1] != "g" or c.get("id"):
                continue
            if not any(d.get("id") in PARTS for d in c.iter() if d is not c):
                continue
            root.remove(c)
            for j, ch in enumerate(list(c)):
                for k, v in c.attrib.items():
                    ch.attrib.setdefault(k, v)
                root.insert(i + j, ch)
            changed = True
            break
    return root


def top_groups(svg: str):
    root = unwrap_parts(ET.fromstring(svg))
    out = {}
    for c in root:
        if c.tag.split("}")[-1] == "g" and c.get("id"):
            out[c.get("id")] = c
    return root, out


def raster_only(svg: str, keep: str, width: int, height: int) -> Image.Image:
    root, groups = top_groups(svg)
    for gid, g in groups.items():
        if gid != keep:
            root.remove(g)
    png = cairosvg.svg2png(bytestring=ET.tostring(root), output_width=width, output_height=height)
    import io
    return Image.open(io.BytesIO(png)).convert("RGBA")


def build_char_sprites(svg: str, outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    _, groups = top_groups(svg)
    W = int(1000 * RIG_SCALE)
    rig = {"scale": RIG_SCALE, "size": W, "parts": {}}
    for p in PARTS:
        if p not in groups:
            continue
        pv = (groups[p].get("data-pivot") or "500 500").replace(",", " ").split()
        try:
            px, py = float(pv[0]), float(pv[1])
        except (ValueError, IndexError):
            px, py = 500.0, 500.0
        im = raster_only(svg, p, W, W)
        bb = im.getbbox()
        if not bb:
            continue
        crop = im.crop(bb)
        crop.save(outdir / f"{p}.png")
        rig["parts"][p] = {"bbox": list(bb), "pivot": [px * RIG_SCALE, py * RIG_SCALE]}
    full = cairosvg.svg2png(bytestring=svg.encode(), output_width=W, output_height=W)
    import io
    im = Image.open(io.BytesIO(full)).convert("RGBA")
    # bỏ nhóm eyes_shut khỏi ảnh tổng
    if "eyes_shut" in groups:
        root, gs = top_groups(svg)
        root.remove(gs["eyes_shut"])
        im = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=ET.tostring(root), output_width=W, output_height=W))).convert("RGBA")
    bb = im.getbbox() or (0, 0, W, W)
    rig["full_bbox"] = list(bb)
    im.resize((W // 4, W // 4)).save(outdir / "_preview.png")
    (outdir / "rig.json").write_text(json.dumps(rig, indent=1))
    return rig


def build_loc_layers(svg: str, outdir: Path) -> dict:
    outdir.mkdir(parents=True, exist_ok=True)
    _, groups = top_groups(svg)
    info = {"size": [BG_W, BG_H], "layers": []}
    for L in LAYERS:
        if L not in groups:
            continue
        im = raster_only(svg, L, BG_W, BG_H)
        if L == "sky":  # bảo đảm nền kín
            base = Image.new("RGBA", im.size, (14, 14, 20, 255))
            base.alpha_composite(im)
            im = base
        im.save(outdir / f"{L}.png")
        info["layers"].append(L)
    import io
    full = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode(), output_width=960, output_height=540)))
    full.convert("RGB").save(outdir / "_preview.jpg", quality=85)
    (outdir / "layers.json").write_text(json.dumps(info))
    return info


def char_prompt(sp: dict, c: dict) -> str:
    return (f"Film: {sp['title']} (dark folk horror). Character: {c['name']} — {c.get('role','')}; "
            f"{'male' if c.get('sex') == 'M' else 'female'}, about {c.get('age', 30)} years old, kind: {c.get('kind','human')}.\n"
            f"Look: {c.get('look','')}\n"
            + ("Ghost: pale desaturated skin, hollow dark eyes, hair partly over the face, clothing hem fading into "
               "wisps (the program adds transparency and glow).\n" if c.get("kind") == "ghost" else "")
            + ("Demon/creature: inhuman but readable anatomy, keep the six groups and jaw for speech.\n"
               if c.get("kind") in ("demon", "creature") else "")
            + "Draw the puppet now.")


def loc_prompt(sp: dict, l: dict) -> str:
    return (f"Film: {sp['title']} (dark folk horror). Location: {l['name']}.\nLook: {l.get('look','')}\n"
            f"Time: {l.get('time','night')}; weather: {l.get('weather','none')}; main light source: {l.get('light','moon')}.\n"
            "Paint the background now.")


def job(kind: str, sp: dict, item: dict, d: Path, redo: bool) -> tuple[str, str]:
    if kind == "char":
        svg_p = d / "chars" / f"{item['id']}.svg"
        sysmsg, prompt, vb, maxt = CHAR_SYSTEM, char_prompt(sp, item), "0 0 1000 1000", 16000
    else:
        svg_p = d / "locs" / f"{item['id']}.svg"
        sysmsg, prompt, vb, maxt = LOC_SYSTEM, loc_prompt(sp, item), "0 0 1920 1080", 20000
    svg_p.parent.mkdir(parents=True, exist_ok=True)
    if redo or not svg_p.exists():
        notes = d / "redo_notes.json"
        note = json.loads(notes.read_text(encoding="utf-8")).get(item["id"]) if (redo and notes.exists()) else None
        if note:
            prompt += ("\nThe previous drawing of this character had this defect, which must not happen again: "
                       + note + "\nRe-check every joint: the head overlaps the neck, sleeves overlap the shoulders, "
                       "the jaw piece covers its own mouth area exactly, and no stray strokes cross the face.")
        raw = call_claude(prompt, svg_p.with_suffix(".raw.txt"), sysmsg, max_tokens=maxt, effort="low", no_cache=redo)
        svg_p.write_text(clean_svg(raw, vb), encoding="utf-8")
    svg = svg_p.read_text(encoding="utf-8")
    if kind == "char":
        rig = build_char_sprites(svg, svg_p.with_suffix(""))
        miss = [p for p in PARTS if p not in rig["parts"]]
        return item["id"], f"char ok, thiếu {miss}" if miss else "char ok"
    info = build_loc_layers(svg, svg_p.with_suffix(""))
    return item["id"], f"loc ok {info['layers']}"


def contact(d: Path, sp: dict):
    """Bảng xem nhanh toàn bộ mỹ thuật (để Vision chấm và để người xem)."""
    tiles = []
    for c in sp["characters"]:
        p = d / "chars" / c["id"] / "_preview.png"
        if p.exists():
            im = Image.new("RGB", (600, 600), (60, 60, 66))
            pr = Image.open(p).convert("RGBA")
            im.paste(pr, (0, 0), pr)
            tiles.append(im)
    for l in sp["locations"]:
        p = d / "locs" / l["id"] / "_preview.jpg"
        if p.exists():
            tiles.append(Image.open(p).convert("RGB").resize((1067, 600)))
    if not tiles:
        return None
    W = 2200
    rows, x, y, h, sheet_parts = [], 0, 0, 600, []
    for t in tiles:
        if x + t.width > W:
            x, y = 0, y + h
        sheet_parts.append((t, x, y))
        x += t.width
    sheet = Image.new("RGB", (W, y + h), (20, 20, 24))
    for t, xx, yy in sheet_parts:
        sheet.paste(t, (xx, yy))
    out = d / "art_contact.jpg"
    sheet.save(out, quality=85)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fid")
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--redo", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    fd = FILMS / a.fid
    sp = json.loads((fd / "screenplay.json").read_text(encoding="utf-8"))
    d = fd / "art"
    todo = [("char", c) for c in sp["characters"]] + [("loc", l) for l in sp["locations"]]
    if a.only:
        todo = [t for t in todo if t[1]["id"] in a.only]
    res = {}
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        futs = {ex.submit(job, k, sp, it, d, a.redo): it["id"] for k, it in todo}
        for f in cf.as_completed(futs):
            try:
                i, msg = f.result()
            except Exception as e:  # noqa: BLE001
                i, msg = futs[f], f"LỖI {e}"
            res[i] = msg
            print(i, msg, flush=True)
    c = contact(d, sp)
    print(json.dumps({"results": res, "contact": str(c) if c else None}, ensure_ascii=False))


if __name__ == "__main__":
    main()
