"""YouTube Thumbnail Agent: chọn khung sắc nét/có mặt người từ chính video, render 2–3 phương án,
kiểm kích thước, dung lượng, độ dài chữ và cặp tiêu đề + chữ thumbnail (title.py).

Không sinh ảnh AI, không dùng ảnh ngoài. Chữ tiếng Việt dùng Inter (OFL) vì Poppins thiếu dấu.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

from ..common import POLICY_FACTS, nfc, read_json, run_tool, write_json

VI_FONT_ENV = {"YT_THUMB_FONT": "Inter.ttf", "YT_THUMB_FONT_WEIGHT": "Black"}


def text_options(job) -> list[dict]:
    sp = job.spec
    texts = sp.get("thumbnail_texts") or ([sp["thumbnail_text"]] if sp.get("thumbnail_text") else [])
    return [{"text": nfc(t), "highlight": (sp.get("thumbnail_highlight") or "").strip() or None} for t in texts]


def run(job) -> dict:
    vp = job.path("video")
    if not vp or not vp.exists():
        return {"status": "FAIL", "errors": ["Thiếu video để lấy khung"]}
    out = job.out("thumbnail")
    out.mkdir(parents=True, exist_ok=True)
    fr = run_tool("pack", "frames", str(vp), "--out", str(out), "--count", "6", parse_json=False, timeout=900)
    frames = (read_json(out / "frames.json") or {}).get("frames", [])
    if not frames:
        return {"status": "FAIL", "errors": ["Không trích được khung", fr.get("stderr", "")[-400:]]}
    frames = sorted(frames, key=lambda f: -f.get("score", 0))
    texts = text_options(job)
    is_short = job.spec.get("format") == "short"
    title = (job.result("seo").get("title") or job.spec.get("title") or job.spec.get("topic", ""))
    opts = []
    for i, f in enumerate(frames[:3]):
        o = {"name": "abc"[i], "frame": f["t"], "zoom": 1.08}
        if i < len(texts) and texts[i]["text"]:
            o.update({"text": texts[i]["text"], "layout": "side", "side": "left" if i % 2 == 0 else "right"})
            if texts[i]["highlight"]:
                o["highlight"] = texts[i]["highlight"]
        elif texts and i == 0:
            o.update({"text": texts[0]["text"], "layout": "side"})
        else:
            o["layout"] = "none"
        opts.append(o)
    spec = {"video": str(vp), "title": title, "channel": job.channel["name"], "accent": job.channel.get("accent", "#FFD43B"),
            "options": opts}
    if is_short:
        spec["vertical"] = True
    spec_path = write_json(out / "thumbs.json", spec)
    env = VI_FONT_ENV if job.spec.get("language", job.channel["language"]) == "vi" else {}
    r = run_tool("thumbnail", str(spec_path), "--out", str(out), env=env, parse_json=False, timeout=900)
    errs, warns, made = [], [], []
    lim = POLICY_FACTS["limits"]
    for o in opts:
        p = out / f"thumb-{o['name']}.jpg"
        if not p.exists():
            errs.append(f"Không render được thumb-{o['name']}: {r.get('stderr', '')[-300:]}")
            continue
        with Image.open(p) as im:
            w, h = im.size
        size = p.stat().st_size
        item = {"file": str(p.relative_to(job.dir)), "w": w, "h": h, "bytes": size, "text": o.get("text")}
        if size > lim["thumb_max_bytes"]:
            errs.append(f"{p.name} {size/1e6:.2f} MB > 2 MB")
        ratio = w / h
        if not is_short and abs(ratio - 16 / 9) > 0.02:
            errs.append(f"{p.name} tỉ lệ {w}x{h} không phải 16:9")
        if not is_short and w < 1280:
            warns.append(f"{p.name} rộng {w}px < 1280px")
        if o.get("text") and len(o["text"].split()) > 5:
            warns.append(f"{p.name}: chữ {len(o['text'].split())} từ; trên điện thoại nên ≤ 4–5 từ")
        if o.get("text"):
            tc = run_tool("title", "--title", title, "--thumb", o["text"], "--json")
            item["title_thumb_check"] = tc.get("data")
        made.append(item)
    tj = read_json(out / "thumbnails.json") or {}
    for w_ in tj.get("warnings", []) if isinstance(tj, dict) else []:
        warns.append(str(w_))
    if not texts:
        warns.append("Chưa có thumbnail_text: chỉ render phương án ảnh không chữ")
    return {"status": "FAIL" if errs else ("WARN" if warns else "PASS"), "errors": errs, "warnings": warns,
            "options": made, "preview": str((out / "preview.png").relative_to(job.dir)) if (out / "preview.png").exists() else None,
            "pick_rule": "Chủ kênh chọn 1; A/B test bằng 'Test & Compare' trong YouTube Studio"}
