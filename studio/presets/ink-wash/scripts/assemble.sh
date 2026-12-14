#!/usr/bin/env bash
# CP07 · ghép phần video + premix → master −14 LUFS / −1.5 dBTP, tag BT.709, +faststart, rồi QA.
# usage: assemble.sh <partsDir(có part_*.mp4)> <premix.wav> <outDir>
set -euo pipefail
PARTS=$1; PREMIX=$2; OUT=$3; mkdir -p "$OUT"
HERE=$(cd "$(dirname "$0")" && pwd)
PARTS=$(cd "$PARTS" && pwd)   # đường dẫn tuyệt đối: concat của FFmpeg đọc đường dẫn tương đối theo thư mục của concat.txt
ls "$PARTS"/part_*.mp4 | sort | sed "s#^#file '#; s#\$#'#" > "$OUT/concat.txt"
ffmpeg -v error -y -f concat -safe 0 -i "$OUT/concat.txt" -c copy "$OUT/video.mp4"

# loudnorm 2 lượt → −14 LUFS, TP −1.5
J=$(ffmpeg -hide_banner -i "$PREMIX" -af loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g() { echo "$J" | python3 -c "import json,sys;print(json.load(sys.stdin)['$1'])"; }
ffmpeg -v error -y -i "$PREMIX" -af "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,aresample=48000" \
  -ar 48000 "$OUT/master.wav"

ffmpeg -v error -y -i "$OUT/video.mp4" -i "$OUT/master.wav" -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -ar 48000 \
  -shortest -movflags +faststart -metadata title="${FILM_TITLE:-ink-wash}" -metadata comment="Studio preset ink-wash@1 · Shanshui (MIT) · World Model (MIT) · Lemo-Opuscar (MIT)" \
  "$OUT/film.mp4"
# đảm bảo tag màu BT.709 ở luồng video (không encode lại)
ffmpeg -v error -y -i "$OUT/film.mp4" -c copy -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1 \
  -movflags +faststart "$OUT/film_tagged.mp4" && mv "$OUT/film_tagged.mp4" "$OUT/film.mp4"
rm -f "$OUT/video.mp4" "$OUT/concat.txt"
python3 "$HERE/qa.py" "$OUT/film.mp4" "$OUT/qa.json" ${FILM_JSON:-}
