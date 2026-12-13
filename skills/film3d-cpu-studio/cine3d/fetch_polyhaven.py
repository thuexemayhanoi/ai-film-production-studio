"""Download Poly Haven (CC0) models, textures and HDRIs into ~/.cine3d/assets/polyhaven (never into git).

usage: python3 fetch_polyhaven.py assets.json
assets.json: {"models": {"id": "1k"}, "textures": {"id": "2k"}, "hdris": {"id": "2k"}}
Models are fetched in Poly Haven's own .blend format (Cycles materials kept), textures as JPG/EXR maps.
Writes a manifest with the CC0 source page of every asset.
"""
import hashlib, json, os, sys, urllib.request

ROOT = os.path.expanduser("~/.cine3d/assets/polyhaven")
API = "https://api.polyhaven.com/files/"
UA = {"User-Agent": "cine3d-asset-fetch/1.0"}


def get(url, dest, md5=None):
    if os.path.exists(dest) and (md5 is None or hashlib.md5(open(dest, "rb").read()).hexdigest() == md5):
        return False
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r, open(dest + ".part", "wb") as f:
        f.write(r.read())
    os.replace(dest + ".part", dest)
    return True


def files(aid):
    with urllib.request.urlopen(urllib.request.Request(API + aid, headers=UA), timeout=60) as r:
        return json.load(r)


def main(spec_path):
    spec = json.load(open(spec_path))
    man_path = os.path.join(ROOT, "manifest.json")
    man = json.load(open(man_path)) if os.path.exists(man_path) else {}
    n = 0
    for aid, res in spec.get("models", {}).items():
        f = files(aid)["blend"][res]["blend"]
        d = os.path.join(ROOT, "models", aid)
        n += get(f["url"], os.path.join(d, f"{aid}_{res}.blend"), f.get("md5"))
        for rel, inc in f.get("include", {}).items():
            n += get(inc["url"], os.path.join(d, rel), inc.get("md5"))
        man[aid] = {"type": "model", "res": res, "license": "CC0", "source": f"https://polyhaven.com/a/{aid}"}
    for aid, res in spec.get("textures", {}).items():
        f = files(aid)
        d = os.path.join(ROOT, "textures", aid)
        for m in ("Diffuse", "nor_gl", "Rough", "AO", "Displacement"):
            if m in f and res in f[m]:
                fmt = "jpg" if "jpg" in f[m][res] else next(iter(f[m][res]))
                x = f[m][res][fmt]
                n += get(x["url"], os.path.join(d, os.path.basename(x["url"])), x.get("md5"))
        man[aid] = {"type": "texture", "res": res, "license": "CC0", "source": f"https://polyhaven.com/a/{aid}"}
    for aid, res in spec.get("hdris", {}).items():
        x = files(aid)["hdri"][res]["hdr"]
        n += get(x["url"], os.path.join(ROOT, "hdris", os.path.basename(x["url"])), x.get("md5"))
        man[aid] = {"type": "hdri", "res": res, "license": "CC0", "source": f"https://polyhaven.com/a/{aid}"}
    json.dump(man, open(man_path, "w"), indent=1, sort_keys=True)
    print(json.dumps({"downloaded_files": n, "assets": len(man), "root": ROOT}))


if __name__ == "__main__":
    main(sys.argv[1])
