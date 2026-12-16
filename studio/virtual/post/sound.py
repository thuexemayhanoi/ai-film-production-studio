#!/usr/bin/env python3
"""Âm thanh phim trường (CPU, offline, tất định, chỉ numpy + stdlib).

  sound.py lipsync --wav thoai.wav --start-s 13.0 --actor MAI [--fps 24] -o lipsync.json
  sound.py mix --spec sound_spec.json -o mix.wav

lipsync: độ mở miệng theo năng lượng giọng (RMS mỗi khung), thời gian = giây cục bộ của lần diễn.
mix: tổng hợp foley (bước chân theo vật liệu, then cửa, bản lề, đặt đèn), nền đêm (dế, gió),
     đặt thoại, phòng vang nhẹ trong nhà; xuất WAV 48 kHz stereo. Master −14 LUFS làm ở bước ghép.
"""
import argparse, json, math, sys, wave, zlib
from pathlib import Path
import numpy as np

SR = 48000


def rng(tag):  # tất định theo nhãn
    return np.random.default_rng(zlib.crc32(tag.encode()) ^ 1642)


def read_wav(path):
    with wave.open(str(path), 'rb') as w:
        sr, ch, sw, n = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        raise SystemExit(f'{path}: chỉ hỗ trợ PCM 16-bit (đang là {8*sw}-bit)')
    x = np.frombuffer(raw, dtype='<i2').astype(np.float32) / 32768.0
    x = x.reshape(-1, ch).mean(axis=1)
    if sr != SR:  # nội suy tuyến tính đơn giản (thoại VieNeu đã là 48 kHz)
        t = np.arange(0, len(x) / sr, 1 / SR)
        x = np.interp(t, np.arange(len(x)) / sr, x).astype(np.float32)
    return x


def write_wav(path, st):
    st = np.clip(st, -1, 1)
    pcm = (st * 32767).astype('<i2')
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def onepole(x, fc, hp=False):
    a = math.exp(-2 * math.pi * fc / SR)
    y = np.empty_like(x); s = 0.0
    for i in range(len(x)):  # mẫu ngắn (foley) nên vòng lặp chấp nhận được
        s = (1 - a) * x[i] + a * s; y[i] = s
    return x - y if hp else y


def bandnoise(n, lo, hi, tag):
    x = rng(tag).standard_normal(n).astype(np.float32)
    return onepole(onepole(x, hi), lo, hp=True)


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


# ---------- foley ----------
def footstep(floor, tag):
    n = int(0.16 * SR)
    lo, hi, dec, thump = {'tile': (900, 6000, 0.018, 0.5), 'brick': (500, 4200, 0.025, 0.8), 'earth': (150, 1800, 0.035, 1.0)}.get(floor, (500, 4000, 0.025, 0.8))
    heel = bandnoise(n, lo, hi, tag) * env(n, 0.001, dec)
    t = np.arange(n) / SR
    low = np.sin(2 * math.pi * 85 * t) * env(n, 0.002, 0.03) * thump
    toe = np.zeros(n, np.float32); k = int(0.07 * SR)  # mũi bàn chân nhẹ hơn, trễ 70 ms
    toe[k:] = bandnoise(n - k, lo, hi, tag + 't') * env(n - k, 0.001, dec * 0.8) * 0.45
    return (heel + toe + low * 0.6) * 0.5


def latch(kind, tag):
    n = int(0.12 * SR); t = np.arange(n) / SR
    knock = bandnoise(n, 700, 3500, tag) * env(n, 0.0005, 0.012)
    res = np.sin(2 * math.pi * (420 if kind == 'latch_lift' else 340) * t) * env(n, 0.001, 0.04) * 0.4
    return (knock + res) * 0.8


def creak(dur, tag):
    n = int(dur * SR); t = np.arange(n) / SR; r = rng(tag)
    f = 170 + 90 * np.sin(2 * math.pi * 0.7 * t) + 25 * np.cumsum(r.standard_normal(n)) / math.sqrt(SR) * 4
    ph = 2 * math.pi * np.cumsum(f) / SR
    saw = 2 * ((ph / (2 * math.pi)) % 1) - 1
    stick = 0.55 + 0.45 * (np.sin(2 * math.pi * 11 * t + 2 * np.sin(2 * math.pi * 1.3 * t)) > 0.2)  # dính-trượt
    x = onepole(onepole(saw * stick, 2400), 220, hp=True)
    fade = np.minimum(1, np.minimum(t / 0.08, (dur - t) / 0.25))
    return x * fade * 0.22


def lamp_set(tag):
    n = int(0.35 * SR); t = np.arange(n) / SR
    thunk = bandnoise(n, 200, 1600, tag) * env(n, 0.001, 0.02)
    ring = (np.sin(2 * math.pi * 1180 * t) * 0.5 + np.sin(2 * math.pi * 2630 * t) * 0.25) * env(n, 0.001, 0.09)  # kính bóng đèn
    return (thunk + ring * 0.35) * 0.7


def night_ambience(n, tag):
    r = rng(tag); t = np.arange(n) / SR
    wind = onepole(onepole(r.standard_normal(n).astype(np.float32), 380), 40, hp=True)
    wind *= 0.35 * (0.6 + 0.4 * np.sin(2 * math.pi * 0.07 * t + 1.0))
    crick = np.zeros(n, np.float32)
    for v in range(4):  # 4 con dế, nhịp riêng
        fc = 4300 + 350 * v; per = 0.55 + 0.23 * v; pan_amp = 0.12 / (1 + v * 0.6)
        start = r.uniform(0, per)
        for c0 in np.arange(start, n / SR, per * r.uniform(0.9, 1.1)):
            for k in range(3):  # 3 xung mỗi tiếng kêu
                a = int((c0 + k * 0.045) * SR); m = int(0.028 * SR)
                if a + m >= n: break
                tt = np.arange(m) / SR
                crick[a:a + m] += pan_amp * np.sin(2 * math.pi * fc * tt) * np.sin(math.pi * tt / 0.028) ** 2
    return wind * 0.5 + crick


def room(x, wet=0.18):
    """Phòng nhỏ tường vôi: vài phản xạ sớm + đuôi ngắn."""
    y = x.copy()
    for d, g in ((0.011, 0.42), (0.017, 0.33), (0.026, 0.27), (0.037, 0.2), (0.051, 0.14)):
        k = int(d * SR); y[k:] += g * x[:-k]
    tail = np.zeros_like(x); k = int(0.063 * SR)
    for i in range(k, len(x)): tail[i] = y[i - k] * 0.3 + tail[i - k] * 0.35
    return (1 - wet) * x + wet * (y - x + tail)


def place(bus, sig, t0, gain_db=0.0, pan=0.0):
    a = int(round(t0 * SR))
    if a >= len(bus): return
    s = sig[: max(0, len(bus) - a)] * (10 ** (gain_db / 20))
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    bus[a:a + len(s), 0] += s * l * 1.4142
    bus[a:a + len(s), 1] += s * r * 1.4142


def gain_curve(keys, n):
    """keys [[giây, dB], ...] → hệ số tuyến tính mỗi mẫu."""
    if not keys: return np.ones(n, np.float32)
    ts = np.array([k[0] for k in keys]); db = np.array([k[1] for k in keys])
    return (10 ** (np.interp(np.arange(n) / SR, ts, db) / 20)).astype(np.float32)


def cmd_mix(a):
    spec = json.loads(Path(a.spec).read_text(encoding='utf-8'))
    base = Path(a.spec).resolve().parent
    dur = float(spec['duration_s']); n = int(round(dur * SR)); fps = spec.get('fps', 24)
    bus = np.zeros((n, 2), np.float32)
    amb = spec.get('ambience')
    if amb:
        x = night_ambience(n, 'amb:' + spec.get('id', '')) * gain_curve(amb.get('gain_keys', [[0, amb.get('gain_db', -18)]]), n)
        bus[:, 0] += x; bus[:, 1] += np.roll(x, int(0.013 * SR))  # rộng stereo nhẹ
    fx = np.zeros(n, np.float32)
    cues = spec.get('cues')
    if cues:
        C = json.loads((base / cues).read_text(encoding='utf-8'))
        off = C['frames'][0]
        for i, f in enumerate(C['footfalls']):
            place(bus, footstep(f['floor'], f'fs{i}'), (f['frame'] - off) / fps, spec.get('footstep_db', -8), pan=-0.1)
        for i, d in enumerate(C['door']):
            if d['kind'] in ('latch_lift', 'latch_free', 'latch_drop'):
                place(bus, latch(d['kind'], f'l{i}'), (d['frame'] - off) / fps, spec.get('latch_db', -6), pan=0.1)
        sw = [d for d in C['door'] if d['kind'] == 'swing_start']; se = [d for d in C['door'] if d['kind'] == 'swing_end']
        for i, (s0, s1) in enumerate(zip(sw, se)):
            place(bus, creak((s1['frame'] - s0['frame']) / fps, f'c{i}'), (s0['frame'] - off) / fps, spec.get('creak_db', -10), pan=0.15)
        for i, h in enumerate(C['lamp']):
            if str(h.get('to', '')).startswith('TABLE'):
                place(bus, lamp_set(f'p{i}'), (h['frame'] - off) / fps - 0.02, spec.get('lamp_db', -9), pan=0.2)
    for d in spec.get('dialogue', []):
        x = read_wav(base / d['wav'] if not Path(d['wav']).is_absolute() else d['wav'])
        if d.get('room'): x = room(np.concatenate([x, np.zeros(int(0.4 * SR), np.float32)]), d.get('wet', 0.18))
        place(bus, x, float(d['start_s']), d.get('gain_db', 0), d.get('pan', 0))
    write_wav(a.out, bus)
    peak = float(np.max(np.abs(bus)))
    print(json.dumps({'ok': True, 'out': str(a.out), 'duration_s': dur, 'peak': round(peak, 3)}, ensure_ascii=False))


def cmd_lipsync(a):
    x = read_wav(a.wav); fps = a.fps; hop = SR / fps
    nf = int(math.ceil(len(x) / hop))
    rms = np.array([math.sqrt(float(np.mean(x[int(i * hop):int((i + 1) * hop)] ** 2)) + 1e-12) for i in range(nf)])
    ref = np.percentile(rms, 95) or 1.0
    v = np.clip((rms / ref - 0.1) / 0.85, 0, 1) ** 0.7 * 0.62
    o = np.zeros_like(v); s = 0.0
    for i, val in enumerate(v):  # mở nhanh, khép chậm
        s = val if val > s else s + (val - s) * 0.45
        o[i] = s
    keys = [{'t': round(a.start_s + i / fps, 4), 'open': round(float(val), 3)} for i, val in enumerate(o)]
    keys.insert(0, {'t': round(a.start_s - 1 / fps, 4), 'open': 0.0}); keys.append({'t': round(a.start_s + nf / fps, 4), 'open': 0.0})
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps({'schema': 'studio.lipsync/1', 'source': str(a.wav), 'fps': fps, a.actor: keys}, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'ok': True, 'frames': nf, 'max_open': round(float(o.max()), 3), 'out': a.out}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('lipsync'); p.add_argument('--wav', required=True); p.add_argument('--start-s', type=float, required=True)
    p.add_argument('--actor', required=True); p.add_argument('--fps', type=int, default=24); p.add_argument('-o', '--out', required=True)
    p = sp.add_parser('mix'); p.add_argument('--spec', required=True); p.add_argument('-o', '--out', required=True)
    a = ap.parse_args()
    {'lipsync': cmd_lipsync, 'mix': cmd_mix}[a.cmd](a)


if __name__ == '__main__':
    main()
