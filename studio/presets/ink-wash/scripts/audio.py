#!/usr/bin/env python3
"""Preset ink-wash · âm thanh (dùng lại từ CP07) — tổng hợp offline từ manifest, không tải mẫu âm nào.

- Nền nước: brown noise lọc thấp + sóng vỗ bờ (water_lap) + giọt nước (drip) + gió lau (wind_reeds).
- Nhạc: đàn bầu mô phỏng (dây gảy bồi âm + luyến), cổ cầm gảy thưa, ngũ cung; trống trầm, chiêng nhỏ.
  Dây gảy dùng pluck.py của Lemo-Opuscar (MIT). "silence" = im lặng thật (STYLE.md: silence is literal).
- Lời dẫn: edge-tts vi-VN (chính) → Piper vi_VN (dự phòng) → không lời (ghi trạng thái).
- Ducking ~8 dB dưới lời dẫn. Xuất out/audio/premix.wav (48 kHz stereo, chưa master), out/audio/status.json,
  và ghi narration.dur_s vào film.json để phụ đề khớp tiếng.
usage: audio.py <film.json> <outdir>
"""
import json, os, subprocess, sys, shutil, tempfile
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).parent / 'lemo_audio'))
from sfx import SR  # 48000
import pluck as P

rng = np.random.default_rng(1797)
FILM, OUT = Path(sys.argv[1]), Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
M = json.loads(FILM.read_text())
T = float(M['duration_s']); N = int(T * SR)

def sos(kind, f, o=2): return butter(o, f, kind, fs=SR, output='sos')
def filt(x, kind, f, o=2): return sosfilt(sos(kind, f, o), x)
def place(buf, x, t, g=1.0):
    s = int(t * SR); e = min(len(buf), s + len(x))
    if s < len(buf) and e > s: buf[s:e] += g * x[:e - s]

def lap(v=1.0):           # sóng vỗ bờ: tiếng ồn dải 200–1400 Hz, đường bao bật nhanh tắt chậm
    d = 1.6 + rng.random() * .8; n = int(d * SR); t = np.arange(n) / SR
    env = (1 - np.exp(-t / .12)) * np.exp(-t / (.35 + rng.random() * .25))
    return v * filt(rng.standard_normal(n), 'bandpass', [180, 1300]) * env * 1.6
def drip(v=1.0):          # giọt nước: sin trượt lên + vòng vang ngắn
    d = .35; n = int(d * SR); t = np.arange(n) / SR
    f = 900 + 1500 * (t / d) ** .6
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .045)
    return v * .5 * x
def wind(d, v=1.0):       # gió qua lau: ồn dải cao, đường bao thở chậm
    n = int(d * SR); t = np.arange(n) / SR
    env = np.clip(np.sin(np.pi * t / d), 0, 1) ** 1.5 * (.7 + .3 * np.sin(2 * np.pi * t / 2.7))
    return v * filt(rng.standard_normal(n), 'bandpass', [1400, 5200]) * env * .5
def drum_low(v=1.0):      # trống trầm: sin 52 Hz trượt xuống + da trống
    d = 2.8; n = int(d * SR); t = np.arange(n) / SR
    f = 52 + 30 * np.exp(-t / .05)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / .7)
    skin = filt(rng.standard_normal(n), 'lowpass', 400) * np.exp(-t / .04) * .4
    return v * (body + skin)
def gong_small(v=1.0):    # chiêng nhỏ: các thành phần không hòa âm, tắt dài
    d = 5.0; n = int(d * SR); t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t / tau)
            for f, a, tau in [(311, 1, 2.6), (622 * 1.013, .5, 1.6), (933 * .985, .35, 1.1), (1450, .2, .6), (2100, .1, .35)])
    x *= (1 + .08 * np.sin(2 * np.pi * 3.2 * t))
    return v * .35 * x * (1 - np.exp(-t / .004))

# Ngũ cung điệu Bắc trên Rê: D E G A B
DANBAU = [('D4', 'A4'), ('A3', 'D4')]   # đàn bầu: nốt mở, luyến lên rồi trả về; lần sau hạ quãng
def danbau(i, v=1.0):
    a, b = DANBAU[min(i, len(DANBAU) - 1)]
    step = P.midi(b) - P.midi(a)
    x = P.pluck('guqin', a, 4.5, vel=.6, harmonic=True, bend=[(0.0, 0), (0.9, 0), (1.6, step), (3.0, step), (3.8, step - 2)], vib=(5.2, .35, 1.7), t60=6)
    return v * x
def guqin3(v=1.0):        # cổ cầm: ba nốt thưa
    out = np.zeros(int(6 * SR), np.float32)
    for k, (p, t) in enumerate([('A3', 0), ('G3', 1.7), ('D3', 3.6)]):
        place(out, P.pluck('guqin', p, 2.5, vel=.55 - k * .05, vib=(4.5, .15, .8)), t)
    return v * out

bed = np.zeros(N); music = np.zeros(N); fx = np.zeros(N)
mute = np.ones(N)          # vùng im lặng thật
events = []
db_i = 0
# manifest preset: sfx là danh sách tuyệt đối {at_s, kind, gain, until_s?}; mỗi sự kiện nền kéo tới sự kiện kế tiếp
SFXL = sorted(M.get('sfx', []), key=lambda e: e['at_s'])
def next_at(t):
    nx = [e['at_s'] for e in SFXL if e['at_s'] > t + 1e-3]
    return min(nx) if nx else T
for ev in SFXL:
    t, k, g = float(ev['at_s']), ev['kind'], float(ev.get('gain', .5))
    t1 = max(t + 2.0, next_at(t))
    events.append({'t': round(t, 2), 'kind': k, 'gain': g})
    if k == 'water_lap':
        for j in range(int((t1 - t) / 2.3) + 1): place(bed, lap(g), t + j * 2.3 + rng.random() * .8)
    elif k == 'drip': place(fx, drip(g * 1.4), t)
    elif k == 'wind_reeds': place(bed, wind(min(6, t1 - t + 1), g * 1.2), t)
    elif k == 'danbau': place(music, danbau(db_i, g * 2.4), t); db_i += 1
    elif k == 'guqin': place(music, guqin3(g * 2.4), t)
    elif k == 'drum_low': place(fx, drum_low(g), t)
    elif k == 'gong_small': place(fx, gong_small(g * 1.6), t)
    elif k == 'silence':
        u = float(ev.get('until_s', t1)); a, b = int(t * SR), min(N, int(u * SR)); r = int(.6 * SR)
        if b > a:
            ramp = np.zeros(b - a); m_ = min(r, len(ramp)); ramp[:m_] = np.linspace(1, 0, m_)
            ramp[-m_:] = np.maximum(ramp[-m_:], np.linspace(0, 1, m_))
            mute[a:b] = np.minimum(mute[a:b], np.maximum(ramp, .03))

# nền nước liên tục rất nhỏ (brown noise lọc thấp) để mặt sông "thở"
br = np.cumsum(rng.standard_normal(N)); br -= filt(br, 'lowpass', .5, 1); br = filt(br, 'lowpass', 500)
br *= .25 / (np.abs(br).max() + 1e-9) * (.75 + .25 * np.sin(2 * np.pi * np.arange(N) / SR / 7))
bed += br

# ——— Lời dẫn ———
nar = M['narration']; nar_state, voice = 'none', None
tmp = Path(tempfile.mkdtemp())
raw = tmp / 'nar.mp3'
try:
    subprocess.run([sys.executable, '-m', 'edge_tts', '--voice', 'vi-VN-NamMinhNeural', '--rate=-18%', '--pitch=-6Hz',
                    '--text', nar['text'], '--write-media', str(raw)], check=True, timeout=120, capture_output=True)
    nar_state, voice = 'edge-tts', 'vi-VN-NamMinhNeural (rate -18%, pitch -6Hz)'
except Exception as e:
    print('WARN edge-tts:', str(e)[:200])
    model = os.environ.get('PIPER_MODEL', '')
    if shutil.which('piper') and model and Path(model).exists():
        try:
            raw = tmp / 'nar.wav'
            subprocess.run(['piper', '-m', model, '-f', str(raw), '--length-scale', '1.55', '--sentence-silence', '0.4'], input=nar['text'].encode(), check=True, timeout=300)
            nar_state, voice = 'piper', Path(model).name
        except Exception as e2: print('WARN piper:', str(e2)[:200])
voice_track = np.zeros(N); nar_dur = 0.0
if nar_state != 'none':
    wav = tmp / 'nar48.wav'
    # làm ấm giọng: lọc thấp nhẹ, cắt rít, chút vang phòng
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', str(raw), '-af',
                    'highpass=f=70,lowpass=f=9000,equalizer=f=220:t=q:w=1:g=2,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=200,aecho=0.8:0.5:38:0.12',
                    '-ar', str(SR), '-ac', '1', str(wav)], check=True)
    sr, v = wavfile.read(wav); v = v.astype(np.float64) / 32768
    nar_dur = len(v) / SR
    # chuẩn hoá giọng theo RMS phần có tiếng (edge-tts và Piper ra mức rất khác nhau): ~−18 dBFS RMS, đỉnh ≤ 0,95
    act = v[np.abs(v) > 0.05 * (np.abs(v).max() + 1e-9)]
    v = v * (0.125 / (np.sqrt(np.mean(act ** 2)) + 1e-9)); v *= min(1.0, 0.95 / (np.abs(v).max() + 1e-9))
    place(voice_track, v, float(nar['start_s']))

# ——— Trộn: duck nền + nhạc 8 dB dưới lời dẫn ———
env = np.abs(voice_track); w = int(.25 * SR)
env = np.convolve(env, np.ones(w) / w, 'same'); env = np.clip(env / (env.max() + 1e-9) * 4, 0, 1)
duck = 10 ** (-14 * env / 20)
mix_m = (bed * .32 + music * .65) * duck * mute + fx * .9 * np.maximum(mute, .9) * (.45 + .55 * duck)   # hiệu ứng cũng nhường lời dẫn (~−5 dB)
# đuôi: tắt dần 1,2 s cuối
tail = int(1.2 * SR); mix_m[-tail:] *= np.linspace(1, 0, tail); voice_track[-tail:] *= np.linspace(1, 0, tail)
# stereo: nền rộng (trễ nhỏ kênh phải), lời dẫn giữa
d = int(.011 * SR)
L = mix_m + voice_track; R = np.concatenate([np.zeros(d), mix_m[:-d]]) * .96 + voice_track
snr_db = None
if nar_dur:  # tỷ lệ giọng/nền trong khung lời dẫn, đo trên track riêng trước khi trộn (dải tiếng nói 300–3400 Hz)
    a_, b_ = int(float(nar['start_s']) * SR), int((float(nar['start_s']) + nar_dur) * SR)
    sb = sos('bandpass', [300, 3400], 4)
    vr = np.sqrt(np.mean(sosfilt(sb, voice_track[a_:b_]) ** 2)) + 1e-12; br_ = np.sqrt(np.mean(sosfilt(sb, mix_m[a_:b_]) ** 2)) + 1e-12
    snr_db = round(20 * np.log10(vr / br_), 1)
st = np.stack([L, R], 1); st *= .5 / (np.abs(st).max() + 1e-9)
wavfile.write(OUT / 'premix.wav', SR, (st * 32767).astype(np.int16))

M['narration']['dur_s'] = round(nar_dur, 2) if nar_dur else None
FILM.write_text(json.dumps(M, ensure_ascii=False, indent=1))
status = {'narration': nar_state, 'voice': voice, 'narration_s': round(nar_dur, 2), 'narration_start_s': nar['start_s'],
          'duration_s': T, 'speech_snr_db': snr_db, 'events': events, 'duck_db': 14, 'note': 'premix chưa master; master −14 LUFS ở bước assemble'}
(OUT / 'status.json').write_text(json.dumps(status, ensure_ascii=False, indent=1))
print('AUDIO', json.dumps({k: status[k] for k in ('narration', 'voice', 'narration_s')}, ensure_ascii=False))
if nar_state == 'none': sys.exit(0)
