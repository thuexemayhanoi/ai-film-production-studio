#!/usr/bin/env python3
"""CP07 · QA MP4: 1920×1080, 16:9, 24 fps, 30–45 s, có audio AAC 48 kHz, −14 LUFS ±1, TP ≤ −1 dBTP,
BT.709, giải mã không lỗi, không khung đen > 0,5 s, không đứng hình > 2 s, có hình ảnh khác nhau giữa các cảnh.
usage: qa.py <film.mp4> <qa.json> [film.json]  (thoát 1 nếu FAIL)
Có film.json: thêm kiểm tra cảnh tối nhìn rõ (độ sáng + tương phản mỗi beat), độ mượt thân linh thú
(chênh lệch khung liên tiếp không có cú nhảy) và lời dẫn nghe rõ (dải tiếng nói nổi trên nền khi có lời dẫn)."""
import json, os, re, subprocess, sys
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
# khoảng thời lượng: theo manifest (±0,5 s) nếu có film.json, không thì 30–45 s; QA_DUR_MIN/MAX ghi đè
_M = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}
d_lo, d_hi = (_M['duration_s'] - 0.5, _M['duration_s'] + 0.5) if _M.get('duration_s') else (30.0, 45.0)
d_lo, d_hi = float(os.environ.get('QA_DUR_MIN', d_lo)), float(os.environ.get('QA_DUR_MAX', d_hi))
checks = {
    'size_1920x1080': (v['width'], v['height']) == (1920, 1080),
    'dar_16_9': v.get('display_aspect_ratio', '16:9') == '16:9',
    'fps_24': abs(num / den - 24) < 1e-3,
    f'duration_{d_lo:g}_{d_hi:g}': d_lo <= dur <= d_hi,
    'h264_yuv420p': v['codec_name'] == 'h264' and v.get('pix_fmt') == 'yuv420p',
    'bt709': v.get('color_primaries') == 'bt709' and v.get('color_transfer') == 'bt709' and v.get('color_space') == 'bt709',
    'audio_present': a is not None and a['codec_name'] == 'aac' and int(a['sample_rate']) == 48000,
    'loudness_-14': abs(I + 14) <= 1.0,
    'true_peak': TP <= -1.0,
    'decode_clean': dec == '',
    'no_black_gaps': 'black_start' not in bd,
    'no_freeze_2s': 'freeze_start' not in fz,
}
extra = {}
if len(sys.argv) > 3:
    import numpy as np
    M = json.load(open(sys.argv[3]))
    W2, H2 = 192, 108
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-vf', f'scale={W2}:{H2},format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    Y = np.frombuffer(raw, np.uint8).reshape(-1, H2, W2).astype(np.float32)
    fps = num / den
    beats = []
    for b in M['beats']:
        a0, a1 = int(b['start_s'] * fps), int((b['start_s'] + b['dur_s']) * fps)
        seg = Y[a0:a1]
        beats.append({'id': b['id'], 'kind': b['kind'], 'mean_luma': round(float(seg.mean()), 1), 'p5': round(float(np.percentile(seg, 5)), 1),
                      'p95': round(float(np.percentile(seg, 95)), 1), 'contrast_std': round(float(seg.std(axis=(1, 2)).mean()), 2)})
    darkest = min(beats, key=lambda x: x['mean_luma'])
    extra['beats_luma'] = beats
    checks['dark_scene_visible'] = darkest['mean_luma'] >= 60 and darkest['p95'] - darkest['p5'] >= 40
    C = M.get('creature') or {}
    if C:
        a0, a1 = int((C['t0'] + 1.0) * fps), int((C['t1'] - 1.0) * fps)
        d = np.abs(np.diff(Y[a0:a1], axis=0)).mean(axis=(1, 2))
        med = float(np.median(d)) + 1e-6; spike = float(d.max()) / med
        extra['creature_motion'] = {'frames': int(len(d)), 'median_diff': round(med, 3), 'max_diff': round(float(d.max()), 3), 'spike_ratio': round(spike, 2)}
        checks['creature_motion_smooth'] = spike < 4.0 and med > 0.02
    n = M.get('narration') or {}
    if n.get('dur_s'):
        def band_rms(t0, t1):
            o = run(['ffmpeg', '-hide_banner', '-ss', str(t0), '-to', str(t1), '-i', f, '-map', '0:a', '-af', 'highpass=f=300,lowpass=f=3400,volumedetect', '-f', 'null', '-']).stderr
            return float(re.findall(r'mean_volume: (-?[\d.]+) dB', o)[-1])
        ns, ne = n['start_s'] + 0.3, n['start_s'] + n['dur_s'] - 0.3
        v_in = band_rms(ns, ne); v_out = band_rms(max(0, ns - 2.5), ns - 0.3) if ns > 3 else band_rms(ne + 0.5, ne + 3)
        extra['narration'] = {'speech_band_db': v_in, 'bed_band_db': v_out, 'lift_db': round(v_in - v_out, 1)}
        st = os.environ.get('AUDIO_STATUS')
        snr = json.load(open(st)).get('speech_snr_db') if st and os.path.exists(st) else None
        extra['narration']['speech_snr_db'] = snr
        checks['narration_clear'] = (snr >= 10) if snr is not None else (v_in - v_out >= 6)
res = {'file': f, 'duration_s': round(dur, 3), 'frames': int(v.get('nb_frames', 0)), 'width': v['width'], 'height': v['height'],
       'fps': round(num / den, 3), 'video_codec': v['codec_name'], 'audio': a and {'codec': a['codec_name'], 'sr': a['sample_rate'], 'ch': a['channels']},
       'lufs_i': I, 'true_peak_dbtp': TP, 'decode_errors': dec[:500],
       'black': re.findall(r'black_start:[\d.]+ black_end:[\d.]+', bd), 'freeze': re.findall(r'freeze_start: [\d.]+', fz),
       'long_silences': re.findall(r'silence_start: [\d.]+', sil), 'size_mb': round(int(pr['format']['size']) / 1e6, 2),
       'checks': checks, **extra, 'pass': all(checks.values())}
open(out, 'w').write(json.dumps(res, ensure_ascii=False, indent=1))
print('QA', 'PASS' if res['pass'] else 'FAIL', json.dumps({k: x for k, x in checks.items() if not x} or checks))
sys.exit(0 if res['pass'] else 1)
