#!/usr/bin/env python3
"""Voice Director — multi-character AI dialogue for batch film production (CPU, offline, no paid API).

    vd.py cast    SCRIPT --cast cast.json --lock voice_bible.lock.json      # auto-casting, locks voices
    vd.py plan    SCRIPT --cast ... --lock ...                               # dry run: what will be spoken / synthesised
    vd.py render  SCRIPT --cast ... --lock ... -o OUT [--music bed.ogg]      # voices → timing → lips → subs → mix → QA
    vd.py preview OUT -o film.mp4                                            # lip-synced test film (BT.709, −14 LUFS)

Engines: VieNeu-TTS v3 Turbo (Vietnamese, through the `vtts` CLI of the vieneu-tts skill) and Qwen3-TTS
CustomVoice (English + 9 other languages, through engines/qwen_worker.py in its own venv). Original code;
the agent-real-talk repository (no licence) was used as an architecture reference only.

Script format (UTF-8 text):
    @title: Chợ sáng          @music: bed.ogg -17        @sfxdir: sfx
    # Cảnh 1                  (scene heading: longer gap)
    [sfx: bicycle_bell_ring -8]                          (stand-alone sound cue at the current time)
    BÀ BA {vui}: Bánh đa nóng giòn đây! [cười]
    TOM {en, curious, slow}: How much is one?
    >> CU TÍ {hào hứng}: Bà ơi!                          (">>" = cuts in, overlaps the previous line)
    Inline: [cười]/[laugh], [nghỉ 0.4]/[pause 0.4], [sfx: name gain_db]
"""
import argparse, hashlib, json, math, os, re, resource, shutil, subprocess, sys, time, unicodedata
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SR = 48000
SCHEMA = "vd-clip-v1"
HOME = Path.home()
VTTS = os.environ.get("VD_VTTS", str(HOME / ".vieneu-tts/bin/vtts"))
ASR_PY = os.environ.get("VD_ASR_PY", str(HOME / ".vieneu-tts/venv/bin/python"))      # has faster-whisper
QWEN_PY = os.environ.get("VD_QWEN_PY", "/root/.cine3d/qwen-tts-venv/bin/python")
RHUBARB = os.environ.get("VD_RHUBARB", "/root/.cine3d/upgrade/Rhubarb-Lip-Sync-1.14.0-Linux/rhubarb")
HF_HUB = Path(os.environ.get("HF_HUB_CACHE", HOME / ".cache/huggingface/hub"))
CACHE = Path(os.environ.get("VD_CACHE", HOME / ".cache/voice-director"))
FFMPEG = os.environ.get("VD_FFMPEG", "ffmpeg")

CATALOG = json.loads((HERE / "presets/voices.json").read_text(encoding="utf-8"))
EMO = json.loads((HERE / "presets/emotions.json").read_text(encoding="utf-8"))
LANGS = {"vi"} | set(CATALOG["engines"]["qwen"]["langs"])
LAUGH = {("vi", "female"): "Hì hì hì!", ("vi", "male"): "Ha ha ha!", ("vi", "child"): "Hí hí hí!",
         ("vi", "elder-female"): "Hà hà hà!", ("en", None): "Haha!", ("ja", None): "Fufufu!",
         ("zh", None): "Hahaha!", ("ko", None): "Hahaha!"}
STATS = {"synth": 0, "cache_hit": 0, "asr": 0, "retakes": 0, "lips": 0, "wall": {}}


def log(*a):
    print("[vd]", *a, file=sys.stderr, flush=True)


def sha(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def file_sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        raise SystemExit(f"command failed ({r.returncode}): {' '.join(map(str, cmd))[:300]}\n{r.stderr[-2000:]}")
    return r


# ------------------------------------------------------------------ audio io (ffmpeg, no extra deps)
def load(path, sr=SR):
    b = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    return np.frombuffer(b, np.float32).copy()


def save(path, x, sr=SR, ch=1, bits=16):
    x = np.clip(np.asarray(x, np.float32), -1, 1)
    fmt = {16: "pcm_s16le", 24: "pcm_s24le"}[bits]
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "f32le", "-ar", str(sr), "-ac", str(ch), "-i", "-",
                    "-c:a", fmt, str(path)], input=x.tobytes(), check=True)


def rms_db(x):
    """Speech level: RMS over 20 ms frames that are within 30 dB of the loudest frame."""
    n = 960
    f = x[: len(x) // n * n].reshape(-1, n)
    if not len(f):
        return -90.0
    e = 10 * np.log10(np.mean(f ** 2, axis=1) + 1e-12)
    act = e[e > e.max() - 30]
    return float(10 * np.log10(np.mean(10 ** (act / 10))))


def median_f0(x, sr=SR):
    """Median F0 (Hz) of voiced 40 ms frames by FFT autocorrelation; None if unvoiced."""
    n, hop = int(0.04 * sr), int(0.02 * sr)
    if len(x) < n:
        return None
    idx = np.arange(0, len(x) - n, hop)
    fr = np.stack([x[i:i + n] for i in idx]) * np.hanning(n)
    en = np.mean(fr ** 2, axis=1)
    fr = fr[en > en.max() * 0.05]
    if not len(fr):
        return None
    spec = np.fft.rfft(fr, 2 * n)
    ac = np.fft.irfft(np.abs(spec) ** 2)[:, :n]
    lo, hi = int(sr / 500), int(sr / 60)
    lag = lo + np.argmax(ac[:, lo:hi], axis=1)
    strength = ac[np.arange(len(ac)), lag] / (ac[:, 0] + 1e-9)
    f0 = sr / lag[strength > 0.45]
    return float(np.median(f0)) if len(f0) > 3 else None


# ------------------------------------------------------------------ script parsing
LINE_RE = re.compile(r"^(?P<ovl>>>\s*)?(?P<name>[^\s:{\[#@>][^:{]*?)\s*(?:\{(?P<tags>[^}]*)\})?\s*:\s*(?P<text>.+)$")
TOK_RE = re.compile(r"\[(?P<kind>cười|laugh|nghỉ|pause|sfx)\s*:?\s*(?P<arg>[^\]]*)\]", re.I)


def norm_emotion(tag):
    t = tag.strip().lower()
    if t in EMO["emotions"]:
        return t
    return EMO["aliases"].get(t)


def parse_sfx(arg):
    bits = arg.split()
    name, gain, off = bits[0] if bits else "", -10.0, 0.0
    for b in bits[1:]:
        if b.startswith("@"):
            off = float(b[1:])
        else:
            gain = float(b)
    return {"kind": "sfx", "name": name, "gain": gain, "offset": off}


def parse_script(path):
    meta = {"title": Path(path).stem, "music": None, "music_db": -17.0, "sfxdir": None, "lang": "vi"}
    events, scene, n, warns = [], 0, 0, []
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        s = raw.strip()
        if not s or s.startswith("<!--") or s.startswith("//"):
            continue
        if s.startswith("@"):
            k, _, v = s[1:].partition(":")
            k, v = k.strip().lower(), v.strip()
            if k == "music":
                p = v.split()
                meta["music"], meta["music_db"] = p[0], float(p[1]) if len(p) > 1 else -17.0
            elif k in meta:
                meta[k] = v
            continue
        if s.startswith("#"):
            scene += 1
            events.append({"kind": "scene", "scene": scene, "title": s.lstrip("# ").strip()})
            continue
        m = TOK_RE.fullmatch(s)
        if m and m["kind"].lower() == "sfx":
            events.append(parse_sfx(m["arg"]) | {"scene": scene})
            continue
        m = LINE_RE.match(s)
        if not m:
            if s.startswith("[") and s.endswith("]"):
                continue  # stage direction
            warns.append(f"ignored: {s[:60]}")
            continue
        n += 1
        line = {"kind": "line", "id": f"L{n:03d}", "scene": scene, "speaker": m["name"].strip().upper(),
                "overlap": bool(m["ovl"]), "lang": None, "emotion": "neutral", "pace": 1.0, "gap": 0.0,
                "take_bias": 0, "notes": []}
        for tag in [t.strip() for t in (m["tags"] or "").split(",") if t.strip()]:
            tl = tag.lower()
            if tl in LANGS:
                line["lang"] = tl
            elif tl in EMO["pace"]:
                line["pace"] *= EMO["pace"][tl]
            elif norm_emotion(tl):
                line["emotion"] = norm_emotion(tl)
            elif tl.startswith("gap="):
                line["gap"] = float(tl[4:])
            else:
                line["notes"].append(tag)
                warns.append(f"{line['id']}: unknown tag '{tag}' (kept as note)")
        parts, pos, text = [], 0, m["text"]
        for t in TOK_RE.finditer(text):
            seg = text[pos:t.start()].strip()
            if seg:
                parts.append({"kind": "say", "text": seg})
            k = t["kind"].lower()
            if k in ("cười", "laugh"):
                parts.append({"kind": "laugh"})
            elif k in ("nghỉ", "pause"):
                parts.append({"kind": "pause", "sec": float(t["arg"].replace(",", ".") or 0.5)})
            else:
                parts.append(parse_sfx(t["arg"]))
            pos = t.end()
        if text[pos:].strip():
            parts.append({"kind": "say", "text": text[pos:].strip()})
        line["parts"] = parts
        line["display"] = re.sub(r"\s+", " ", TOK_RE.sub(" ", text)).strip()
        events.append(line)
    for e in events:
        if e["kind"] == "line" and not e["lang"]:
            e["lang"] = None  # filled from the cast
    return meta, events, warns


# ------------------------------------------------------------------ casting + voice bible lock
def engine_for(lang):
    if lang == "vi":
        return "vieneu"
    if lang in CATALOG["engines"]["qwen"]["langs"]:
        return "qwen"
    raise SystemExit(f"no engine for language '{lang}'")


def score_voice(v, c, taken):
    s = 0.0
    child = c.get("age") == "child"
    # children's voices are rare in the presets: age matters more than gender for a child role
    s += 5 if v["gender"] == c.get("gender") else (-8 if c.get("gender") and not child else -2)
    s += (10 if child else 3) if v["age"] == c.get("age") else (1 if {v["age"], c.get("age")} <= {"young", "adult"} else 0)
    s += 2 if c.get("role") in v["roles"] else 0
    s += 2 if c.get("region") and v["region"].startswith(c["region"]) else 0
    s += 1.5 if v.get("native") == c.get("lang") else 0
    s += 0.5 if v.get("featured") else 0
    s -= 20 if v["id"] in taken else 0
    return s


def cast_characters(cast_path, lock_path, speakers, recast=()):
    cast = json.loads(Path(cast_path).read_text(encoding="utf-8")) if cast_path else {}
    cast = {k.upper(): v for k, v in cast.items() if not k.startswith("_")}
    lock = json.loads(Path(lock_path).read_text(encoding="utf-8")) if Path(lock_path).exists() else \
        {"schema": "vd-voice-bible-v1", "characters": {}}
    chars = lock["characters"]
    for r in recast:
        chars.pop(r.upper(), None)
    changed = []
    for name in speakers:
        c = cast.get(name, {})
        c.setdefault("lang", "vi")
        prof = {k: c.get(k) for k in ("lang", "gender", "age", "role", "region", "voice", "engine", "laugh",
                                      "speed", "pitch", "gain")}
        if name in chars:
            if chars[name].get("profile_sha") != sha(prof):
                log(f"WARN {name}: cast profile changed since lock — keeping locked voice (use --recast {name})")
            continue
        eng = c.get("engine") or engine_for(c["lang"])
        taken = {v["voice"] for v in chars.values()}
        if c.get("voice"):
            voice = c["voice"]
        else:
            pool = [v for v in CATALOG["voices"] if v["engine"] == eng]
            voice = max(pool, key=lambda v: score_voice(v, c, taken))["id"]
        e = CATALOG["engines"][eng]
        age_key = "child" if c.get("age") == "child" else (
            "elder-female" if c.get("age") == "elder" and c.get("gender") == "female" else c.get("gender"))
        laugh = c.get("laugh") or LAUGH.get((c["lang"], age_key)) or LAUGH.get((c["lang"], c.get("gender"))) \
            or LAUGH.get((c["lang"], None)) or "Haha!"
        chars[name] = {"engine": eng, "voice": voice, "lang": c["lang"], "model": e["model"],
                       "model_rev": e["model_rev"], "seed": int(sha(name)[:6], 16) % 100000,
                       "speed": c.get("speed", 1.0), "pitch": c.get("pitch", 0.0), "gain": c.get("gain", 0.0),
                       "laugh": laugh, "profile_sha": sha(prof), "locked_at": time.strftime("%Y-%m-%d %H:%M")}
        changed.append(name)
    Path(lock_path).write_text(json.dumps(lock, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return chars, changed


# ------------------------------------------------------------------ engines
def vnni():
    try:
        return bool(re.search(r"\b(avx512_vnni|avx_vnni)\b", Path("/proc/cpuinfo").read_text()))
    except OSError:
        return False


VIENEU_PREC = os.environ.get("VD_VIENEU_PRECISION") or ("int8" if vnni() else "fp32")
QWEN_DTYPE = os.environ.get("VD_QWEN_DTYPE", "bf16")
ANCHOR = os.environ.get("VD_QWEN_ANCHOR", "1") != "0"


def clip_key(ch, kind, text, lang, emotion, take):
    instruct = ""
    if ch["engine"] == "qwen":
        emo = "Laughing heartily, a short natural laugh." if kind == "laugh" else EMO["emotions"][emotion]["instruct"]
        if ANCHOR and emo:  # persona + pitch anchor keeps one timbre across emotions (measured: QA pitch table)
            v = next((x for x in CATALOG["voices"] if x["engine"] == "qwen" and x["id"] == ch["voice"]), {})
            emo = " ".join(filter(None, [v.get("persona"), CATALOG["engines"]["qwen"]["instruct_anchor"], emo]))
        instruct = emo
        prec = QWEN_DTYPE
    else:
        prec = VIENEU_PREC
    job = {"schema": SCHEMA, "engine": ch["engine"], "model": ch["model"], "rev": ch["model_rev"], "prec": prec,
           "voice": ch["voice"], "text": text, "lang": lang, "instruct": instruct,
           "seed": ch["seed"] + 1000 * take if ch["engine"] == "qwen" else take}
    return sha(job), job


def synth_vieneu(jobs, tmp):
    by_seed = {}
    for k, j in jobs:
        by_seed.setdefault(j["seed"], []).append((k, j))
    for seed, grp in by_seed.items():
        d = tmp / f"vieneu_s{seed}"
        d.mkdir(parents=True, exist_ok=True)
        segs = [{"id": k[:20], "text": j["text"], "voice": j["voice"], "pause_before": 0.3} for k, j in grp]
        (d / "in.json").write_text(json.dumps({"segments": segs}, ensure_ascii=False), encoding="utf-8")
        t = time.time()
        run([VTTS, "synth", str(d / "in.json"), "-o", str(d / "out"), "--name", "batch", "--asr", "off",
             "--seed", str(seed), "--precision", VIENEU_PREC, "--cache", str(CACHE / "vtts")],
            env=os.environ | {"HF_HUB_OFFLINE": "1"})
        for k, j in grp:
            shutil.copy(d / "out/stems" / f"{k[:20]}.wav", CACHE / "raw" / f"{k}.wav")
        log(f"vieneu: {len(grp)} clips seed {seed} in {time.time() - t:.1f}s")


def qwen_snapshot(model, rev):
    snaps = sorted((HF_HUB / f"models--{model.replace('/', '--')}" / "snapshots").glob(f"{rev}*"))
    if not snaps:
        raise SystemExit(f"Qwen model {model}@{rev} not in HF cache {HF_HUB} (download once with `hf download`)")
    return str(snaps[0])


def synth_qwen(jobs, tmp, threads):
    by_model = {}
    for k, j in jobs:
        by_model.setdefault((j["model"], j["rev"]), []).append((k, j))
    for (model, rev), grp in by_model.items():
        spec = {"model_dir": qwen_snapshot(model, rev), "dtype": QWEN_DTYPE, "threads": threads,
                "jobs": [{"out": str(CACHE / "raw" / f"{k}.wav"), "text": j["text"], "lang": j["lang"],
                          "speaker": j["voice"], "instruct": j["instruct"], "seed": j["seed"]} for k, j in grp]}
        p = tmp / f"qwen_{len(grp)}.json"
        p.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
        t = time.time()
        r = run(["nice", "-n", "5", QWEN_PY, "-I", str(HERE / "engines/qwen_worker.py"), str(p)],
                env=os.environ | {"HF_HUB_OFFLINE": "1"})
        evs = [json.loads(x) for x in r.stdout.splitlines() if x.startswith("{")]
        rss = next((e["max_rss_mb"] for e in evs if e["event"] == "exit"), None)
        STATS.setdefault("qwen_rss_mb", 0)
        STATS["qwen_rss_mb"] = max(STATS["qwen_rss_mb"], rss or 0)
        done = [e for e in evs if e["event"] == "done"]
        log(f"qwen: {len(done)} clips in {time.time() - t:.1f}s, RTF {np.mean([e['rtf'] for e in done]):.2f}, RSS {rss} MB")


ASR_SRC = r'''
import json, subprocess, sys, numpy as np
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8")
out = {}
for f, lang in json.load(open(sys.argv[1])):
    b = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                       capture_output=True, check=True).stdout
    segs, _ = m.transcribe(np.frombuffer(b, np.float32).copy(), language=lang, beam_size=1)
    out[f] = " ".join(s.text.strip() for s in segs)
json.dump(out, open(sys.argv[2], "w"), ensure_ascii=False)
'''


def asr_batch(items, tmp):
    """items: [(wav, lang)] → {wav: transcript} using faster-whisper small (int8, offline)."""
    if not items:
        return {}
    (tmp / "asr.py").write_text(ASR_SRC)
    (tmp / "asr_in.json").write_text(json.dumps(items))
    run([ASR_PY, "-I", str(tmp / "asr.py"), str(tmp / "asr_in.json"), str(tmp / "asr_out.json")],
        env=os.environ | {"HF_HUB_OFFLINE": "1"})
    STATS["asr"] += len(items)
    return json.loads((tmp / "asr_out.json").read_text())


VI_D = "không một hai ba bốn năm sáu bảy tám chín".split()


def vi_words(n):
    """Integer → Vietnamese words (ASR writes '5.000' where the script says 'năm nghìn')."""
    if n < 10:
        return VI_D[n]
    if n < 100:
        t, u = divmod(n, 10)
        s = "mười" if t == 1 else VI_D[t] + " mươi"
        return s + ("" if not u else " " + ("lăm" if u == 5 else "mốt" if u == 1 and t > 1 else VI_D[u]))
    for unit, name in ((10 ** 9, "tỷ"), (10 ** 6, "triệu"), (1000, "nghìn"), (100, "trăm")):
        if n >= unit:
            q, r = divmod(n, unit)
            s = vi_words(q) + " " + name
            return s + ("" if not r else " lẻ " + VI_D[r] if r < 10 and unit == 100 else " " + vi_words(r))
    return str(n)


def norm_text(s, lang="vi"):
    if lang == "vi":
        s = re.sub(r"\d[\d.,]*", lambda m: " " + vi_words(int(re.sub(r"[.,]", "", m.group()) or 0)) + " ", s)
    s = unicodedata.normalize("NFD", s.lower().replace("đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def cer(ref, hyp, lang="vi"):
    a, b = norm_text(ref, lang), norm_text(hyp, lang)
    if not a:
        return 0.0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb))
        prev = cur
    return prev[-1] / len(a)


# ------------------------------------------------------------------ render pipeline
def delivery(ch, line):
    e = EMO["emotions"][line["emotion"]]
    native = CATALOG["engines"][ch["engine"]]["native_emotion"]
    speed = ch["speed"] * line["pace"] * (1.0 if native else e["speed"])
    pitch = ch["pitch"] + (0.0 if native else e["pitch"])
    return {"speed": round(speed, 4), "pitch": round(pitch, 3), "gain": ch["gain"] + e["gain"],
            "lowpass": e.get("lowpass")}


def spoken(ch, line, text):
    """Light text shaping for engines without emotion control (punctuation carries prosody)."""
    if ch["engine"] == "vieneu" and line["emotion"] in ("excited", "angry", "surprised") and text.endswith("."):
        return text[:-1] + "!"
    return text


def post(raw_key, d):
    """Trim silences, apply tempo/pitch/lowpass; cached by (raw clip, delivery)."""
    k = sha("post-v1", raw_key, d)
    out = CACHE / "post" / f"{k}.wav"
    if out.exists():
        return k, out
    trim = "silenceremove=start_periods=1:start_threshold=-48dB:start_silence=0.02"
    af = [f"aresample={SR}", trim, "areverse", trim, "areverse"]
    if abs(d["speed"] - 1) > 1e-3 or abs(d["pitch"]) > 1e-3:
        af.append(f"rubberband=tempo={d['speed']:.4f}:pitch={2 ** (d['pitch'] / 12):.5f}:formant=preserved")
    if d.get("lowpass"):
        af.append(f"lowpass=f={d['lowpass']}")
    af.append("apad=pad_dur=0.03")
    run([FFMPEG, "-v", "error", "-y", "-i", str(CACHE / "raw" / f"{raw_key}.wav"), "-ac", "1", "-af", ",".join(af),
         "-c:a", "pcm_s16le", str(out)])
    return k, out


def lips(post_key, wav, text, lang):
    out = CACHE / "lips" / f"{post_key}.json"
    if out.exists():
        return json.loads(out.read_text())
    cues = []
    if Path(RHUBARB).exists():
        tmpd = CACHE / "lips" / f"{post_key}.txt"
        tmpd.write_text(text, encoding="utf-8")
        rec = ["-r", "pocketSphinx", "--dialogFile", str(tmpd)] if lang == "en" else ["-r", "phonetic"]
        r = subprocess.run([RHUBARB, "-q", "-f", "json", "--extendedShapes", "GHX", *rec, str(wav)],
                           capture_output=True, text=True)
        if r.returncode == 0:
            cues = [{"t0": c["start"], "t1": c["end"], "shape": c["value"]} for c in json.loads(r.stdout)["mouthCues"]]
        tmpd.unlink(missing_ok=True)
    if not cues:  # fallback: amplitude envelope → open/closed
        x = load(wav)
        n = SR // 25
        e = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1))
        lvl = np.digitize(e, [0.01, 0.04, 0.09])
        cues = [{"t0": i / 25, "t1": (i + 1) / 25, "shape": "XBCD"[l]} for i, l in enumerate(lvl)]
    out.write_text(json.dumps(cues))
    STATS["lips"] += 1
    return cues


def wrap2(t, w=42):
    if len(t) <= w:
        return t
    cut = t.rfind(" ", 0, len(t) // 2 + 8)
    return t[:cut] + "\n" + t[cut + 1:] if cut > 0 else t


def srt_ts(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def make_cues(lines):
    cues = []
    for ln in lines:
        text = ln["display"] or "(cười)"
        chunks = re.split(r"(?<=[.!?…])\s+", text) if len(text) > 84 else [text]
        merged = []
        for c in chunks:
            if merged and len(merged[-1]) + len(c) < 84:
                merged[-1] += " " + c
            else:
                merged.append(c)
        tot = sum(len(c) for c in merged)
        t = ln["start"]
        for c in merged:
            dur = (ln["end"] - ln["start"]) * len(c) / tot
            cues.append({"t0": round(t, 3), "t1": round(t + max(dur, 0.8), 3), "text": wrap2(c), "speaker": ln["speaker"]})
            t += dur
    for a, b in zip(cues, cues[1:]):  # no overlapping subtitles
        a["t1"] = min(a["t1"], b["t0"] - 0.04)
    return cues


def cmd_cast(a):
    meta, ev, warns = parse_script(a.script)
    speakers = list(dict.fromkeys(e["speaker"] for e in ev if e["kind"] == "line"))
    chars, changed = cast_characters(a.cast, a.lock, speakers, a.recast or [])
    for n in speakers:
        c = chars[n]
        print(f"{n:12s} {c['engine']:7s} {c['voice']:14s} lang={c['lang']} laugh={c['laugh']!r}"
              f"{'  (new)' if n in changed else ''}")
    return 0


def build_jobs(ev, chars):
    jobs = []
    for ln in (e for e in ev if e["kind"] == "line"):
        ch = chars[ln["speaker"]]
        ln["lang"] = ln["lang"] or ch["lang"]
        if engine_for(ln["lang"]) != ch["engine"]:
            raise SystemExit(f"{ln['id']} {ln['speaker']}: line language '{ln['lang']}' but locked engine "
                             f"'{ch['engine']}' — give this character one language or a second character entry")
        for p in ln["parts"]:
            if p["kind"] in ("say", "laugh"):
                p["spoken"] = ch["laugh"] if p["kind"] == "laugh" else spoken(ch, ln, p["text"])
                jobs.append((ln, p))
    return jobs


def cmd_plan(a):
    meta, ev, warns = parse_script(a.script)
    speakers = list(dict.fromkeys(e["speaker"] for e in ev if e["kind"] == "line"))
    chars, _ = cast_characters(a.cast, a.lock, speakers)
    for w in warns:
        log("WARN", w)
    for ln, p in build_jobs(ev, chars):
        ch = chars[ln["speaker"]]
        k, _ = clip_key(ch, p["kind"], p["spoken"], ln["lang"], ln["emotion"], 0)
        hit = "cache" if (CACHE / "raw" / f"{k}.wav").exists() else "SYNTH"
        print(f"{ln['id']} {ln['speaker']:10s} {ch['voice']:12s} {ln['emotion']:9s} {hit:5s} -> {p['spoken']}")


def cmd_render(a):
    t_all = time.time()
    for d in ("raw", "post", "lips", "vtts"):
        (CACHE / d).mkdir(parents=True, exist_ok=True)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / ".work"
    tmp.mkdir(exist_ok=True)
    meta, ev, warns = parse_script(a.script)
    base = Path(a.script).resolve().parent
    for w in warns:
        log("WARN", w)
    speakers = list(dict.fromkeys(e["speaker"] for e in ev if e["kind"] == "line"))
    chars, changed = cast_characters(a.cast, a.lock, speakers)
    if changed:
        log("cast new:", ", ".join(f"{n}→{chars[n]['voice']}" for n in changed))
    jobs = build_jobs(ev, chars)

    # ---- synthesis with ASR-checked takes
    t = time.time()
    pending = [(ln, p) for ln, p in jobs]
    for take in range(a.takes):
        need = {}
        for ln, p in pending:
            k, job = clip_key(chars[ln["speaker"]], p["kind"], p["spoken"], ln["lang"], ln["emotion"], take)
            p.setdefault("takes", []).append(k)
            if not (CACHE / "raw" / f"{k}.wav").exists():
                need[k] = job
            else:
                STATS["cache_hit"] += 1
        vjobs = [(k, j) for k, j in need.items() if j["engine"] == "vieneu"]
        qjobs = [(k, j) for k, j in need.items() if j["engine"] == "qwen"]
        if vjobs:
            synth_vieneu(vjobs, tmp)
        if qjobs:
            synth_qwen(qjobs, tmp, a.threads)
        STATS["synth"] += len(need)
        # ASR every clip whose take has no stored transcript yet (laughs skipped)
        todo = []
        for ln, p in pending:
            k = p["takes"][-1]
            m = CACHE / "raw" / f"{k}.json"
            if p["kind"] == "say" and not a.no_asr and not m.exists():
                todo.append((str(CACHE / "raw" / f"{k}.wav"), ln["lang"]))
        got = asr_batch(todo, tmp)
        for ln, p in pending:
            k = p["takes"][-1]
            m = CACHE / "raw" / f"{k}.json"
            wav = str(CACHE / "raw" / f"{k}.wav")
            if wav in got:
                m.write_text(json.dumps({"asr": got[wav], "text": p["spoken"], "lang": ln["lang"]},
                                        ensure_ascii=False))
            # CER is recomputed from the stored transcript, so metric fixes never need a new ASR pass
            p.setdefault("cer", {})[k] = round(cer(p["spoken"], json.loads(m.read_text())["asr"], ln["lang"]), 4) \
                if m.exists() else None
        if a.no_asr:
            break
        pending = [(ln, p) for ln, p in pending
                   if p["kind"] == "say" and (p["cer"][p["takes"][-1]] or 0) > a.cer_max]
        if not pending:
            break
        if take + 1 < a.takes:
            STATS["retakes"] += len(pending)
            log(f"retake {take + 1}: {', '.join(ln['id'] for ln, _ in pending)}")
    STATS["wall"]["synth_asr"] = round(time.time() - t, 1)

    # ---- pick best take, post-process, lip sync
    t = time.time()
    for ln, p in jobs:
        c = p.get("cer", {})
        scored = [(c.get(k) if c.get(k) is not None else 0.0, i, k) for i, k in enumerate(p["takes"])]
        best = min(scored)
        p["raw"], p["take"], p["cer_best"] = best[2], best[1], best[0] if p["kind"] == "say" else None
        p["delivery"] = delivery(chars[ln["speaker"]], ln)
        p["post"], wav = post(p["raw"], p["delivery"])
        p["wav"] = str(wav)
        p["dur"] = len(load(wav)) / SR
        p["lips"] = lips(p["post"], wav, p["spoken"], ln["lang"])
    STATS["wall"]["post_lips"] = round(time.time() - t, 1)

    # ---- timing (turn-taking rules, deterministic jitter)
    tm = EMO["timing"]
    cur, prev, lines, sfx_ev = tm["lead_in"], None, [], []
    new_scene = False
    for e in ev:
        if e["kind"] == "scene":
            new_scene = prev is not None
            continue
        if e["kind"] == "sfx":
            sfx_ev.append({**e, "t": cur + e["offset"]})
            continue
        ch = chars[e["speaker"]]
        jit = (int(sha(e["id"])[:4], 16) / 65535 - 0.5) * 2 * tm["jitter"]
        if prev is None:
            start = cur
        elif e["overlap"]:
            start = prev["end"] - tm["interrupt_overlap"]
        else:
            g = tm["same_speaker"] if prev["speaker"] == e["speaker"] else (
                tm["answer_after_question"] if prev["display"].rstrip().endswith("?") else tm["turn"])
            g += EMO["emotions"][e["emotion"]]["gap"] + e["gap"] + jit + (tm["scene_gap"] if new_scene else 0)
            start = prev["end"] + max(g, 0.06)
        new_scene, t0 = False, start
        segs = []
        for p in e["parts"]:
            if p["kind"] in ("say", "laugh"):
                gain = p["delivery"]["gain"] + (EMO["laugh_gain_db"] if p["kind"] == "laugh" else 0)
                segs.append({"kind": p["kind"], "t0": round(t0, 3), "t1": round(t0 + p["dur"], 3), "wav": p["wav"],
                             "gain_db": gain, "text": p["spoken"], "take": p["take"], "cer": p["cer_best"],
                             "lips": p["lips"]})
                t0 += p["dur"] + 0.08
            elif p["kind"] == "pause":
                t0 += p["sec"]
            else:
                sfx_ev.append({**p, "t": t0 + p["offset"], "scene": e["scene"]})
        end = max(s["t1"] for s in segs) if segs else t0
        ln = {"id": e["id"], "scene": e["scene"], "speaker": e["speaker"], "lang": e["lang"], "emotion": e["emotion"],
              "engine": ch["engine"], "voice": ch["voice"], "start": round(start, 3), "end": round(end, 3),
              "overlap": e["overlap"], "display": e["display"], "segments": segs}
        lines.append(ln)
        prev, cur = ln, end
    total = cur + tm["tail"]

    # ---- dialogue stem + per-character stems
    n = int(math.ceil(total * SR))
    dia = np.zeros(n, np.float32)
    stems = {s: np.zeros(n, np.float32) for s in speakers}
    target = -20.0
    for ln in lines:
        for s in ln["segments"]:
            x = load(s["wav"])
            g = 10 ** ((target - rms_db(x) + s["gain_db"]) / 20)
            i = int(s["t0"] * SR)
            x = (x * g)[: n - i]
            dia[i:i + len(x)] += x
            stems[ln["speaker"]][i:i + len(x)] += x
    (out / "stems").mkdir(exist_ok=True)
    save(out / "dialogue.wav", dia)
    for s, x in stems.items():
        save(out / "stems" / f"{re.sub(r'[^\w]+', '_', s).strip('_').lower()}.wav", x)

    # ---- sfx bed
    sfx = np.zeros(n, np.float32)
    sfxdir = (base / meta["sfxdir"]) if meta["sfxdir"] else base / "sfx"
    used_sfx = {}
    for e in sfx_ev:
        f = next((p for p in [sfxdir / f"{e['name']}.wav", sfxdir / e["name"]] if p.exists()), None)
        if not f:
            log("WARN missing sfx", e["name"])
            continue
        x = load(f)
        x *= 10 ** ((e["gain"] - rms_db(x) - 20) / 20)
        i = int(max(e["t"], 0) * SR)
        x = x[: n - i]
        sfx[i:i + len(x)] += x
        used_sfx[e["name"]] = file_sha(f)[:16]
    save(out / "sfx.wav", sfx)

    # ---- mix: music ducked under dialogue, then master −14 LUFS / −1.5 dBTP, BT.709 delivery is in `preview`
    t = time.time()
    music = a.music or meta["music"]
    mdb = a.music_db if a.music_db is not None else meta["music_db"]
    inputs = ["-i", str(out / "dialogue.wav"), "-i", str(out / "sfx.wav")]
    if music:
        mpath = (base / music) if not Path(music).is_absolute() else Path(music)
        inputs += ["-stream_loop", "-1", "-i", str(mpath)]
        fc = (f"[2:a]aresample={SR},aformat=channel_layouts=stereo,atrim=0:{total:.3f},volume={mdb}dB,"
              f"afade=t=in:d=1.5,afade=t=out:st={max(total - 2.5, 0):.2f}:d=2.5[m];"
              f"[0:a]asplit=2[d][sc];[sc]aformat=channel_layouts=stereo[scs];"
              f"[m][scs]sidechaincompress=threshold=0.02:ratio=6:attack=20:release=400:makeup=1[md];"
              f"[d]aformat=channel_layouts=stereo[ds];[1:a]aformat=channel_layouts=stereo[fx];"
              f"[ds][md][fx]amix=inputs=3:normalize=0:duration=first[mix]")
    else:
        fc = "[0:a][1:a]amix=inputs=2:normalize=0:duration=first,aformat=channel_layouts=stereo[mix]"
    run([FFMPEG, "-v", "error", "-y", *inputs, "-filter_complex", fc, "-map", "[mix]", "-ar", str(SR),
         "-c:a", "pcm_s24le", str(tmp / "premix.wav")])
    r = run([FFMPEG, "-hide_banner", "-i", str(tmp / "premix.wav"), "-af",
             "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    mj = json.loads(r.stderr[r.stderr.rfind("{"):])
    ln_args = (f"loudnorm=I=-14:TP=-1.5:LRA=11:measured_I={mj['input_i']}:measured_TP={mj['input_tp']}:"
               f"measured_LRA={mj['input_lra']}:measured_thresh={mj['input_thresh']}:offset={mj['target_offset']}:"
               f"linear=true")
    run([FFMPEG, "-v", "error", "-y", "-i", str(tmp / "premix.wav"), "-af", ln_args, "-ar", str(SR),
         "-c:a", "pcm_s24le", str(out / "master.wav")])
    STATS["wall"]["mix"] = round(time.time() - t, 1)

    # ---- subtitles, timing, lip-sync tracks
    cues = make_cues(lines)
    (out / "dialogue.srt").write_text("".join(f"{i}\n{srt_ts(c['t0'])} --> {srt_ts(c['t1'])}\n{c['text']}\n\n"
                                              for i, c in enumerate(cues, 1)), encoding="utf-8")
    lip = {"fps_hint": 24, "shapes": "Rhubarb A-H,X (Preston Blair)", "characters": {}}
    for ln in lines:
        for s in ln["segments"]:
            lip["characters"].setdefault(ln["speaker"], []).extend(
                {"t0": round(s["t0"] + c["t0"], 3), "t1": round(s["t0"] + c["t1"], 3), "shape": c["shape"]}
                for c in s["lips"])
    (out / "lipsync.json").write_text(json.dumps(lip, ensure_ascii=False), encoding="utf-8")
    timing = {"schema": "vd-timing-v1", "title": meta["title"], "duration": round(total, 3), "sampleRate": SR,
              "lines": [{k: v for k, v in ln.items()} | {"segments": [{k: v for k, v in s.items() if k != "lips"}
                                                                        for s in ln["segments"]]} for ln in lines],
              "sfx": [{k: e[k] for k in ("name", "t", "gain")} for e in sfx_ev], "cues": cues}
    (out / "timing.json").write_text(json.dumps(timing, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.copy(a.lock, out / "voice_bible.lock.json")

    # ---- QA
    qa = qa_report(out, lines, chars, speakers, total, a)
    STATS["wall"]["total"] = round(time.time() - t_all, 1)
    manifest = {"schema": "vd-manifest-v1", "script": {"path": str(a.script), "sha256": file_sha(a.script)},
                "cast_sha256": file_sha(a.cast) if a.cast else None, "lock_sha256": file_sha(a.lock),
                "music": {"path": str(music), "sha256": file_sha((base / music) if not Path(music).is_absolute() else music)}
                if music else None, "sfx": used_sfx,
                "engines": {"vieneu": {"precision": VIENEU_PREC, **CATALOG["engines"]["vieneu"]},
                            "qwen": {"dtype": QWEN_DTYPE, **CATALOG["engines"]["qwen"]}},
                "stats": STATS, "max_rss_children_mb": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss // 1024,
                "max_rss_self_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
                "api_usd": 0, "backend": "CPU only, offline",
                "outputs": {f.name: file_sha(f) for f in sorted(out.glob("*")) if f.is_file()},
                "qa_status": qa["status"]}
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    print(json.dumps({"status": qa["status"], "duration": round(total, 2), "lines": len(lines),
                      "synth": STATS["synth"], "cache_hit": STATS["cache_hit"], "retakes": STATS["retakes"],
                      "loudness": qa["loudness"], "cer_mean": qa["cer_mean"], "wall": STATS["wall"]}, ensure_ascii=False))
    return {"PASS": 0, "WARN": 2}.get(qa["status"], 1)


PITCH_EMOTIONS = {"surprised", "excited", "scared", "angry", "whisper"}  # expected to move F0; reported, not judged


def qa_report(out, lines, chars, speakers, total, a):
    r = run([FFMPEG, "-hide_banner", "-nostats", "-i", str(out / "master.wav"), "-af", "ebur128=peak=true",
             "-f", "null", "-"])
    tail = r.stderr[r.stderr.rfind("Summary:"):]
    I = float(re.search(r"I:\s+(-?[\d.]+) LUFS", tail)[1])
    TP = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)[1])
    say = [s for ln in lines for s in ln["segments"] if s["kind"] == "say"]
    cers = [s["cer"] for s in say if s["cer"] is not None]
    flagged = [(ln["id"], s["text"], s["cer"]) for ln in lines for s in ln["segments"]
               if s["cer"] is not None and s["cer"] > a.cer_max]
    voices = {s: sorted({ln["voice"] for ln in lines if ln["speaker"] == s}) for s in speakers}
    f0, emo_dev = {}, []
    for ln in lines:
        for s in ln["segments"]:
            if s["kind"] == "say" and ln["emotion"] in PITCH_EMOTIONS:
                v = median_f0(load(s["wav"]))
                if v:
                    emo_dev.append((ln["speaker"], ln["id"], ln["emotion"], v))
            elif s["kind"] == "say":
                v = median_f0(load(s["wav"]))
                if v:
                    f0.setdefault(ln["speaker"], []).append((ln["id"], v))
    drift = {}
    for spk, vals in f0.items():
        med = float(np.median([v for _, v in vals]))
        dev = [(i, round(12 * math.log2(v / med), 2)) for i, v in vals]
        drift[spk] = {"median_f0_hz": round(med, 1), "max_dev_st": max(abs(d) for _, d in dev),
                      "outliers": [i for i, d in dev if abs(d) > 4.0],
                      "emotional_lines_st": {i: round(12 * math.log2(v / med), 2)
                                             for sp, i, _, v in emo_dev if sp == spk}}
    checks = {
        "loudness_-14±1": abs(I + 14) <= 1.0,
        "true_peak_<=-1.0": TP <= -1.0,
        "one_voice_per_character": all(len(v) == 1 for v in voices.values()),
        "asr_cer_ok": not flagged,
        "pitch_consistency": all(not d["outliers"] for d in drift.values()),
        "subtitles": (out / "dialogue.srt").stat().st_size > 0,
        "lipsync_all_speech": all(s["lips"] for ln in lines for s in ln["segments"]),
    }
    hard = ("loudness_-14±1", "true_peak_<=-1.0", "one_voice_per_character", "subtitles", "lipsync_all_speech")
    status = "FAIL" if not all(checks[k] for k in hard) else ("PASS" if all(checks.values()) else "WARN")
    qa = {"status": status, "checks": checks, "loudness": {"I": I, "TP": TP}, "duration": round(total, 2),
          "lines": len(lines), "clips": len(say), "cer_mean": round(float(np.mean(cers)), 4) if cers else None,
          "cer_max": round(max(cers), 4) if cers else None, "flagged": flagged, "voices": voices,
          "pitch": drift, "overlaps": [ln["id"] for ln in lines if ln["overlap"]], "stats": STATS}
    (out / "qa.json").write_text(json.dumps(qa, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# QA — {status}", "", f"- Thời lượng {qa['duration']} s · {qa['lines']} câu · {qa['clips']} clip thoại",
          f"- Loudness {I} LUFS · true peak {TP} dBTP", f"- CER trung bình {qa['cer_mean']} · tối đa {qa['cer_max']}",
          f"- Tổng hợp mới {STATS['synth']} · cache {STATS['cache_hit']} · thu lại {STATS['retakes']}", "",
          "| Kiểm tra | Kết quả |", "|---|---|"] + [f"| {k} | {'PASS' if v else 'FAIL'} |" for k, v in checks.items()] + \
         ["", "| Nhân vật | Giọng | F0 trung vị | Lệch tối đa (st) |", "|---|---|---|---|"] + \
         [f"| {s} | {', '.join(voices[s])} | {drift.get(s, {}).get('median_f0_hz', '-')} Hz | "
          f"{drift.get(s, {}).get('max_dev_st', '-')} |" for s in speakers]
    if flagged:
        md += ["", "Cần nghe lại:"] + [f"- {i}: CER {c:.2f} — {t}" for i, t, c in flagged]
    (out / "qa.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return qa


# ------------------------------------------------------------------ preview film (lip-synced cards)
MOUTH = {"X": (34, 4), "A": (30, 4), "B": (40, 12), "C": (46, 22), "D": (52, 32), "E": (36, 26),
         "F": (22, 18), "G": (40, 10), "H": (44, 18)}
PALETTE = [(231, 111, 81), (42, 157, 143), (233, 196, 106), (69, 123, 157), (199, 125, 255), (244, 162, 97)]


def _disk(h, w, cy, cx, ry, rx):
    y, x = np.ogrid[:h, :w]
    d = ((y - cy) / max(ry, 1)) ** 2 + ((x - cx) / max(rx, 1)) ** 2
    return np.clip((1 - d) * max(ry, rx) / 2, 0, 1)


def sprite(color, shape, talking, blink, size=220):
    h = w = size
    img = np.zeros((h, w, 3), np.float32)
    a = np.zeros((h, w), np.float32)
    ring = _disk(h, w, h / 2, w / 2, 106, 106)
    face = _disk(h, w, h / 2, w / 2, 96, 96)
    rc = np.array((255, 255, 255) if talking else (40, 40, 48), np.float32)
    img += ring[..., None] * rc
    a = np.maximum(a, ring if talking else ring * 0.0)
    fc = np.array(color, np.float32)
    img = img * (1 - face[..., None]) + face[..., None] * fc
    a = np.maximum(a, face)
    for ex in (-34, 34):
        eye = _disk(h, w, h / 2 - 22, w / 2 + ex, 2 if blink else 11, 9)
        img = img * (1 - eye[..., None]) + eye[..., None] * np.array((25, 25, 35), np.float32)
    mw, mh = MOUTH.get(shape, MOUTH["X"])
    mouth = _disk(h, w, h / 2 + 40, w / 2, mh / 2 + 1.5, mw / 2)
    img = img * (1 - mouth[..., None]) + mouth[..., None] * np.array((70, 20, 30), np.float32)
    if shape in ("B", "C", "D", "G") and mh > 8:
        teeth = _disk(h, w, h / 2 + 40 - mh / 4, w / 2, max(mh / 6, 1.5), mw / 2.6)
        img = img * (1 - teeth[..., None]) + teeth[..., None] * 245
    return img, a


def cmd_preview(a):
    out = Path(a.dir)
    tm = json.loads((out / "timing.json").read_text(encoding="utf-8"))
    lip = json.loads((out / "lipsync.json").read_text(encoding="utf-8"))
    W, H = map(int, a.size.split("x"))
    fps, total = a.fps, tm["duration"]
    names = list(dict.fromkeys(ln["speaker"] for ln in tm["lines"]))
    xs = np.linspace(W / (len(names) + 1), W - W / (len(names) + 1), len(names)).astype(int)
    cy = int(H * 0.42)
    cache = {}
    def spr(i, shape, talk, blink):
        k = (i, shape, talk, blink)
        if k not in cache:
            cache[k] = sprite(PALETTE[i % len(PALETTE)], shape, talk, blink)
        return cache[k]
    tracks = {n: lip["characters"].get(n, []) for n in names}
    def shape_at(n, t):
        for c in tracks[n]:
            if c["t0"] <= t < c["t1"]:
                return c["shape"]
        return "X"
    talking = lambda n, t: any(ln["speaker"] == n and ln["start"] <= t < ln["end"] for ln in tm["lines"])
    scenes = sorted({ln["scene"] for ln in tm["lines"]})
    bgcols = [((28, 34, 52), (60, 46, 70)), ((34, 52, 44), (70, 66, 46)), ((52, 34, 34), (40, 46, 76))]
    def bg_for(t):
        sc = next((ln["scene"] for ln in reversed(tm["lines"]) if ln["start"] <= t), scenes[0])
        c0, c1 = bgcols[(sc - 1) % len(bgcols)]
        g = np.linspace(0, 1, H)[:, None, None]
        return (np.array(c0) * (1 - g) + np.array(c1) * g).astype(np.float32) * np.ones((1, W, 1), np.float32)
    bgs = {}
    srt = out / "dialogue.srt"
    font = a.font
    labels = ",".join(
        f"drawtext=fontfile={font}:text='{n.title()}':fontsize=30:fontcolor=white:x={x}-tw/2:y={cy + 125}:"
        f"shadowx=2:shadowy=2" for n, x in zip(names, xs))
    vf = (f"{labels},drawtext=fontfile={font}:text='{tm['title']}':fontsize=34:fontcolor=white@0.9:x=40:y=30,"
          f"subtitles={srt}:force_style='FontName=DejaVu Sans,FontSize=20,Outline=2,MarginV=40',"
          f"format=yuv420p")
    cmd = [FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-", "-i", str(out / "master.wav"), "-vf", vf, "-c:v", "libx264", "-preset", "medium", "-crf", "20",
           "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(a.o)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nf = int(math.ceil(total * fps))
    for f in range(nf):
        t = f / fps
        sc = next((ln["scene"] for ln in reversed(tm["lines"]) if ln["start"] <= t), scenes[0])
        if sc not in bgs:
            bgs[sc] = bg_for(t)
        frame = bgs[sc].copy()
        for i, (n, x) in enumerate(zip(names, xs)):
            blink = (int(t * 10) + i * 7) % 43 == 0
            img, al = spr(i, shape_at(n, t), talking(n, t), blink)
            s = img.shape[0]
            y0, x0 = cy - s // 2, x - s // 2
            region = frame[y0:y0 + s, x0:x0 + s]
            frame[y0:y0 + s, x0:x0 + s] = region * (1 - al[..., None]) + img * al[..., None]
        p.stdin.write(frame.clip(0, 255).astype(np.uint8).tobytes())
    p.stdin.close()
    if p.wait():
        raise SystemExit("ffmpeg preview failed")
    print(json.dumps({"preview": str(a.o), "frames": nf, "fps": fps}))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("cast", "plan", "render"):
        s = sub.add_parser(name)
        s.add_argument("script")
        s.add_argument("--cast", help="character sheet JSON (lang, gender, age, role, region, voice?, laugh?)")
        s.add_argument("--lock", required=True, help="voice bible lock (created/extended, reused across episodes)")
        if name == "cast":
            s.add_argument("--recast", nargs="*", help="drop these characters from the lock and cast again")
        if name == "render":
            s.add_argument("-o", "--out", required=True)
            s.add_argument("--music")
            s.add_argument("--music-db", type=float)
            s.add_argument("--takes", type=int, default=3, help="max takes per clip when ASR CER is too high")
            s.add_argument("--cer-max", type=float, default=0.35)
            s.add_argument("--no-asr", action="store_true")
            s.add_argument("--threads", type=int, default=2, help="CPU threads for Qwen")
    s = sub.add_parser("preview")
    s.add_argument("dir")
    s.add_argument("-o", required=True)
    s.add_argument("--size", default="1280x720")
    s.add_argument("--fps", type=int, default=24)
    s.add_argument("--font", default="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
    a = ap.parse_args()
    return {"cast": cmd_cast, "plan": cmd_plan, "render": cmd_render, "preview": cmd_preview}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
