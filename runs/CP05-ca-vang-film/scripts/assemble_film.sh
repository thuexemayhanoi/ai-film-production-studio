#!/usr/bin/env bash
# Ghép phim CP05: shot mp4 -> picture, âm thanh, phụ đề, -14 LUFS, BT.709, QA. Dùng FFmpeg Skill (MIT).
# Dùng: bash assemble_film.sh SHOTS_DIR WORK OUT [PIPER_MODEL]
set -euo pipefail
SH=$(realpath "$1"); WORK=$(realpath -m "$2"); OUT=$(realpath -m "$3"); PIPER=${4:-}
HERE=$(cd "$(dirname "$0")" && pwd); RUN=$(dirname "$HERE"); ROOT=$(cd "$RUN/../.." && pwd)
SK="$ROOT/.claude/skills/ffmpeg-skill/scripts"
mkdir -p "$WORK" "$OUT"
FILM="$RUN/out/screenplay.json"
python3 - "$FILM" "$SH" > "$WORK/list.txt" <<'PY'
import json,sys
for s in json.load(open(sys.argv[1]))["shots"]: print(f"file '{sys.argv[2]}/{s['id']}.mp4'")
PY
T() { date +%s; }; t0=$(T)
if [ -z "${SKIP_PICTURE:-}" ] || [ ! -s "$WORK/picture_legal.mp4" ]; then
  ffmpeg -v error -y -f concat -safe 0 -i "$WORK/list.txt" -c copy "$WORK/picture.mp4"
  python3 "$SK/color.py" "$WORK/picture.mp4" --correct --legalize bt709 --overwrite -o "$WORK/picture_legal.mp4" --json-brief
fi
t1=$(T)
python3 "$HERE/audio_film.py" --film "$FILM" --work "$WORK" ${PIPER:+--piper "$PIPER"}
# nén nhẹ + loudnorm động để bản master đạt −14 LUFS mà không vượt true peak
ffmpeg -v error -y -i "$WORK/mix.wav" -af "acompressor=threshold=-24dB:ratio=4:attack=5:release=120:makeup=3,alimiter=limit=0.7:attack=3:release=60,loudnorm=I=-14:TP=-1.5:LRA=8,aresample=48000" -ar 48000 "$WORK/mix_c.wav" && mv "$WORK/mix_c.wav" "$WORK/mix.wav"
t2=$(T)
DUR=$(python3 -c "import json;print(json.load(open('$WORK/spec.json'))['format']['duration'])")
ffmpeg -v error -y -i "$WORK/picture_legal.mp4" -i "$WORK/mix.wav" -map 0:v:0 -map 1:a:0 -t "$DUR" -c:v copy -c:a aac -b:a 192k "$WORK/av.mp4"
python3 "$SK/caption.py" "$WORK/av.mp4" --srt "$WORK/film.srt" --font "DejaVu Sans" --fonts-dir /usr/share/fonts/truetype/dejavu \
  --font-size 12 --bold --outline 1.2 --shadow 0.6 --position bottom --margin 24 --max-lines 2 --overwrite -o "$WORK/capt.mp4" --json-brief
python3 "$SK/loudness.py" "$WORK/capt.mp4" -I -14 --tp -1 --overwrite -o "$WORK/loud.mp4" --json-brief
ffmpeg -v error -y -i "$WORK/loud.mp4" -i "$WORK/film.srt" -map 0:v -map 0:a -map 1 -c copy -c:s mov_text \
  -metadata:s:s:0 language=vie -metadata:s:s:0 title="Tiếng Việt" \
  -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -movflags +faststart \
  -metadata title="Biển Đã Nghe Rồi — Ông lão đánh cá và con cá vàng" "$OUT/film.mp4"
t3=$(T)
cp "$WORK/film.srt" "$WORK/audio.json" "$WORK/spec.json" "$OUT/"
python3 "$SK/check.py" "$OUT/film.mp4" --platform youtube --lufs -14 --levels bt709 --json > "$OUT/check.json" || true
python3 "$SK/look.py" "$OUT/film.mp4" --tiles 6x5 --overwrite -o "$OUT/contact.png" --json-brief || true
ffmpeg -v error -y -ss 60 -i "$OUT/film.mp4" -frames:v 1 -q:v 3 "$OUT/poster.jpg"
echo "{\"concat_legalize_s\":$((t1-t0)),\"audio_s\":$((t2-t1)),\"mux_caption_loud_tag_s\":$((t3-t2))}" > "$OUT/timing_assemble.json"
python3 "$ROOT/runs/CP04-trailer15/scripts/qa.py" --shots "$OUT/spec.json" --out "$OUT"
