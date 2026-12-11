#!/usr/bin/env bash
set -euo pipefail
run=$(cd "$(dirname "$0")/.." && pwd)
ffmpeg -hide_banner -loglevel error -n \
    -f lavfi -i 'testsrc2=size=640x360:rate=24:duration=30' \
    -i "$run/audio/voice-vi.wav" \
    -map 0:v:0 -map 1:a:0 -t 30 \
    -af 'apad=whole_dur=30,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000' \
    -c:v libx264 -preset veryfast -threads:v 2 -pix_fmt yuv420p \
    -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
    -c:a aac -ac 2 -movflags +faststart "$run/video/ffmpeg-smoke.mp4"
ffmpeg -hide_banner -v error -xerror -i "$run/video/ffmpeg-smoke.mp4" -f null -
