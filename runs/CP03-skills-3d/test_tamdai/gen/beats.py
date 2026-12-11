"""Shared blocking for the CP03 A/B test 'Tam đại con gà' (same script, same keys in before and after)."""
DUR = 42.0
# voice line placements (seconds on the film timeline); durations come from voices/dur.json
LINES = [("t01", 0.40), ("n01", 2.60), ("n02", 6.60), ("t02", 11.60), ("n03", 18.20),
         ("t03", 21.00), ("n04", 24.80), ("t04", 29.20), ("n05", 34.80)]
TEACHER = {"t01": "puzzled", "t02": "hushed", "t03": "shout", "t04": "firm"}
# body poses: deltas on top of the seated base pose (armature axes; character faces -Y, +X = his left)
P = {
 "read":    [["spine03", "x", 6], ["neck01", "x", 6], ["head", "x", 14]],
 "scratch": [["spine03", "x", -2], ["head", "y", 8], ["head", "x", 6], ["aim", "upperarm01.R", [-0.8, -0.1, 0.58]], ["aim", "lowerarm01.R", [0.62, 0.05, 0.78]]],
 "look_l":  [["neck01", "z", 14], ["head", "z", 22], ["spine04", "z", 6]],
 "look_r":  [["neck01", "z", -14], ["head", "z", -22], ["spine04", "z", -6]],
 "lean_in": [["spine03", "x", 10], ["neck01", "x", -4], ["head", "x", -6]],
 "pray":    [["spine03", "x", 4], ["head", "x", 10], ["aim", "upperarm01.X", [0.25, -0.55, -0.8]], ["aim", "lowerarm01.X", [-0.55, -0.6, 0.58]]],
 "proud":   [["spine03", "x", -9], ["spine04", "x", -4], ["head", "x", -12], ["aim", "upperarm01.X", [0.55, 0.1, -0.83]], ["aim", "lowerarm01.X", [0.35, -0.75, -0.55]]],
 "turn_door": [["spine04", "z", -14], ["neck01", "z", -16], ["head", "z", -24], ["head", "x", -4]],
 "point":   [["spine03", "x", -4], ["head", "x", -10], ["head", "y", -6], ["aim", "upperarm01.R", [-0.25, -0.75, 0.6]], ["aim", "lowerarm01.R", [-0.15, -0.85, 0.5]]],
 "startle": [["spine03", "x", -12], ["clavicle.X", "x", -8], ["head", "x", -14], ["aim", "upperarm01.X", [0.5, -0.4, -0.75]], ["aim", "lowerarm01.X", [0.2, -0.7, 0.68]]],
 "slump":   [["spine03", "x", 12], ["spine04", "x", 6], ["head", "x", 16]],
}
# blocking keys (t, pose name). The same list drives before and after.
ACT = [(0.0, "read"), (2.2, "read"), (3.2, "scratch"), (5.8, "scratch"), (6.6, "read"), (9.2, "read"),
       (9.8, "look_l"), (10.6, "look_r"), (11.3, "lean_in"), (14.8, "lean_in"), (15.6, "pray"), (19.6, "pray"),
       (20.5, "proud"), (24.0, "proud"), (25.6, "turn_door"), (28.6, "turn_door"), (29.3, "point"), (32.4, "point"),
       (33.0, "proud"), (36.6, "proud"), (37.05, "startle"), (38.6, "startle"), (40.0, "slump"), (42.0, "slump")]
# face holds between lines (before: keyed directly; after: emotion layer)
FACE = [(0.0, "puzzled"), (2.2, "puzzled"), (9.4, "nervous"), (15.2, "hushed"), (20.4, "excited"), (25.2, "nervous"),
        (32.4, "smirk"), (37.0, "stunned"), (40.0, "weak")]
# shots: same cuts in both versions
SHOTS = [
 {"t0": 0.0,  "t1": 2.4,  "name": "hook_cu",      "frm": [0.08, -0.42, 1.08], "to": "head", "lens": 50, "fstop": 2.8},
 {"t0": 2.4,  "t1": 6.4,  "name": "establish",    "frm": [-1.15, -1.75, 1.55], "to": [0.0, 0.35, 0.95], "lens": 28, "fstop": 5.6, "move_to": [-0.9, -1.45, 1.48]},
 {"t0": 6.4,  "t1": 9.4,  "name": "insert_page",  "frm": [0.05, -0.12, 1.32], "to": [0.02, 0.02, 0.80], "lens": 40, "fstop": 4},
 {"t0": 9.4,  "t1": 15.0, "name": "ms_whisper",   "frm": [0.55, -1.05, 1.25], "to": "chest", "lens": 40, "fstop": 3.2},
 {"t0": 15.0, "t1": 20.6, "name": "mcu_pray",     "frm": [-0.75, -0.75, 1.05], "to": "chest", "lens": 45, "fstop": 3.2},
 {"t0": 20.6, "t1": 24.6, "name": "low_push",     "frm": [0.12, -0.95, 0.78], "to": "head", "lens": 32, "fstop": 2.8, "move_to": [0.1, -0.62, 0.86]},
 {"t0": 24.6, "t1": 29.0, "name": "wide_door",    "frm": [1.25, -1.6, 1.5], "to": [0.0, 0.35, 1.0], "lens": 28, "fstop": 5.6},
 {"t0": 29.0, "t1": 34.6, "name": "cu_defend",    "frm": [-0.18, -0.55, 1.2], "to": "head", "lens": 50, "fstop": 2.8},
 {"t0": 34.6, "t1": 42.0, "name": "ms_end",       "frm": [0.0, -1.35, 1.3], "to": "chest", "lens": 35, "fstop": 4, "move_to": [0.0, -1.55, 1.34]},
]
