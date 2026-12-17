#!/usr/bin/env python3
"""Một lô 5 diễn viên: dựng (MakeHuman CC0) -> render ảnh nghiệm thu -> ghép -> Claude Vision chấm -> cập nhật registry.

    python3 studio/virtual/cast_library/run_batch.py 3              # lô 3 (= diễn viên thứ 11-15 trong registry)
    python3 studio/virtual/cast_library/run_batch.py 3 --no-vision  # chỉ dựng + render
    python3 studio/virtual/cast_library/run_batch.py --ids C02,D01  # chọn tay

Tài sản HQ ghi vào $STUDIO_ASSETS (mặc định /opt/studio_assets_v2: kho thư viện, KHÔNG đụng kho phim đang render).
Ảnh gốc (PNG) ở $CAST_WORK/<lô>/ (ngoài Git); ảnh ghép JPG nhỏ + qa.json vào cast_library/qa/batch_XX/ (vào Git).
Chạy SCHED_IDLE (chrt -i 0): chỉ dùng CPU rảnh, không giành CPU của render phim (nice không đủ do autogroup).
"""
import argparse
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import time
import warnings
warnings.filterwarnings("ignore", category=DeprecationWarning)

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
REG = HERE / "CAST_REGISTRY.json"
BPY = os.environ.get("BPY", "/opt/bpyenv/bin/python")
ASSETS = os.environ.get("STUDIO_ASSETS", "/opt/studio_assets_v2")
WORK = pathlib.Path(os.environ.get("CAST_WORK", "/opt/hqwork/cast"))
SHOTS = ["face_neutral", "face_fear", "face_viseme_aa", "face_night_fear", "face_34", "body_day", "body_side", "body_night"]
from qa_policy import CRITERIA, verdict
STILL_ONLY = {"chuyen_dong", "tuong_tac_dao_cu", "nhat_quan"}  # không chấm được từ ảnh tĩnh -> chưa PASS


def run(cmd, log):
    env = dict(os.environ, STUDIO_ASSETS=ASSETS)
    t = time.time()
    p = subprocess.run(["chrt", "-i", "0"] + cmd, cwd=ROOT, env=env, capture_output=True, text=True)
    log.write(p.stdout[-4000:] + p.stderr[-4000:])
    return p.returncode, time.time() - t, p.stdout


def contact(aid, src, dst):
    """Bảng nghiệm thu 1536x1464: 2x2 mặt 768x432; hàng dưới 4 ô dọc 338x600 (đầu 3/4, toàn thân ngày, nghiêng, đêm)."""
    from PIL import Image, ImageDraw
    FW, FH, BW, BH = 768, 432, 338, 600
    f = Image.new("RGB", (2 * FW, 2 * FH + BH), (0, 0, 0))
    d = ImageDraw.Draw(f)
    faces = [s for s in SHOTS if s.startswith("face") and s != "face_34"]; bodies = [s for s in SHOTS if s not in faces]
    x0 = (2 * FW - len(bodies) * BW) // 2
    for s in SHOTS:
        p = src / f"{aid}_{s}.png"
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB"); w, h = im.size
        if s in faces:
            i = faces.index(s); im = im.resize((FW, FH), Image.LANCZOS); x, y = (i % 2) * FW, (i // 2) * FH
        else:
            i = bodies.index(s); cw = int(h * 9 / 16)
            im = im.crop((w // 2 - cw // 2, 0, w // 2 + cw // 2, h)).resize((BW, BH), Image.LANCZOS)
            x, y = x0 + i * BW, 2 * FH
        f.paste(im, (x, y)); d.rectangle((x, y, x + 8 * len(s) + 8, y + 16), fill=(0, 0, 0)); d.text((x + 4, y + 2), s, fill=(255, 220, 120))
    f.save(dst, quality=88)


VISION_PROMPT = """Bạn là giám khảo casting phim kinh dị Việt Nam, chấm KHẮT KHE theo tiêu chuẩn phim điện ảnh (10 = người thật
quay phim chuyên nghiệp; 7 = đủ dùng làm diễn viên CG trong phim YouTube chất lượng cao; 5 = CG game cũ thấy rõ giả).
Mỗi ảnh là bảng nghiệm thu MỘT diễn viên 3D (render Blender Cycles CPU): 4 ô mặt (trung tính, sợ hãi, khẩu hình "a",
mặt đêm đèn dầu) và hàng dưới 4 ô dọc (đầu góc 3/4 để xem tóc; toàn thân ngày, nghiêng, đêm). Hồ sơ từng diễn viên theo thứ tự ảnh:
{profiles}
Chấm từng diễn viên theo 13 tiêu chí (số nguyên 1-10). Ba tiêu chí chuyen_dong, tuong_tac_dao_cu, nhat_quan KHÔNG thể chấm
từ ảnh tĩnh: ghi null. Đánh giá khớp hồ sơ (tuổi, giới, nghề, loại ma). Chỉ ra lỗi cụ thể nhìn thấy (xuyên vải, tay cứng,
da nhựa, tóc giả, sai tuổi...). Trả về DUY NHẤT JSON hợp lệ, không chữ nào khác:
{{"actors":[{{"cast_id":"...","scores":{{{crit}}},"defects":["..."],"fixes":["..."],"distinct_face":true}}],
"batch_notes":"...", "faces_too_similar":[["id1","id2"]]}}"""


def vision(batch_dir, actors, log):
    imgs = [batch_dir / f"{a['cast_id']}_sheet.jpg" for a in actors]
    profiles = "\n".join(f"{i + 1}. {a['cast_id']} {a['name']}: {a['sex']}, {a['age']} tuổi, {a['role']}, dáng {a['build']}"
                         for i, a in enumerate(actors))
    crit = ", ".join(f'"{c}":0' for c in CRITERIA)
    prompt = VISION_PROMPT.format(profiles=profiles, crit=crit)
    cmd = [sys.executable, str(ROOT / "tools/claude_api.py"), "-e", "medium", "--max-tokens", "6000",
           "--system", "Bạn chấm điểm hình ảnh trung thực, không khen xã giao. Chỉ xuất JSON."]
    for p in imgs:
        cmd += ["-i", str(p)]
    cmd.append(prompt)
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    log.write("\n[vision]\n" + p.stdout[-6000:] + p.stderr[-3000:])
    txt = p.stdout
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None, p.stderr[-500:]
    try:
        return json.loads(m.group(0)), None
    except json.JSONDecodeError as e:
        return None, f"JSON lỗi: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("batch", nargs="?", type=int)
    ap.add_argument("--ids", default="")
    api = ap.add_mutually_exclusive_group()
    api.add_argument("--no-vision", action="store_true", default=True)
    api.add_argument("--paid-vision", dest="no_vision", action="store_false", help="Chỉ sau khi chủ dự án duyệt chi phí")
    ap.add_argument("--samples", type=int, default=24)
    ap.add_argument("--res", default="960x540")
    ap.add_argument("--skip-build", action="store_true")
    a = ap.parse_args()
    reg = json.load(open(REG))
    if a.ids:
        want = a.ids.split(","); actors = [x for x in reg["actors"] if x["cast_id"] in want]; tag = "custom_" + "_".join(want)
    else:
        actors = reg["actors"][(a.batch - 1) * 5: a.batch * 5]; tag = f"batch_{a.batch:02d}"
    if not actors:
        ap.error("Cần diễn viên hợp lệ")
    tag += "_" + datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
    out = HERE / "qa" / tag; out.mkdir(parents=True, exist_ok=True)
    work = WORK / tag; work.mkdir(parents=True, exist_ok=True)
    log = open(work / "run.log", "a")
    now = lambda: datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M")
    ids = [x["actor_id"] for x in actors]
    print(f"[batch] {tag}: {[x['cast_id'] for x in actors]}")
    times = {}
    if not a.skip_build:
        rc, dt, so = run([BPY, "studio/virtual/hq/mh_actor.py"] + ids, log)
        built = set(re.findall(r"\[mh_actor\] (\S+):", so))
        for x in actors:
            if x["actor_id"] in built:
                x["status"] = "BUILT"; x["history"].append([now(), "BUILT"])
        print(f"[batch] dựng {len(built)}/{len(ids)} trong {dt:.0f}s")
    for x in actors:
        rc, dt, so = run([BPY, "studio/virtual/hq/actor_sheet.py", x["actor_id"], "--out", str(work), "--shots", ",".join(SHOTS),
                          "--samples", str(a.samples), "--res", a.res], log)
        n = so.count("[sheet]"); times[x["cast_id"]] = round(dt, 1)
        if n == len(SHOTS):
            x["status"] = "RENDERED"; x["history"].append([now(), "RENDERED"])
        # ảnh theo cast_id (actor_id cũ như MAI vẫn ra tên MAI_*.png)
        contact(x["actor_id"], work, out / f"{x['cast_id']}_sheet.jpg")
        print(f"[batch] {x['cast_id']} ({x['actor_id']}): {n}/{len(SHOTS)} ảnh, {dt:.0f}s")
    qa = {"batch": tag, "when": now(), "res": a.res, "samples": a.samples, "render_s": times,
          "assets": ASSETS, "registry_sha": hashlib.sha256(REG.read_bytes()).hexdigest()[:12]}
    if not a.no_vision and all(x["status"] == "RENDERED" for x in actors):
        res, err = vision(out, actors, log)
        qa["vision_error"] = err
        if res:
            qa["vision"] = res
            by = {r["cast_id"]: r for r in res.get("actors", [])}
            for x in actors:
                r = by.get(x["cast_id"])
                if not r:
                    continue
                grade, fails = verdict(r.get("scores") or {})
                st = "QA_FAILED" if grade == "FAIL" else "BLOCKED"
                x["qa"] = {"when": now(), "scores": r.get("scores"), "defects": r.get("defects"), "fixes": r.get("fixes"),
                           "fails": fails, "judge": "Claude Vision (claude_api.py, effort medium)",
                           "evidence": f"studio/virtual/cast_library/qa/{tag}/{x['cast_id']}_sheet.jpg"}
                x["status"] = st; x["history"].append([now(), st])
                print(f"[batch] {x['cast_id']}: {st} (thiếu: {', '.join(fails)})")
    (out / "qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=1))
    # ghi lại registry: đọc lại bản mới nhất, chỉ cập nhật trạng thái/QA/lịch sử của diễn viên trong lô
    # (build_registry có thể đã đổi spec trong lúc lô chạy — không ghi đè bằng bản cũ nạp lúc đầu)
    byid = {x["cast_id"]: x for x in actors}
    fresh = json.loads(REG.read_text())
    for x in fresh["actors"]:
        b = byid.get(x["cast_id"])
        if b and b["status"] in ("QA_FAILED", "BLOCKED") and b.get("qa", {}).get("evidence", "").endswith(f"/{tag}/{b['cast_id']}_sheet.jpg"):
            x["status"], x["qa"], x["history"] = b["status"], b.get("qa", {}), b.get("history", [])
    REG.write_text(json.dumps(fresh, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
