#!/usr/bin/env python3
"""Âm thanh phim trường (CPU, offline, tất định, chỉ numpy + stdlib).

Lệnh
----
  sound.py lipsync --wav thoai.wav --start-s 13.0 --actor MAI [--fps 24] -o lipsync.json
  sound.py lipsync-merge -o out.json in1.json in2.json ...
  sound.py mix --spec sound_spec.json -o mix.wav

lipsync
  Độ mở miệng theo năng lượng giọng (RMS mỗi khung), mở nhanh / khép chậm.
  Thời gian = giây cục bộ của lần diễn. Xuất schema "studio.lipsync/1":
  {"schema", "source", "fps", "<ACTOR>": [{"t", "open"}, ...]}.

lipsync-merge
  Gộp nhiều file studio.lipsync/1 (mỗi file một hoặc nhiều khóa diễn viên).
  Với mỗi diễn viên: nối, sắp theo t, bỏ trùng t (giữ open lớn nhất).

mix
  Tổng hợp foley, nền, hiệu ứng và đặt thoại; xuất WAV 48 kHz stereo 16-bit.
  Master −14 LUFS làm ở bước ghép. In JSON: ok, out, duration_s, peak, counts.

Spec của mix (JSON, đường dẫn tương đối tính từ thư mục chứa spec)
-------------------------------------------------------------------
  id                  chuỗi, dùng làm nhãn rng cho nền.
  duration_s          độ dài (giây), bắt buộc.
  fps                 mặc định 24 (đổi khung cue → giây).

  ambience            một object HOẶC mảng nhiều lớp, mỗi lớp:
      type            "night_village" (mặc định: dế + gió đêm)
                      "morning_village" (gió nhẹ, 3-4 loài chim, gà gáy xa 1-2 lần/phút)
                      "interior_still" (tiếng phòng rất nhỏ + gió lọt khe)
                      "horror_drone" (nền trầm 40-70 Hz biến điệu chậm + gió rít mảnh)
      gain_keys       [[giây, dB], ...]; nếu thiếu dùng [[0, gain_db]] (gain_db mặc định -18).
      seed            chuỗi tùy chọn thay nhãn rng.

  cues                file studio.cues/1 (export_cues.mjs):
      footfalls[]     {frame, actor, floor} → bước chân theo vật liệu (tile/brick/earth).
      door[]          latch_lift/latch_free/latch_drop → then cửa; swing_start/swing_end → bản lề.
      lamp[]          handover có "to" bắt đầu bằng TABLE → tiếng đặt đèn.
      world[]         {frame, kind: shift_start|shift_end, object} → chair_scrape theo cặp.
  cue_frame_offset    khung gốc khi đổi sang giây (mặc định cues.frames[0]).
  footstep_db         mặc định -8;  footstep_db_by_actor {ACTOR: dB}
  footstep_pan_by_actor {ACTOR: pan}  (mặc định pan -0.1)
  latch_db -6, creak_db -10, lamp_db -9, world_db -16

  dialogue[]          {wav, start_s, gain_db, pan, room, wet, lowpass_hz, highpass_hz,
                       delay_s, echoes [[giây, gain], ...], space}
      space preset (khóa riêng ghi đè preset):
        on_screen       room, wet 0.14, gain 0
        house_far       lowpass 2200, room, wet 0.32, gain -5   (trong nhà nghe từ sân)
        yard_far        lowpass 3400, highpass 180, không room, gain -8,
                        dội ngoài trời 0.09 s/0.18 và 0.17 s/0.1 (sân/cổng nghe từ trong nhà)
        near_cam        gain -1, room, wet 0.05, highpass 120   (thì thầm sát máy)
        far_procession  lowpass 1600, gain -14, không room
      Lọc thấp/cao là 2 cực (hai tầng một cực). Thứ tự: highpass → lowpass → echoes → room.

  dialogue_bus        tùy chọn, nén bus thoại: {threshold_db (-24), ratio (3), attack_ms (3),
                       release_ms (150), makeup_db (0), lookahead_ms (3)}

  sfx[]               {type, t, dur?, db (0), pan (0), lowpass_hz?, highpass_hz?,
                       room?, wet? (0.18), seed?, ...tham số riêng}
      creak           bản lề (dur mặc định 1.0)
      bamboo_creak    cọt kẹt gỗ tre, dính-trượt 300-900 Hz, 0.6-1.5 s
      chair_scrape    ghế mây cọ gạch: nhiễu 400-3000 Hz rung gai 25-40 Hz (dur 0.8)
      pole_creak      đòn gánh kẽo kẹt chu kỳ 0.55 s trong dur (mặc định 4)
      knock           gõ đốt ngón tay: pitch_hz (900), hollow (false), count (1), interval (0.2)
      knock_reply     gõ đáp mờ trong tường: knock hollow lọc thấp 1200 Hz (count, interval)
      footsteps_fade  đoàn người đi xa trên đất (people 5), dur (6): −30 dB, lọc 4000→900 Hz
      murmur_fade     rì rầm không thành lời (voices 4), 200-900 Hz, âm tiết 3-5 Hz, nhỏ dần
      wind_gust       gió giật 1-3 s
      heartbeat       lub-dub 60-75 bpm (bpm tùy chọn), dur (4)
      fan_whoosh      quạt nan phẩy sát micro, 150-2500 Hz, chuông 0.35 s
      cloth_rustle    sột soạt vải 0.4 s
      rooster         gà gáy FM 1.2 s
      drone_swell     nền trầm dâng dần trong dur (6) rồi tắt
      sub_hit         cú trầm 45 Hz 1.5 s
      silence_duck    không tạo tiếng; giảm bus nền (ambience) thêm |db| trong [t, t+dur],
                      fade 0.3 s ở hai đầu bên trong khoảng.
"""
import argparse, json, math, sys, wave, zlib
from pathlib import Path
import numpy as np

SR = 48000


# ---------- tiện ích ----------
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
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def _op_core(x, a, s=0.0):
    """Lọc một cực y[n] = (1-a)x[n] + a·y[n-1], vector hoá theo khối (cumsum có trọng số)."""
    x = np.asarray(x, np.float64); n = len(x); y = np.empty(n)
    if n == 0:
        return y, s
    w = -math.log(a)
    B = int(min(n, 8192, max(8, 500.0 / w)))  # giữ a^-B < e^500, tránh tràn số
    j = np.arange(B, dtype=np.float64)
    ap = np.exp(-w * j); inv = np.exp(w * j); g = 1.0 - a
    for b0 in range(0, n, B):
        xb = x[b0:b0 + B]; m = len(xb)
        yb = g * ap[:m] * np.cumsum(xb * inv[:m]) + s * a * ap[:m]
        y[b0:b0 + m] = yb; s = float(yb[-1])
    return y, s


def onepole(x, fc, hp=False):
    fc = min(float(fc), 0.45 * SR)
    y, _ = _op_core(x, math.exp(-2 * math.pi * fc / SR))
    out = np.asarray(x, np.float64) - y if hp else y
    return out.astype(np.float32)


def onepole_sweep(x, f0, f1, block=480):
    """Lọc thấp một cực, tần số cắt trượt hình học f0 → f1 theo thời gian (giữ trạng thái giữa khối)."""
    x = np.asarray(x, np.float64); n = len(x); y = np.empty(n); s = 0.0
    for b0 in range(0, n, block):
        frac = min(1.0, (b0 + block / 2) / max(n, 1))
        fc = min(f0 * (f1 / f0) ** frac, 0.45 * SR)
        y[b0:b0 + block], s = _op_core(x[b0:b0 + block], math.exp(-2 * math.pi * fc / SR), s)
    return y.astype(np.float32)


def lp2(x, fc):
    return onepole(onepole(x, fc), fc)


def hp2(x, fc):
    return onepole(onepole(x, fc, hp=True), fc, hp=True)


def bandnoise(n, lo, hi, tag):
    x = rng(tag).standard_normal(n).astype(np.float32)
    return onepole(onepole(x, hi), lo, hp=True)


def env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def fades(n, fin, fout):
    t = np.arange(n) / SR; d = n / SR
    return np.clip(np.minimum(t / max(fin, 1e-4), (d - t) / max(fout, 1e-4)), 0, 1)


def norm(x, peak):
    x = np.asarray(x, np.float64)
    m = float(np.max(np.abs(x))) if len(x) else 0.0
    return (x * (peak / m) if m > 1e-12 else x).astype(np.float32)


def smooth_rand(n, rate_hz, r):
    """Đường ngẫu nhiên mượt 0..1 (nội suy cosine giữa các điểm cách 1/rate giây)."""
    k = int(n / SR * rate_hz) + 3
    p = r.uniform(0, 1, k)
    u = np.arange(n) / SR * rate_hz
    i = u.astype(np.int64); f = u - i
    w = 0.5 - 0.5 * np.cos(np.pi * f)
    return p[i] * (1 - w) + p[i + 1] * w


def add_at(dst, src, a):
    if a >= len(dst) or a + len(src) <= 0:
        return
    s0 = max(0, -a); a0 = max(0, a); m = min(len(src) - s0, len(dst) - a0)
    if m > 0:
        dst[a0:a0 + m] += src[s0:s0 + m]


def echoes(x, taps):
    """Phản xạ rời rạc [[giây, gain], ...] (ví dụ dội ngoài trời thưa)."""
    if not taps:
        return x
    y = np.concatenate([x, np.zeros(int(max(d for d, _ in taps) * SR) + 1, np.float32)])
    for d, g in taps:
        k = int(d * SR); y[k:k + len(x)] += g * x
    return y


# ---------- foley ----------
def footstep(floor, tag):
    n = int(0.16 * SR)
    lo, hi, dec, thump = {'tile': (900, 6000, 0.018, 0.5), 'brick': (500, 4200, 0.025, 0.8), 'earth': (150, 1800, 0.035, 1.0)}.get(floor, (500, 4000, 0.025, 0.8))
    heel = bandnoise(n, lo, hi, tag) * env(n, 0.001, dec)
    t = np.arange(n) / SR
    low = np.sin(2 * math.pi * 85 * t) * env(n, 0.002, 0.03) * thump
    toe = np.zeros(n, np.float32); k = int(0.07 * SR)  # mũi bàn chân nhẹ hơn, trễ 70 ms
    toe[k:] = bandnoise(n - k, lo, hi, tag + 't') * env(n - k, 0.001, dec * 0.8) * 0.45
    return ((heel + toe + low * 0.6) * 0.5).astype(np.float32)


def latch(kind, tag):
    n = int(0.12 * SR); t = np.arange(n) / SR
    knock = bandnoise(n, 700, 3500, tag) * env(n, 0.0005, 0.012)
    res = np.sin(2 * math.pi * (420 if kind == 'latch_lift' else 340) * t) * env(n, 0.001, 0.04) * 0.4
    return ((knock + res) * 0.8).astype(np.float32)


def creak(dur, tag):
    n = int(dur * SR); t = np.arange(n) / SR; r = rng(tag)
    f = 170 + 90 * np.sin(2 * math.pi * 0.7 * t) + 25 * np.cumsum(r.standard_normal(n)) / math.sqrt(SR) * 4
    ph = 2 * math.pi * np.cumsum(f) / SR
    saw = 2 * ((ph / (2 * math.pi)) % 1) - 1
    stick = 0.55 + 0.45 * (np.sin(2 * math.pi * 11 * t + 2 * np.sin(2 * math.pi * 1.3 * t)) > 0.2)  # dính-trượt
    x = onepole(onepole(saw * stick, 2400), 220, hp=True)
    fade = np.minimum(1, np.minimum(t / 0.08, (dur - t) / 0.25))
    return (x * fade * 0.22).astype(np.float32)


def lamp_set(tag):
    n = int(0.35 * SR); t = np.arange(n) / SR
    thunk = bandnoise(n, 200, 1600, tag) * env(n, 0.001, 0.02)
    ring = (np.sin(2 * math.pi * 1180 * t) * 0.5 + np.sin(2 * math.pi * 2630 * t) * 0.25) * env(n, 0.001, 0.09)  # kính bóng đèn
    return ((thunk + ring * 0.35) * 0.7).astype(np.float32)


def _squeak(dur, f0, r):
    """Tiếng kẹt ngắn kiểu dính-trượt (răng cưa bị kẹt nhịp)."""
    n = int(dur * SR); t = np.arange(n) / SR
    f = f0 * (1 + 0.3 * np.sin(np.pi * t / dur)) + 15 * np.cumsum(r.standard_normal(n)) / math.sqrt(SR)
    ph = np.cumsum(f) / SR
    saw = 2 * (ph % 1) - 1
    stick = 0.55 + 0.45 * (np.sin(2 * math.pi * r.uniform(9, 16) * t) > 0.1)
    x = onepole(onepole(saw * stick, 2600), 200, hp=True)
    return x * np.sin(np.pi * t / dur) ** 1.5


def _knock1(pitch, hollow, tag):
    n = int((0.4 if hollow else 0.15) * SR); t = np.arange(n) / SR
    click = bandnoise(n, 1500, 7000, tag) * env(n, 0.0002, 0.004)
    res = np.sin(2 * math.pi * pitch * t) * env(n, 0.0005, 0.025) + 0.4 * np.sin(2 * math.pi * pitch * 2.37 * t) * env(n, 0.0005, 0.012)
    x = click * 0.7 + res
    if hollow:  # cộng hưởng hốc rỗng 180-320 Hz, kéo dài ~0.25 s
        fh = rng(tag + 'h').uniform(180, 320)
        x = x + 0.6 * np.sin(2 * math.pi * fh * t + 0.5 * np.sin(2 * math.pi * 7 * t)) * env(n, 0.003, 0.09)
    return x * fades(n, 0.0001, 0.05)


def _recede(x, dur):
    """Đi xa: âm lượng giảm tuyến tính về −30 dB, lọc thấp 2 cực trượt 4000 → 900 Hz."""
    t = np.arange(len(x)) / SR
    g = 10 ** ((-30 * np.minimum(t / max(dur, 1e-3), 1)) / 20)
    return onepole_sweep(onepole_sweep(x * g, 4000, 900), 4000, 900)


def drone(n, r):
    t = np.arange(n) / SR; x = np.zeros(n)
    for i, f in enumerate((41.2, 55.0, 61.7, 69.3)):
        fm = f * (1 + 0.006 * np.sin(2 * math.pi * r.uniform(0.03, 0.09) * t + r.uniform(0, 6.28)))
        ph = 2 * math.pi * np.cumsum(fm) / SR
        x += np.sin(ph) * (0.3 + 0.7 * smooth_rand(n, 0.15, r)) / math.sqrt(i + 1)
    rumble = lp2(r.standard_normal(n), 70)
    return x / 2.5 + norm(rumble, 0.3)


# ---------- nền ----------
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


def morning_ambience(n, tag):
    r = rng(tag); t = np.arange(n) / SR; dur_s = n / SR
    wind = onepole(onepole(r.standard_normal(n).astype(np.float32), 300), 50, hp=True)
    wind *= 0.18 * (0.6 + 0.4 * np.sin(2 * math.pi * 0.05 * t + 0.4))
    birds = np.zeros(n, np.float32)
    for v in range(int(r.integers(3, 5))):  # 3-4 loài, mỗi loài một "giọng" chirp FM
        f0 = r.uniform(2400, 5200); sweep = r.uniform(-1500, 1800); fm = r.uniform(25, 70); dev = r.uniform(80, 600)
        cd = r.uniform(0.04, 0.12); gap = r.uniform(0.03, 0.09); amp = r.uniform(0.03, 0.07)
        tp = r.uniform(0, 3)
        while tp < dur_s:
            for _ in range(int(r.integers(3, 9))):  # một câu hót 3-8 tiếng
                d = cd * r.uniform(0.8, 1.2); a0 = int(tp * SR); m = int(d * SR)
                if a0 + m >= n: break
                tt = np.arange(m) / SR
                f = f0 * r.uniform(0.93, 1.07) + sweep * (tt / d) + dev * np.sin(2 * math.pi * fm * tt)
                birds[a0:a0 + m] += amp * r.uniform(0.6, 1.0) * np.sin(2 * math.pi * np.cumsum(f) / SR) * np.sin(np.pi * tt / d) ** 2
                tp += d + gap * r.uniform(0.7, 1.3)
            tp += r.uniform(1.5, 7.0)
    out = wind * 0.5 + birds
    tr = r.uniform(4, 20); k = 0
    while tr < dur_s:  # gà gáy xa 1-2 lần/phút
        add_at(out, lp2(rooster(f'{tag}:r{k}'), 1800) * 0.06, int(tr * SR))
        tr += r.uniform(30, 60); k += 1
    return out


def interior_ambience(n, tag):
    r = rng(tag)
    tone = norm(lp2(r.standard_normal(n), 250), 0.04)
    draft = bandnoise(n, 700, 2600, tag + ':d')
    draft = norm(draft, 0.05) * (0.25 + 0.75 * smooth_rand(n, 0.3, r) ** 2)
    return tone + draft


def horror_ambience(n, tag):
    r = rng(tag)
    base = drone(n, r) * 0.6
    lfo = smooth_rand(n, 0.2, r); lfo2 = smooth_rand(n, 0.12, r)
    whistle = np.sin(2 * math.pi * np.cumsum(1700 + 500 * lfo) / SR) * lfo2 ** 3 * 0.025
    thin = norm(bandnoise(n, 1500, 4000, tag + ':w'), 0.06) * (0.3 + 0.7 * lfo2)
    return base + whistle + thin


AMBIENCE = {'night_village': night_ambience, 'morning_village': morning_ambience,
            'interior_still': interior_ambience, 'horror_drone': horror_ambience}


# ---------- sfx ----------
def sfx_creak(p, dur, tag):
    return creak(dur or 1.0, tag)


def sfx_bamboo_creak(p, dur, tag):
    r = rng(tag); dur = dur or r.uniform(0.6, 1.5); n = int(dur * SR)
    f = 300 + 600 * smooth_rand(n, 2.5, r)  # tần số trượt 300-900 Hz
    ph = np.cumsum(f) / SR
    idx = np.nonzero(np.diff(np.floor(ph)) > 0)[0] + 1
    imp = np.zeros(n); imp[idx] = r.uniform(0.4, 1.0, len(idx))
    imp *= smooth_rand(n, 6, r) > 0.3  # đoạn dính (kẹt) xen đoạn trượt
    kt = np.arange(int(0.012 * SR)) / SR
    ker = (np.sin(2 * math.pi * 1350 * kt) * 0.6 + np.sin(2 * math.pi * 2750 * kt) * 0.3 + np.sin(2 * math.pi * 620 * kt) * 0.4) * np.exp(-kt / 0.003)
    x = np.convolve(imp, ker)[:n]
    x = onepole(onepole(x, 3500), 250, hp=True)
    return norm(x * fades(n, 0.05, 0.2), 0.5)


def sfx_chair_scrape(p, dur, tag):
    r = rng(tag); dur = dur or 0.8; n = int(dur * SR); t = np.arange(n) / SR
    noise = bandnoise(n, 400, 3000, tag)
    fj = r.uniform(25, 40)
    ph = np.cumsum(fj * (1 + 0.3 * (smooth_rand(n, 3, r) - 0.5))) / SR
    judder = 0.35 + 0.65 * (0.5 + 0.5 * np.sin(2 * math.pi * ph)) ** 3  # rung gai mây trên gạch
    tonal = np.sin(2 * math.pi * fj * 9 * t + np.sin(2 * math.pi * ph)) * 0.15
    press = 0.5 + 0.5 * smooth_rand(n, 3, r)
    return norm((noise * judder + tonal * judder) * press * fades(n, 0.03, 0.1), 0.5)


def sfx_pole_creak(p, dur, tag):
    r = rng(tag); dur = dur or 4.0; n = int(dur * SR); x = np.zeros(n, np.float32)
    per = float(p.get('period', 0.55)); k = 0
    while k * per < dur:
        t0 = max(0.0, k * per + r.uniform(-0.02, 0.02))
        add_at(x, _squeak(0.28, r.uniform(240, 420), r) * r.uniform(0.6, 1.0), int(t0 * SR))
        add_at(x, _squeak(0.16, r.uniform(320, 520), r) * 0.35, int((t0 + per / 2) * SR))  # nhịp nảy ngược
        k += 1
    return norm(x, 0.5)


def sfx_knock(p, dur, tag, hollow=None, pitch=900):
    r = rng(tag); pitch = float(p.get('pitch_hz', pitch))
    hollow = bool(p.get('hollow', False)) if hollow is None else hollow
    count = max(1, int(p.get('count', 1))); interval = float(p.get('interval', 0.2))
    n = int(((count - 1) * interval + (0.4 if hollow else 0.15)) * SR) + 1
    x = np.zeros(n, np.float32)
    for k in range(count):
        add_at(x, _knock1(pitch * r.uniform(0.97, 1.03), hollow, f'{tag}:{k}') * r.uniform(0.8, 1.0), int(k * interval * SR))
    return norm(x, 0.6)


def sfx_knock_reply(p, dur, tag):
    return norm(lp2(sfx_knock(p, dur, tag, hollow=True, pitch=700), 1200), 0.5)


def sfx_footsteps_fade(p, dur, tag):
    r = rng(tag); dur = dur or 6.0; n = int(dur * SR); x = np.zeros(n, np.float32)
    for k in range(int(p.get('people', 5))):
        per = r.uniform(0.48, 0.62); tp = r.uniform(0, per); j = 0
        while tp < dur:
            add_at(x, footstep('earth', f'{tag}:{k}:{j}') * r.uniform(0.6, 1.0), int(tp * SR))
            tp += per * r.uniform(0.95, 1.05); j += 1
    return _recede(norm(x, 0.6), dur)


def sfx_murmur_fade(p, dur, tag):
    r = rng(tag); dur = dur or 6.0; n = int(dur * SR); t = np.arange(n) / SR; x = np.zeros(n)
    for v in range(int(p.get('voices', 4))):
        noise = bandnoise(n, 200, 900, f'{tag}:v{v}')
        rate = r.uniform(3, 5)
        ph = np.cumsum(rate * (1 + 0.3 * (smooth_rand(n, 1.5, r) - 0.5))) / SR
        syl = np.maximum(0, np.sin(2 * math.pi * ph)) ** 1.5  # âm tiết 3-5 Hz
        phrase = np.clip((smooth_rand(n, 0.4, r) - 0.3) * 4, 0, 1)  # ngắt câu
        buzz = onepole(np.sign(np.sin(2 * math.pi * r.uniform(110, 220) * t)), 700) * 0.3
        x += (noise + buzz) * syl * phrase * r.uniform(0.6, 1.0)
    return _recede(norm(x * fades(n, 0.3, 0.3), 0.6), dur)


def sfx_wind_gust(p, dur, tag):
    r = rng(tag); dur = dur or r.uniform(1, 3); n = int(dur * SR); t = np.arange(n) / SR
    noise = r.standard_normal(n).astype(np.float32)
    e = np.sin(np.pi * t / dur) ** 1.5 * (0.7 + 0.3 * smooth_rand(n, 4, r))
    lo = onepole(onepole(noise, 500), 80, hp=True); hi = onepole(onepole(noise, 2200), 300, hp=True)
    whistle = np.sin(2 * math.pi * np.cumsum(900 + 500 * e) / SR) * e ** 3 * 0.05
    return norm((lo * (1 - e) + hi * e) * e + whistle, 0.6)


def sfx_heartbeat(p, dur, tag):
    r = rng(tag); dur = dur or 4.0; n = int(dur * SR); x = np.zeros(n, np.float32)
    per = 60.0 / float(p.get('bpm') or r.uniform(60, 75))
    nb = int(0.18 * SR); tt = np.arange(nb) / SR
    def thump(f, dec):
        return np.sin(2 * math.pi * np.cumsum(f * (1 + 0.6 * np.exp(-tt / 0.02))) / SR) * env(nb, 0.004, dec)
    lub, dub = thump(55, 0.045), thump(70, 0.035) * 0.7
    k = 0
    while k * per < dur:
        add_at(x, lub, int(k * per * SR)); add_at(x, dub, int((k * per + 0.3 * per) * SR)); k += 1
    return norm(lp2(x, 200), 0.8)


def sfx_fan_whoosh(p, dur, tag):
    dur = dur or 0.35; n = int(dur * SR); t = np.arange(n) / SR
    bell = np.sin(np.pi * t / dur) ** 2
    air = bandnoise(n, 150, 2500, tag) * bell
    thump = lp2(rng(tag + ':t').standard_normal(n), 150) * bell * 0.5
    return norm(air + thump, 0.6)


def sfx_cloth_rustle(p, dur, tag):
    r = rng(tag); dur = dur or 0.4; n = int(dur * SR); t = np.arange(n) / SR
    base = bandnoise(n, 1200, 7000, tag) * 0.3
    crackle = (r.uniform(0, 1, n) < 300 / SR) * r.uniform(0.2, 1.0, n)  # hạt gãy vải ~300/s
    crackle = np.convolve(crackle, np.exp(-np.arange(96) / 12.0))[:n] * bandnoise(n, 2000, 9000, tag + ':c')
    e = np.sin(np.pi * t / dur) ** 0.8 * (0.5 + 0.5 * smooth_rand(n, 12, r))
    return norm((base + crackle) * e, 0.5)


def rooster(tag):
    r = rng(tag); n = int(1.2 * SR); x = np.zeros(n)
    notes = ((0.0, 0.13, 520, 780, 0.7), (0.16, 0.14, 640, 900, 0.8), (0.33, 0.16, 820, 980, 0.9), (0.53, 0.67, 980, 680, 1.0))
    for i, (s, d, fa, fb, amp) in enumerate(notes):
        m = int(d * SR); tt = np.arange(m) / SR; u = tt / d
        f = (fa + (fb - fa) * u + (150 * np.sin(np.pi * u) if i == 3 else 0)) * (1 + 0.02 * np.sin(2 * math.pi * 18 * tt))
        ph = 2 * math.pi * np.cumsum(f) / SR
        e = np.clip(np.minimum(tt / 0.02, (d - tt) / 0.05), 0, 1)
        y = np.sin(ph + 2.2 * e * np.sin(ph)) * e  # FM tỉ lệ 1: giọng khàn giàu hoạ âm
        y += bandnoise(m, 600, 3000, f'{tag}:{i}') * 0.08 * e
        add_at(x, y * amp * r.uniform(0.9, 1.0), int(s * SR))
    return norm(onepole(lp2(x, 4000), 300, hp=True), 0.6)


def sfx_rooster(p, dur, tag):
    return rooster(tag)


def sfx_drone_swell(p, dur, tag):
    r = rng(tag); dur = dur or 6.0; n = int(dur * SR); t = np.arange(n) / SR
    rise = (t / dur) ** 1.8 * fades(n, 0.01, min(0.25, dur * 0.1))
    return norm(drone(n, r) * rise, 0.7)


def sfx_sub_hit(p, dur, tag):
    dur = dur or 1.5; n = int(dur * SR); t = np.arange(n) / SR
    body = np.sin(2 * math.pi * np.cumsum(45 + 25 * np.exp(-t / 0.06)) / SR) * env(n, 0.004, 0.45)
    click = bandnoise(n, 80, 2000, tag) * env(n, 0.0005, 0.01) * 0.3
    return norm((body + click) * fades(n, 0.001, 0.1), 0.9)


SFX = {'creak': sfx_creak, 'bamboo_creak': sfx_bamboo_creak, 'chair_scrape': sfx_chair_scrape,
       'pole_creak': sfx_pole_creak, 'knock': sfx_knock, 'knock_reply': sfx_knock_reply,
       'footsteps_fade': sfx_footsteps_fade, 'murmur_fade': sfx_murmur_fade, 'wind_gust': sfx_wind_gust,
       'heartbeat': sfx_heartbeat, 'fan_whoosh': sfx_fan_whoosh, 'cloth_rustle': sfx_cloth_rustle,
       'rooster': sfx_rooster, 'drone_swell': sfx_drone_swell, 'sub_hit': sfx_sub_hit}


def compress(x, threshold_db=-24.0, ratio=3.0, attack_ms=3.0, release_ms=150.0, makeup_db=0.0, lookahead_ms=3):
    """Nén bus (stereo liên kết), bao đỉnh theo khối 1 ms, nhìn trước vài ms. Trả về (y, gr_max_db)."""
    n = len(x)
    if n == 0: return x, 0.0
    blk = SR // 1000
    nb = (n + blk - 1) // blk
    m = np.abs(x).max(axis=1)
    m = np.pad(m, (0, nb * blk - n)).reshape(nb, blk).max(axis=1)
    la = max(0, int(lookahead_ms))
    if la:  # nhìn trước: gain giảm sẵn trước đỉnh
        mm = m.copy()
        for k in range(1, la + 1): mm[:-k] = np.maximum(mm[:-k], m[k:])
        m = mm
    lvl = 20 * np.log10(m + 1e-9)
    tgt = np.where(lvl > threshold_db, (lvl - threshold_db) * (1 - 1 / ratio), 0.0)
    aa, ar = math.exp(-1 / max(attack_ms, 0.1)), math.exp(-1 / max(release_ms, 0.1))
    g = np.empty(nb); cur = 0.0
    for i in range(nb):  # 1 phần tử / ms → vài chục nghìn vòng cho 1 phút, đủ nhanh
        t = tgt[i]; a_ = aa if t > cur else ar
        cur = a_ * cur + (1 - a_) * t; g[i] = cur
    gs = np.interp(np.arange(n) / blk, np.arange(nb) + 0.5, g)
    y = x * (10 ** ((makeup_db - gs) / 20))[:, None]
    return y.astype(np.float32), float(g.max())


# ---------- không gian & bus ----------
def room(x, wet=0.18):
    """Phòng nhỏ tường vôi: vài phản xạ sớm + đuôi ngắn (comb hồi tiếp, vector hoá theo khối dài k)."""
    x = np.asarray(x, np.float32); n = len(x); y = x.copy()
    for d, g in ((0.011, 0.42), (0.017, 0.33), (0.026, 0.27), (0.037, 0.2), (0.051, 0.14)):
        k = int(d * SR)
        if k < n: y[k:] += g * x[:-k]
    tail = np.zeros_like(x); k = int(0.063 * SR)
    for i0 in range(k, n, k):  # khối b chỉ phụ thuộc khối b-1 → tính cả khối một lần
        m = min(k, n - i0)
        tail[i0:i0 + m] = y[i0 - k:i0 - k + m] * 0.3 + tail[i0 - k:i0 - k + m] * 0.35
    return (1 - wet) * x + wet * (y - x + tail)


def place(bus, sig, t0, gain_db=0.0, pan=0.0):
    a = int(round(t0 * SR))
    if a < 0:
        sig = sig[-a:]; a = 0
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


def duck_curve(ducks, n):
    """[(t, dur, db), ...] → hệ số giảm bus nền, fade 0.3 s bên trong khoảng."""
    db = np.zeros(n)
    for t0, dur, depth in ducks:
        a = max(0, int(t0 * SR)); b = min(n, int((t0 + dur) * SR))
        if b <= a: continue
        tt = np.arange(a, b) / SR; fd = max(min(0.3, dur / 2), 1e-4)
        db[a:b] -= abs(depth) * np.clip(np.minimum((tt - t0) / fd, (t0 + dur - tt) / fd), 0, 1)
    return (10 ** (db / 20)).astype(np.float32)


SPACES = {
    'on_screen': {'room': True, 'wet': 0.14, 'gain_db': 0},
    'house_far': {'lowpass_hz': 2200, 'room': True, 'wet': 0.32, 'gain_db': -5},
    'yard_far': {'lowpass_hz': 3400, 'highpass_hz': 180, 'room': False, 'gain_db': -8, 'echoes': [[0.09, 0.18], [0.17, 0.1]]},
    'near_cam': {'gain_db': -1, 'room': True, 'wet': 0.05, 'highpass_hz': 120},
    'far_procession': {'lowpass_hz': 1600, 'gain_db': -14, 'room': False},
}


def shape(x, cfg):
    """Chuỗi xử lý chung cho thoại/sfx: highpass → lowpass → echoes → room."""
    if cfg.get('highpass_hz'): x = hp2(x, float(cfg['highpass_hz']))
    if cfg.get('lowpass_hz'): x = lp2(x, float(cfg['lowpass_hz']))
    if cfg.get('echoes'): x = echoes(np.asarray(x, np.float32), cfg['echoes'])
    if cfg.get('room'):
        x = room(np.concatenate([np.asarray(x, np.float32), np.zeros(int(0.4 * SR), np.float32)]), cfg.get('wet', 0.18))
    return np.asarray(x, np.float32)


# ---------- lệnh ----------
def cmd_mix(a):
    spec = json.loads(Path(a.spec).read_text(encoding='utf-8'))
    base = Path(a.spec).resolve().parent
    dur = float(spec['duration_s']); n = int(round(dur * SR)); fps = spec.get('fps', 24)
    bus = np.zeros((n, 2), np.float32); bed = np.zeros((n, 2), np.float32)
    counts = {'ambience': 0, 'footsteps': 0, 'door': 0, 'lamp': 0, 'world': 0, 'dialogue': 0, 'sfx': 0, 'duck': 0}
    sid = spec.get('id', '')

    amb = spec.get('ambience')
    if amb:
        layers = [(amb, 'amb:' + sid)] if isinstance(amb, dict) else [(L, f'amb:{sid}:{i}') for i, L in enumerate(amb)]
        for L, tag in layers:
            typ = L.get('type', 'night_village')
            if typ not in AMBIENCE: raise SystemExit(f'ambience.type không hỗ trợ: {typ}')
            x = AMBIENCE[typ](n, L.get('seed', tag)) * gain_curve(L.get('gain_keys', [[0, L.get('gain_db', -18)]]), n)
            bed[:, 0] += x; bed[:, 1] += np.roll(x, int(0.013 * SR))  # rộng stereo nhẹ
            counts['ambience'] += 1

    cues = spec.get('cues')
    if cues:
        C = json.loads((base / cues).read_text(encoding='utf-8'))
        off = spec.get('cue_frame_offset', C['frames'][0])
        db_by = spec.get('footstep_db_by_actor', {}); pan_by = spec.get('footstep_pan_by_actor', {})
        for i, f in enumerate(C.get('footfalls', [])):
            act = f.get('actor')
            place(bus, footstep(f['floor'], f'fs{i}'), (f['frame'] - off) / fps,
                  db_by.get(act, spec.get('footstep_db', -8)), pan=pan_by.get(act, -0.1))
            counts['footsteps'] += 1
        door = C.get('door', [])
        for i, d in enumerate(door):
            if d['kind'] in ('latch_lift', 'latch_free', 'latch_drop'):
                place(bus, latch(d['kind'], f'l{i}'), (d['frame'] - off) / fps, spec.get('latch_db', -6), pan=0.1)
                counts['door'] += 1
        sw = [d for d in door if d['kind'] == 'swing_start']; se = [d for d in door if d['kind'] == 'swing_end']
        for i, (s0, s1) in enumerate(zip(sw, se)):
            place(bus, creak((s1['frame'] - s0['frame']) / fps, f'c{i}'), (s0['frame'] - off) / fps, spec.get('creak_db', -10), pan=0.15)
            counts['door'] += 1
        for i, h in enumerate(C.get('lamp', [])):
            if str(h.get('to', '')).startswith('TABLE'):
                place(bus, lamp_set(f'p{i}'), (h['frame'] - off) / fps - 0.02, spec.get('lamp_db', -9), pan=0.2)
                counts['lamp'] += 1
        open_shift = {}
        for i, w in enumerate(sorted(C.get('world', []), key=lambda e: e['frame'])):
            obj = w.get('object')
            if w['kind'] == 'shift_start':
                open_shift[obj] = w['frame']
            elif w['kind'] == 'shift_end' and obj in open_shift:
                f0 = open_shift.pop(obj); d = (w['frame'] - f0) / fps
                if d > 0:
                    place(bus, sfx_chair_scrape({}, d, f'w{i}:{obj}'), (f0 - off) / fps,
                          spec.get('world_db', -16), spec.get('world_pan', 0.0))
                    counts['world'] += 1

    dbus = np.zeros((n, 2), np.float32)
    for d in spec.get('dialogue', []):
        space = d.get('space')
        if space is not None and space not in SPACES: raise SystemExit(f'dialogue.space không hỗ trợ: {space}')
        cfg = dict(SPACES.get(space, {})); cfg.update(d)
        x = read_wav(base / d['wav'] if not Path(d['wav']).is_absolute() else d['wav'])
        x = shape(x, cfg)
        place(dbus, x, float(cfg['start_s']) + float(cfg.get('delay_s', 0)), cfg.get('gain_db', 0), cfg.get('pan', 0))
        counts['dialogue'] += 1
    db_cfg = spec.get('dialogue_bus')
    if db_cfg:  # nén bus thoại: giảm hệ số đỉnh để master −14 LUFS không phải ép limiter
        dbus, grm = compress(dbus, **{k: float(v) for k, v in db_cfg.items() if k in
                                      ('threshold_db', 'ratio', 'attack_ms', 'release_ms', 'makeup_db', 'lookahead_ms')})
        counts['dialogue_gr_max_db'] = round(grm, 1)
    bus += dbus

    ducks = []
    for i, p in enumerate(spec.get('sfx', [])):
        typ = p['type']
        if typ == 'silence_duck':
            ducks.append((float(p['t']), float(p.get('dur', 1.0)), float(p.get('db', -12)))); counts['duck'] += 1
            continue
        if typ not in SFX: raise SystemExit(f'sfx.type không hỗ trợ: {typ}')
        d = float(p['dur']) if p.get('dur') else None
        x = shape(SFX[typ](p, d, p.get('seed') or f'sfx{i}:{typ}'), p)
        place(bus, x, float(p['t']), p.get('db', 0), p.get('pan', 0))
        counts['sfx'] += 1

    if ducks: bed *= duck_curve(ducks, n)[:, None]
    bus += bed
    write_wav(a.out, bus)
    peak = float(np.max(np.abs(bus))) if n else 0.0
    print(json.dumps({'ok': True, 'out': str(a.out), 'duration_s': dur, 'peak': round(peak, 3), 'counts': counts}, ensure_ascii=False))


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


def cmd_lipsync_merge(a):
    meta = {'schema', 'source', 'sources', 'fps'}
    acc, sources, fps = {}, [], None
    for path in a.inputs:
        D = json.loads(Path(path).read_text(encoding='utf-8'))
        if D.get('schema') != 'studio.lipsync/1':
            print(f'cảnh báo: {path} không phải studio.lipsync/1', file=sys.stderr)
        sources.extend(D.get('sources') or [D.get('source', str(path))])
        if D.get('fps') is not None:
            if fps is not None and D['fps'] != fps:
                print(f'cảnh báo: {path} fps {D["fps"]} khác {fps}', file=sys.stderr)
            fps = fps if fps is not None else D['fps']
        for actor, keys in D.items():
            if actor in meta or not isinstance(keys, list): continue
            m = acc.setdefault(actor, {})
            for k in keys:
                t = round(float(k['t']), 4); o = float(k['open'])
                m[t] = max(m.get(t, -math.inf), o)
    out = {'schema': 'studio.lipsync/1', 'sources': sources, 'fps': fps}
    for actor, m in acc.items():
        out[actor] = [{'t': t, 'open': round(m[t], 3)} for t in sorted(m)]
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False), encoding='utf-8')
    print(json.dumps({'ok': True, 'out': a.out, 'actors': {k: len(v) for k, v in acc.items()}}, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest='cmd', required=True)
    p = sp.add_parser('lipsync'); p.add_argument('--wav', required=True); p.add_argument('--start-s', type=float, required=True)
    p.add_argument('--actor', required=True); p.add_argument('--fps', type=int, default=24); p.add_argument('-o', '--out', required=True)
    p = sp.add_parser('lipsync-merge'); p.add_argument('-o', '--out', required=True); p.add_argument('inputs', nargs='+')
    p = sp.add_parser('mix'); p.add_argument('--spec', required=True); p.add_argument('-o', '--out', required=True)
    a = ap.parse_args()
    {'lipsync': cmd_lipsync, 'lipsync-merge': cmd_lipsync_merge, 'mix': cmd_mix}[a.cmd](a)


if __name__ == '__main__':
    main()
