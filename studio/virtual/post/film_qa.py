#!/usr/bin/env python3
"""QA phim giao: định dạng, màu, âm lượng, khung đen, đồng bộ tiếng–hình (đo thật trên tệp giao).

  film_qa.py --edl <edl.json> --mp4 <phim.mp4> [--cues cues.json] [--lipsync lipsync.json] -o qa.json
"""
import argparse, json, re, subprocess, sys, unicodedata, wave
from pathlib import Path
import numpy as np


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--edl', required=True); ap.add_argument('--mp4', required=True)
    ap.add_argument('--cues'); ap.add_argument('--sound'); ap.add_argument('--srt'); ap.add_argument('-o', '--out', required=True)
    a = ap.parse_args()
    E = json.loads(Path(a.edl).read_text(encoding='utf-8')); F = E['format']; fps = E['fps']
    n_exp = E['frames'][1] - E['frames'][0]
    rows = []
    def row(k, ok, val, want): rows.append({'check': k, 'result': 'PASS' if ok else 'FAIL', 'value': val, 'want': want})
    pr = json.loads(run(['ffprobe', '-v', 'error', '-count_frames', '-show_streams', '-show_format', '-of', 'json', a.mp4]).stdout)
    v = next(s for s in pr['streams'] if s['codec_type'] == 'video'); au = next((s for s in pr['streams'] if s['codec_type'] == 'audio'), None)
    row('codec', v['codec_name'] == 'h264', v['codec_name'], 'h264')
    row('size', (v['width'], v['height']) == (F['width'], F['height']), f"{v['width']}x{v['height']}", f"{F['width']}x{F['height']}")
    num, den = map(int, v['r_frame_rate'].split('/')); row('fps', abs(num / den - fps) < 1e-3, num / den, fps)
    row('frames', int(v.get('nb_read_frames', 0)) == n_exp, int(v.get('nb_read_frames', 0)), n_exp)
    row('pix_fmt', v.get('pix_fmt') == 'yuv420p', v.get('pix_fmt'), 'yuv420p')
    tags = {k: v.get(k) for k in ('color_space', 'color_primaries', 'color_transfer')}
    row('bt709', all(t == 'bt709' for t in tags.values()), tags, 'bt709 ×3')
    row('audio', bool(au) and au['codec_name'] == 'aac' and int(au['sample_rate']) == 48000 and au['channels'] == 2,
        au and f"{au['codec_name']} {au['sample_rate']} Hz {au['channels']}ch", 'aac 48000 Hz 2ch')
    vd, ad = float(v.get('duration', 0)), float(au.get('duration', 0)) if au else 0
    row('av_duration', abs(vd - ad) <= 1.5 / fps, {'video': vd, 'audio': ad}, '≤ 1,5 khung')
    r = run(['ffmpeg', '-hide_banner', '-nostdin', '-i', a.mp4, '-af', 'ebur128=peak=true', '-f', 'null', '-'])
    I = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)[-1]); tp = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r.stderr)[-1])
    row('loudness', abs(I - F['lufs']) <= 0.5, I, f"{F['lufs']} ± 0,5 LUFS")
    row('true_peak', tp <= F['true_peak'] + 0.1, tp, f"≤ {F['true_peak']} dBTP")
    r = run(['ffmpeg', '-hide_banner', '-nostdin', '-i', a.mp4, '-vf', 'blackdetect=d=0.25:pix_th=0.04', '-an', '-f', 'null', '-'])
    blacks = re.findall(r'black_start:([\d.]+) black_end:([\d.]+)', r.stderr)
    row('no_black', not blacks, blacks, 'không đoạn đen ≥ 0,25 s')
    # đồng bộ: đo onset trong âm thanh đã giao so với khung hành động
    if a.cues:
        C = json.loads(Path(a.cues).read_text(encoding='utf-8')); off = C['frames'][0]
        wav = Path(a.out).with_name('qa_audio.wav')
        run(['ffmpeg', '-y', '-v', 'error', '-i', a.mp4, '-ac', '1', '-ar', '48000', str(wav)])
        with wave.open(str(wav)) as w: x = np.frombuffer(w.readframes(w.getnframes()), '<i2').astype(np.float32) / 32768
        # chỉ đo dải 60–1800 Hz (bước chân, then cửa); dế/chim 3–6 kHz không được che onset
        tt = np.arange(-63, 64); lp = np.sinc(2 * 1800 / 48000 * tt) * np.hanning(len(tt)); lp /= lp.sum()
        xb = np.convolve(x, lp, mode='same')
        hp = np.diff(xb, prepend=0)  # nhấn quá độ
        hop = 48000 // 240  # lưới 1/240 s
        e = np.array([np.sqrt(np.mean(hp[i:i + hop] ** 2)) for i in range(0, len(hp) - hop, hop)])
        offs, masked = [], []
        talk = []  # khoảng có thoại: onset thoại trùng dải tần bước chân → không đo được, tính là bị che
        if a.sound:
            S0 = json.loads(Path(a.sound).read_text(encoding='utf-8'))
            for d in S0.get('dialogue', []):
                wp = Path(d['wav']) if Path(d['wav']).is_absolute() else Path(a.sound).parent / d['wav']
                try:
                    with wave.open(str(wp)) as w_: dd = w_.getnframes() / w_.getframerate()
                except Exception: continue
                t0 = float(d['start_s']) + float(d.get('delay_s', 0)); talk.append((t0 - 0.05, t0 + dd + 0.05))
        allf = sorted([c['frame'] for c in C['footfalls']] + [d['frame'] for d in C['door'] if d['kind'].startswith('latch')])
        dense = []  # cue cách cue trước < 8 khung: cửa sổ ±4 khung không tách được onset → đo theo cue đầu nhóm
        for idx_, f in enumerate(allf):
            if idx_ and f - allf[idx_ - 1] < 8:
                dense.append(f); continue
            t = (f - off) / fps; i0, i1 = int((t - 4 / fps) * 240), int((t + 4 / fps) * 240)
            if any(a_ <= t <= b_ for a_, b_ in talk):
                masked.append(f); continue
            seg = e[max(0, i0):i1]
            if len(seg) == 0: continue
            base = np.median(e[max(0, i0 - 240):max(1, i0)]) if i0 > 0 else 0
            # tiếng bị che (thoại/hiệu ứng to hơn đang kêu ngay trước cue): không đo được onset → ghi riêng, không tính là đạt
            pre = e[max(0, i0):max(0, i0) + 8]
            if len(pre) and seg.max() < 1.5 * max(base, pre.max()):
                masked.append(f); continue
            k = int(np.argmax(seg > base + 0.5 * (seg.max() - base))) + max(0, i0)
            offs.append(round((k / 240 - t) * fps, 2))
        mx = max((abs(o) for o in offs), default=None)
        okm = len(masked) <= max(1, (len(offs) + len(masked)) // 5)  # che quá 20 % cue → mix sai, coi là lỗi
        row('sync_foley', mx is not None and mx <= 2 and okm,
            {'max_offset_frames': mx, 'measured': len(offs), 'masked_frames': masked, 'dense_frames': dense, 'offsets': offs},
            '≤ 2 khung; cue bị che ≤ 20 %')
    if a.sound:
        S = json.loads(Path(a.sound).read_text(encoding='utf-8'))
        for d in S.get('dialogue', []):
            subs = E.get('subtitles', [])
            sub = next((s for s in subs if d.get('line_id') and s.get('line_id') == d.get('line_id')), None)
            if sub is None and subs:  # EDL cũ không có line_id: lấy phụ đề gần nhất
                sub = min(subs, key=lambda s: abs(s['start_f'] - E['frames'][0] - d['start_s'] * fps))
            if sub:
                off = abs(sub['start_f'] - E['frames'][0] - d['start_s'] * fps)
                row(f"sync_sub_{d['line_id']}", off <= 2, round(off, 2), 'phụ đề lệch thoại ≤ 2 khung')
    if a.srt:
        t = Path(a.srt).read_text(encoding='utf-8')
        row('srt_nfc', t == unicodedata.normalize('NFC', t) and all(s['text'] in t for s in E.get('subtitles', [])), len(t), 'NFC, khớp kịch bản')
    ok = all(r['result'] == 'PASS' for r in rows)
    Path(a.out).write_text(json.dumps({'mp4': a.mp4, 'ok': ok, 'checks': rows}, ensure_ascii=False, indent=1), encoding='utf-8')
    for r_ in rows: print(r_['result'], r_['check'], json.dumps(r_['value'], ensure_ascii=False)[:160])
    print('QA', 'PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
