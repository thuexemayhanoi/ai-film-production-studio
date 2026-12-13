#!/usr/bin/env bash
# Cài bpy 4.2 + MPFB2 (GPL-3, chỉ làm công cụ, không chép vào repo) + gói asset CC0 vào ~/mh (cache Actions).
set -euo pipefail
sudo apt-get update -q && sudo apt-get install -y -q libxi6 libxkbcommon0 libsm6 libgl1 libegl1 ffmpeg >/dev/null
pip install -q bpy==4.2.0
mkdir -p ~/mh && cd ~/mh
[ -d mpfb2 ] || git clone -q --depth 1 --branch "$MPFB_REF" https://github.com/makehumancommunity/mpfb2.git
[ -s sys.zip ] || curl -fsSL -o sys.zip "$PACK_URL" || curl -fsSL -o sys.zip "$PACK_URL2"
[ -s dress01.zip ] || curl -fsSL -o dress01.zip "$DRESS_URL" || curl -fsSL -o dress01.zip "$DRESS_URL2"
(cd mpfb2 && git rev-parse HEAD) > ~/mh/mpfb_commit.txt; sha256sum sys.zip dress01.zip > ~/mh/pack_sha256.txt
cat ~/mh/mpfb_commit.txt ~/mh/pack_sha256.txt
