#!/usr/bin/env python3
"""Pick the few skill files one task needs, instead of loading the whole vendor library.

usage:
  python3 scripts/skill_pick.py --list            # lanes and what they cover
  python3 scripts/skill_pick.py camera            # files to open + scripts to run for one lane
  python3 scripts/skill_pick.py camera --more     # add the second-level references (still capped at 3 files)
  python3 scripts/skill_pick.py --measure         # bytes opened per lane vs. the whole vendor folder
Byte counts are UTF-8 sizes of the files, not Claude tokens or quota.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = json.load(open(os.path.join(ROOT, "vendor", "catalog.json"), encoding="utf-8"))
VR = os.path.join(ROOT, CAT["root"])
CAP = 3


def size(rel):
    p = os.path.join(VR, rel)
    return os.path.getsize(p) if os.path.isfile(p) else None


def files_for(lane, more=False):
    L = CAT["lanes"][lane]
    fs = list(L.get("open", [])) + (list(L.get("more", [])) if more else [])
    return fs[:CAP]


def total_vendor():
    n = 0
    for dp, _, fn in os.walk(VR):
        n += sum(os.path.getsize(os.path.join(dp, f)) for f in fn if f.endswith(".md"))
    return n


def main(a):
    if not a or a[0] in ("-h", "--help"):
        print(__doc__); return 0
    if a[0] == "--list":
        for k, v in CAT["lanes"].items():
            print(f"{k:18s} {v['vi']}")
        return 0
    if a[0] == "--measure":
        allmd = total_vendor(); rows = []
        for k in CAT["lanes"]:
            b = sum(size(f) or 0 for f in files_for(k)); bm = sum(size(f) or 0 for f in files_for(k, True))
            rows.append({"lane": k, "open_bytes": b, "open_more_bytes": bm})
        print(json.dumps({"vendor_md_bytes": allmd, "lanes": rows}, ensure_ascii=False, indent=1)); return 0
    lane = a[0]
    if lane not in CAT["lanes"]:
        print("unknown lane; use --list", file=sys.stderr); return 2
    L = CAT["lanes"][lane]; more = "--more" in a
    print(f"# {lane}: {L['vi']}\n{CAT['rule']}")
    missing = 0
    for f in files_for(lane, more):
        s = size(f); missing += s is None
        print(f"OPEN  {CAT['root']}/{f}  ({s if s is not None else 'MISSING'} B)")
    for r in L.get("run", []):
        print(f"RUN   {r}")
    if L.get("with"):
        print(f"NOTE  {L['with']}")
    for r in L.get("requires", []):
        print(f"NEEDS {r}")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
