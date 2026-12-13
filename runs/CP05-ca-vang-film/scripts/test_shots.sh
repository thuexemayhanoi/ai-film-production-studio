#!/usr/bin/env bash
# Render thử vài shot đại diện ở 960x540 -> out/test/*.jpg + out/test/errors.txt + out/test/sheet.jpg
set -u
HERE=$(cd "$(dirname "$0")" && pwd); RUN=$(dirname "$HERE")
cp "$RUN/out/screenplay.json" "$RUN/engine/film.json"
T="$RUN/out/test"; rm -rf "$T"; mkdir -p "$T"
SHOTS=${SHOTS:-"S01 S06 S07 S12 S15 S20 S24 S29"}
for s in $SHOTS; do
  d=$(python3 -c "import json;print([x['dur'] for x in json.load(open('$RUN/engine/film.json'))['shots'] if x['id']=='$s'][0])")
  tt=$(python3 -c "print(round($d*0.55,2))")
  timeout 300 node "$HERE/render_shot.mjs" "$RUN/engine" "$T" "$s" 960 540 24 --times "$tt" 2>&1 | sed "s/^/$s /" | grep -E "ERR|INFO setup" >> "$T/log.txt"
done
grep ERR "$T/log.txt" > "$T/errors.txt" || true
cat "$T/log.txt"
ls "$T"/*.jpg >/dev/null 2>&1 && ffmpeg -v error -y -pattern_type glob -i "$T/*.jpg" -vf "scale=480:-1,tile=4x2" -frames:v 1 "$RUN/out/sheet.jpg"
