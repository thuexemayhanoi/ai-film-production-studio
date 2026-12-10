#!/usr/bin/env bash
# CP02 · Cài bộ công cụ dựng phim CPU đã kiểm thử (2 vCPU / 8 GB, không GPU, không API trả phí).
# Cài vào thư mục MỚI ($STUDIO), không đụng Lemo-Opuscar, Toon Universe, thư mục skill toàn cục.
# Dùng: STUDIO=$HOME/film-studio-cp02 bash install_cpu_toolchain.sh [manim|remotion|hyperframes|whisper|sdcpp|comfyui|models|all]
set -euo pipefail
STUDIO="${STUDIO:-$HOME/film-studio-cp02}"
mkdir -p "$STUDIO"/{engines,models,logs}
export HYPERFRAMES_NO_TELEMETRY=1 HYPERFRAMES_SKIP_SKILLS=1 DO_NOT_TRACK=1 REMOTION_DISABLE_TELEMETRY=1 DISABLE_TELEMETRY=1

# --- Phiên bản đã audit (CP02, 2026-12-10) ---
MANIM_VER=0.22.1
REMOTION_VER=4.0.549
HYPERFRAMES_VER=0.10.30
GSAP_VER=3.15.0
WHISPER_SHA=1cffd26ecde93c58913779ba22f66c90afc60ebd
SDCPP_SHA=50caf6d45204e2abf81c257c2eb625309afc3b3a
COMFY_SHA=9088485f9e8b7df968a10e4a5d6b80266285e596

fetch_pinned() { # repo dir sha
  local repo=$1 dir=$2 sha=$3
  [ -d "$dir/.git" ] || git clone --filter=blob:none "https://github.com/$repo" "$dir"
  git -C "$dir" fetch --depth 1 origin "$sha" && git -C "$dir" checkout -q "$sha"
  test "$(git -C "$dir" rev-parse HEAD)" = "$sha" || { echo "SHA mismatch $repo"; exit 1; }
}

dl() { # url out sha256
  local url=$1 out=$2 sum=$3
  [ -f "$out" ] && echo "$sum  $out" | sha256sum -c --quiet - 2>/dev/null && return 0
  curl -fL --retry 3 -o "$out.part" "$url" && mv "$out.part" "$out"
  echo "$sum  $out" | sha256sum -c - || { echo "HASH FAIL $out"; rm -f "$out"; exit 1; }
}

sysdeps() { # cần quyền root; chỉ thư viện hệ thống, không cài app nền
  command -v apt-get >/dev/null && apt-get install -y --no-install-recommends \
    libcairo2-dev libpango1.0-dev pkg-config espeak-ng sox time cmake build-essential || true
}

manim() {
  python3 -m venv "$STUDIO/venv-manim"
  "$STUDIO/venv-manim/bin/pip" install -q "manim==$MANIM_VER"
  "$STUDIO/venv-manim/bin/manim" --version
}

remotion() { # Giấy phép Remotion: miễn phí cho cá nhân/công ty ≤3 người; đọc https://www.remotion.dev/license
  mkdir -p "$STUDIO/remotion" && cd "$STUDIO/remotion"
  [ -f package.json ] || cat > package.json <<EOF
{"name":"studio-remotion","private":true,"type":"module","dependencies":{"@remotion/cli":"$REMOTION_VER","remotion":"$REMOTION_VER","react":"19.1.0","react-dom":"19.1.0"}}
EOF
  npm install --ignore-scripts --no-audit --no-fund
}

hyperframes() { # Apache-2.0. Telemetry tắt bằng biến môi trường; KHÔNG để init cài skill toàn cục.
  mkdir -p "$STUDIO/hyperframes" && cd "$STUDIO/hyperframes"
  [ -f package.json ] || npm init -y >/dev/null
  npm install --ignore-scripts --no-audit --no-fund "hyperframes@$HYPERFRAMES_VER" "gsap@$GSAP_VER"
  npx --no-install hyperframes --version
  echo "Tạo dự án: npx --no-install hyperframes init <tên> --non-interactive --skip-skills"
}

whisper() {
  fetch_pinned ggml-org/whisper.cpp "$STUDIO/engines/whisper.cpp" "$WHISPER_SHA"
  cmake -S "$STUDIO/engines/whisper.cpp" -B "$STUDIO/engines/whisper.cpp/build" -DCMAKE_BUILD_TYPE=Release -DWHISPER_BUILD_TESTS=OFF -DGGML_NATIVE=ON
  cmake --build "$STUDIO/engines/whisper.cpp/build" -j"$(nproc)" --target whisper-cli
}

sdcpp() { # chỉ build CLI, bỏ server/frontend để nhanh hơn
  fetch_pinned leejet/stable-diffusion.cpp "$STUDIO/engines/sdcpp" "$SDCPP_SHA"
  git -C "$STUDIO/engines/sdcpp" submodule update --init --depth 1 ggml
  cmake -S "$STUDIO/engines/sdcpp" -B "$STUDIO/engines/sdcpp/build" -DCMAKE_BUILD_TYPE=Release -DGGML_NATIVE=ON
  cmake --build "$STUDIO/engines/sdcpp/build" -j"$(nproc)" --target sd-cli
}

comfyui() { # GPL-3.0. Chỉ node cục bộ; KHÔNG dùng comfy_api_nodes (dịch vụ trả phí). Chỉ bind 127.0.0.1.
  fetch_pinned Comfy-Org/ComfyUI "$STUDIO/engines/ComfyUI" "$COMFY_SHA"
  cd "$STUDIO/engines/ComfyUI"
  uv venv -q .venv
  uv pip install -q --python .venv/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cpu
  sed -n '1,/^#non essential/p' requirements.txt | grep -vE '^(torch|torchvision|torchsde)?$|^#' > /tmp/comfy_req.txt
  uv pip install -q --python .venv/bin/python torchsde -r /tmp/comfy_req.txt
  echo "Chạy (một mình, RAM đỉnh ~6 GB): .venv/bin/python main.py --cpu --listen 127.0.0.1 --port 8188 --disable-auto-launch --disable-partner-nodes"
}

models() { # chỉ model có quyền thương mại phù hợp; hash đã kiểm CP02
  dl https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin "$STUDIO/models/ggml-base.bin" 60ed5bc3dd14eea856493d334349b405782ddcaf0028d4b5df4088345fba2efe
  dl https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin "$STUDIO/models/ggml-large-v3-turbo-q5_0.bin" 394221709cd5ad1f40c46e6031ca61bce88931e6e088c188294c6d5a55ffa7e2
  # SD 1.5 (CreativeML OpenRAIL-M: cho phép thương mại kèm danh sách cấm sử dụng)
  dl https://huggingface.co/second-state/stable-diffusion-v1-5-GGUF/resolve/main/stable-diffusion-v1-5-pruned-emaonly-Q8_0.gguf "$STUDIO/models/sd15-Q8_0.gguf" d0555243938c62faeefb4ac93f6c7a053ad373a4290c5256bce229aeb193bf94
  if [ -d "$STUDIO/engines/ComfyUI" ]; then
    dl https://huggingface.co/Comfy-Org/stable-diffusion-v1-5-archive/resolve/main/v1-5-pruned-emaonly-fp16.safetensors "$STUDIO/engines/ComfyUI/models/checkpoints/sd15-fp16.safetensors" e9476a13728cd75d8279f6ec8bad753a66a1957ca375a1464dc63b37db6e3916
  fi
}

# VieNeu-TTS và Kokoro: KHÔNG cài trùng. Dùng skill sẵn có của người dùng:
#   sh <vieneu-tts>/scripts/install.sh            (VieNeu v3 Turbo, Apache-2.0, giọng preset)
#   python3 <kokoro-english-voice>/scripts/kokoro_voice.py setup   (Kokoro-82M v1.0, Apache-2.0)
# ACE-Step: không cài trên máy CPU 8 GB (weights 8,28 GB). Chạy ACE-Step v1.5 (MIT) trên máy GPU rồi mang WAV về.

case "${1:-all}" in
  all) sysdeps; manim; remotion; hyperframes; whisper; sdcpp; models ;;
  *) "$1" ;;
esac
echo "Xong: $STUDIO"
