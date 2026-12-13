#!/usr/bin/env python3
"""CP06 · Sinh thư viện 180 cue âm thanh kinh dị nguyên bản bằng SuperCollider (NRT, CPU).

Tất định: cùng seed => cùng file. Mỗi cue = một Score SuperCollider tạo từ các SynthDef trong synthdefs.scd.
Dùng:  python3 gen_library.py --out LIBDIR [--only ID,ID] [--limit N]
Ra:    LIBDIR/raw/<id>.wav (48 kHz stereo) + LIBDIR/cues.json (danh sách cue + tag) ; sau đó chạy post_library.py
"""
import argparse, json, os, random, subprocess, sys, time, zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Thang ngũ cung Việt: điệu Oán (buồn, ma mị) và điệu Bắc. Cung tính theo bán cung so với chủ âm.
OAN = [0, 3, 5, 7, 10]
BAC = [0, 2, 5, 7, 9]


def hz(root, semis):
    return round(root * 2 ** (semis / 12), 3)


def ev(t, name, **kw):
    return [round(t, 3), name, kw]


def phrase(rng, inst, t0, length, root, scale, dens=0.6, octs=(0, 12), pan=0.0, amp=0.3):
    """Câu nhạc ngẫu nhiên có kiểm soát trên ngũ cung, kiểu luyến láy dân gian."""
    out, t = [], t0
    while t < t0 + length:
        deg = rng.choice(scale) + rng.choice(octs)
        d = rng.choice([1.2, 1.6, 2.2, 3.0])
        if inst == "danbau":
            out.append(ev(t, "danbau", f=hz(root, deg), harm=rng.choice([1, 2, 2, 3]), bend=rng.choice([0, 0, 1, -1, 2, 3]),
                          bendt=rng.uniform(0.4, 1.0), dur=d, pan=pan, amp=amp))
        elif inst == "dannhi":
            nxt = deg + rng.choice([0, -2, 2, 3, -3, 5])
            out.append(ev(t, "dannhi", f=hz(root, deg), f2=hz(root, nxt), glide=rng.uniform(0.3, 1.0), dur=d + 0.8, pan=pan, amp=amp * 0.8))
        elif inst == "sao":
            nxt = deg + rng.choice([0, 0, 2, -2])
            out.append(ev(t, "sao", f=hz(root * 2, deg), f2=hz(root * 2, nxt), dur=d, pan=pan, amp=amp * 0.7))
        elif inst == "ru":
            out.append(ev(t, "voice_ru", f=hz(root, deg), f2=hz(root, deg - rng.choice([1, 2, 3])), vow=rng.choice([0, 1, 1]),
                          dur=d + 1.2, pan=pan, amp=amp * 0.7))
        t += d * (1.0 / dens) * rng.uniform(0.7, 1.3)
    return out


def build():
    cues = []

    def add(cid, cat, tags, dur, events, space="none", level="bed"):
        cues.append({"id": cid, "cat": cat, "tags": tags, "dur": round(dur, 2), "events": events, "space": space, "level": level})

    R = random.Random(20261213)
    # ---------------- A. 60 nhạc nền (30 s) ----------------
    for i in range(12):  # drone sợ hãi
        rng = random.Random(1000 + i); f = rng.choice([36.7, 41.2, 43.65, 49, 55, 61.7])
        evs = [ev(0, "drone", f=f, cut=rng.randint(350, 1100), det=rng.uniform(0.3, 1.2), move=rng.uniform(0.03, 0.12), dur=30, seed=i, amp=0.22),
               ev(0, "rumble", f=f / 2, dur=30, seed=i + 50, amp=0.25)]
        if i % 3 == 0:
            evs.append(ev(rng.uniform(8, 18), "reverse_swell", f=f * 2, dur=3.5, amp=0.2))
        add(f"BED_DREAD_{i+1:02d}", "music_bed", ["dread", "drone", "night", "indoor", "outdoor"], 30, evs, "hall")
    for i in range(10):  # dân gian ma mị (đàn bầu trên drone)
        rng = random.Random(2000 + i); root = rng.choice([196, 207.65, 220, 233])
        evs = [ev(0, "drone", f=root / 4, cut=600, dur=30, seed=100 + i, amp=0.07)]
        evs += phrase(rng, "danbau", rng.uniform(2, 4), 24, root, OAN, dens=0.8, pan=rng.uniform(-0.4, 0.4))
        add(f"BED_FOLK_DANBAU_{i+1:02d}", "music_bed", ["folk", "danbau", "eerie", "vietnam", "unease"], 30, evs, "hall")
    for i in range(8):  # chùa đêm
        rng = random.Random(3000 + i); f = rng.choice([150, 165, 180, 200])
        evs = [ev(0, "drone", f=f / 4, cut=420, dur=30, seed=200 + i, amp=0.06), ev(0, "insects", dur=30, seed=i, amp=0.05)]
        t = rng.uniform(1, 3)
        while t < 27:
            evs.append(ev(t, "chuong", f=f, decay=rng.uniform(7, 11), pan=rng.uniform(-0.3, 0.3), amp=0.35)); t += rng.uniform(7, 11)
        t = rng.uniform(4, 6)
        for k in range(rng.randint(6, 12)):
            evs.append(ev(t, "mo", f=rng.choice([820, 900, 960]), pan=0.2, amp=0.25)); t += rng.choice([0.6, 0.6, 1.2, 1.8])
        add(f"BED_TEMPLE_NIGHT_{i+1:02d}", "music_bed", ["temple", "chuong", "mo", "vietnam", "dread", "spiritual"], 30, evs, "temple")
    for i in range(8):  # tiếng ru ma
        rng = random.Random(4000 + i); root = rng.choice([262, 277, 294, 311])
        evs = [ev(0, "pad_cluster", f=root / 2, dur=30, seed=300 + i, amp=0.08, bright=1200)]
        evs += phrase(rng, "ru", 2, 25, root, OAN, dens=0.4, octs=(0,), pan=rng.uniform(-0.6, 0.6), amp=0.3)
        if i % 2:
            evs += phrase(rng, "dannhi", 10, 16, root, OAN, dens=0.3, pan=-0.5, amp=0.12)
        add(f"BED_LULLABY_GHOST_{i+1:02d}", "music_bed", ["lullaby", "ru", "ghost", "female", "vietnam", "eerie", "sorrow"], 30, evs, "room")
    for i in range(8):  # căng thẳng nhịp
        rng = random.Random(5000 + i); f = rng.choice([55, 58.27, 61.74])
        evs = [ev(0, "pad_cluster", f=f * 2, dur=30, seed=400 + i, amp=0.1, spread=0.08), ev(0, "rumble", f=f / 2, dur=30, seed=i + 70, amp=0.2)]
        bpm = rng.choice([60, 66, 72]); t = 2.0
        while t < 28:
            evs.append(ev(t, "trong", f=rng.choice([55, 60, 65]), decay=0.9, amp=0.35)); t += 60 / bpm * rng.choice([1, 1, 2])
        add(f"BED_TENSION_{i+1:02d}", "music_bed", ["tension", "pulse", "suspense", "build"], 30, evs, "hall")
    for i in range(8):  # bi thương nhị
        rng = random.Random(6000 + i); root = rng.choice([330, 349.2, 370, 392])
        evs = [ev(0, "pad_cluster", f=root / 4, dur=30, seed=500 + i, amp=0.08, bright=900)]
        evs += phrase(rng, "dannhi", 1.5, 26, root, OAN, dens=0.42, octs=(0, 12), pan=rng.uniform(-0.3, 0.3), amp=0.22)
        add(f"BED_SORROW_NHI_{i+1:02d}", "music_bed", ["sorrow", "dannhi", "vietnam", "aftermath", "release"], 30, evs, "hall")
    for i in range(6):  # rượt đuổi
        rng = random.Random(7000 + i); f = rng.choice([49, 55, 61.7])
        evs = [ev(0, "rumble", f=f / 2, dur=30, seed=i + 90, amp=0.3), ev(18, "riser", f=f * 2, f2=f * 16, dur=11.5, seed=i, amp=0.25)]
        t, bpm = 0.5, rng.choice([132, 140, 150])
        while t < 29.5:
            evs.append(ev(t, "trong", f=rng.choice([60, 70, 90]), decay=0.35, amp=0.45, pan=rng.uniform(-0.2, 0.2)))
            if rng.random() < 0.25:
                evs.append(ev(t, "chieng", f=f * 2, decay=2, amp=0.2))
            t += 60 / bpm * rng.choice([0.5, 0.5, 1])
        add(f"BED_CHASE_{i+1:02d}", "music_bed", ["chase", "terror", "fast", "climax"], 30, evs, "none")

    # ---------------- B. 24 nền không gian (30 s) ----------------
    for i in range(6):
        rng = random.Random(8000 + i)
        evs = [ev(0, "insects", dur=30, seed=10 + i, rate=rng.uniform(14, 24), f=rng.uniform(4000, 5600), amp=0.1),
               ev(0, "wind", dur=30, seed=20 + i, cut=500, amp=0.08)]
        evs.append(ev(rng.uniform(3, 20), "gecko", f=rng.uniform(950, 1250), pan=rng.uniform(-0.8, 0.8), amp=0.25))
        if i % 2:
            evs.append(ev(rng.uniform(5, 25), "owl", f=rng.uniform(340, 420), pan=rng.uniform(-0.9, 0.9), amp=0.15))
        if i % 3 == 0:
            evs.append(ev(rng.uniform(8, 22), "howl", f=rng.uniform(380, 460), dur=4, pan=rng.uniform(-0.9, 0.9), amp=0.08))
        add(f"AMB_VILLAGE_NIGHT_{i+1:02d}", "ambience", ["night", "village", "outdoor", "insects", "gecko", "vietnam"], 30, evs, "outdoor")
    for i in range(5):
        rng = random.Random(8100 + i)
        evs = [ev(0, "rain", dur=30, seed=30 + i, dens=rng.randint(250, 700), amp=0.22)]
        if i >= 2:
            evs.append(ev(rng.uniform(6, 18), "thunder", dur=8, seed=40 + i, amp=0.4))
        add(f"AMB_RAIN_{i+1:02d}", "ambience", ["rain", "storm", "indoor", "outdoor", "night"], 30, evs, "room" if i % 2 else "outdoor")
    for i in range(5):
        rng = random.Random(8200 + i)
        evs = [ev(0, "wind", dur=30, seed=50 + i, gust=rng.uniform(0.08, 0.3), cut=rng.randint(400, 1100), amp=0.25)]
        for k in range(rng.randint(2, 5)):  # tre cọ kẹt
            evs.append(ev(rng.uniform(2, 27), "creak", f=rng.uniform(180, 320), f2=rng.uniform(120, 200), dur=rng.uniform(0.8, 1.8), pan=rng.uniform(-0.8, 0.8), amp=0.12, seed=k))
        add(f"AMB_WIND_BAMBOO_{i+1:02d}", "ambience", ["wind", "bamboo", "outdoor", "forest", "night"], 30, evs, "outdoor")
    for i in range(4):
        rng = random.Random(8300 + i)
        evs = [ev(0, "water", dur=30, seed=60 + i, amp=0.25), ev(0, "insects", dur=30, seed=70 + i, amp=0.05)]
        for k in range(rng.randint(2, 4)):
            evs.append(ev(rng.uniform(2, 27), "drip", f=rng.uniform(900, 1800), pan=rng.uniform(-0.6, 0.6), amp=0.15))
        add(f"AMB_RIVER_POND_{i+1:02d}", "ambience", ["water", "river", "pond", "outdoor", "night"], 30, evs, "outdoor")
    for i in range(4):
        rng = random.Random(8400 + i)
        evs = [ev(0, "fire", dur=30, seed=80 + i, amp=0.15), ev(0, "rumble", f=30, dur=30, seed=85 + i, amp=0.06)]
        evs.append(ev(0, "clock", dur=30, rate=1, pan=0.4, amp=0.06 if i % 2 else 0.0001))
        add(f"AMB_LAMP_ROOM_{i+1:02d}", "ambience", ["indoor", "lamp", "fire", "room", "night", "quiet"], 30, evs, "room")

    # ---------------- C. 36 stinger / chuyển cảnh ----------------
    for i in range(10):
        rng = random.Random(9000 + i)
        add(f"STING_SCARE_{i+1:02d}", "stinger", ["scare", "jump", "impact"], 4,
            [ev(0, "stinger", f=rng.choice([41.2, 46.25, 55, 61.7]), dur=3.8, amp=0.5), ev(0, "sub_hit", f=rng.choice([32, 36, 40]), amp=0.5)], "hall", "hit")
    for i in range(8):
        rng = random.Random(9100 + i); d = rng.choice([4, 5, 6, 8])
        add(f"RISER_{i+1:02d}", "riser", ["riser", "build", "tension"], d,
            [ev(0, "riser", dur=d, f=rng.choice([60, 80, 100]), f2=rng.choice([480, 640, 900]), seed=i, amp=0.35)], "hall", "hit")
    for i in range(6):
        rng = random.Random(9200 + i)
        add(f"SWELL_REVERSE_{i+1:02d}", "riser", ["reverse", "appear", "ghost", "transition"], 3,
            [ev(0, "reverse_swell", f=rng.choice([98, 110, 123, 147]), dur=2.8, amp=0.4)], "hall", "hit")
    for i in range(6):
        rng = random.Random(9300 + i)
        add(f"HIT_SUB_{i+1:02d}", "stinger", ["impact", "sub", "cut", "transition"], 3, [ev(0, "sub_hit", f=rng.choice([30, 34, 38, 42, 46]), amp=0.6)], "none", "hit")
    for i in range(6):
        rng = random.Random(9400 + i)
        add(f"HIT_CHIENG_{i+1:02d}", "stinger", ["chieng", "gong", "vietnam", "impact", "ritual"], 7,
            [ev(0, "chieng", f=rng.choice([82, 92, 104, 116]), decay=rng.uniform(4, 7), amp=0.6), ev(0, "sub_hit", f=36, amp=0.3)], "temple", "hit")

    # ---------------- D. 42 tiếng động ----------------
    def sfx(prefix, n, tags, dur, mk, space="room"):
        for i in range(n):
            rng = random.Random(zlib.crc32(prefix.encode()) % 10000 + i)
            add(f"SFX_{prefix}_{i+1:02d}", "sfx", tags, dur, mk(rng, i), space, "sfx")
    sfx("DOOR_CREAK", 6, ["door", "creak", "wood", "indoor"], 3.5, lambda r, i: [ev(0.1, "creak", f=r.uniform(90, 160), f2=r.uniform(50, 90), dur=r.uniform(1.5, 3), seed=i, amp=0.4)])
    sfx("STEPS_WOOD", 4, ["steps", "footsteps", "wood", "indoor", "approach"], 6,
        lambda r, i: [ev(0.3 + k * r.uniform(0.6, 0.9), "step", f=r.uniform(150, 220), surface=0, amp=0.3 + k * 0.04, pan=-0.6 + k * 0.15) for k in range(7)])
    sfx("STEPS_DIRT", 3, ["steps", "footsteps", "dirt", "leaves", "outdoor", "approach"], 6,
        lambda r, i: [ev(0.3 + k * r.uniform(0.55, 0.8), "step", surface=1, amp=0.25 + k * 0.04, pan=0.6 - k * 0.15) for k in range(7)], "outdoor")
    sfx("KNOCK", 4, ["knock", "door", "wood"], 3, lambda r, i: [ev(0.1 + k * r.choice([0.25, 0.35, 0.6]), "knock", f=r.uniform(110, 170), amp=0.5) for k in range(r.choice([2, 3, 3, 4]))])
    sfx("WHISPER", 6, ["whisper", "ghost", "voice", "spatial"], 4,
        lambda r, i: [ev(0.1, "whisper", dur=r.uniform(2.5, 3.8), rate=r.uniform(5, 9), seed=i, pan=r.choice([-0.9, 0.9, 0]), pmove=0.9, amp=0.3)])
    sfx("BREATH", 3, ["breath", "close", "fear"], 5, lambda r, i: [ev(0.1, "breath", dur=4.6, rate=r.uniform(0.4, 0.9), amp=0.3, pan=r.uniform(-0.5, 0.5))])
    sfx("SCRAPE", 3, ["scrape", "nails", "wood", "glass"], 3, lambda r, i: [ev(0.1, "scrape", dur=r.uniform(1.5, 2.6), f=r.uniform(700, 1400), seed=i, amp=0.3)])
    sfx("DRIP", 2, ["drip", "water", "quiet"], 4, lambda r, i: [ev(0.2 + k * r.uniform(0.7, 1.2), "drip", f=r.uniform(1000, 1700), amp=0.25) for k in range(3)])
    sfx("GLASS", 2, ["glass", "cup", "altar", "indoor"], 3, lambda r, i: [ev(0.1, "glass", f=r.uniform(1800, 2800), amp=0.3)])
    sfx("CLOCK", 1, ["clock", "tick", "indoor", "quiet"], 8, lambda r, i: [ev(0, "clock", dur=8, rate=r.choice([1, 0.9]), amp=0.25)])
    sfx("GECKO", 2, ["gecko", "tacke", "night", "vietnam", "omen"], 6, lambda r, i: [ev(0.1, "gecko", f=r.uniform(950, 1250), amp=0.35)], "outdoor")
    sfx("STATIC", 2, ["static", "radio", "tv", "interference"], 4, lambda r, i: [ev(0, "static", dur=3.8, seed=i, amp=0.2)])
    sfx("OWL", 2, ["owl", "night", "outdoor", "omen"], 3, lambda r, i: [ev(0.1, "owl", f=r.uniform(330, 420), amp=0.3)], "outdoor")
    sfx("DOG_HOWL", 2, ["dog", "howl", "night", "outdoor", "omen"], 5, lambda r, i: [ev(0.1, "howl", dur=4.5, f=r.uniform(380, 470), amp=0.25)], "outdoor")

    # ---------------- E. 18 câu/nhát nhạc cụ dân gian ----------------
    def folk(prefix, n, tags, dur, mk, space="hall"):
        for i in range(n):
            rng = random.Random(zlib.crc32(prefix.encode()) % 10000 + 50 + i)
            add(f"FOLK_{prefix}_{i+1:02d}", "folk", tags + ["vietnam"], dur, mk(rng, i), space, "sfx")
    folk("DANBAU", 5, ["danbau", "phrase", "eerie"], 10, lambda r, i: phrase(r, "danbau", 0.2, 8, r.choice([196, 220, 233]), OAN, dens=1.1))
    folk("DANNHI", 4, ["dannhi", "phrase", "sorrow"], 10, lambda r, i: phrase(r, "dannhi", 0.2, 7, r.choice([330, 370, 392]), OAN, dens=0.5))
    folk("SAO", 3, ["sao", "flute", "distant", "phrase"], 9, lambda r, i: phrase(r, "sao", 0.2, 6, r.choice([294, 330]), BAC, dens=0.5), "outdoor")
    folk("MO", 2, ["mo", "temple", "ritual", "pulse"], 8, lambda r, i: [ev(0.1 + k * 0.6, "mo", f=r.choice([850, 900]), amp=0.35) for k in range(12)], "temple")
    folk("CHUONG", 2, ["chuong", "bell", "temple", "omen"], 12, lambda r, i: [ev(0.1, "chuong", f=r.choice([160, 190]), decay=10, amp=0.5)], "temple")
    folk("TRONG_CHIENG", 2, ["trong", "chieng", "ritual", "funeral"], 10,
          lambda r, i: [ev(0.1 + k * 1.1, "trong", f=60, decay=1, amp=0.5) for k in range(6)] + [ev(0.1 + k * 3.3, "chieng", f=96, decay=4, amp=0.5) for k in range(3)], "temple")
    assert len(cues) == 180, len(cues)
    ids = [c["id"] for c in cues]
    assert len(set(ids)) == len(ids)
    return cues


def sc_val(v):
    if isinstance(v, str):
        return "\\" + v
    return repr(float(v)) if isinstance(v, float) else str(v)


def write_scd(cues, raw_dir, scd_path):
    lines = [f'"{HERE / "synthdefs.scd"}".load;', "~jobs = ["]
    for c in cues:
        msgs = []
        for k, (t, name, kw) in enumerate(c["events"]):
            args = ", ".join(f"\\{a}, {sc_val(v)}" for a, v in kw.items())
            msgs.append(f"[{t}, [\\s_new, \\{name}, {1000 + k}, 0, 0, {args}]]")
        msgs.append(f"[{c['dur'] + 0.05}, [\\c_set, 0, 0]]")
        lines.append(f'["{raw_dir / (c["id"] + ".wav")}", {c["dur"]}, [{", ".join(msgs)}]],')
    lines.append("];")
    lines.append("""
fork {
  var cond = Condition.new, t0 = Main.elapsedTime;
  ~jobs.do {|j, i|
    cond.test = false;
    Score(j[2]).recordNRT(outputFilePath: j[0], headerFormat: "wav", sampleFormat: "float",
      options: ServerOptions.new.numOutputBusChannels_(2).sampleRate_(48000).memSize_(65536),
      duration: j[1], action: { cond.test = true; cond.signal });
    cond.wait;
    ("RENDERED " ++ (i+1) ++ "/" ++ ~jobs.size ++ " " ++ j[0].basename).postln;
  };
  ("ALLDONE " ++ (Main.elapsedTime - t0).round(0.1)).postln;
  0.exit;
};""")
    scd_path.write_text("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out).resolve(); raw = out / "raw"; raw.mkdir(parents=True, exist_ok=True)
    cues = build()
    (out / "cues.json").write_text(json.dumps(cues, ensure_ascii=False, indent=1))
    sel = cues
    if a.only:
        keep = set(a.only.split(",")); sel = [c for c in cues if c["id"] in keep]
    if a.limit:
        sel = sel[: a.limit]
    scd = out / "render_library.scd"
    write_scd(sel, raw, scd)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox")
    t0 = time.time()
    p = subprocess.run(["sclang", str(scd)], env=env, capture_output=True, text=True, timeout=7200)
    log = p.stdout + p.stderr
    (out / "sclang.log").write_text(log)
    done = sum(1 for c in sel if (raw / f"{c['id']}.wav").exists())
    errs = [l for l in log.splitlines() if "ERROR" in l or "FAILURE" in l]
    print(json.dumps({"cues": len(sel), "rendered": done, "wall_s": round(time.time() - t0, 1), "errors": errs[:10]}, ensure_ascii=False))
    sys.exit(0 if done == len(sel) and not errs else 1)


if __name__ == "__main__":
    main()
