"""Preset ink-wash@1 · schema "ý đồ đạo diễn" (đầu ra của mô hình) và trình biên dịch sang manifest render.

Mô hình chỉ quyết định nội dung và nhịp: beat, chuyển động camera theo tên, ánh sáng, thời điểm linh thú
xuất hiện, lời dẫn, âm thanh. Toạ độ, lane nước, phối cảnh là của preset (bảng SETTINGS/CREATURES dưới đây),
nên manifest luôn render được và dùng lại cho tập sau chỉ bằng cách đổi setting/creature/narration/duration.
"""
import copy

# ——— thư viện của preset (khớp runtime/settings/*.js, runtime/creatures/*.js) ———
def _foot(x):  # song_hong_de: chân đê (khớp footY trong song_hong_de.js)
    return 598 + (x + 200) * 0.129

SETTINGS = {
    "song_hong_de": {
        "horizon": 506, "near_y": 1016,
        # lane nước trước chân đê: linh thú bơi từ phải (gần) sang trái (xa) = ngược dòng
        "creature_lane": {"from": [2500, round(_foot(2500) + 70)], "to": [-500, round(_foot(-500) + 70)]},
        "wake_lane": {"from": [1700, round(_foot(1700) + 120)], "to": [-300, round(_foot(-300) + 110)]},
        # khung camera mặc định theo loại beat (from, to); tên chuyển động sẽ chỉnh quanh khung này
        "frames": {
            "mist_bank": {"x": -160, "y": -15, "dolly": 0.0, "zoom": 1.0},
            "upstream_wake": {"x": -60, "y": 65, "dolly": 0.10, "zoom": 1.03},
            "creature_pass": {"x": 300, "y": 115, "dolly": 0.15, "zoom": 1.05},
            "coda": {"x": 40, "y": 20, "dolly": 0.03, "zoom": 1.01},
        },
    },
}
CREATURES = {
    "giao_long": {"segments": 56, "length_px": [900, 1600], "width_px": [70, 110], "sway_px": 46, "sway_period_s": [3.4, 2.2]},
}
MOVES = {  # độ lệch from/to quanh khung beat
    "drift": ({"x": -40}, {"x": 40}), "pan_right": ({"x": -200}, {"x": 160}), "pan_left": ({"x": 160}, {"x": -200}),
    "push_in": ({"dolly": -0.05, "zoom": -0.02}, {"dolly": 0.05, "zoom": 0.02}), "pull_back": ({"dolly": 0.06, "zoom": 0.02}, {"dolly": -0.03, "zoom": -0.01}),
    "follow_left": ({"x": 140}, {"x": -180}), "locked": ({}, {}),
}
KINDS = ["mist_bank", "upstream_wake", "creature_pass", "coda"]
SFX = ["water_lap", "drip", "wind_reeds", "danbau", "guqin", "drum_low", "gong_small", "silence"]

SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["title", "logline", "script", "storyboard", "setting", "creature", "beats", "narration", "sfx", "music"],
    "properties": {
        "title": {"type": "string"}, "logline": {"type": "string"},
        "script": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["beat_id", "action"],
                   "properties": {"beat_id": {"type": "string"}, "action": {"type": "string"}}}},
        "storyboard": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["beat_id", "frame", "composition", "ink"],
                       "properties": {"beat_id": {"type": "string"}, "frame": {"type": "string"}, "composition": {"type": "string"}, "ink": {"type": "string"}}}},
        "setting": {"type": "object", "additionalProperties": False, "required": ["id", "mist"],
                    "properties": {"id": {"type": "string", "enum": list(SETTINGS)}, "mist": {"type": "number"}}},
        "creature": {"type": "object", "additionalProperties": False, "required": ["id", "depth", "length", "speed", "band"],
                     "properties": {"id": {"type": "string", "enum": list(CREATURES)}, "depth": {"type": "number"}, "length": {"type": "number"},
                                    "speed": {"type": "number"}, "band": {"type": "number"}}},
        "beats": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "kind", "dur_s", "camera_move", "light", "transition_in"],
                  "properties": {"id": {"type": "string"}, "kind": {"type": "string", "enum": KINDS}, "dur_s": {"type": "number"},
                                 "camera_move": {"type": "string", "enum": list(MOVES)}, "light": {"type": "number"},
                                 "transition_in": {"type": "string", "enum": ["mist", "cut"]}}}},
        "narration": {"type": "object", "additionalProperties": False, "required": ["text", "start_s", "delivery"],
                      "properties": {"text": {"type": "string"}, "start_s": {"type": "number"}, "delivery": {"type": "string"}}},
        "sfx": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["beat_id", "at_s", "kind", "gain"],
                "properties": {"beat_id": {"type": "string"}, "at_s": {"type": "number"}, "kind": {"type": "string", "enum": SFX}, "gain": {"type": "number"}}}},
        "music": {"type": "object", "additionalProperties": False, "required": ["mode", "notes"],
                  "properties": {"mode": {"type": "string"}, "notes": {"type": "string"}}},
    },
}

cl = lambda v, a=0.0, b=1.0: max(a, min(b, float(v)))
snap = lambda s, fps=24: round(round(s * fps) / fps, 4)


def compile_manifest(d, fps=24, dur_range=(30.0, 45.0), cut=None):
    """ý đồ (schema trên) → manifest render đầy đủ. Trả (manifest, cảnh báo).
    cut (tuỳ chọn, cho bản cắt ngắn/teaser dùng lại ý đồ cũ, không gọi API): {"beat_durs": {kind: giây},
    "lane_frac": 0..1 (đoạn đường linh thú), "narration_start_s", "title_offset_s", "seal_at", "creature_lead_s", "creature_tail_s"}"""
    d = copy.deepcopy(d); warn = []; cut = cut or {}
    orig_dur = {b["id"]: b["dur_s"] for b in d["beats"]}
    if cut.get("beat_durs"):
        for b in d["beats"]:
            if b["kind"] in cut["beat_durs"]: b["dur_s"] = cut["beat_durs"][b["kind"]]
    S = SETTINGS.get(d["setting"]["id"]) or SETTINGS["song_hong_de"]
    beats = [b for b in d["beats"] if b["kind"] in KINDS]
    if [b["kind"] for b in beats][:1] != ["mist_bank"] or "creature_pass" not in [b["kind"] for b in beats]:
        raise ValueError("cần mở bằng mist_bank và có creature_pass")
    lo_d = 1.5 if cut else 3
    tot = sum(cl(b["dur_s"], lo_d, 16) for b in beats)
    k = 1.0
    if tot < dur_range[0] or tot > dur_range[1]:
        k = min(max(tot, dur_range[0]), dur_range[1]) / tot; warn.append(f"co giãn thời lượng {tot:.1f}s ×{k:.3f}")
    t = 0.0; out_beats = []
    for b in beats:
        dur = snap(cl(b["dur_s"], lo_d, 16) * k, fps)
        base = S["frames"][b["kind"]]; mf, mt = MOVES.get(b["camera_move"], MOVES["drift"])
        cam = lambda off: {n: round(base[n] + off.get(n, 0.0), 4) for n in base}
        out_beats.append({"id": b["id"], "kind": b["kind"], "start_s": round(t, 4), "dur_s": dur, "light": cl(b["light"], 0.45, 1.0),
                          "transition_in": "mist" if t == 0 else b["transition_in"], "camera_move": b["camera_move"],
                          "camera": {"from": cam(mf), "to": cam(mt)}})
        t += dur
    T = snap(t, fps)
    byid = {b["id"]: b for b in out_beats}
    first = lambda kind: next((b for b in out_beats if b["kind"] == kind), None)
    cr = d["creature"]; C = CREATURES[cr["id"]]
    cp = first("creature_pass")
    sp = cl(cr["speed"])
    lead = cut.get("creature_lead_s", 0.4)
    pass_dur = cp["dur_s"] * (0.95 - 0.25 * sp) + cut.get("creature_tail_s", 0.0)
    lane = S["creature_lane"]; lf = cl(cut.get("lane_frac", 1.0), 0.2, 1.0); l0 = cl(cut.get("lane_start_frac", 0.0), 0.0, lf - 0.2)
    lane_at = lambda f: [round(lane["from"][i] + (lane["to"][i] - lane["from"][i]) * f) for i in (0, 1)]
    lane_from, lane_to = lane_at(l0), lane_at(lf)
    creature = {"id": cr["id"], "present": True, "t0": round(cp["start_s"] + lead, 3), "t1": round(cp["start_s"] + lead + pass_dur, 3),
                "motion": {"from": lane_from, "to": lane_to, "segments": C["segments"],
                           "length_px": round(C["length_px"][0] + (C["length_px"][1] - C["length_px"][0]) * cl(cr["length"])),
                           "sway_px": C["sway_px"], "sway_period_s": round(C["sway_period_s"][0] + (C["sway_period_s"][1] - C["sway_period_s"][0]) * sp, 2)},
                "look": {"depth": cl(cr["depth"], 0.2, 0.85), "band": [0.18, round(0.3 + 0.3 * cl(cr["band"]), 3)], "scale_px": 20, "ink": 0.95,
                         "width_px": round(C["width_px"][0] + (C["width_px"][1] - C["width_px"][0]) * cl(cr["length"])),
                         "persp": {"horizon": S["horizon"], "near_y": S["near_y"]}}}
    uw = first("upstream_wake")
    wake = None
    if uw:
        wake = {"t0": round(uw["start_s"] + 0.5, 3), "t1": round(uw["start_s"] + uw["dur_s"] - 0.3, 3), "from": S["wake_lane"]["from"], "to": S["wake_lane"]["to"],
                "strength": 1.0, "length_px": 900}
    coda = first("coda")
    sfx = []
    for e in d["sfx"]:
        b = byid.get(e["beat_id"])
        if not b: warn.append(f"sfx bỏ: beat {e['beat_id']} không có"); continue
        if cut:   # bản cắt: co giãn mốc âm thanh theo tỉ lệ beat mới/beat gốc, không để rơi ra sau khung cuối
            r = b["dur_s"] / max(orig_dur.get(e["beat_id"], b["dur_s"]), 1e-6)
            at = round(b["start_s"] + cl(e["at_s"] * r, 0, max(b["dur_s"] - 0.4, 0)), 3)
        else:
            at = round(b["start_s"] + cl(e["at_s"], 0, b["dur_s"]) * (k if k < 1 else 1), 3)
        it = {"at_s": at, "kind": e["kind"], "gain": cl(e["gain"], 0, 1)}
        if e["kind"] == "silence":
            nxt = [x["at_s"] for x in sfx if x["at_s"] > at]
            it["until_s"] = round(min([b["start_s"] + b["dur_s"]] + [s["at_s"] for s in d["sfx"] if False]), 3)
        sfx.append(it)
    sfx.sort(key=lambda x: x["at_s"])
    for it in sfx:  # im lặng kéo tới sự kiện kế tiếp (không phải silence) hoặc hết beat
        if it["kind"] == "silence":
            nx = [x["at_s"] for x in sfx if x["at_s"] > it["at_s"] and x["kind"] != "silence"]
            it["until_s"] = round(min([it["until_s"]] + nx), 3)
    n = d["narration"]; words = len(n["text"].split())
    if not 8 <= words <= 34: raise ValueError(f"lời dẫn {words} chữ, cần 8–34")
    nstart = round(cut["narration_start_s"], 3) if "narration_start_s" in cut else round(cl(n["start_s"], 0.8, T - 6) * (k if k < 1 else 1), 3)
    m = {"preset": "ink-wash@1", "title": d["title"].strip(), "logline": d["logline"], "duration_s": T, "fps": fps, "width": 1920, "height": 1080,
         "setting": {"id": d["setting"]["id"], "mist": cl(d["setting"]["mist"], 0.2, 1.0), "flow": 1, "reeds": 44},
         "creature": creature, "wake": wake, "beats": out_beats,
         "narration": {"text": n["text"].strip(), "start_s": nstart, "position": "top", "delivery": n["delivery"]},
         "title_card": {"start_s": round((coda or out_beats[-1])["start_s"] + cut.get("title_offset_s", 1.0), 3), "x": 170, "y": 250, "seal_at": cut.get("seal_at", 2.6), "write_s": cut.get("title_write_s", 1.8)},
         "sfx": sfx, "music": d["music"], "script": d["script"], "storyboard": d["storyboard"]}
    return m, warn
