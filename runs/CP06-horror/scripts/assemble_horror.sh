#!/usr/bin/env bash
# Ghép phim CP06: shot 12 fps (960x540) -> nội suy 24 fps -> 1080p, look kinh dị (grain, vignette), âm thanh horror_score,
# phụ đề, −14 LUFS, BT.709, QA. Dùng FFmpeg Skill (MIT) như CP05.
# Dùng: bash assemble_horror.sh SHOTS_DIR AUDIO_DIR WORK OUT
set -euo pipefail
SH=$(realpath "$1"); AU=$(realpath "$2"); WORK=$(realpath -m "$3"); OUT=$(realpath -m "$4")
HERE=$(cd "$(dirname "$0")" && pwd); RUN=$(dirname "$HERE"); ROOT=$(cd "$RUN/../.." && pwd)
SK="$ROOT/.claude/skills/ffmpeg-skill/scripts"
mkdir -p "$WORK" "$OUT"
FILM="$RUN/out/screenplay.json"
python3 - "$FILM" "$SH" > "$WORK/list.txt" <<'PY'
import json,sys
for s in json.load(open(sys.argv[1]))["shots"]: print(f"file '{sys.argv[2]}/{s['id']}.mp4'")
PY
T() { date +%s; }; t0=$(T)
DUR=$(python3 -c "import json;print(sum(s['dur'] for s in json.load(open('$FILM'))['shots']))")
# shot chớp (lightning_flash): phần trước tia chớp gần như đen -> nâng gamma để người xem vẫn thấy hành lang
LIFT=$(python3 -c "
import json;t=0;w=[]
for s in json.load(open('$FILM'))['shots']:
    if s.get('light')=='lightning_flash': w.append(f\"between(t,{t},{t+s['dur']-2})\")
    t+=s['dur']
print('+'.join(w) or '0')")
TITLE=$(python3 -c "import json;print(json.load(open('$FILM'))['title'].upper())")
ffmpeg -v error -y -f concat -safe 0 -i "$WORK/list.txt" -c copy "$WORK/pic12.mp4"
# nội suy chuyển động 12→24 fps ở 540p (rẻ), rồi phóng 1080p + look: tương phản, bóng xanh lạnh, hạt phim, vignette
ffmpeg -v error -y -i "$WORK/pic12.mp4" -vf "minterpolate=fps=24:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1,\
scale=1920:1080:flags=lanczos,eq=gamma=1.8:brightness=0.01:enable='$LIFT',eq=gamma=1.6:enable='gte(t,$DUR-3.5)',eq=contrast=1.06:saturation=0.82:gamma=0.97,\
colorbalance=bs=0.05:bm=0.02:rh=0.03,noise=alls=7:allf=t+u,vignette=angle=PI/4.5,\
drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='$TITLE':fontsize=64:fontcolor=0xE8E2D6:x=(w-tw)/2:y=h*0.62:\
alpha='if(lt(t,$DUR-3.2),0,min(1,(t-($DUR-3.2))/1.0))',format=yuv420p" \
  -t "$DUR" -c:v libx264 -preset medium -crf 17 -r 24 "$WORK/picture.mp4"
python3 "$SK/color.py" "$WORK/picture.mp4" --correct --legalize bt709 --overwrite -o "$WORK/picture_legal.mp4" --json-brief
t1=$(T)
# âm thanh: mix của horror_score (đã duck theo thoại) -> nén nhẹ, giữ dải động kinh dị (LRA 11) -> −14 LUFS
ffmpeg -v error -y -i "$AU/mix.wav" -af "acompressor=threshold=-26dB:ratio=3:attack=4:release=140:makeup=4,\
alimiter=limit=0.72:attack=2:release=80,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000" -ar 48000 -t "$DUR" "$WORK/mix.wav"
cp "$AU/film.srt" "$WORK/film.srt"
python3 - "$AU/lines.json" "$DUR" > "$WORK/spec.json" <<'PY'
import json,sys
lines=json.load(open(sys.argv[1])); d=float(sys.argv[2])
print(json.dumps({"format":{"width":1920,"height":1080,"fps":24,"duration":d},"loudness_lufs":-14,
 "lines":[{"text":l["text"]} for l in lines],"sub_band":[330,260],"srt_name":"film.srt","mp4_name":"film.mp4"},ensure_ascii=False))
PY
t2=$(T)
ffmpeg -v error -y -i "$WORK/picture_legal.mp4" -i "$WORK/mix.wav" -map 0:v:0 -map 1:a:0 -t "$DUR" -c:v copy -c:a aac -b:a 192k "$WORK/av.mp4"
python3 "$SK/caption.py" "$WORK/av.mp4" --srt "$WORK/film.srt" --font "DejaVu Sans" --fonts-dir /usr/share/fonts/truetype/dejavu \
  --font-size 12 --bold --outline 1.2 --shadow 0.6 --position bottom --margin 24 --max-lines 2 --overwrite -o "$WORK/capt.mp4" --json-brief
python3 "$SK/loudness.py" "$WORK/capt.mp4" -I -14 --tp -1 --overwrite -o "$WORK/loud.mp4" --json-brief
ffmpeg -v error -y -i "$WORK/loud.mp4" -i "$WORK/film.srt" -map 0:v -map 0:a -map 1 -c copy -c:s mov_text \
  -metadata:s:s:0 language=vie -metadata:s:s:0 title="Tiếng Việt" \
  -bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0 \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -movflags +faststart \
  -metadata title="Bốn Mươi Chín Ngày — phim ngắn kinh dị" "$OUT/film.mp4"
t3=$(T)
cp "$WORK/film.srt" "$WORK/spec.json" "$AU/lines.json" "$AU/cue_sheet.json" "$AU/qa_score.json" "$OUT/" 2>/dev/null || true
python3 "$SK/check.py" "$OUT/film.mp4" --platform youtube --lufs -14 --levels bt709 --json > "$OUT/check.json" || true
python3 "$SK/look.py" "$OUT/film.mp4" --tiles 6x4 --overwrite -o "$OUT/contact.png" --json-brief || true
ffmpeg -v error -y -ss 62 -i "$OUT/film.mp4" -frames:v 1 -q:v 3 "$OUT/poster.jpg"
ffmpeg -v error -y -i "$OUT/film.mp4" -vf scale=1280:720 -c:v libx264 -crf 24 -preset veryfast -c:a aac -b:a 128k \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -movflags +faststart "$OUT/preview_720p.mp4"
echo "{\"picture_s\":$((t1-t0)),\"audio_s\":$((t2-t1)),\"mux_caption_loud_tag_s\":$((t3-t2))}" > "$OUT/timing_assemble.json"
python3 "$ROOT/runs/CP04-trailer15/scripts/qa.py" --shots "$OUT/spec.json" --out "$OUT"
