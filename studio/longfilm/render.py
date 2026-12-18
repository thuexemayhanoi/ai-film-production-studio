#!/usr/bin/env python3
"""Bước 4 · Dựng hình: ghép phông nhiều lớp + rối cắt khớp + hiệu ứng → MP4 1080p24 (song song theo đoạn).

  python3 studio/longfilm/render.py HOR-003 [--jobs 4] [--from F --to F] [--preview]

Mỗi worker dựng một dải khung liền nhau, ghi thẳng vào ffmpeg (libx264), rồi nối bằng concat (stream copy).
Dải đã dựng xong (có .done) được giữ khi chạy lại (--resume mặc định).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from write import FILMS  # noqa: E402

OUT_W, OUT_H = 1920, 1080
CW, CH = 2074, 1166            # khung dựng dư 8 % để zoom
STAGE_W, STAGE_H = 1920, 1080  # toạ độ sân khấu = toạ độ phông
FLOOR_Y = 990                  # chân nhân vật
CHAR_H = 760                   # chiều cao nhân vật trên sân khấu
FONT_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
FONT_SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SLOTS = {1: [960], 2: [700, 1220], 3: [610, 960, 1310]}
PARALLAX = {"sky": 0.15, "far": 0.45, "mid": 1.0, "near": 1.5}
GRADE = {  # nhân màu theo nguồn sáng (R, G, B) và độ sáng
    "moon": ((0.78, 0.86, 1.05), 0.92), "lantern": ((1.08, 0.92, 0.72), 0.95), "candle": ((1.1, 0.9, 0.7), 0.9),
    "fire": ((1.15, 0.88, 0.66), 1.0), "daylight": ((1.0, 0.98, 0.94), 1.0), "ghostfire": ((0.72, 1.0, 0.95), 0.9),
    "dusk": ((1.08, 0.86, 0.82), 0.95), "storm": ((0.75, 0.82, 0.95), 0.85)}
FLICKER = {"lantern": 0.05, "candle": 0.07, "fire": 0.09, "ghostfire": 0.06}


def ease(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


class Film:
    def __init__(self, fid: str):
        self.fd = FILMS / fid
        self.sp = json.loads((self.fd / "screenplay.json").read_text(encoding="utf-8"))
        self.tl = json.loads((self.fd / "timeline.json").read_text(encoding="utf-8"))
        self.fps = self.tl["fps"]
        jz = np.load(self.fd / "jaw.npz")
        self.jaw = {k: jz[k] for k in jz.files}
        self.chars = {c["id"]: c for c in self.sp["characters"]}
        self.hscale = {cid: char_height(c) for cid, c in self.chars.items()}
        self.locs = {l["id"]: l for l in self.sp["locations"]}
        self.scenes = self.tl["scenes"]
        self.rigs = {}
        for cid in self.chars:
            p = self.fd / "art/chars" / cid / "rig.json"
            if p.exists():
                self.rigs[cid] = json.loads(p.read_text())
        self.acts_by = {}
        for a in self.tl["acts"]:
            self.acts_by.setdefault(a["who"], []).append(a)
        self.talks_by = {}
        for tk in self.tl["talks"]:
            self.talks_by.setdefault(tk["who"], []).append(tk)
        self._grain = None
        self._vig = None

    # ───────── tài nguyên có cache ─────────
    @lru_cache(maxsize=64)
    def part(self, cid, p):
        rig = self.rigs[cid]
        info = rig["parts"].get(p)
        if not info:
            return None
        im = Image.open(self.fd / "art/chars" / cid / f"{p}.png").convert("RGBA")
        x0, y0, _, _ = info["bbox"]
        px, py = info["pivot"]
        # đặt pivot vào tâm ảnh vuông để xoay quanh pivot
        corners = [(x0, y0), (x0 + im.width, y0), (x0, y0 + im.height), (x0 + im.width, y0 + im.height)]
        R = int(max(math.hypot(cx - px, cy - py) for cx, cy in corners)) + 4
        pad = Image.new("RGBA", (2 * R, 2 * R), (0, 0, 0, 0))
        pad.paste(im, (int(round(R - (px - x0))), int(round(R - (py - y0)))))
        return pad, (px, py), R

    @lru_cache(maxsize=512)
    def part_tinted(self, cid, p, k, tint):
        got = self.part(cid, p)
        if got is None:
            return None
        pad, (px, py), R = got
        size = max(2, int(2 * R * k))
        im = pad.resize((size, size), Image.BILINEAR)
        if tint != (1.0, 1.0, 1.0):
            r, g, b, a = im.split()
            r = r.point(lambda v, m=tint[0]: min(255, int(v * m)))
            g = g.point(lambda v, m=tint[1]: min(255, int(v * m)))
            b = b.point(lambda v, m=tint[2]: min(255, int(v * m)))
            im = Image.merge("RGBA", (r, g, b, a))
        return im, (px * k, py * k), size / 2

    @lru_cache(maxsize=4096)
    def part_scaled(self, cid, p, k, ang_q, tint):
        got = self.part_tinted(cid, p, k, tint)
        if got is None:
            return None
        im, pv, half = got
        if ang_q:
            im = im.rotate(ang_q / 2.0, resample=Image.BILINEAR)
        bb = im.getchannel("A").getbbox() or (0, 0, 1, 1)
        return im.crop(bb), pv, half, (bb[0], bb[1])

    @lru_cache(maxsize=48)
    def layer(self, lid, name):
        p = self.fd / "art/locs" / lid / f"{name}.png"
        if not p.exists():
            return None
        im = Image.open(p).convert("RGBA")
        if name == "near":
            # tiền cảnh chỉ được ở mép trái/phải hoặc dải đáy: xoá phần lấn vào vùng diễn (x 330..1590, trên y 1035)
            W, H = im.size
            sx, sy = W / 1920, H / 1080
            x = np.arange(W) / sx
            keep_x = np.clip(np.maximum((330 - x) / 90 + 1, (x - 1590) / 90 + 1), 0, 1)
            y = np.arange(H) / sy
            keep_y = np.clip((y - 1035) / 30 + 1, 0, 1)
            m = np.maximum(keep_x[None, :], keep_y[:, None])
            a = np.asarray(im.getchannel("A"), np.float32) * m
            im.putalpha(Image.fromarray(a.astype(np.uint8)))
        return im

    @lru_cache(maxsize=48)
    def loc_gain(self, lid, light):
        """Phơi sáng tự động theo bối cảnh: nền quá tối thì nâng (tối đa 1,9×) để xem được trên điện thoại."""
        base = Image.new("RGBA", (480, 270), (0, 0, 0, 255))
        for name in ("sky", "far", "mid", "near"):
            L = self.layer(lid, name)
            if L is not None:
                base.alpha_composite(L.resize((480, 270), Image.BILINEAR))
        m = GRADE.get(light, GRADE["moon"])
        lum = np.asarray(base.convert("L"), np.float32).mean() * m[1]
        return float(np.clip(64.0 / max(lum, 1.0), 1.0, 1.9))

    def grain(self, i):
        if self._grain is None:
            rng = np.random.default_rng(7)
            self._grain = [(rng.normal(0, 7.5, (OUT_H // 2, OUT_W // 2, 1))).astype(np.float32) for _ in range(6)]
        g = self._grain[i % 6]
        return np.repeat(np.repeat(g, 2, 0), 2, 1)

    def vignette(self):
        if self._vig is None:
            y, x = np.mgrid[0:OUT_H, 0:OUT_W].astype(np.float32)
            d = np.sqrt(((x - OUT_W / 2) / (OUT_W / 2)) ** 2 + ((y - OUT_H / 2) / (OUT_H / 2)) ** 2)
            self._vig = (1 - 0.42 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
        return self._vig

    # ───────── tra cứu theo thời gian ─────────
    def scene_at(self, t):
        for s in self.scenes:
            if s["t0"] <= t < s["t1"]:
                return s
        return self.scenes[-1]

    def act_state(self, cid, t, scene_id):
        """(hành động, tiến độ 0..1, đã xong các hành động 'bền' trong cảnh)"""
        cur, persist = None, {}
        for a in self.acts_by.get(cid, []):
            if a["scene"] != scene_id or a["t0"] > t:
                continue
            if t < a["t1"]:
                cur = (a["do"], (t - a["t0"]) / max(0.01, a["t1"] - a["t0"]))
            persist[a["do"]] = True
            persist["_last"] = a["do"]
        return cur, persist

    def jaw_at(self, cid, t):
        for tk in self.talks_by.get(cid, []):
            f = int((t - tk["t0"]) * self.fps)
            arr = self.jaw.get(tk["id"])
            if arr is not None and 0 <= f < len(arr):
                return arr[f] / 255.0
        return 0.0


def pose(film: Film, cid: str, t: float, scene: dict, slot_x: float):
    """→ dict(x, y_off, facing, angles{part}, jaw, blink, alpha, rot, visible)"""
    c = film.chars[cid]
    ghost = c.get("kind") == "ghost"
    aura = c.get("kind") == "deity"
    seed = (sum(map(ord, cid)) * 37 % 1000) / 1000.0
    ang = {p: 0.0 for p in ("arm_far", "arm_near", "leg_far", "leg_near", "head")}
    breathe = math.sin(2 * math.pi * (t / 4.2 + seed))
    ang["arm_far"] = 2.0 * breathe
    ang["arm_near"] = -2.0 * breathe
    ang["head"] = 1.2 * math.sin(2 * math.pi * (t / 6.3 + seed))
    y_off = -3.0 * breathe
    x = slot_x
    if len(scene["cast"]) == 1 or slot_x < 960:
        facing = 1
    elif slot_x > 960:
        facing = -1
    else:  # giữa: quay về nhân vật chính (đứng đầu danh sách)
        facing = 1 if scene["cast"][0] == cid else -1
    alpha, rot, visible = 1.0, 0.0, True
    entering = cid in scene.get("entering", [])
    cur, done = film.act_state(cid, t, scene["id"])
    if entering and not (done.get("enter_left") or done.get("enter_right") or done.get("appear")):
        visible = False
    if done.get("exit_left") or done.get("exit_right") or done.get("vanish"):
        last = done.get("_last")
        if last in ("exit_left", "exit_right", "vanish") and (cur is None or cur[0] != last):
            visible = False
    def center_target():
        # đi vào giữa nhưng dừng cạnh bạn diễn đang đứng giữa, không chồng lên người khác
        tgt = 960.0
        for other, ox in cast_x(film, scene["cast"]).items():
            if other != cid and film.hscale.get(other, 1.0) >= 0.6 and abs(ox - tgt) < 260:
                tgt = ox + math.copysign(260, (slot_x - ox) or 1)
        return tgt
    if done.get("walk_center") and (cur is None or cur[0] != "walk_center"):
        x = center_target()
    if done.get("fall") and (cur is None or cur[0] != "fall"):
        rot = -82.0
    legsq = 1.0
    if done.get("kneel") and (cur is None or cur[0] not in ("kneel",)):
        y_off += CHAR_H * 0.16; legsq = 0.68
    if done.get("sit") and (cur is None or cur[0] != "sit"):
        y_off += CHAR_H * 0.12; legsq = 0.76
    if ghost:
        y_off += -14 + 8 * math.sin(2 * math.pi * (t / 3.1 + seed))
        alpha = 0.72
    talk = film.jaw_at(cid, t)
    if cur:
        do, k = cur
        e = ease(k)
        # vào/ra từ mép gần chỗ đứng: không đi xuyên qua bạn diễn đang đứng giữa khung
        if len(scene["cast"]) > 1:
            if do in ("enter_left", "enter_right"):
                do = "enter_right" if slot_x > 960 else ("enter_left" if slot_x < 960 else do)
            elif do in ("exit_left", "exit_right"):
                do = "exit_right" if slot_x > 960 else ("exit_left" if slot_x < 960 else do)
        walk = math.sin(2 * math.pi * t * 1.6)
        if do in ("enter_left", "enter_right", "exit_left", "exit_right", "walk_center"):
            ang["leg_far"], ang["leg_near"] = 18 * walk, -18 * walk
            ang["arm_far"], ang["arm_near"] = -14 * walk, 14 * walk
            y_off += -6 * abs(walk)
            if do == "enter_left":
                x = -260 + (slot_x + 260) * e; facing = 1
            elif do == "enter_right":
                x = STAGE_W + 260 - (STAGE_W + 260 - slot_x) * e; facing = -1
            elif do == "exit_left":
                x = slot_x - (slot_x + 300) * e; facing = -1
            elif do == "exit_right":
                x = slot_x + (STAGE_W + 300 - slot_x) * e; facing = 1
            else:
                x = slot_x + (center_target() - slot_x) * e
        elif do == "kneel":
            y_off += CHAR_H * 0.16 * e; legsq = 1 - 0.32 * e
            ang["head"] -= 10 * e; ang["arm_near"] += 12 * e; ang["arm_far"] += 10 * e
        elif do == "sit":
            y_off += CHAR_H * 0.12 * e; legsq = 1 - 0.24 * e
        elif do == "bow":
            b = math.sin(math.pi * k)
            ang["head"] -= 18 * b; ang["arm_near"] += 16 * b; ang["arm_far"] += 13 * b
        elif do == "point":
            a = ease(min(1, k * 3)) * (1 - ease(max(0, k - 0.8) * 5))
            ang["arm_near"] += 62 * a
        elif do == "recoil":
            a = math.sin(math.pi * k)
            x -= 40 * facing * a; ang["head"] += 12 * a; ang["arm_near"] += 28 * a; ang["arm_far"] += 22 * a
        elif do == "raise_arms":
            a = math.sin(math.pi * min(1, k * 1.2))
            ang["arm_near"] += 75 * a; ang["arm_far"] += 68 * a; ang["head"] += 8 * a
        elif do == "look_back":
            if 0.25 < k < 0.8:
                facing = -facing
        elif do == "fall":
            rot = -82.0 * ease(k * 1.4)
        elif do == "float":
            y_off -= 40 * math.sin(math.pi * k)
        elif do == "vanish":
            alpha *= 1 - e
        elif do == "appear":
            alpha *= e
        elif do == "tremble":
            x += 3 * math.sin(t * 61); ang["arm_near"] += 4 * math.sin(t * 47); ang["head"] += 2 * math.sin(t * 53)
        elif do == "write":
            ang["arm_near"] += 38 + 4 * math.sin(t * 9)
    blink = ((t + seed * 7) % 4.3) < 0.13
    return {"x": x, "y_off": y_off, "facing": facing, "ang": ang, "jaw": talk, "blink": blink, "alpha": alpha,
            "rot": rot, "visible": visible, "ghost": ghost, "aura": aura, "legsq": legsq}


SMALL_ANIMALS = ("cat", "kitten", "dog", "puppy", "fox", "crow", "raven", "owl", "rat", "mouse", "bird", "snake",
                 "rabbit", "monkey", "toad", "frog", "chicken", "rooster", "mèo", "chó", "quạ", "chuột", "rắn")


def char_height(c: dict) -> float:
    """Chiều cao so với người lớn. Ưu tiên trường height trong kịch bản; nếu thiếu, đoán từ loài/tuổi."""
    h = c.get("height")
    if isinstance(h, (int, float)) and 1.25 < h <= 2.6:
        # kịch bản ghi chiều cao bằng mét (vd 1.8) → quy về tỉ lệ so với người lớn ~1,72 m
        return float(min(1.2, max(0.8, h / 1.72)))
    if isinstance(h, (int, float)) and 0.15 <= h <= 1.25:
        return float(h)
    text = f"{c.get('look', '')} {c.get('name', '')} {c.get('role', '')}".lower()
    if c.get("kind") == "creature" and any(f" {w}" in f" {text}" for w in SMALL_ANIMALS):
        return 0.4 if any(w in text for w in ("huge", "giant", "large", "khổng lồ")) else 0.32
    if c.get("kind", "human") in ("human", "ghost") and isinstance(c.get("age"), (int, float)) and c["age"] < 14:
        return 0.55 + 0.03 * max(c["age"] - 4, 0)
    return 1.0


@lru_cache(maxsize=32)
def contact_shadow(wd: int) -> Image.Image:
    wd = max(wd, 8); ht = max(int(wd * 0.17), 3); pad = max(ht, 6)
    im = Image.new("RGBA", (wd + 2 * pad, ht + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).ellipse((pad, pad, pad + wd, pad + ht), fill=(5, 4, 8, 140))
    return im.filter(ImageFilter.GaussianBlur(pad * 0.6))


def draw_char(film: Film, cid: str, P: dict, k: float, tint) -> tuple[Image.Image, tuple[float, float]] | None:
    """Lắp rối ở thang k (px trên 1 px sprite) → ảnh RGBA + toạ độ (tâm chân) trong ảnh."""
    rig = film.rigs.get(cid)
    if not rig:
        return None
    fb = rig["full_bbox"]
    W = int((fb[2] - fb[0] + 1100) * k)
    H = int((fb[3] - fb[1] + 600) * k)
    ox, oy = (fb[0] - 550) * k, (fb[1] - 300) * k   # gốc khung trong toạ độ sprite đã scale
    canvas = Image.new("RGBA", (max(4, W), max(4, H)), (0, 0, 0, 0))
    q = lambda a: int(round(a)) * 2   # lượng tử 1° → trúng cache nhiều hơn
    head_ang = P["ang"]["head"]
    hp = rig["parts"].get("head", {}).get("pivot", [1200, 600])

    def place(p, ang, pivot_override=None, sq=1.0):
        got = film.part_scaled(cid, p, k, q(ang), tint)
        if got is None:
            return
        im, (px, py), half, (bx, by) = got
        if pivot_override is not None:
            px, py = pivot_override
        x = int(px - ox - half + bx)
        if sq < 0.995:  # co chân quanh khớp hông: quỳ / ngồi
            im = im.resize((im.width, max(2, int(im.height * sq))), Image.BILINEAR)
            canvas.alpha_composite(im, (x, int(py - oy - (half - by) * sq)))
            return
        canvas.alpha_composite(im, (x, int(py - oy - half + by)))

    def rot_about(pt, center, deg):
        a = math.radians(deg)  # PIL: dương = ngược chiều kim đồng hồ (trục y hướng xuống)
        dx, dy = pt[0] - center[0], pt[1] - center[1]
        return (center[0] + dx * math.cos(a) + dy * math.sin(a), center[1] - dx * math.sin(a) + dy * math.cos(a))

    for p in ("arm_far", "leg_far", "leg_near", "body"):
        place(p, P["ang"].get(p, 0.0), sq=P.get("legsq", 1.0) if p.startswith("leg") else 1.0)
    place("head", head_ang)
    for p, extra in (("jaw", -16.0 * P["jaw"]), ("eyes_shut", 0.0)):
        if p == "eyes_shut" and not P["blink"]:
            continue
        info = rig["parts"].get(p)
        if not info:
            continue
        piv = rot_about(info["pivot"], hp, head_ang)
        place(p, head_ang + extra, (piv[0] * k, piv[1] * k))
    place("arm_near", P["ang"].get("arm_near", 0.0))
    foot = ((rig["full_bbox"][0] + rig["full_bbox"][2]) / 2 * k - ox, 960 * rig["scale"] * k - oy)
    if P["rot"]:
        canvas = canvas.rotate(P["rot"], center=foot, resample=Image.BILINEAR)
    if P["facing"] < 0:
        canvas = canvas.transpose(Image.FLIP_LEFT_RIGHT)
        foot = (canvas.width - foot[0], foot[1])
    if P["alpha"] < 0.999:
        a = canvas.getchannel("A").point(lambda v, m=P["alpha"]: int(v * m))
        canvas.putalpha(a)
    if P["ghost"] or P.get("aura"):
        col, k = ((150, 230, 220), 0.55) if P["ghost"] else ((240, 200, 120), 0.3)
        small = canvas.getchannel("A").resize((max(1, canvas.width // 4), max(1, canvas.height // 4)))
        glow = small.filter(ImageFilter.GaussianBlur(6)).resize(canvas.size, Image.BILINEAR)
        g = Image.new("RGBA", canvas.size, col + (0,))
        g.putalpha(glow.point(lambda v, k=k: int(v * k)))
        g.alpha_composite(canvas)
        canvas = g
    return canvas, foot


def cast_x(film: "Film", cast: list) -> dict:
    """Vị trí x trên sân khấu cho từng nhân vật. Con vật nhỏ đứng sát chân người gần nhất thay vì chiếm một slot."""
    cast = cast[:3]
    big = [c for c in cast if film.hscale.get(c, 1.0) >= 0.6] or cast[:1]
    slots = SLOTS.get(min(max(len(big), 1), 3), [960])
    xs = {c: slots[min(i, len(slots) - 1)] for i, c in enumerate(big)}
    for c in cast:
        if c in xs:
            continue
        hs = film.hscale.get(c, 1.0)
        if hs >= 0.6:
            xs[c] = 960; continue
        near = min(xs.values(), key=lambda x: abs(x - 960)) if xs else 960
        side = 1 if near <= 960 else -1
        xs[c] = near + side * (150 + 60 * (1 - hs))
    return xs


def shot_window(shot, film: Film, scene, t):
    """Cửa sổ sân khấu (cx, cy, w) tại thời điểm t."""
    xs = cast_x(film, scene["cast"])
    sx = xs.get(shot["subject"], 960)
    hs = film.hscale.get(shot["subject"], 1.0)
    typ = shot["type"]
    rng = np.random.default_rng(shot["seed"])
    if typ == "wide":
        w, cx, cy = 1920, 960, 540
    elif typ == "medium":
        w, cx, cy = 1060, sx, 540
    elif typ == "close":
        w, cx, cy = 600, sx + (40 if True else 0), 360
    elif typ == "insert":
        w = 760
        cx, cy = float(rng.uniform(420, 1500)), float(rng.uniform(300, 700))
    else:
        w, cx, cy = 1920, 960, 540
    big_in = [ox for o, ox in xs.items() if o != shot["subject"] and film.hscale.get(o, 1.0) >= 0.6
              and abs(ox - cx) < w / 2 + 110]
    if typ in ("medium", "close") and hs < 0.6 and big_in and shot["subject"] in xs:
        # trẻ em / con vật đứng cạnh người lớn: mở khung rộng để người lớn trọn đầu và thân, không cụt ngang eo
        w = 1500
        hh = w * 9 / 16
        cx = (min(big_in + [sx]) + max(big_in + [sx])) / 2
        cy = (FLOOR_Y - CHAR_H * max(film.hscale.get(o, 1.0) for o in xs if o != shot["subject"])) - 0.07 * hh + hh / 2
    elif typ in ("medium", "close") and hs < 0.6:
        # con vật nhỏ: hạ khung xuống ngang tầm nó
        cy = FLOOR_Y - CHAR_H * hs * (0.75 if typ == "close" else 0.6)
    elif typ in ("medium", "close") and shot["subject"] in xs:
        # đặt đỉnh đầu chủ thể cách mép trên ~10% (cận) / 8% (trung) theo chiều cao thật của nhân vật:
        # người lớn không bị cụt đầu, trẻ em không bị dồn xuống đáy khung
        hh = w * 9 / 16
        head_top = FLOOR_Y - CHAR_H * hs
        if typ == "medium":  # cảnh trung: không cụt đầu bạn diễn cao hơn đứng trong khung
            for other, ox in xs.items():
                ho = film.hscale.get(other, 1.0)
                if ho >= 0.6 and abs(ox - cx) < w / 2 - 60:
                    head_top = min(head_top, FLOOR_Y - CHAR_H * ho)
        cy = head_top - (0.10 if typ == "close" else 0.08) * hh + hh / 2
    if typ in ("medium", "close") and shot["subject"] in xs and hs >= 0.6:
        for other, ox in xs.items():
            if other == shot["subject"] or film.hscale.get(other, 1.0) < 0.6:
                continue
            d = ox - cx
            half = w / 2
            if half - 170 < abs(d) < half + 170:   # bạn diễn bị cắt đôi ở mép → đẩy hẳn ra ngoài khung
                cx -= math.copysign(min(0.3 * w, (half + 170) - abs(d)), d)
    h = w * 9 / 16
    cx = min(max(cx, w / 2), STAGE_W - w / 2)
    cy = min(max(cy, h / 2), STAGE_H - h / 2)
    k = (t - shot["t0"]) / max(0.1, shot["t1"] - shot["t0"])
    k = ease(k) * 0.6 + k * 0.4
    mv, amt = shot["move"], (0.06 if typ == "wide" else 0.045)
    pan = 0.0
    zoom = 1.0
    if mv == "push":
        zoom = 1 + amt * k
    elif mv == "pull":
        zoom = 1 + amt * (1 - k)
    elif mv == "pan_l":
        pan = -w * 0.035 * (k - 0.5); zoom = 1 + amt * 0.5
    elif mv == "pan_r":
        pan = w * 0.035 * (k - 0.5); zoom = 1 + amt * 0.5
    else:
        pan = w * 0.02 * math.sin(math.pi * k); zoom = 1 + amt * 0.3 * k
    return cx, cy, w, pan, zoom


class Weather:
    def __init__(self):
        self.cache = {}

    def fog(self, seed, strength=0.32):
        key = ("fog", seed, strength)
        if key not in self.cache:
            rng = np.random.default_rng(seed)
            small = rng.random((18, 60)).astype(np.float32)
            im = Image.fromarray((small * 255).astype(np.uint8)).resize((CW * 2, CH), Image.BICUBIC)
            im = im.filter(ImageFilter.GaussianBlur(30))
            a = np.asarray(im).astype(np.float32) / 255
            y = np.linspace(0, 1, CH)[:, None]
            a = np.clip((a - 0.4) * 1.7, 0, 1) * (0.1 + 0.9 * y ** 1.6) * strength
            rgba = np.zeros((CH, CW * 2, 4), np.uint8)
            rgba[..., :3] = (190, 200, 210)
            rgba[..., 3] = (a * 255).astype(np.uint8)
            self.cache[key] = Image.fromarray(rgba, "RGBA")
        return self.cache[key]

    def particles(self, kind, i):
        key = (kind, i % 8)
        if key not in self.cache:
            rng = np.random.default_rng(sum(map(ord, kind)) * 31 + i % 8)
            im = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
            d = ImageDraw.Draw(im)
            if kind == "rain":
                for _ in range(900):
                    x, y = rng.uniform(0, CW), rng.uniform(0, CH)
                    L = rng.uniform(25, 60)
                    d.line([(x, y), (x - L * 0.18, y + L)], fill=(180, 195, 215, int(rng.uniform(40, 110))), width=1)
            elif kind == "snow":
                for _ in range(500):
                    x, y, r = rng.uniform(0, CW), rng.uniform(0, CH), rng.uniform(1, 3.5)
                    d.ellipse([x - r, y - r, x + r, y + r], fill=(235, 240, 250, int(rng.uniform(90, 200))))
            elif kind in ("embers", "ghostfire"):
                col = (255, 150, 70) if kind == "embers" else (140, 255, 220)
                for _ in range(70):
                    x, y, r = rng.uniform(0, CW), rng.uniform(0, CH), rng.uniform(1.5, 4)
                    d.ellipse([x - r, y - r, x + r, y + r], fill=col + (int(rng.uniform(60, 200)),))
                im = im.filter(ImageFilter.GaussianBlur(1.2))
            self.cache[key] = im
        return self.cache[key]


def text_card(kind, text, prog, base: Image.Image | None):
    im = base.copy() if base is not None else Image.new("RGBA", (CW, CH), (6, 6, 9, 255))
    if kind in ("title", "end") and base is None:
        g = Image.new("L", (CW, CH), 0)
        ImageDraw.Draw(g).ellipse([CW * 0.2, CH * 0.15, CW * 0.8, CH * 0.85], fill=60)
        g = g.filter(ImageFilter.GaussianBlur(160))
        im.alpha_composite(Image.merge("RGBA", (g.point(lambda v: v // 2), g.point(lambda v: v // 3),
                                                g.point(lambda v: v // 3), g)))
    a = min(1.0, prog * 3, (1 - prog) * 3)
    d = ImageDraw.Draw(im)
    if kind == "title":
        f = ImageFont.truetype(FONT_SERIF_B, 118)
        f2 = ImageFont.truetype(FONT_SERIF, 36)
        tw = d.textlength(text, font=f)
        while tw > CW * 0.86:
            f = ImageFont.truetype(FONT_SERIF_B, f.size - 6); tw = d.textlength(text, font=f)
        d.text(((CW - tw) / 2, CH * 0.42), text, font=f, fill=(226, 214, 196, int(255 * a)))
        s = "BÍ ẨN SAU NỬA ĐÊM"
        d.text(((CW - d.textlength(s, font=f2)) / 2, CH * 0.42 + f.size + 30), s, font=f2,
               fill=(160, 40, 36, int(230 * a)))
    elif kind == "chapter":
        f = ImageFont.truetype(FONT_SERIF_B, 64)
        band = Image.new("RGBA", (CW, 150), (0, 0, 0, int(150 * a)))
        im.alpha_composite(band, (0, int(CH * 0.72)))
        tw = d.textlength(text, font=f)
        d.text(((CW - tw) / 2, CH * 0.72 + 38), text, font=f, fill=(232, 222, 205, int(255 * a)))
    elif kind == "end":
        f = ImageFont.truetype(FONT_SERIF, 34)
        fb = ImageFont.truetype(FONT_SERIF_B, 54)
        lines = [("BÍ ẨN SAU NỬA ĐÊM", fb, (200, 60, 50)), ("", f, (0, 0, 0))]
        words, cur = text.split(), ""
        for w in words:
            if d.textlength(cur + " " + w, font=f) > CW * 0.72:
                lines.append((cur.strip(), f, (220, 212, 200))); cur = ""
            cur += " " + w
        if cur.strip():
            lines.append((cur.strip(), f, (220, 212, 200)))
        lines += [("", f, (0, 0, 0)),
                  ("Kịch bản chuyển thể mới. Hình ảnh, chuyển động và giọng đọc được tạo bằng máy tính (AI).", f, (170, 166, 160)),
                  ("Đăng ký kênh để nghe câu chuyện tiếp theo.", f, (170, 166, 160))]
        y = CH * 0.28
        for s, ff, col in lines:
            d.text(((CW - d.textlength(s, font=ff)) / 2, y), s, font=ff, fill=col + (int(255 * a),))
            y += ff.size * 1.5
    return im


def render_frame(film: Film, wx: Weather, f: int, cache: dict, fast_post: bool = False):
    t = f / film.fps
    shot = next((s for s in film.tl["shots"] if s["f0"] <= f < s["f1"]), film.tl["shots"][-1])
    scene = film.scene_at(t)
    card = next((c for c in film.tl["cards"] if c["t0"] <= t < c["t1"]), None)
    if shot["type"] == "card" or scene["location"] is None:
        kind = card["kind"] if card else "title"
        prog = (t - card["t0"]) / (card["t1"] - card["t0"]) if card else 0.5
        canvas = text_card(kind, card["text"] if card else "", prog, None)
        light = "moon"
    else:
        loc = scene["location"]
        light = scene["light"]
        cx, cy, w, pan, zoom = shot_window(shot, film, scene, t)
        k_stage = CW / w                      # px canvas / đơn vị sân khấu
        tint = tuple(round(v, 2) for v in GRADE.get(light, GRADE["moon"])[0])
        canvas = Image.new("RGBA", (CW, CH), (0, 0, 0, 255))
        layers = [L for L in ("sky", "far", "mid") if film.layer(loc, L) is not None]
        blur = 0 if shot["type"] == "wide" else (1.2 if shot["type"] == "medium" else 2.6)
        for L in layers:
            key = ("L", loc, L, shot["f0"])
            if key not in cache:
                src = film.layer(loc, L)
                sc = src.width / STAGE_W
                ww = w * 1.25
                hh = ww * 9 / 16
                x0 = (cx - ww / 2) * sc; y0 = (cy - hh / 2) * sc
                box = (x0, y0, x0 + ww * sc, y0 + hh * sc)
                im = src.transform((int(CW * 1.25), int(CH * 1.25)), Image.EXTENT, box, Image.BILINEAR)
                if blur and L != "sky":
                    im = im.filter(ImageFilter.GaussianBlur(blur * (0.6 if L == "mid" else 1.0)))
                m = GRADE.get(light, GRADE["moon"])
                ev = m[1] * film.loc_gain(loc, light)
                r, g, b, a = im.split()
                im = Image.merge("RGBA", (r.point(lambda v: min(255, int(v * m[0][0] * ev))),
                                          g.point(lambda v: min(255, int(v * m[0][1] * ev))),
                                          b.point(lambda v: min(255, int(v * m[0][2] * ev))), a))
                cache[key] = im
            im = cache[key]
            off = pan * PARALLAX[L] * k_stage
            canvas.alpha_composite(im, (int(-CW * 0.125 - off), int(-CH * 0.125)))
        # nhân vật
        xs = cast_x(film, scene["cast"])
        if shot["type"] != "insert":
            order = sorted(enumerate(scene["cast"][:3]), key=lambda e: 0 if e[1] != shot["subject"] else 1)
            for i, cid in order:
                if cid not in film.rigs:
                    continue
                P = pose(film, cid, t, scene, xs.get(cid, 960))
                if not P["visible"] or P["alpha"] < 0.02:
                    continue
                rig = film.rigs[cid]
                hs = film.hscale.get(cid, 1.0)
                k_sprite = (CHAR_H * hs / (rig["full_bbox"][3] - rig["full_bbox"][1])) * k_stage
                got = draw_char(film, cid, P, k_sprite, tint)
                if not got:
                    continue
                im, foot = got
                sx = (P["x"] - cx + w / 2) * k_stage - pan * k_stage
                sy = (FLOOR_Y + P["y_off"] - cy + (w * 9 / 16) / 2) * k_stage
                if not P["ghost"] and P["alpha"] > 0.3:
                    # bóng tiếp đất: elip mờ dưới chân để nhân vật không "dán" lên nền
                    lift = max(0.0, -P["y_off"])
                    sh = contact_shadow(int(CHAR_H * (0.34 if hs >= 0.6 else 0.6 * hs) * k_stage))
                    a = 0.55 * P["alpha"] * max(0.0, 1 - lift / 120)
                    if a > 0.03:
                        if a < 0.54:
                            sh = sh.copy(); sh.putalpha(sh.getchannel("A").point(lambda v, a=a: int(v * a / 0.55)))
                        gy = (FLOOR_Y - cy + (w * 9 / 16) / 2) * k_stage
                        canvas.alpha_composite(sh, (int(sx - sh.width / 2), int(gy - sh.height / 2)))
                canvas.alpha_composite(im, (int(sx - foot[0]), int(sy - foot[1])))
        # sương / thời tiết
        wt = scene["weather"]
        if wt in ("fog", "rain", "storm", "snow") or scene["time"] == "night":
            fog = wx.fog(sum(map(ord, scene["id"])) % 997, 0.34 if wt == "fog" else 0.16)
            off = int((t * 18) % CW)
            canvas.alpha_composite(fog.crop((off, 0, off + CW, CH)))
        if wt in ("rain", "storm"):
            canvas.alpha_composite(wx.particles("rain", f))
        elif wt == "snow":
            canvas.alpha_composite(wx.particles("snow", f // 2))
        if light in ("fire",) or scene["ambience"] == "underworld":
            canvas.alpha_composite(wx.particles("embers", f // 3))
        if light == "ghostfire":
            canvas.alpha_composite(wx.particles("ghostfire", f // 4))
        nearL = film.layer(loc, "near")
        if nearL is not None and shot["type"] in ("wide", "medium"):
            key = ("N", loc, shot["f0"])
            if key not in cache:
                sc = nearL.width / STAGE_W
                ww = w * 1.25; hh = ww * 9 / 16
                x0 = (cx - ww / 2) * sc; y0 = (cy - hh / 2) * sc
                im = nearL.transform((int(CW * 1.25), int(CH * 1.25)), Image.EXTENT,
                                     (x0, y0, x0 + ww * sc, y0 + hh * sc), Image.BILINEAR)
                gk = min(1.4, film.loc_gain(loc, light))
                if gk > 1.01:
                    r, g, b, a = im.split()
                    lut = lambda v, gk=gk: min(255, int(v * gk))
                    im = Image.merge("RGBA", (r.point(lut), g.point(lut), b.point(lut), a))
                cache[key] = im
            canvas.alpha_composite(cache[key], (int(-CW * 0.125 - pan * PARALLAX["near"] * k_stage), int(-CH * 0.125)))
        if card and card["kind"] == "chapter":
            canvas = text_card("chapter", card["text"], (t - card["t0"]) / (card["t1"] - card["t0"]), canvas)
        zoom_c = zoom
        zw, zh = OUT_W * (CW / OUT_W) / zoom_c, OUT_H * (CH / OUT_H) / zoom_c
        zw, zh = min(zw, CW), min(zh, CH)
        box = (max(0.0, (CW - zw) / 2), max(0.0, (CH - zh) / 2), min(CW, (CW + zw) / 2), min(CH, (CH + zh) / 2))
        canvas = canvas.convert("RGB").resize((OUT_W, OUT_H), Image.BILINEAR, box=box)
    if canvas.size != (OUT_W, OUT_H):
        canvas = canvas.resize((OUT_W, OUT_H), Image.BILINEAR)
    if canvas.mode != "RGB":
        canvas = canvas.convert("RGB")
    gain = 1.0
    fl = FLICKER.get(light, 0)
    if fl:
        gain *= 1 + fl * (0.6 * math.sin(t * 7.3) + 0.4 * math.sin(t * 17.9 + 1.3))
    # chớp sét
    for e in film.tl["sfx"]:
        if e["cue"] == "thunder" and 0 <= t - e["t"] < 0.35:
            gain *= 1 + 1.4 * (1 - (t - e["t"]) / 0.35)
    # mờ dần ở đầu/cuối cảnh
    for s in film.scenes:
        if abs(t - s["t0"]) < 0.4 and s["t0"] > 0:
            gain *= 0.25 + 0.75 * (abs(t - s["t0"]) / 0.4)
    if t < 0.8:
        gain *= t / 0.8
    if t > film.tl["duration"] - 1.5:
        gain *= max(0.0, (film.tl["duration"] - t) / 1.5)
    if fast_post:  # hạt + viền tối do ffmpeg làm (nhanh hơn numpy)
        if abs(gain - 1) > 0.004:
            canvas = canvas.point(lambda v, g=gain: min(255, int(v * g)))
        return canvas
    arr = np.asarray(canvas).astype(np.float32)
    arr = arr * film.vignette() * gain + film.grain(f)
    return np.clip(arr, 0, 255).astype(np.uint8)


def worker(args):
    fid, f0, f1, out, preview = args
    film = Film(fid)
    wx = Weather()
    w, h = (OUT_W, OUT_H)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", str(film.fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast" if preview else "medium",
           "-crf", "26" if preview else "21", "-maxrate", "9M", "-bufsize", "18M", "-pix_fmt", "yuv420p", "-threads", "1",
           "-vf", "vignette=angle=0.55:mode=forward,noise=c0s=5:c0f=t,scale=out_color_matrix=bt709:out_range=tv", "-color_primaries", "bt709", "-color_trc", "bt709",
           "-colorspace", "bt709", "-color_range", "tv", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    cache = {}
    cur_shot = None
    for f in range(f0, f1):
        sh = next((s["f0"] for s in film.tl["shots"] if s["f0"] <= f < s["f1"]), None)
        if sh != cur_shot:
            cache.clear(); cur_shot = sh
            film.part_scaled.cache_clear(); film.part_tinted.cache_clear()
        p.stdin.write(render_frame(film, wx, f, cache, fast_post=True).tobytes())
    p.stdin.close()
    rc = p.wait()
    if rc == 0:
        Path(str(out) + ".done").write_text("ok")
    return out, rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("fid")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--chunk", type=int, default=1440)
    ap.add_argument("--from", dest="f_from", type=int, default=0)
    ap.add_argument("--to", dest="f_to", type=int, default=None)
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--stills", help="danh sách khung, xuất PNG để kiểm tra")
    a = ap.parse_args()
    film = Film(a.fid)
    if a.stills:
        od = film.fd / "stills"; od.mkdir(exist_ok=True)
        wx = Weather()
        for f in [int(x) for x in a.stills.split(",")]:
            Image.fromarray(render_frame(film, wx, f, {})).save(od / f"f{f:06d}.jpg", quality=88)
        print(od)
        return
    total = a.f_to or film.tl["frames"]
    od = film.fd / ("chunks_preview" if a.preview else "chunks")
    od.mkdir(exist_ok=True)
    jobs = []
    for c0 in range(a.f_from, total, a.chunk):
        c1 = min(total, c0 + a.chunk)
        out = od / f"c_{c0:07d}_{c1:07d}.mp4"
        if not Path(str(out) + ".done").exists():
            jobs.append((a.fid, c0, c1, out, a.preview))
    import time
    t0 = time.time()
    with Pool(a.jobs) as pool:
        for out, rc in pool.imap_unordered(worker, jobs):
            print(f"{out.name} rc={rc} {time.time() - t0:.0f}s", flush=True)
    parts = sorted(od.glob("c_*.mp4"))
    lst = od / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for p in parts))
    video = film.fd / ("video_preview.mp4" if a.preview else "video.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
                    str(video)], check=True)
    print(json.dumps({"video": str(video), "chunks": len(parts), "wall_s": round(time.time() - t0)}))


if __name__ == "__main__":
    main()
