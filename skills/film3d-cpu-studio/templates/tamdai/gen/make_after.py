"""Emit film_after.json: the same blocking, cuts and render settings as film_before.json + CP03 skill layers."""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__)); import beats as B
f = json.load(open("film_before.json"))
f["acting"] = [{"t": t, "pose": B.P[n], "name": n} for t, n in B.ACT]
f["face"] = []; f["lines"] = []; f.pop("blink", None)         # face comes from the merged lipsync curves (blinks included)
f["face_curves"] = "face/film_face.json"
f["craft"] = {"follow": True, "anticipate": ["scratch", "pray", "proud", "point", "startle"], "overshoot": ["proud", "point", "startle", "look_l", "look_r"]}
f["camera"] = {"rig": True, "frame_ratio": 0.32, "drift": 0.003, "fit": {"head": [0.45, 0.65], "chest": [0.9, 0.7], "set": [2.4, 0.7]}}
f["look"] = {"portal": True, "rim": 45, "catch": 2.5, "key_mul": 0.95, "fill_mul": 0.85, "bloom": True, "bloom_threshold": 3.0, "vignette": 0.18, "exposure": 0.5}
push = {"hook_cu": 0.035, "ms_whisper": 0.03, "cu_defend": 0.045, "mcu_pray": 0.02}
for s, b in zip(f["shots"], B.SHOTS):
    if b["name"] in push and "from2" not in s: s["push"] = push[b["name"]]
    if b["name"] in ("hook_cu", "cu_defend", "low_push"): s["fstop"] = 3.2   # skill: never default to the widest aperture
    if b["name"] == "low_push":   # desk-level hero angle: distance from distance_for_framing (0.6 m subject, 28 mm, 60 % of 9:16 height)
        s["from"], s["from2"], s["lens"], s["fit"], s["catch"] = [0.12, -0.34, 0.93], [0.09, -0.2, 0.96], 28, False, False   # no catchlight: one-frame brightness step at f564 (CP03 QA)
    if b["name"] == "insert_page": s["fit"], s["from"] = [0.36, 0.8], [0.17, 0.2, 1.36]          # over-the-shoulder POV: the page reads upright
    if b["name"] == "ms_whisper": s["from"] = [-0.55, -1.0, 1.32]                                    # clear of the photo frame, same side as next shot
f["actor"]["blend"] = "thaydo_cp03.blend"
json.dump(f, open("film_after.json", "w"), ensure_ascii=False, indent=1)
print("after:", len(f["acting"]), "acting keys,", sum(1 for s in f["shots"] if "push" in s), "push-ins,", f["look"])
