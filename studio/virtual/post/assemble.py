#!/usr/bin/env python3
"""Ghép phim theo EDL: khung đã render của từng góc máy → H.264 BT.709 + âm thanh master −14 LUFS + SRT.

  assemble.py --edl films/BAIDAU_A60/edit/A04_slice.edl.json --frames-root runs/VS04a-a04-slice --out runs/VS04a-a04-slice/out

Khung của đoạn (cam, [a,b)) được tìm trong <frames-root>/hd_<cam>_<a>/frame_%06d.png (đặt tên theo render.mjs).
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        sys.exit(f'Lỗi lệnh: {" ".join(map(str, cmd))[:300]}\n{r.stderr[-1500:]}')
    return r


def srt_time(f, fps):
    ms = round(f / fps * 1000)
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--edl', required=True); ap.add_argument('--frames-root', required=True); ap.add_argument('--out', required=True)
    a = ap.parse_args()
    edl_p = (ROOT / a.edl) if not os.path.isabs(a.edl) else Path(a.edl)
    E = json.loads(edl_p.read_text(encoding='utf-8'))
    fr_root = Path(a.frames_root).resolve(); out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)
    fps, F = E['fps'], E['format']
    seq = out / 'seq'; shutil.rmtree(seq, ignore_errors=True); seq.mkdir()
    # 1) chuỗi khung liền theo EDL (symlink, kiểm đủ khung, không chồng/hở)
    expect = E['frames'][0]; i = 0
    for s in E['segments']:
        a0, a1 = s['frames']
        if a0 != expect: sys.exit(f'EDL hở/chồng tại khung {expect} (đoạn bắt đầu {a0})')
        src = fr_root / f"hd_{s['cam']}_{a0}"
        for f in range(a0, a1):
            p = src / f'frame_{f:06d}.png'
            if not p.exists(): sys.exit(f'Thiếu khung {p}')
            os.symlink(p, seq / f'{i:06d}.png'); i += 1
        expect = a1
    if expect != E['frames'][1]: sys.exit(f'EDL dừng ở {expect}, cần {E["frames"][1]}')
    n = i; dur = n / fps
    # 2) âm thanh: mix → loudnorm 2 lượt (−14 LUFS, TP −1.5 dBTP, 48 kHz)
    snd = ROOT / E['sound']
    mix = out / 'mix.wav'
    sh([sys.executable, str(Path(__file__).with_name('sound.py')), 'mix', '--spec', str(snd), '-o', str(mix)])
    L, TP = F['lufs'], F['true_peak']
    master = out / 'master.wav'

    def meter(path):  # EBU R128 integrated + true peak (cùng thước với film_qa.py)
        r = subprocess.run(['ffmpeg', '-hide_banner', '-nostdin', '-i', str(path), '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True)
        return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr)[-1]), float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r.stderr)[-1])

    I0, P0 = meter(mix)
    m = {'input_i': I0, 'input_tp': P0, 'limiter': False}
    src = mix

    def aac_tp(path):  # đỉnh thật SAU khi mã hoá AAC 192k (cùng tham số với bước ghép mp4)
        tmp = out / '_tp_check.m4a'
        sh(['ffmpeg', '-y', '-hide_banner', '-nostdin', '-v', 'error', '-i', str(path), '-c:a', 'aac', '-b:a', '192k', str(tmp)])
        v = meter(tmp)
        tmp.unlink(missing_ok=True)
        return v

    # Vòng kín: khuếch đại tuyến tính + limiter 192 kHz; trần limiter hạ dần nếu AAC vượt đỉnh
    # (phim kinh dị có nền rất nhỏ và thoại nổi → dải động rộng, AAC dễ vượt 1–1,5 dB).
    ceil = TP - 1.0
    MAX_EXTRA_DB = 6.0  # limiter ép quá mức này là méo nghe rõ → dừng, báo sửa mix
    gain = L - I0
    for outer in range(4):
        for it in range(8):
            chain = f'volume={gain:.3f}dB'
            if P0 + gain > ceil - 0.2:
                chain += f',aresample=192000,alimiter=limit={10 ** (ceil / 20):.4f}:attack=1:release=50:level=disabled'
                m['limiter'] = True
            sh(['ffmpeg', '-y', '-hide_banner', '-nostdin', '-i', str(src), '-af', chain + ',aresample=48000', '-c:a', 'pcm_s16le', str(master)])
            I1, P1 = meter(master)
            m.update(output_i=I1, output_tp=P1, gain_db=round(gain, 2), passes=m.get('passes', 0) + 1)
            if abs(I1 - L) <= 0.2 and P1 <= TP: break
            gain += (L - I1)
            if gain - (L - I0) > MAX_EXTRA_DB:
                raise SystemExit(f'Mix có dải động quá rộng: để đạt {L} LUFS phải khuếch đại thêm {gain - (L - I0):.1f} dB '
                                 f'qua limiter (giới hạn {MAX_EXTRA_DB} dB). Sửa mix: tăng nền/foley hoặc giảm đỉnh thoại '
                                 f'(input I {I0} LUFS, TP {P0} dBTP).')
        Ia, Pa = aac_tp(master)
        m.update(aac_i=Ia, aac_tp=Pa, limiter_ceiling_db=round(ceil, 2))
        if Pa <= TP - 0.1 and abs(Ia - L) <= 0.4: break
        if Pa > TP - 0.1: ceil -= (Pa - (TP - 0.1)) + 0.2
    # 3) phụ đề SRT (chữ kịch bản, NFC)
    import unicodedata
    srt = out / 'subtitles.srt'
    lines = []
    for k, sub in enumerate(E.get('subtitles', []), 1):
        lines += [str(k), f"{srt_time(sub['start_f'] - E['frames'][0], fps)} --> {srt_time(min(sub['end_f'], E['frames'][1]) - E['frames'][0], fps)}", unicodedata.normalize('NFC', sub['text']), '']
    srt.write_text('\n'.join(lines), encoding='utf-8')
    # 4) video H.264 yuv420p BT.709 + AAC 48 kHz, faststart
    mp4 = out / f"{E['edit_id']}.mp4"
    # nhãn chữ in thẳng vào hình (ví dụ "Truyện hư cấu"): hiện trong [start_f, end_f), mờ vào/ra 0,4 s
    vf_lab = ''
    font = next((f for f in (os.environ.get('VD_FONT', ''), '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf') if f and os.path.exists(f)), None)
    for lab in E.get('labels', []):
        a0, a1 = lab['start_f'] - E['frames'][0], lab['end_f'] - E['frames'][0]
        t = lab['text'].replace('\\', '\\\\').replace("'", '’').replace('%', '\\%').replace(':', '\\:')
        fs = max(18, F['height'] // 30); y = f'h-{fs * 3}' if lab.get('pos', 'bottom') == 'bottom' else f'{fs * 2}'
        fade = f"if(lt(n,{a0}+10),(n-{a0})/10,if(gt(n,{a1}-10),({a1}-n)/10,1))"
        vf_lab += (f",drawtext={'fontfile=' + font + ':' if font else ''}text='{t}':fontsize={fs}:fontcolor=white:alpha='{fade}':"
                   f"box=1:boxcolor=black@0.45:boxborderw={fs // 3}:x=(w-text_w)/2:y={y}:enable='between(n,{a0},{a1 - 1})'")
    sh(['ffmpeg', '-y', '-hide_banner', '-nostdin', '-framerate', str(fps), '-i', str(seq / '%06d.png'), '-i', str(master),
        '-vf', f"scale={F['width']}:{F['height']}:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p" + vf_lab,
        '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
        '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-ac', '2', '-t', f'{dur:.4f}', '-movflags', '+faststart', str(mp4)])
    shutil.rmtree(seq)
    print(json.dumps({'ok': True, 'mp4': str(mp4), 'frames': n, 'duration_s': dur, 'loudnorm_input': m}, ensure_ascii=False))


if __name__ == '__main__':
    main()
