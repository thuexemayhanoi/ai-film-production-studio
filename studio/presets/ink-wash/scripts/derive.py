"""Dựng manifest cho một bản cắt (teaser 15 s, bản dài/ngắn khác) từ intent API ĐÃ LƯU của tập khác — 0 lượt gọi API.
usage: derive.py <srcRunDir> <dstRunDir> <cut.json>"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from manifest import compile_manifest
src, dst, cutp = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
cut = json.loads(cutp.read_text())
intent = json.loads((src / "out" / "intent.json").read_text())
src_meta = json.loads((src / "out" / "manifest.json").read_text()).get("_meta", {})
m, warn = compile_manifest(intent, dur_range=tuple(cut.get("dur_range", [15, 15])), cut=cut)
if cut.get("render"): m["render"] = cut["render"]   # tuỳ chọn render (vd. cache_atmos) — không đổi nội dung phim
m["_meta"] = {"source": "derived", "from_run": src.name, "from_brief_hash": src_meta.get("brief_hash"), "cut": cutp.name, "compile_warnings": warn}
(dst / "out").mkdir(parents=True, exist_ok=True)
(dst / "out" / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
print(m["duration_s"], [(b["kind"], b["start_s"], b["dur_s"]) for b in m["beats"]], "creature", m["creature"]["t0"], m["creature"]["t1"], m["creature"]["motion"]["to"], "nar", m["narration"]["start_s"], "title", m["title_card"], warn)
