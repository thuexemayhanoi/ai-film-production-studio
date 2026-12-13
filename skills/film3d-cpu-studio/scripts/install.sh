#!/bin/sh
# Cài một lần (CPU, không GPU, 0 đồng). Không ghi vào thư mục skill.
#   sh scripts/install.sh          # cài
#   sh scripts/install.sh check    # chỉ kiểm
# Tạo: ~/.film3d/venv (earshot ghim commit, OpenCV, SciPy, soundfile), ~/.film3d/lemo-opuscar (chỉ dùng core/audio),
#      ~/.cine3d (Blender bpy 5.3.1, MPFB2, tài sản CC0 MakeHuman, Rhubarb, Poly Haven) qua cine3d/install_upgrade.sh.
# Cần mạng tới pypi.org, github.com, files.makehumancommunity.org, api.polyhaven.com, dl.polyhaven.org.
set -eu
SKILL=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
ROOT=${FILM3D_HOME:-$HOME/.film3d}
EARSHOT_REV=7a7f7c5c70d4a763a1eca4b3666af7c77e313f97   # Leonxlnx/earshot (MIT)
LEMO_SHA=439b98af08b04400f8fd8a8dd19cd773c0c96532      # lemomo-ai/lemo-opuscar v2.0.0 (pluck.py cho nhạc nền)
VENV=$ROOT/venv; PY=$VENV/bin/python; LEMO=${LEMO_ROOT:-$ROOT/lemo-opuscar}

check() {
  ok=0
  "$PY" -c "import numpy, scipy, cv2, soundfile, PIL" 2>/dev/null && echo "OK  python deps" || { echo "THIẾU python deps"; ok=1; }
  "$VENV/bin/earshot" --version >/dev/null 2>&1 && echo "OK  earshot" || { echo "THIẾU earshot"; ok=1; }
  command -v espeak-ng >/dev/null && echo "OK  espeak-ng" || { echo "THIẾU espeak-ng (sudo apt-get install espeak-ng)"; ok=1; }
  command -v ffmpeg >/dev/null && echo "OK  ffmpeg" || { echo "THIẾU ffmpeg"; ok=1; }
  [ -f "$LEMO/core/audio/pluck.py" ] && echo "OK  lemo-opuscar $(git -C "$LEMO" rev-parse --short HEAD)" || { echo "THIẾU lemo-opuscar"; ok=1; }
  CPY=${CINE3D_HOME:-$HOME/.cine3d}/blender-venv/bin/python
  "$CPY" -c "import bpy; print('OK  bpy', bpy.app.version_string)" 2>/dev/null | grep OK || { echo "THIẾU Blender bpy (chạy lại install)"; ok=1; }
  return $ok
}
[ "${1:-}" = check ] && { check; exit $?; }

mkdir -p "$ROOT"
if [ ! -x "$PY" ]; then
  if command -v uv >/dev/null; then uv venv --python 3.13 "$VENV" -q; INST="uv pip install -q --python $PY"
  else python3 -m venv "$VENV"; INST="$VENV/bin/pip install -q"; fi
  $INST "earshot @ git+https://github.com/Leonxlnx/earshot@$EARSHOT_REV" opencv-python-headless pillow scipy numpy soundfile
fi
command -v espeak-ng >/dev/null || (apt-get install -y -q espeak-ng >/dev/null 2>&1 || echo "Cần cài espeak-ng thủ công: sudo apt-get install espeak-ng")
[ -d "$LEMO/.git" ] || git clone -q --filter=blob:none https://github.com/lemomo-ai/lemo-opuscar.git "$LEMO"
git -C "$LEMO" checkout -q "$LEMO_SHA"
sh "$SKILL/cine3d/install_upgrade.sh"
check
