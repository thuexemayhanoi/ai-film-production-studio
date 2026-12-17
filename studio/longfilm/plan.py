#!/usr/bin/env python3
"""Bước 3 · Giọng + dòng thời gian.

  python3 studio/longfilm/plan.py voice HOR-003     # VieNeu đọc mọi lời kể/thoại (cache theo câu)
  python3 studio/longfilm/plan.py timeline HOR-003  # timeline.json + jaw.npz (khẩu hình theo âm lượng)

Thời gian lấy từ độ dài thật của giọng: hình chạy theo tiếng.
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS  # noqa: E402

FPS = 24
VTTS = "/opt/vieneu-tts/bin/vtts"
ACT_DUR = {"enter_left": 2.6, "enter_right": 2.6, "exit_left": 2.6, "exit_right": 2.6, "walk_center": 2.4,
           "kneel": 1.8, "bow": 1.6, "point": 1.6, "recoil": 1.4, "raise_arms": 1.8, "look_back": 1.6, "fall": 1.8,
           "float": 2.0, "vanish": 2.2, "appear": 2.2, "tremble": 1.8, "write": 2.2, "sit": 1.8, "idle": 1.2}
SFX_HOLD = {"thunder": 1.4, "gong": 1.2, "temple_bell": 1.2, "door": 0.6, "heartbeat": 1.0, "drum": 0.8}
SPEED = {"thì thầm": 0.93, "buồn": 0.94, "van xin": 0.97, "sợ": 1.04, "giận": 1.03, "lạnh lùng": 0.95}
STRONG = {"sợ", "giận", "thì thầm", "van xin", "ngạc nhiên", "cười"}
TITLE_S, CHAPTER_S, END_S, SCENE_TAIL = 5.0, 3.2, 14.0, 0.9


def lines_of(sp: dict) -> list[dict]:
    chars = {c["id"]: c for c in sp["characters"]}
    out = []
    for s in sp["scenes"]:
        for k, b in enumerate(s["beats"]):
            txt = (b.get("text") or "").strip()
            if b["t"] not in ("narr", "line", "act") or not txt:
                continue
            if b["t"] == "line":
                voice, spd = chars[b["who"]]["voice"], SPEED.get(b.get("emo", ""), 1.0)
            else:
                voice, spd = sp["narrator_voice"], 0.97
            b["_id"] = f"{s['id']}_{k:02d}"
            out.append({"id": b["_id"], "text": txt, "voice": voice, "speed": spd})
    return out


def cmd_voice(fid: str):
    fd = FILMS / fid
    sp = json.loads((fd / "screenplay.json").read_text(encoding="utf-8"))
    lines = lines_of(sp)
    (fd / "lines.json").write_text(json.dumps(lines, ensure_ascii=False, indent=1), encoding="utf-8")
    p = subprocess.run([VTTS, "lines", str(fd / "lines.json"), str(fd / "audio"), "--threads", "4", "--retries", "1"],
                       capture_output=True, text=True)
    (fd / "voice.log").write_text(p.stderr[-20000:] + "\n" + p.stdout, encoding="utf-8")
    dur = json.loads((fd / "audio/dur.json").read_text())
    tot = sum(dur.values())
    print(json.dumps({"rc": p.returncode, "lines": len(dur), "speech_min": round(tot / 60, 2)}, ensure_ascii=False))


def read_wav(p: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(p)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return x, sr


def jaw_track(p: Path) -> np.ndarray:
    x, sr = read_wav(p)
    hop = sr // FPS
    n = max(1, len(x) // hop)
    rms = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2) + 1e-9) for i in range(n)])
    ref = np.percentile(rms, 90) + 1e-6
    v = np.clip((rms / ref - 0.12) / 0.88, 0, 1)
    v = np.convolve(v, [0.25, 0.5, 0.25], "same")
    return (v * 255).astype(np.uint8)


class Shotter:
    """Chọn khung máy: toàn cảnh mở cảnh, trung cảnh/cận cảnh theo người nói, đổi góc khi giữ quá lâu."""

    def __init__(self, rng):
        self.rng = rng

    def make(self, kind, subject, scene_id, cast):
        r = self.rng
        move = r.choice(["push", "pull", "pan_l", "pan_r", "push", "drift"])
        return {"type": kind, "subject": subject, "move": move, "scene": scene_id, "cast": list(cast),
                "seed": r.randrange(1 << 30)}


def cmd_timeline(fid: str):
    fd = FILMS / fid
    sp = json.loads((fd / "screenplay.json").read_text(encoding="utf-8"))
    lines_of(sp)  # gán _id
    dur = json.loads((fd / "audio/dur.json").read_text())
    locs = {l["id"]: l for l in sp["locations"]}
    rng = random.Random(fid)
    sh = Shotter(rng)
    t = 0.0
    shots, audio, sfx, cards, acts, talks, scenes_out, chapters = [], [], [], [], [], [], [], []
    jaws = {}

    def cut(kind, subject, s, cast):
        if shots and shots[-1]["t0"] >= t - 1e-6:   # khung rỗng: thay
            shots.pop()
        shot = sh.make(kind, subject, s["id"], cast)
        shot["t0"] = t
        shots.append(shot)

    for si, s in enumerate(sp["scenes"]):
        loc = locs[s["location"]]
        s_t0 = t
        if s.get("chapter") and si > 0:
            chapters.append({"t": round(t, 2), "title": s["chapter"]})
            cards.append({"kind": "chapter", "t0": t, "t1": t + CHAPTER_S, "text": s["chapter"]})
        elif si == 0:
            chapters.append({"t": 0.0, "title": s.get("chapter") or "Mở đầu"})
        cast = list(s.get("cast", []))
        entering = set()
        for b in s["beats"]:
            if b.get("t") == "act" and b.get("do") in ("enter_left", "enter_right", "appear"):
                entering.add(b["who"])
        # trạng thái có mặt ban đầu
        present = {c: (c not in entering) for c in cast}
        cut("wide", None, s, cast)
        forced = None
        for b in s["beats"]:
            typ = b.get("t")
            if typ == "shot":
                forced = b.get("type", "wide")
                continue
            if typ == "sfx":
                sfx.append({"t": round(t, 3), "cue": b["cue"]})
                t += SFX_HOLD.get(b["cue"], 0.25)
                continue
            if typ not in ("narr", "line", "act"):
                continue
            d_audio = dur.get(b.get("_id", ""), 0.0)
            cur = shots[-1]
            held = t - cur["t0"]
            if typ == "line":
                who = b["who"]
                want = forced or ("close" if b.get("emo") in STRONG and rng.random() < 0.6 else "medium")
                if forced or cur["subject"] != who or cur["type"] != want or held > 7:
                    cut(want, who, s, cast)
                talks.append({"who": who, "t0": round(t, 3), "id": b["_id"]})
                jaws[b["_id"]] = jaw_track(fd / "audio" / f"{b['_id']}.wav")
            elif typ == "act":
                who, do = b["who"], b["do"]
                if do in ("enter_left", "enter_right", "appear"):
                    present[who] = True
                want = forced or ("wide" if do in ("enter_left", "enter_right", "exit_left", "exit_right", "fall",
                                                    "walk_center") else "medium")
                if forced or cur["type"] != want or (want != "wide" and cur["subject"] != who) or held > 6:
                    cut(want, who if want != "wide" else None, s, cast)
                d = max(ACT_DUR.get(do, 1.6), d_audio + 0.3 if d_audio else 0)
                acts.append({"who": who, "do": do, "t0": round(t, 3), "t1": round(t + ACT_DUR.get(do, 1.6), 3),
                             "scene": s["id"]})
                if do in ("exit_left", "exit_right", "vanish"):
                    present[who] = False
            else:  # narr
                if forced or held > 8.5:
                    options = ["wide", "wide", "insert"] + (["medium"] * (2 if any(present.values()) else 0))
                    k = forced or rng.choice(options)
                    subj = rng.choice([c for c, p in present.items() if p]) if k == "medium" and any(present.values()) else None
                    if k == "medium" and subj is None:
                        k = "wide"
                    cut(k, subj, s, cast)
            forced = None
            if d_audio:
                audio.append({"t": round(t, 3), "id": b["_id"], "kind": typ})
            if typ == "act":
                t += max(ACT_DUR.get(b["do"], 1.6), d_audio + 0.35 if d_audio else 0)
            else:
                t += d_audio + (0.42 if typ == "narr" else 0.32)
        t += SCENE_TAIL
        scenes_out.append({"id": s["id"], "t0": round(s_t0, 3), "t1": round(t, 3), "location": s["location"],
                           "mood": s.get("mood", "tense"), "music": s.get("music", "drone"),
                           "ambience": loc.get("ambience", "wind"), "light": loc.get("light", "moon"),
                           "weather": loc.get("weather", "none"), "time": loc.get("time", "night"),
                           "cast": cast, "entering": sorted(entering)})
        if si == 0:  # sau hook: thẻ tên phim
            cards.append({"kind": "title", "t0": t, "t1": t + TITLE_S, "text": sp["title"]})
            scenes_out.append({"id": "TITLE", "t0": round(t, 3), "t1": round(t + TITLE_S, 3), "location": None,
                               "mood": "awe", "music": "drone", "ambience": "silence", "light": "moon",
                               "weather": "none", "time": "night", "cast": [], "entering": []})
            shots.append({"type": "card", "subject": None, "move": "push", "scene": "TITLE", "cast": [],
                          "seed": 1, "t0": t})
            t += TITLE_S
    cards.append({"kind": "end", "t0": t, "t1": t + END_S, "text": sp.get("source_credit", "")})
    scenes_out.append({"id": "END", "t0": round(t, 3), "t1": round(t + END_S, 3), "location": None, "mood": "sad",
                       "music": "sorrow", "ambience": "silence", "light": "moon", "weather": "none", "time": "night",
                       "cast": [], "entering": []})
    shots.append({"type": "card", "subject": None, "move": "pull", "scene": "END", "cast": [], "seed": 2, "t0": t})
    t += END_S
    for i, s in enumerate(shots):
        s["t1"] = shots[i + 1]["t0"] if i + 1 < len(shots) else t
        s["f0"], s["f1"] = round(s["t0"] * FPS), round(s["t1"] * FPS)
    shots = [s for s in shots if s["f1"] > s["f0"]]
    tl = {"id": fid, "fps": FPS, "duration": round(t, 3), "frames": round(t * FPS), "shots": shots,
          "scenes": scenes_out, "audio": audio, "sfx": sfx, "cards": cards, "acts": acts, "talks": talks,
          "chapters": chapters}
    (fd / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    np.savez_compressed(fd / "jaw.npz", **jaws)
    print(json.dumps({"duration_min": round(t / 60, 2), "shots": len(shots), "lines": len(audio),
                      "avg_shot_s": round(t / max(1, len(shots)), 1)}, ensure_ascii=False))


if __name__ == "__main__":
    {"voice": cmd_voice, "timeline": cmd_timeline}[sys.argv[1]](sys.argv[2])
