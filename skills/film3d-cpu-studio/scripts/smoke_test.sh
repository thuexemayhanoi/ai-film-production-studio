#!/bin/sh
# Kiểm nhanh sau khi cài (~3-5 phút trên 2 vCPU): nhân vật → sửa QA → mặt → 1 ảnh render → SFX → mix → QA.
# usage: sh scripts/smoke_test.sh [out_dir]
set -eu
SKILL=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OUT=${1:-/tmp/film3d_smoke}; rm -rf "$OUT"; mkdir -p "$OUT"; cp -r "$SKILL/templates/tamdai/." "$OUT/"; cd "$OUT"
PY=${FILM3D_HOME:-$HOME/.film3d}/venv/bin/python
BPY=${CINE3D_HOME:-$HOME/.cine3d}/blender-venv/bin/python
step() { echo "== $1"; }
step "1 nhân vật MPFB"; "$BPY" "$SKILL/cine3d/build_character.py" thay_do.json thaydo.blend > build.log 2>&1
step "2 sửa lỗi QA nhân vật"; "$BPY" "$SKILL/scripts/fix_character_cp03.py" thaydo.blend thaydo_cp03.blend 2>&1 | grep "@@FIX" | cut -c1-120
step "3 giọng giả 2 s + căn âm tiết + mặt"; mkdir -p voices
"$PY" - <<'EOF'
import numpy as np, soundfile as sf
sr = 48000; t = np.arange(int(1.6 * sr)) / sr
env = np.clip(np.sin(np.pi * t / 0.32) ** 2, 0, 1) * (t < 1.6)          # 5 "syllables"
sf.write("voices/t01.wav", (0.3 * env * np.sin(2 * np.pi * 140 * t)).astype("float32"), sr)
EOF
"$PY" "$SKILL/scripts/vi_syllable_words.py" voices/t01.wav "Chữ... chữ gì thế này?" words/t01.json
"$PY" "$SKILL/vendor/skills/3d-animator/scripts/lipsync.py" --audio voices/t01.wav --text "Chữ... chữ gì thế này?" --lang vi \
  --words words/t01.json --emotion puzzled:0.8 --out face/t01.json 2>&1 | tail -1 | cut -c1-120
"$PY" "$SKILL/scripts/make_face.py" gen . face/film_face.json
step "4 render 1 ảnh (270x480, CPU)"; "$PY" - <<'EOF'
import json; f = json.load(open("film_after.json"))
f["render_smoke"] = {"w": 270, "h": 480, "samples": 4, "threshold": 0.1, "bounces": 2}; json.dump(f, open("film_after.json", "w"))
EOF
"$BPY" "$SKILL/scripts/render_film_cp03.py" film_after.json --q smoke --stills 1.2 --out stills 2>&1 | grep -E '"still"|Traceback|Error:' | cut -c1-160
step "5 SFX earshot"; mkdir -p sfx; "${FILM3D_HOME:-$HOME/.film3d}/venv/bin/earshot" make "page turn" -o sfx/page.wav 2>&1 | head -1 | cut -c1-120
step "6 kết quả"; ls -la stills/ face/film_face.json sfx/page.wav thaydo_cp03.blend | awk '{print $5, $9}'
[ -s stills/still_001.20.jpg ] && echo "SMOKE PASS" || { echo "SMOKE FAIL"; exit 1; }
