"""Schema của manifest CP07 (dùng cho structured output của API) và hàm kiểm tra/chuẩn hoá cho renderer.

Manifest gom 3 đầu ra cần mô hình trong MỘT lượt gọi: kịch bản (script), storyboard và shot manifest.
"""
KINDS = ["mist_bank", "upstream_ripples", "dragon_dyke", "coda"]
MOVES = ["locked", "pan_rl", "push_in", "pull_back", "tilt_down"]
TRANS = ["ink_bloom", "mist", "cut", "none"]
ELEMS = ["far_hills", "dyke", "bamboo", "reeds", "boat", "ripples", "drifting_leaf", "rain_streaks", "title", "seal"]
SFX = ["water_lap", "drip", "wind_reeds", "danbau", "guqin", "drum_low", "gong_small", "silence"]

_num = {"type": "number"}
_str = {"type": "string"}


def _obj(props, req=None):
    return {"type": "object", "properties": props, "required": req or list(props), "additionalProperties": False}


SCHEMA = _obj({
    "title": _str,
    "logline": _str,
    "duration_s": _num,
    "narration": _obj({"text": _str, "start_s": _num, "delivery": _str}),
    "script": {"type": "array", "items": _obj({"beat": _str, "action": _str})},
    "storyboard": {"type": "array", "items": _obj({"shot_id": _str, "frame": _str, "composition": _str, "ink": _str})},
    "shots": {"type": "array", "items": _obj({
        "id": _str,
        "kind": {"type": "string", "enum": KINDS},
        "dur_s": _num,
        "camera": _obj({"move": {"type": "string", "enum": MOVES}, "amount": _num}),
        "mist": _num,
        "ink": _num,
        "flow": _num,
        "elements": {"type": "array", "items": {"type": "string", "enum": ELEMS}},
        "dragon": _obj({"present": {"type": "boolean"}, "depth": _num, "speed": _num, "length": _num}),
        "transition_in": {"type": "string", "enum": TRANS},
        "sfx": {"type": "array", "items": _obj({"at_s": _num, "kind": {"type": "string", "enum": SFX}, "gain": _num})},
    })},
    "red_accent": _str,
    "music": _obj({"mode": _str, "notes": _str}),
})


def clamp(x, a, b):
    return max(a, min(b, float(x)))


def normalize(m):
    """Kiểm tra và kẹp giá trị về miền renderer hiểu. Trả (manifest, danh sách cảnh báo). Lỗi nặng -> ValueError."""
    warn = []
    shots = m.get("shots") or []
    if not 3 <= len(shots) <= 7:
        raise ValueError(f"cần 3–7 shot, có {len(shots)}")
    kinds = [s["kind"] for s in shots]
    for k in ("mist_bank", "upstream_ripples", "dragon_dyke"):
        if k not in kinds:
            raise ValueError(f"thiếu shot {k}")
    if kinds.index("mist_bank") > kinds.index("upstream_ripples") or kinds.index("upstream_ripples") > kinds.index("dragon_dyke"):
        raise ValueError("thứ tự nhịp phải là mist_bank → upstream_ripples → dragon_dyke")
    t = 0.0
    for i, s in enumerate(shots):
        d = clamp(s["dur_s"], 3, 16)
        if d != s["dur_s"]:
            warn.append(f"{s['id']}: dur_s {s['dur_s']} → {d}")
        s["dur_s"] = round(d * 24) / 24
        s["start_s"] = round(t, 4)
        t += s["dur_s"]
        s["camera"]["amount"] = clamp(s["camera"]["amount"], 0, 1)
        for k in ("mist", "ink"):
            s[k] = clamp(s[k], 0, 1)
        s["flow"] = clamp(s["flow"], -1, 1)
        dr = s["dragon"]
        for k in ("depth", "speed", "length"):
            dr[k] = clamp(dr[k], 0, 1)
        if s["kind"] == "dragon_dyke":
            dr["present"] = True
        if i == 0:
            s["transition_in"] = "none"
        s["sfx"] = [dict(x, at_s=clamp(x["at_s"], 0, s["dur_s"]), gain=clamp(x["gain"], 0, 1)) for x in s["sfx"]][:10]
    if not 30 <= t <= 45:
        # co giãn đều để vào khung 30–45 s
        k = clamp(t, 30, 45) / t
        warn.append(f"tổng {t:.2f}s ngoài 30–45 → nhân {k:.3f}")
        t2 = 0.0
        for s in shots:
            s["dur_s"] = round(s["dur_s"] * k * 24) / 24
            s["start_s"] = round(t2, 4)
            t2 += s["dur_s"]
            s["sfx"] = [dict(x, at_s=min(x["at_s"] * k, s["dur_s"])) for x in s["sfx"]]
        t = t2
    m["duration_s"] = round(t, 4)
    m["fps"], m["width"], m["height"] = 24, 1920, 1080
    n = m["narration"]
    words = len(n["text"].split())
    if not 8 <= words <= 34:
        raise ValueError(f"lời dẫn {words} chữ, cần một câu 14–26 chữ")
    n["start_s"] = clamp(n["start_s"], 0.5, max(0.5, t - 8))
    return m, warn
