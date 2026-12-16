#!/usr/bin/env python3
"""vi_visemes.py - Vietnamese text + word timings -> frame-accurate viseme track.

Uses the Meta/Oculus 15-viseme set:
    sil, PP, FF, TH, DD, kk, CH, SS, nn, RR, aa, E, I, O, U

Pipeline: syllable G2P (onset / medial glide / nucleus / coda + tone), then
weighted timing inside each word, then per-frame trapezoid envelopes
(2-frame attack and release, linear crossfade), then normalization with 'sil'
filling the remainder. Standard library only, Python 3.13.

    python3 vi_visemes.py "Mẹ ơi, mẹ đâu rồi?" --t0 0 --t1 1.6 --fps 24
    python3 vi_visemes.py --words words.json --fps 24
    python3 vi_visemes.py --selftest
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata

VISEMES = ("sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn", "RR",
           "aa", "E", "I", "O", "U")

# Combining tone marks (after NFD) -> tone name. Other diacritics
# (breve, circumflex, horn) belong to the base letter and are kept.
TONE_MARKS = {"\u0300": "huyen", "\u0301": "sac", "\u0303": "nga",
              "\u0309": "hoi", "\u0323": "nang"}
# Tone effect on nucleus duration: sac/nang shorten 15%, huyen/nga/hoi lengthen 10%.
TONE_NUCLEUS_FACTOR = {"ngang": 1.0, "sac": 0.85, "nang": 0.85,
                       "huyen": 1.10, "nga": 1.10, "hoi": 1.10}

# Longest match first.
ONSETS = ("ngh", "ng", "nh", "ch", "tr", "th", "ph", "kh", "gh", "gi", "qu",
          "b", "c", "d", "đ", "g", "h", "k", "l", "m", "n", "p", "r", "s",
          "t", "v", "x")
CODAS = ("ch", "nh", "ng", "c", "m", "n", "p", "t")
VOWELS = set("aăâeêioôơuưy")
FRONT_VOWELS = set("eêiy")

# Phoneme (grapheme) -> viseme for onsets, glide and vowels.
PHONEME_VISEME = {
    # bilabials / labiodentals
    "b": "PP", "m": "PP", "p": "PP",
    "ph": "FF", "v": "FF",
    # alveolars: 'th' is aspirated /tʰ/, not dental -> DD; 'd' (/z/) -> DD
    "th": "DD", "t": "DD", "đ": "DD", "d": "DD",
    "n": "nn", "l": "nn",
    # velars / glottal
    "c": "kk", "k": "kk", "q": "kk", "g": "kk", "gh": "kk", "kh": "kk",
    "ng": "kk", "ngh": "kk", "h": "kk",
    # palatals / retroflex
    "ch": "CH", "tr": "CH", "gi": "CH", "nh": "CH",
    # sibilants and r
    "x": "SS", "s": "SS", "r": "RR",
    # labial glide /w/ (from qu- and medial o/u)
    "w": "U",
    # loan-letter fallbacks
    "f": "FF", "j": "CH", "z": "SS",
    # vowels
    "a": "aa", "ă": "aa", "â": "aa", "ơ": "aa",
    "e": "E", "ê": "E",
    "i": "I", "y": "I",
    "o": "O", "ô": "O",
    "u": "U", "ư": "U",
}
# Coda -> viseme (nh/ch become CH after a front vowel, see parse_syllable).
CODA_VISEME = {"m": "PP", "p": "PP", "n": "nn", "t": "DD",
               "ng": "kk", "c": "kk", "nh": "kk", "ch": "kk",
               "i": "I", "y": "I", "o": "U", "u": "U"}
# Diphthongs: split into two vowel visemes with a 60/40 time share.
DIPHTHONGS = {"iê": ("i", "ê"), "yê": ("y", "ê"), "ia": ("i", "a"),
              "ya": ("y", "a"), "uô": ("u", "ô"), "ua": ("u", "a"),
              "ươ": ("ư", "ơ"), "ưa": ("ư", "a")}
# Nuclei beginning with a medial labial glide (o/u = /w/ + vowel).
MEDIALS = ("oa", "oă", "oe", "uâ", "uê", "uy", "uơ")

W_ONSET, W_GLIDE, W_NUCLEUS, W_CODA = 0.7, 0.5, 2.0, 0.6
DIPH_SHARE = (0.6, 0.4)
PAUSE_WEIGHT = 1.5        # extra weight after , . ? ! etc. (uniform timing only)
WORD_GAP_SIL = 0.12        # inter-word gaps longer than this (s) go to 'sil'
ATTACK_FRAMES = 2
RELEASE_FRAMES = 2
PP_MIN_PEAK = 0.9
PP_FORCED = 0.95          # closure weight forced at the centre of a PP segment
PUNCT_PAUSE = set(",.;:!?…")
PUNCT_STRIP = ",.;:!?…\"'()[]{}“”‘’«»"
SYL_SPLIT = re.compile(r"[\s\-\u2010-\u2015]+")

# Jaw opening per viseme (0..1).
JAW_OPEN = {"aa": 1.0, "O": 0.75, "E": 0.6, "I": 0.4, "U": 0.35,
            "kk": 0.25, "DD": 0.2, "nn": 0.2, "RR": 0.2, "CH": 0.15,
            "TH": 0.15, "SS": 0.1, "PP": 0.0, "FF": 0.0, "sil": 0.0}


# ----------------------------------------------------------------- G2P ----

def split_tone(syl: str) -> tuple[str, str]:
    """Return (lowercase NFC base letters without tone marks, tone name)."""
    tone, out = "ngang", []
    for ch in unicodedata.normalize("NFD", unicodedata.normalize("NFC", syl).lower()):
        if ch in TONE_MARKS:
            tone = TONE_MARKS[ch]
        else:
            out.append(ch)
    base = unicodedata.normalize("NFC", "".join(out))
    return "".join(c for c in base if c.isalpha()), tone


def _seg(ph: str, vis: str, w: float) -> dict:
    return {"ph": ph, "v": vis, "w": w}


def parse_syllable(syl: str) -> dict | None:
    """Split one syllable into onset / glide / nucleus / coda segments."""
    base, tone = split_tone(syl)
    if not base:
        return None
    onset = next((o for o in ONSETS if base.startswith(o)), "")
    rest = base[len(onset):]
    if onset == "gi" and (not rest or rest[0] not in VOWELS):
        rest = "i" + rest                      # 'gì', 'gìn': i is the nucleus

    i = 0
    while i < len(rest) and rest[i] in VOWELS:
        i += 1
    vowels, coda = rest[:i], rest[i:]
    # Semivowel coda: final i/y/o/u of a multi-vowel cluster ('ai', 'ao', 'ươi').
    if not coda and len(vowels) >= 2 and vowels[-1] in "iyou" and vowels != "uy":
        vowels, coda = vowels[:-1], vowels[-1]

    segs = []
    if onset == "qu":                          # qu = /k/ + labial glide /w/
        segs += [_seg("qu", "kk", W_ONSET), _seg("w", "U", W_GLIDE)]
    elif onset:
        segs.append(_seg(onset, PHONEME_VISEME.get(onset, "DD"), W_ONSET))
        if len(vowels) >= 2 and vowels[:2] in MEDIALS:
            segs.append(_seg("w", "U", W_GLIDE))
            vowels = vowels[1:]
    elif len(vowels) >= 2 and vowels[:2] in MEDIALS:
        segs.append(_seg("w", "U", W_GLIDE))
        vowels = vowels[1:]

    nuc_w = W_NUCLEUS * TONE_NUCLEUS_FACTOR[tone]
    if vowels in DIPHTHONGS:
        parts = list(zip(DIPHTHONGS[vowels], DIPH_SHARE))
    else:
        parts = [(c, 1.0 / len(vowels)) for c in vowels]
    for ch, share in parts:
        segs.append(_seg(ch, PHONEME_VISEME.get(ch, "aa"), nuc_w * share))

    if coda:
        vis = CODA_VISEME.get(coda) or PHONEME_VISEME.get(coda[-1], "DD")
        if coda in ("nh", "ch") and vowels and vowels[-1] in FRONT_VOWELS:
            vis = "CH"
        segs.append(_seg(coda, vis, W_CODA))
    return {"syl": syl, "base": base, "tone": tone, "onset": onset,
            "nucleus": vowels, "coda": coda, "segs": segs}


def word_syllables(word: str) -> list[dict]:
    """Parse a word (space/hyphen separated syllables) into syllable dicts."""
    return [p for p in (parse_syllable(s) for s in SYL_SPLIT.split(word) if s) if p]


def syllable_weight(p: dict) -> float:
    return sum(s["w"] for s in p["segs"])


# -------------------------------------------------------------- timing ----

def text_to_words_uniform(text: str, t0: float, t1: float) -> list[dict]:
    """Make word timings from plain text, distributing time by syllable weight."""
    items = []                                 # [word, weight, pause_after]
    for tok in text.split():
        syls = word_syllables(tok)
        pause = PAUSE_WEIGHT if tok[-1] in PUNCT_PAUSE else 0.0
        if not syls:
            if items:
                items[-1][2] = max(items[-1][2], pause)
            continue
        items.append([tok.strip(PUNCT_STRIP), sum(map(syllable_weight, syls)), pause])
    if not items:
        return []
    items[-1][2] = 0.0
    total = sum(w + p for _, w, p in items)
    scale = (t1 - t0) / total if total > 0 else 0.0
    out, t = [], t0
    for tok, w, p in items:
        a, t = t, t + w * scale
        out.append({"w": tok, "t0": round(a, 4), "t1": round(t, 4)})
        t += p * scale
    return out


def timed_segments(words: list[dict]) -> list[dict]:
    """Phoneme segments with absolute times (seconds, relative to line start)."""
    out, prev_end = [], None
    for wd in sorted(words, key=lambda d: float(d["t0"])):
        t0, t1 = float(wd["t0"]), float(wd["t1"])
        segs = [(p["syl"], s) for p in word_syllables(str(wd["w"])) for s in p["segs"]]
        if not segs or t1 <= t0:
            continue
        if out and prev_end is not None and 0 < t0 - prev_end <= WORD_GAP_SIL:
            out[-1]["t1"] = t0                 # bridge short gap: hold last shape
        total = sum(s["w"] for _, s in segs)
        t = t0
        for syl, s in segs:
            d = (t1 - t0) * s["w"] / total
            out.append({"syl": syl, "ph": s["ph"], "v": s["v"], "t0": t, "t1": t + d})
            t += d
        out[-1]["t1"] = t1
        prev_end = t1
    return out


def _floor3(x: float) -> float:
    return math.floor(x * 1000 + 1e-9) / 1000


def build_track(words: list[dict], fps: float, start_frame: int = 0) -> list[dict]:
    """Per-frame viseme weights [{"f": frame, "v": {viseme: weight}}, ...]."""
    segs = timed_segments(words)
    if not segs:
        return [{"f": start_frame, "v": {"sil": 1.0}}]
    n = math.ceil(max(s["t1"] for s in segs) * fps + RELEASE_FRAMES) + 1
    raw = [dict() for _ in range(n)]
    forced = set()                             # frames where PP closure is forced
    for s in segs:
        fs, fe = s["t0"] * fps, s["t1"] * fps
        lo = max(0, math.floor(fs - ATTACK_FRAMES / 2))
        hi = min(n - 1, math.ceil(fe + RELEASE_FRAMES / 2))
        for i in range(lo, hi + 1):
            # Trapezoid: linear ramps centred on segment edges, so adjacent
            # segments crossfade (0.5 / 0.5 at the boundary) over 2 frames.
            up = (i - fs) / ATTACK_FRAMES + 0.5
            down = (fe - i) / RELEASE_FRAMES + 0.5
            e = max(0.0, min(1.0, up, down))
            if e > 0:
                raw[i][s["v"]] = raw[i].get(s["v"], 0.0) + e
        if s["v"] == "PP" and fe - fs >= 1.0:
            forced.add(min(n - 1, max(0, round((fs + fe) / 2))))

    track = []
    for i, r in enumerate(raw):
        r.pop("sil", None)
        if i in forced:
            pp = min(1.0, max(r.get("PP", 0.0), PP_FORCED))
            others = sum(w for k, w in r.items() if k != "PP")
            k = (1.0 - pp) / others if others > 1.0 - pp else 1.0
            r = {v: w * k for v, w in r.items()}
            r["PP"] = pp
        else:
            tot = sum(r.values())
            if tot > 1.0:
                r = {v: w / tot for v, w in r.items()}
        v = {k: _floor3(w) for k, w in sorted(r.items(), key=lambda kv: -kv[1])
             if w >= 0.01}
        sil = round(1.0 - sum(v.values()), 3)
        if sil >= 0.001:
            v["sil"] = sil
        track.append({"f": start_frame + i, "v": v or {"sil": 1.0}})
    return track


def jaw_open(viseme_weights: dict) -> float:
    """Jaw opening 0..1 from a {viseme: weight} dict."""
    j = sum(JAW_OPEN.get(k, 0.1) * w for k, w in viseme_weights.items())
    return max(0.0, min(1.0, j))


# ------------------------------------------------------------ CLI/test ----

def load_words(path: str) -> list[dict]:
    """Load {w,t0,t1} list; also accepts whisper {word,start,end} / segments."""
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    if isinstance(data, dict):
        data = data.get("words") or [w for sg in data.get("segments", [])
                                     for w in sg.get("words", [])]
    out = []
    for d in data:
        w = str(d.get("w", d.get("word", ""))).strip()
        t0, t1 = d.get("t0", d.get("start")), d.get("t1", d.get("end"))
        if w and t0 is not None and t1 is not None:
            out.append({"w": w, "t0": float(t0), "t1": float(t1)})
    return out


SELFTEST_CASES = [
    ("Mai", ["PP", "aa", "I"]),
    ("nghĩ", ["kk", "I"]),
    ("quạt", ["kk", ("U", "O"), "aa", "DD"]),
    ("trời", ["CH", "aa", "I"]),
    ("những", ["CH", "U", "kk"]),
    ("phải", ["FF", "aa", "I"]),
    ("giữa", ["CH", "U", "aa"]),
    ("tuyết", ["DD", "U", "I", "E", "DD"]),
    ("thích", ["DD", "I", "CH"]),
]


def selftest() -> int:
    ok = True
    for text, exp in SELFTEST_CASES:
        got = [s["v"] for p in word_syllables(text) for s in p["segs"]]
        good = len(got) == len(exp) and all(
            g == e if isinstance(e, str) else g in e for g, e in zip(got, exp))
        print(f"{'PASS' if good else 'FAIL'}  {text!r}: {got}")
        ok &= good
    track = build_track(text_to_words_uniform("Ba mẹ ơi, mẹ đâu rồi?", 0, 2.0), 24)
    sums_ok = all(sum(k["v"].values()) <= 1.0 + 1e-6 for k in track)
    pp_ok = any(k["v"].get("PP", 0.0) >= PP_MIN_PEAK for k in track)
    sil_ok = track[-1]["v"].get("sil", 0.0) >= 0.99
    for name, good in (("weights sum <= 1", sums_ok),
                       ("PP closure >= 0.9", pp_ok),
                       ("ends in sil", sil_ok)):
        print(f"{'PASS' if good else 'FAIL'}  track: {name}")
        ok &= good
    print("ALL PASS" if ok else "SOME FAILED")
    return 0 if ok else 1


def segmentation(words: list[dict]) -> list[dict]:
    """Compact phoneme/viseme segmentation for debugging."""
    return [{"syl": s["syl"], "ph": s["ph"], "v": s["v"],
             "t0": round(s["t0"], 3), "t1": round(s["t1"], 3)}
            for s in timed_segments(words)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Vietnamese text/word timings -> Oculus viseme track (JSON).")
    ap.add_argument("text", nargs="?", default="", help="Vietnamese text line")
    ap.add_argument("--t0", type=float, default=0.0, help="line start (s)")
    ap.add_argument("--t1", type=float, default=None,
                    help="line end (s); default ~0.25 s per syllable")
    ap.add_argument("--fps", type=float, default=24.0)
    ap.add_argument("--start-frame", type=int, default=0)
    ap.add_argument("--words", help="JSON file with [{w,t0,t1}] or whisper output")
    ap.add_argument("--indent", type=int, default=None, help="JSON indent")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    if a.selftest:
        return selftest()
    if a.fps <= 0:
        ap.error("--fps must be > 0")
    if a.words:
        words = load_words(a.words)
    elif a.text.strip():
        n_syl = sum(len(word_syllables(t)) for t in a.text.split()) or 1
        t1 = a.t1 if a.t1 is not None else a.t0 + 0.25 * n_syl
        if t1 <= a.t0:
            ap.error("--t1 must be greater than --t0")
        words = text_to_words_uniform(a.text, a.t0, t1)
    else:
        ap.error("need TEXT, --words FILE or --selftest")

    track = build_track(words, a.fps, a.start_frame)
    out = {
        "fps": a.fps,
        "start_frame": a.start_frame,
        "words": words,
        "segments": segmentation(words),
        "track": [{"f": k["f"], "v": k["v"], "jaw": round(jaw_open(k["v"]), 3)}
                  for k in track],
    }
    print(json.dumps(out, ensure_ascii=False, indent=a.indent))
    return 0


if __name__ == "__main__":
    sys.exit(main())
