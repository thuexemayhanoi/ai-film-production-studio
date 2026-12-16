#!/usr/bin/env python3
"""Tải tài sản CC0 cho trình dựng HQ (Blender Cycles) vào STUDIO_ASSETS (ngoài Git).
Dùng: python3 studio/virtual/hq/fetch_assets.py [--hdri-cats] ; chạy lại an toàn (bỏ qua file đã có)."""
import json, os, sys, urllib.request, pathlib
HERE = pathlib.Path(__file__).resolve().parent
ROOT = pathlib.Path(os.environ.get("STUDIO_ASSETS", "/opt/studio_assets"))
MAN = json.load(open(HERE / "assets_manifest.json"))
UA = {"User-Agent": "studio-hq-fetch/1"}
def get(url, dst):
    dst = pathlib.Path(dst)
    if dst.exists() and dst.stat().st_size > 0: return dst
    dst.parent.mkdir(parents=True, exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(str(dst) + ".part", "wb") as f:
        f.write(r.read())
    os.replace(str(dst) + ".part", dst); return dst
def files(aid): return json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.polyhaven.com/files/{aid}", headers=UA), timeout=60))
def tex(aid, res="1k"):
    F = files(aid); out = {}
    for key, names in {"diff": ["Diffuse", "diff"], "nor": ["nor_gl"], "rough": ["Rough", "rough"], "ao": ["AO", "ao"], "disp": ["Displacement", "disp"]}.items():
        for n in names:
            if n in F and res in F[n]:
                fmt = "jpg" if "jpg" in F[n][res] else "png"
                out[key] = str(get(F[n][res][fmt]["url"], ROOT / "tex" / aid / f"{aid}_{key}_{res}.{fmt}")); break
    json.dump(out, open(ROOT / "tex" / aid / "maps.json", "w")); return out
def hdri(aid, res="1k"):
    F = files(aid); return str(get(F["hdri"][res]["hdr"]["url"], ROOT / "hdri" / f"{aid}_{res}.hdr"))
def model(aid, res="1k"):
    F = files(aid); g = F["gltf"][res]["gltf"]; base = ROOT / "models" / aid
    get(g["url"], base / pathlib.Path(g["url"]).name)
    for rel, inc in g.get("include", {}).items(): get(inc["url"], base / rel)
    return str(base)
if __name__ == "__main__":
    for k, aid in MAN["textures_1k"].items():
        if aid: print(k, aid, list(tex(aid).keys()))
    for k, aid in MAN["hdris_1k"].items():
        if aid: print("hdri", k, hdri(aid))
    for aid in MAN["models_1k"]:
        try: print("model", aid, model(aid))
        except Exception as e: print("model", aid, "LỖI", e)
