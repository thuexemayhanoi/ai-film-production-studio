#!/bin/sh
# Encode a frame folder + mix into a 9:16 MP4 (CP02 delivery rules) and run every QA lane on it.
# usage: sh finish_clip.sh <frames_dir> <mix.wav> <out_dir> <name>
# env: PY (venv with numpy/opencv/pillow), QA_VIDEO_DIR, PROBE_PY, VEND (studio vendor/skills)
set -eu
FR=$1; MIX=$2; OUT=$3; NAME=$4; mkdir -p "$OUT"
PY=${PY:-/home/claude/runtime/cp03env/bin/python}
VEND=${VEND:-/home/claude/ai-film-production-studio/vendor/skills}
QA_VIDEO_DIR=${QA_VIDEO_DIR:-/home/claude/ext_repos/salomonMuriel__media-production-skills/skills/video-director/scripts}
PROBE_PY=${PROBE_PY:-/home/claude/ext_repos/iamaanahmad__agents-video-editing-skills/skills/video-qa/scripts/probe.py}
CUTS=2.4,6.4,9.4,15.0,20.6,24.6,29.0,34.6
MP4=$OUT/$NAME.mp4
# 1. encode: 360x640 render -> 720x1280 delivery (lanczos), BT.709 tags, AAC 192k, faststart
ffmpeg -y -hide_banner -loglevel error -framerate 24 -start_number 1 -i "$FR/f_%04d.jpg" -i "$MIX" \
  -vf "scale=720:1280:flags=lanczos,format=yuv420p" -c:v libx264 -preset veryfast -crf 18 \
  -colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv \
  -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest "$MP4"
# 2. QA lanes
"$PY" -I "$PROBE_PY" --expect-width 720 --expect-height 1280 --expect-fps 24 "$MP4" > "$OUT/$NAME.probe.txt" 2>&1 || true
"$PY" -I -c "import sys,runpy; sys.path.insert(0,'$QA_VIDEO_DIR'); sys.argv=['qa_video.py','$MP4','--cuts','$CUTS','--expect-duration','42','--expect-audio','--expect-color','bt709','--report-dir','$OUT/qa','--json']; runpy.run_path('$QA_VIDEO_DIR/qa_video.py', run_name='__main__')" > "$OUT/$NAME.qa_video.txt" 2>&1 || true
"$PY" -I "$VEND/edit-rhythm-qa/skills/retention-oracle/scripts/retention.py" analyze "$MP4" "$OUT/retention" --platform shorts > "$OUT/$NAME.retention.log" 2>&1 || true
"$PY" -I "$VEND/edit-rhythm-qa/skills/rhythm-architect/scripts/rhythm.py" analyze "$MP4" "$OUT/rhythm" > "$OUT/$NAME.rhythm.log" 2>&1 || true
# 3. contact sheet: middle frame of each of the 9 shots
ffmpeg -y -hide_banner -loglevel error -i "$MP4" -vf "select='eq(n\,28)+eq(n\,105)+eq(n\,190)+eq(n\,294)+eq(n\,428)+eq(n\,542)+eq(n\,646)+eq(n\,763)+eq(n\,920)',scale=240:426,tile=9x1" -frames:v 1 "$OUT/$NAME.sheet.jpg"
echo "done $MP4"; ls -la "$OUT"
