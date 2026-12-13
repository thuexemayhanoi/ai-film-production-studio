#!/usr/bin/env python3
"""CP06 · Horror auto-scoring: chọn nhạc/không gian/SFX theo phân cảnh, dựng cao trào, khoảng lặng,
âm thanh không gian, duck theo thoại. Không dùng model AI, không mạng.

Dùng: python3 horror_score.py --scenes scenes.json --lib LIBDIR --out OUTDIR [--dialogue dialogue.wav --segments segs.json]

scenes.json:
{"duration": 90.0, "scenes": [
  {"id": "S01", "start": 0.0, "dur": 12.0, "mood": "unease", "location": "outdoor",
   "events": [{"t": 4.2, "type": "gecko", "pan": -0.6, "dist": "far"}, {"t": 9.0, "type": "scare"}]}]}
mood ∈ calm | unease | dread | terror | silence | release ; location ∈ indoor | outdoor | temple | forest | river
event type ∈ scare | door | steps | steps_out | knock | whisper | breath | creak | bell | gong | mo | gecko | owl | dog |
             drip | glass | clock | static | scrape | thunder | danbau | dannhi | sao | ru | riser
Ra: stems (music, amb, sfx, dialogue), mix.wav (chưa master), cue_sheet.json, qa_score.json
"""
import argparse, json, zlib
from pathlib import Path
import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

SR = 48000
MOOD_BED = {  # tag ưu tiên -> danh sách tiền tố cue (theo thứ tự ưu tiên)
    "calm": ["BED_LULLABY_GHOST", "BED_SORROW_NHI", "BED_TEMPLE_NIGHT"],
    "unease": ["BED_FOLK_DANBAU", "BED_LULLABY_GHOST", "BED_DREAD"],
    "dread": ["BED_DREAD", "BED_TEMPLE_NIGHT", "BED_TENSION"],
    "terror": ["BED_CHASE", "BED_TENSION"],
    "release": ["BED_SORROW_NHI", "BED_LULLABY_GHOST"],
    "silence": [],
}
MOOD_GAIN = {"calm": -4, "unease": -2, "dread": 0, "terror": 2, "release": -3, "silence": -99}
LOC_AMB = {"indoor": ["AMB_LAMP_ROOM", "AMB_RAIN"], "outdoor": ["AMB_VILLAGE_NIGHT", "AMB_WIND_BAMBOO"],
           "temple": ["AMB_VILLAGE_NIGHT"], "forest": ["AMB_WIND_BAMBOO", "AMB_VILLAGE_NIGHT"], "river": ["AMB_RIVER_POND"]}
EVENT_SFX = {"door": "SFX_DOOR_CREAK", "steps": "SFX_STEPS_WOOD", "steps_out": "SFX_STEPS_DIRT", "knock": "SFX_KNOCK",
             "whisper": "SFX_WHISPER", "breath": "SFX_BREATH", "creak": "SFX_DOOR_CREAK", "bell": "FOLK_CHUONG", "gong": "HIT_CHIENG",
             "mo": "FOLK_MO", "gecko": "SFX_GECKO", "owl": "SFX_OWL", "dog": "SFX_DOG_HOWL", "drip": "SFX_DRIP", "glass": "SFX_GLASS",
             "clock": "SFX_CLOCK", "static": "SFX_STATIC", "scrape": "SFX_SCRAPE", "thunder": "AMB_RAIN_03", "danbau": "FOLK_DANBAU",
             "dannhi": "FOLK_DANNHI", "sao": "FOLK_SAO", "ru": "BED_LULLABY_GHOST", "riser": "RISER"}
EVENT_DUR = {"gecko": 6.0, "thunder": 9.0, "ru": 9.0, "clock": 6.0}  # cắt đoạn khi nguồn là cue dài


def db(x):
    return 10 ** (x / 20)


class Lib:
    def __init__(self, d):
        self.d = Path(d); self.man = {m["id"]: m for m in json.loads((self.d / "manifest.json").read_text())}
        self.cache = {}

    def ids(self, prefix):
        return sorted(i for i in self.man if i.startswith(prefix))

    def choose(self, prefix, key, avoid=()):
        c = [i for i in self.ids(prefix) if i not in avoid] or self.ids(prefix)
        return c[zlib.crc32(key.encode()) % len(c)] if c else None

    def load(self, cid):
        if cid not in self.cache:
            f = self.d / "wav" / f"{cid}.wav"
            x, sr = sf.read(f, always_2d=True, dtype="float32") if f.exists() else sf.read(self.d / "ogg" / f"{cid}.ogg", always_2d=True, dtype="float32")
            assert sr == SR, (cid, sr)
            self.cache[cid] = x
        return self.cache[cid]


def place(buf, x, t, gain_db=0.0, fade_in=0.0, fade_out=0.0):
    s = int(round(t * SR))
    if s >= len(buf):
        return
    x = x[: len(buf) - max(s, 0)].copy()
    if s < 0:
        x = x[-s:]; s = 0
    if fade_in > 0:
        n = min(len(x), int(fade_in * SR)); x[:n] *= np.linspace(0, 1, n)[:, None]
    if fade_out > 0:
        n = min(len(x), int(fade_out * SR)); x[-n:] *= np.linspace(1, 0, n)[:, None]
    buf[s:s + len(x)] += x * db(gain_db)


def loop_to(x, n):
    if len(x) >= n:
        return x[:n].copy()
    reps = int(np.ceil(n / len(x)))
    return np.concatenate([x] * reps)[:n]


def spatial(x, pan=0.0, dist="near"):
    """Pan công suất bằng + ITD nhỏ (≤0.6 ms) + xa: lọc thông thấp, giảm mức."""
    m = x.mean(1)
    if dist == "far":
        m = sosfilt(butter(2, 2500 / (SR / 2), output="sos"), m) * 0.55
    th = (pan + 1) * np.pi / 4
    l, r = np.cos(th) * m, np.sin(th) * m
    d = int(abs(pan) * 0.0006 * SR)
    if d:
        if pan > 0:
            l = np.concatenate([np.zeros(d), l[:-d]])
        else:
            r = np.concatenate([np.zeros(d), r[:-d]])
    return np.stack([l, r], 1).astype(np.float32)


def env_from_segments(segs, n, attack=0.15, release=0.5, depth_db=-12.0):
    """Đường cong gain (dB) cho duck: xuống depth_db khi có thoại."""
    g = np.zeros(n, np.float32)
    for t0, t1 in segs:
        a, b = int((t0 - attack) * SR), int((t1 + release) * SR)
        g[max(a, 0):min(b, n)] = 1.0
    k = int(0.12 * SR)  # làm mượt
    g = np.convolve(g, np.ones(k) / k, mode="same")
    return db(depth_db * g)


def rms_db(x):
    return 20 * np.log10(np.sqrt(np.mean(x.astype(np.float64) ** 2)) + 1e-9)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenes", required=True); ap.add_argument("--lib", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--dialogue"); ap.add_argument("--segments")
    ap.add_argument("--duck-db", type=float, default=-12.0)
    a = ap.parse_args()
    S = json.loads(Path(a.scenes).read_text()); L = Lib(a.lib); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    dur = float(S["duration"]); N = int(dur * SR) + 1
    music, amb, sfx, hits = (np.zeros((N, 2), np.float32) for _ in range(4))
    sheet, used, scares, pre_sil = [], [], [], []
    scenes = S["scenes"]
    for i, sc in enumerate(scenes):
        t0, d, mood, loc = sc["start"], sc["dur"], sc.get("mood", "unease"), sc.get("location", "indoor")
        nxt = scenes[i + 1] if i + 1 < len(scenes) else None
        hard_in = mood == "terror" or sc.get("cut") == "hard"
        # --- nhạc nền ---
        cand = [p for p in MOOD_BED.get(mood, [])]
        bed = None
        for p in cand:
            bed = L.choose(p, sc["id"], avoid=used[-3:])
            if bed:
                break
        if bed:
            used.append(bed)
            seg = loop_to(L.load(bed), int((d + 1.5) * SR))
            off = (zlib.crc32((sc["id"] + "off").encode()) % 10) * 0.7  # không bắt đầu đúng đầu cue
            seg = loop_to(L.load(bed)[int(off * SR):], int((d + 1.5) * SR))
            place(music, seg, t0, MOOD_GAIN[mood], fade_in=0.05 if hard_in else 1.5, fade_out=1.5)
            sheet.append({"t": t0, "scene": sc["id"], "layer": "music", "cue": bed, "why": f"mood={mood}"})
        # --- không gian ---
        ambp = LOC_AMB.get(loc, ["AMB_LAMP_ROOM"])[0 if mood != "terror" else -1]
        ambc = L.choose(ambp, sc["id"] + loc)
        if ambc:
            seg = loop_to(L.load(ambc), int((d + 1.0) * SR))
            place(amb, seg, t0, -2 if mood != "silence" else -6, fade_in=0.8, fade_out=0.8)
            sheet.append({"t": t0, "scene": sc["id"], "layer": "amb", "cue": ambc, "why": f"location={loc}"})
        # --- riser trước cao trào ---
        if nxt and nxt.get("mood") == "terror" and mood != "terror":
            r = L.choose("RISER", sc["id"]); x = L.load(r); rl = len(x) / SR
            place(sfx, x, t0 + d - rl, -3)
            sheet.append({"t": round(t0 + d - rl, 2), "scene": sc["id"], "layer": "sfx", "cue": r, "why": "riser trước cảnh terror"})
        # --- sự kiện ---
        for k, e in enumerate(sc.get("events", [])):
            et, typ = t0 + e["t"], e["type"]
            key = f"{sc['id']}_{k}"
            if typ == "scare":
                sw = L.choose("SWELL_REVERSE", key); xs = L.load(sw)
                place(sfx, xs, et - 0.8 - len(xs) / SR, -2)  # hút ngược kết thúc ngay trước khoảng lặng
                st = L.choose("STING_SCARE", key); place(hits, L.load(st), et, 0)
                scares.append(et); pre_sil.append((et - 0.75, et - 0.02))
                sheet += [{"t": round(et - 0.8 - len(xs) / SR, 2), "scene": sc["id"], "layer": "sfx", "cue": sw, "why": "hút ngược trước hù"},
                          {"t": et, "scene": sc["id"], "layer": "sfx", "cue": st, "why": "jump scare"}]
                continue
            pref = EVENT_SFX.get(typ)
            if not pref:
                continue
            cid = L.choose(pref, key) if not pref[-2:].isdigit() else pref
            x = L.load(cid)
            if typ in EVENT_DUR:
                x = x[: int(EVENT_DUR[typ] * SR)].copy(); n = int(0.5 * SR); x[-n:] *= np.linspace(1, 0, n)[:, None]
            x = spatial(x, e.get("pan", 0.0), e.get("dist", "near"))
            place(sfx, x, et, e.get("gain", 0.0), fade_in=0.02)
            sheet.append({"t": round(et, 2), "scene": sc["id"], "layer": "sfx", "cue": cid, "why": f"event={typ} pan={e.get('pan', 0)} dist={e.get('dist', 'near')}"})
    # --- khoảng lặng nín thở trước mỗi cú hù: kéo nhạc + không gian xuống −24 dB trong 0.8 s ---
    g = np.ones(N, np.float32)
    for a0, a1 in pre_sil:
        s0, s1 = int(a0 * SR), int(a1 * SR); r = int(0.25 * SR)
        g[max(s0 - r, 0):s0] = np.minimum(g[max(s0 - r, 0):s0], np.linspace(1, db(-24), min(r, s0))) if s0 > 0 else g[:0]
        g[s0:s1] = db(-24); g[s1:s1 + int(0.06 * SR)] = np.linspace(db(-24), 1, len(g[s1:s1 + int(0.06 * SR)]))
    music *= g[:, None]; amb *= g[:, None]; sfx *= g[:, None]
    # --- thoại + duck ---
    dia = np.zeros((N, 2), np.float32); segs = []
    if a.dialogue:
        x, sr = sf.read(a.dialogue, always_2d=True, dtype="float32"); assert sr == SR
        if x.shape[1] == 1:
            x = np.repeat(x, 2, 1)
        dia[: min(N, len(x))] = x[:N]
        segs = json.loads(Path(a.segments).read_text()) if a.segments else []
        duck = env_from_segments(segs, N, depth_db=a.duck_db)
        music *= duck[:, None]; amb *= duck[:, None]; sfx *= np.sqrt(duck)[:, None]
        # duck thích nghi: nếu nền vẫn còn to (< 12 dB dưới thoại) thì hạ thêm đúng phần thiếu (tối đa −18 dB nữa)
        extra = np.ones(N, np.float32)
        for t0, t1 in segs:
            s0, s1 = int(t0 * SR), int(t1 * SR)
            if s1 <= s0:
                continue
            gap = rms_db(dia[s0:s1]) - rms_db((music + amb + sfx + hits)[s0:s1])
            if gap < 13:
                need = max(-18.0, gap - 13.0)
                a0, b0 = max(int((t0 - 0.2) * SR), 0), min(int((t1 + 0.4) * SR), N)
                extra[a0:b0] = np.minimum(extra[a0:b0], db(need))
        k = int(0.15 * SR); extra = np.convolve(extra, np.ones(k) / k, mode="same").astype(np.float32)
        music *= extra[:, None]; amb *= extra[:, None]; sfx *= extra[:, None]; hits *= extra[:, None]
    sfx = sfx + hits
    mix = music + amb + sfx + dia
    pk = np.abs(mix).max()
    if pk > 0.89:
        mix *= 0.89 / pk; music *= 0.89 / pk; amb *= 0.89 / pk; sfx *= 0.89 / pk; dia *= 0.89 / pk
    for name, x in [("music", music), ("amb", amb), ("sfx", sfx), ("dialogue", dia), ("mix", mix)]:
        sf.write(out / f"{name}.wav", x, SR, subtype="PCM_24")
    # --- QA ---
    bg = music + amb + sfx
    ratios = []
    for t0, t1 in segs:
        s0, s1 = int(t0 * SR), int(t1 * SR)
        if s1 - s0 > SR * 0.3:
            ratios.append(round(rms_db(dia[s0:s1]) - rms_db(bg[s0:s1]), 1))
    sil = [round(rms_db(bg[int(a0 * SR):int(a1 * SR)]), 1) for a0, a1 in pre_sil]
    peaks = [round(rms_db(sfx[int(t * SR):int((t + 0.5) * SR)]) - rms_db(bg[int((t - 0.7) * SR):int((t - 0.05) * SR)]), 1) for t in scares]
    qa = {"dialogue_to_bg_db": ratios,
          "dialogue_to_bg_min": min(ratios) if ratios else None, "dialogue_to_bg_median": float(np.median(ratios)) if ratios else None,
          "pre_scare_bg_dbfs": sil, "scare_jump_db": peaks, "n_cues": len(sheet), "unique_cues": len({c["cue"] for c in sheet})}
    qa["checks"] = {
        "dialogue_clear (min ≥ 8 dB, median ≥ 12 dB)": (not ratios) or (qa["dialogue_to_bg_min"] >= 8 and qa["dialogue_to_bg_median"] >= 12),
        "silence_before_scare (≤ −40 dBFS)": all(s <= -40 for s in sil),
        "scare_contrast (≥ 20 dB)": all(p >= 20 for p in peaks),
        "no_clip": bool(float(np.abs(mix).max()) <= 0.9)}
    qa["checks"] = {k: bool(v) for k, v in qa["checks"].items()}
    qa["pass"] = all(qa["checks"].values())
    (out / "cue_sheet.json").write_text(json.dumps(sorted(sheet, key=lambda c: c["t"]), ensure_ascii=False, indent=1))
    (out / "qa_score.json").write_text(json.dumps(qa, ensure_ascii=False, indent=1))
    print(json.dumps(qa, ensure_ascii=False))


if __name__ == "__main__":
    main()
