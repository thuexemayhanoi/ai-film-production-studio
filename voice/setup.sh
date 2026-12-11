#!/bin/sh
# AFPS voice director — CPU toolchain (pinned). Installs OUTSIDE the repo (default /root/afps), never into Git.
#   sh voice/setup.sh          # voice venv + Qwen3-TTS (torch CPU) + model download + espeak-ng
#   sh voice/setup.sh check
# VieNeu-TTS v3 Turbo is reused from the vieneu-tts toolchain (~/.vieneu-tts, vieneu 3.8.7 pinned there); set VIENEU_PY if elsewhere.
set -eu
ROOT=${AFPS_HOME:-/root/afps}
QWEN_REV=022e286b98fbec7e1e916cb940cdf532cd9f488e          # QwenLM/Qwen3-TTS (Apache-2.0)
QWEN_MODEL=Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice              # Apache-2.0 (model card)
check() {
  "$ROOT/voice-venv/bin/python" -c "import numpy, scipy, soundfile, PIL; print('voice-venv OK')"
  "$ROOT/qwen3-venv/bin/python" -c "import torch, qwen_tts; print('qwen3 OK torch', torch.__version__)"
  "${VIENEU_PY:-/root/.vieneu-tts/venv/bin/python}" -c "import vieneu, faster_whisper; print('vieneu + faster-whisper OK')"
  espeak-ng --version | head -1
}
[ "${1:-}" = check ] && { check; exit $?; }
mkdir -p "$ROOT"
[ -x "$ROOT/voice-venv/bin/python" ] || { python3 -m venv "$ROOT/voice-venv"; "$ROOT/voice-venv/bin/pip" install -q numpy scipy soundfile pillow; }
if [ ! -x "$ROOT/qwen3-venv/bin/python" ]; then
  python3 -m venv "$ROOT/qwen3-venv"
  "$ROOT/qwen3-venv/bin/pip" install -q torch torchaudio --index-url https://download.pytorch.org/whl/cpu
  "$ROOT/qwen3-venv/bin/pip" install -q "qwen-tts @ git+https://github.com/QwenLM/Qwen3-TTS@$QWEN_REV"
fi
HF_HOME=${HF_HOME:-$ROOT/models} "$ROOT/qwen3-venv/bin/python" -c "from huggingface_hub import snapshot_download; snapshot_download('$QWEN_MODEL')"
command -v espeak-ng >/dev/null || apt-get install -y -q espeak-ng >/dev/null
check
