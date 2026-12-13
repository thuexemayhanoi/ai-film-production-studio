#!/usr/bin/env bash
# Ghép trailer CP04 từ các clip đã render. Dùng FFmpeg Skill (MIT) cho join, caption, loudness, check, look.
# Dùng: bash assemble.sh WORK OUT [PIPER_MODEL]
#   WORK chứa intro.mp4, wide.mp4, glow.mp4, storm.mp4, outro.mp4
set -euo pipefail
WORK=$(realpath "$1"); OUT=$(realpath -m "$2"); PIPER=${3:-}
HERE=$(cd "$(dirname "$0")" && pwd); RUN=$(dirname "$HERE")
SK=$(cd "$RUN/../../.claude/skills/ffmpeg-skill/scripts" && pwd)
mkdir -p "$OUT"
T() { date +%s.%N; }
declare -A DT
t0=$(T)
python3 "$SK/join.py" "$WORK/intro.mp4" "$WORK/wide.mp4" "$WORK/glow.mp4" "$WORK/storm.mp4" "$WORK/outro.mp4" \
  --transition none --width 720 --height 1280 --fps 30 --overwrite -o "$WORK/picture.mp4" --json-brief
python3 "$SK/color.py" "$WORK/picture.mp4" --correct --legalize bt709 --overwrite -o "$WORK/picture_legal.mp4" --json-brief
DT[join_legalize]=$(echo "$(T) - $t0" | bc); t0=$(T)
python3 "$HERE/audio.py" --shots "$RUN/shots.json" --work "$WORK" ${PIPER:+--piper-model "$PIPER"}
DT[audio]=$(echo "$(T) - $t0" | bc); t0=$(T)
ffmpeg -v error -y -i "$WORK/picture_legal.mp4" -i "$WORK/mix.wav" -map 0:v:0 -map 1:a:0 -t 15 \
  -c:v copy -c:a aac -b:a 192k "$WORK/av.mp4"
FONTDIR=/usr/share/fonts/truetype/dejavu
python3 "$SK/caption.py" "$WORK/av.mp4" --srt "$WORK/trailer.srt" --font "DejaVu Sans" --fonts-dir "$FONTDIR" \
  --font-size 10 --bold --outline 1.2 --shadow 0.6 --position bottom --margin 50 --max-lines 2 \
  --overwrite -o "$WORK/capt.mp4" --json-brief
DT[caption]=$(echo "$(T) - $t0" | bc); t0=$(T)
python3 "$SK/loudness.py" "$WORK/capt.mp4" -I -14 --tp -1 --overwrite -o "$WORK/loud.mp4" --json-brief
DT[loudness]=$(echo "$(T) - $t0" | bc); t0=$(T)
# Gắn nhãn màu BT.709 vào VUI H.264 và container, không mã hoá lại.
ffmpeg -v error -y -i "$WORK/loud.mp4" -i "$WORK/trailer.srt" -map 0:v -map 0:a -map 1 -c copy -c:s mov_text \
  -metadata:s:s:0 language=vie -metadata:s:s:0 title="Tiếng Việt" \
  -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -movflags +faststart \
  -metadata title="Ông Lão và Con Cá Vàng — trailer thử CP04" "$OUT/trailer.mp4"
cp "$WORK/trailer.srt" "$WORK/audio.json" "$OUT/"
python3 "$SK/check.py" "$OUT/trailer.mp4" --platform shorts --lufs -14 --levels bt709 --json > "$OUT/check.json" || true
python3 "$SK/look.py" "$OUT/trailer.mp4" --tiles 5x1 --overwrite -o "$OUT/contact.png" --json-brief || true
DT[qa]=$(echo "$(T) - $t0" | bc)
python3 - "$OUT/timing_assemble.json" <<PY
import json,sys
json.dump({"join_legalize_s":${DT[join_legalize]},"audio_s":${DT[audio]},"mux_caption_s":${DT[caption]},"loudness_s":${DT[loudness]},"tag_check_look_s":${DT[qa]}},open(sys.argv[1],"w"),indent=1)
PY
python3 "$HERE/qa.py" --shots "$RUN/shots.json" --out "$OUT"
