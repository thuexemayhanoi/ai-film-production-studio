#!/bin/sh
# Ghép khung + mix thành MP4 9:16 (chuẩn CP02: H.264, BT.709, AAC, faststart) và chạy mọi lane QA.
# usage: sh finish_clip.sh <frames_dir> <mix.wav> <out_dir> <name> [fps=24] [cuts="2.4,6.4,..."] [duration_s]
#   frames: f_0001.jpg ... (render_film.py / render_film_cp03.py)
set -eu
FR=$1; MIX=$2; OUT=$3; NAME=$4; FPS=${5:-24}; CUTS=${6:-}; DUR=${7:-}
SKILL=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PY=${PY:-${FILM3D_HOME:-$HOME/.film3d}/venv/bin/python}
VEND=$SKILL/vendor/skills
mkdir -p "$OUT"; MP4=$OUT/$NAME.mp4
N=$(ls "$FR"/f_*.jpg | wc -l)
# 1. encode: render size -> 720x1280 (lanczos), BT.709 tags, AAC 192k, faststart
ffmpeg -y -hide_banner -loglevel error -framerate "$FPS" -start_number 1 -i "$FR/f_%04d.jpg" -i "$MIX" \
  -vf "scale=720:1280:flags=lanczos,format=yuv420p" -c:v libx264 -preset veryfast -crf 18 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest "$MP4"
# 2. QA lanes (vendored, MIT): probe, qa_video (cuts declared = not counted as pops), retention-oracle, rhythm-architect
"$PY" -I "$VEND/probe-cp02/probe.py" --expect-width 720 --expect-height 1280 --expect-fps "$FPS" "$MP4" > "$OUT/$NAME.probe.txt" 2>&1 || true
QA_ARGS="'$MP4','--expect-audio','--expect-color','bt709','--report-dir','$OUT/qa','--json'"
[ -n "$CUTS" ] && QA_ARGS="$QA_ARGS,'--cuts','$CUTS'"
[ -n "$DUR" ] && QA_ARGS="$QA_ARGS,'--expect-duration','$DUR'"
"$PY" -I -c "import sys,runpy; d='$VEND/qa-video-cp02'; sys.path.insert(0,d); sys.argv=['qa_video.py',$QA_ARGS]; runpy.run_path(d+'/qa_video.py', run_name='__main__')" > "$OUT/$NAME.qa_video.txt" 2>&1 || true
"$PY" -I "$VEND/edit-rhythm-qa/skills/retention-oracle/scripts/retention.py" analyze "$MP4" "$OUT/retention" --platform shorts > "$OUT/$NAME.retention.log" 2>&1 || true
"$PY" -I "$VEND/edit-rhythm-qa/skills/rhythm-architect/scripts/rhythm.py" analyze "$MP4" "$OUT/rhythm" > "$OUT/$NAME.rhythm.log" 2>&1 || true
# 3. contact sheet: 9 frames evenly spaced
STEP=$(( N / 9 > 0 ? N / 9 : 1 ))
ffmpeg -y -hide_banner -loglevel error -i "$MP4" -vf "select='not(mod(n+$((STEP/2)),$STEP))',scale=240:426,tile=9x1" -frames:v 1 "$OUT/$NAME.sheet.jpg" || true
grep -E "pass, .* warn, .* fail" "$OUT/$NAME.qa_video.txt" || true
grep -m1 -E "Score|score" "$OUT/retention/report.md" 2>/dev/null || true
echo "done $MP4"
