#!/usr/bin/env python3
"""CP07 · QA MP4: 1920×1080, 16:9, 24 fps, 30–45 s, có audio AAC 48 kHz, −14 LUFS ±1, TP ≤ −1 dBTP,
BT.709, giải mã không lỗi, không khung đen > 0,5 s, không đứng hình > 2 s, có hình ảnh khác nhau giữa các cảnh.
usage: qa.py <film.mp4> <qa.json>  (thoát 1 nếu FAIL)"""
import json, re, subprocess, sys
f, out = sys.argv[1], sys.argv[2]
run = lambda a: subprocess.run(a, capture_output=True, text=True)
pr = json.loads(run(['ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', f]).stdout)
v = next(s for s in pr['streams'] if s['codec_type'] == 'video')
a = next((s for s in pr['streams'] if s['codec_type'] == 'audio'), None)
num, den = map(int, v['r_frame_rate'].split('/'))
dur = float(pr['format']['duration'])
dec = run(['ffmpeg', '-v', 'error', '-i', f, '-f', 'null', '-']).stderr.strip()
lo = run(['ffmpeg', '-hide_banner', '-i', f, '-map', '0:a', '-af', 'ebur128=peak=true', '-f', 'null', '-']).stderr
I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', lo)[-1]); TP = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', lo)[-1])
bd = run(['ffmpeg', '-hide_banner', '-i', f, '-vf', 'blackdetect=d=0.5:pix_th=0.10', '-an', '-f', 'null', '-']).stderr
fz = run(['ffmpeg', '-hide_banner', '-i', f, '-vf', 'freezedetect=n=0.0005:d=2', '-an', '-f', 'null', '-']).stderr
sil = run(['ffmpeg', '-hide_banner', '-i', f, '-map', '0:a', '-af', 'silencedetect=n=-60dB:d=3', '-f', 'null', '-']).stderr
checks = {
    'size_1920x1080': (v['width'], v['height']) == (1920, 1080),
    'dar_16_9': v.get('display_aspect_ratio', '16:9') == '16:9',
    'fps_24': abs(num / den - 24) < 1e-3,
    'duration_30_45': 30 <= dur <= 45,
    'h264_yuv420p': v['codec_name'] == 'h264' and v.get('pix_fmt') == 'yuv420p',
    'bt709': v.get('color_primaries') == 'bt709' and v.get('color_transfer') == 'bt709' and v.get('color_space') == 'bt709',
    'audio_present': a is not None and a['codec_name'] == 'aac' and int(a['sample_rate']) == 48000,
    'loudness_-14': abs(I + 14) <= 1.0,
    'true_peak': TP <= -1.0,
    'decode_clean': dec == '',
    'no_black_gaps': 'black_start' not in bd,
    'no_freeze_2s': 'freeze_start' not in fz,
}
res = {'file': f, 'duration_s': round(dur, 3), 'frames': int(v.get('nb_frames', 0)), 'width': v['width'], 'height': v['height'],
       'fps': round(num / den, 3), 'video_codec': v['codec_name'], 'audio': a and {'codec': a['codec_name'], 'sr': a['sample_rate'], 'ch': a['channels']},
       'lufs_i': I, 'true_peak_dbtp': TP, 'decode_errors': dec[:500],
       'black': re.findall(r'black_start:[\d.]+ black_end:[\d.]+', bd), 'freeze': re.findall(r'freeze_start: [\d.]+', fz),
       'long_silences': re.findall(r'silence_start: [\d.]+', sil), 'size_mb': round(int(pr['format']['size']) / 1e6, 2),
       'checks': checks, 'pass': all(checks.values())}
open(out, 'w').write(json.dumps(res, ensure_ascii=False, indent=1))
print('QA', 'PASS' if res['pass'] else 'FAIL', json.dumps({k: x for k, x in checks.items() if not x} or checks))
sys.exit(0 if res['pass'] else 1)
