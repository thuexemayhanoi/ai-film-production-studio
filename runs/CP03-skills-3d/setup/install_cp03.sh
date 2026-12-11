#!/bin/sh
# CP03 · công cụ cho lane 3D nâng cấp (CPU, không GPU, 0 đồng). Cài vào thư mục mới, không ghi vào repo hay thư mục skill toàn cục.
#   sh runs/CP03-skills-3d/setup/install_cp03.sh            # cài
#   sh runs/CP03-skills-3d/setup/install_cp03.sh check      # chỉ kiểm
# Cần mạng tới: pypi.org, github.com (+ những gì install_upgrade.sh của cine3d cần). Skill đã chép sẵn trong vendor/skills/.
set -eu
ROOT=${CP03_HOME:-$HOME/.cp03}
EARSHOT_REV=7a7f7c5c70d4a763a1eca4b3666af7c77e313f97     # Leonxlnx/earshot (MIT)
LEMO_SHA=439b98af08b04400f8fd8a8dd19cd773c0c96532        # Lemo-Opuscar v2.0.0: chỉ dùng core/audio (pluck.py, sfx.py)
VENV=$ROOT/venv; PY=$VENV/bin/python
mkdir -p "$ROOT"

check() {
  "$PY" -c "import numpy, scipy, cv2, soundfile; print('py deps OK')" &&
  "$VENV/bin/earshot" --version &&
  espeak-ng --version >/dev/null && echo "espeak-ng OK" &&
  git -C "${LEMO_ROOT:-/root/lemo-opuscar}" rev-parse --short HEAD
}
[ "${1:-}" = check ] && { check; exit $?; }

# 1. venv Python 3.13 (uv nếu có) + earshot ghim commit + OpenCV cho QA nhịp phim
if [ ! -x "$PY" ]; then
  if command -v uv >/dev/null; then uv venv --python 3.13 "$VENV" -q; INST="uv pip install --python $PY"
  else python3 -m venv "$VENV"; INST="$VENV/bin/pip install -q"; fi
  $INST "earshot @ git+https://github.com/Leonxlnx/earshot@$EARSHOT_REV" opencv-python-headless pillow scipy numpy
fi
# 2. espeak-ng (G2P tiếng Việt cho lipsync.py). Gói hệ thống: chỉ báo, không tự cài.
command -v espeak-ng >/dev/null || echo "THIẾU espeak-ng: sudo apt-get install espeak-ng"
# 3. Lemo-Opuscar ghim commit (nguồn nhạc pluck dùng chung với cine3d)
L=${LEMO_ROOT:-/root/lemo-opuscar}
[ -d "$L/.git" ] || git clone -q --filter=blob:none https://github.com/lemomo-ai/lemo-opuscar.git "$L"
git -C "$L" checkout -q "$LEMO_SHA"
# 4. Lane Blender (MPFB2, tài sản CC0, Rhubarb, Poly Haven, bpy 5.3.1): dùng script sẵn có của cine3d, không cài trùng
echo "Blender lane: sh <video-youtube>/cine3d/blender/install_upgrade.sh"
check
