#!/usr/bin/env python3
"""Trình dựng HQ: Blender Cycles (CPU) dựng lại đúng cảnh của engine Three.js từ dữ liệu bake.

Dùng (Python có bpy):
  python studio/virtual/hq/hq_render.py --bake DIR --out DIR [--res 1920x1080] [--samples 32]
         [--from F] [--to F] [--step N] [--frames 500,620] [--film-dir runs/<film>] [--save-blend]
DIR bake chứa world.glb + bake.json (node studio/virtual/hq/bake.mjs <shot> --out DIR --world).
Hệ cũ (render/render.mjs) giữ nguyên; HQ chỉ đọc dữ liệu engine đã giải.
"""
import argparse
import json
import math
import os
import pathlib
import sys
import time

import bpy
from mathutils import Matrix, Vector

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
from hq_rig import Retarget, m4, t2b_matrix, C4  # noqa: E402
import vi_visemes  # noqa: E402

ASSETS = pathlib.Path(os.environ.get("STUDIO_ASSETS", "/opt/studio_assets"))

ap = argparse.ArgumentParser()
ap.add_argument("--bake", required=True); ap.add_argument("--out", required=True)
ap.add_argument("--res", default="1920x1080"); ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--check", action="store_true", help="chỉ dựng cảnh, liệt kê ảnh texture thiếu rồi thoát")
ap.add_argument("--lighting", help="ghi đè preset ánh sáng của bake (vd. day_morning) để so ngày/đêm cùng góc máy")
ap.add_argument("--from", dest="f0", type=int); ap.add_argument("--to", dest="f1", type=int)
ap.add_argument("--step", type=int, default=1); ap.add_argument("--frames", default="")
ap.add_argument("--film-dir", default=""); ap.add_argument("--save-blend", action="store_true")
ap.add_argument("--threads", type=int, default=0); ap.add_argument("--no-fog", action="store_true")
args = ap.parse_args()

BAKE = pathlib.Path(args.bake); OUT = pathlib.Path(args.out); OUT.mkdir(parents=True, exist_ok=True)
bake = json.load(open(BAKE / "bake.json"))
SET = json.load(open(ROOT / (bake.get("set_path") or "sets/STUDIO-01/set.json")))
FPS = bake.get("fps", 24)
MANIFEST = json.load(open(HERE / "assets_manifest.json"))
TEX_SIZE_M = {"roof_tile": 1.2, "lime_wall": 2.0, "brick_old": 1.5, "brick_yard": 1.5, "earth": 3.0, "laterite": 2.5,
              "grass": 2.5, "wood": 1.2, "wood_dark": 1.0, "bamboo": 1.5, "rattan": 0.8, "stone": 1.5, "tile_floor": 1.0, "moss": 2.0}


def hexc(h, gamma=True):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x ** 2.2 for x in c] if gamma else c


# ---------------- cảnh trống + thế giới ----------------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=str(BAKE / "world.glb"))
OBJ = {o.name: o for o in bpy.data.objects}


def upgrade_materials():
    """Thay vân canvas thủ tục bằng bộ PBR CC0 (Poly Haven) theo tên vật liệu; giữ UV mét của engine."""
    done = []
    for mat in bpy.data.materials:
        base = mat.name.split(".")[0]
        aid = MANIFEST["textures_1k"].get(base)
        mf = ASSETS / "tex" / (aid or "_") / "maps.json"
        if not aid or not mf.exists() or not mat.use_nodes:
            continue
        maps = json.load(open(mf)); nt = mat.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        old_col = None
        for n in list(nt.nodes):
            if n.type == "TEX_IMAGE":
                nt.nodes.remove(n)
        uv = nt.nodes.new("ShaderNodeUVMap")
        mp = nt.nodes.new("ShaderNodeMapping"); s = 1.0 / TEX_SIZE_M.get(base, 1.5)
        mp.inputs["Scale"].default_value = (s, s, s)
        nt.links.new(uv.outputs["UV"], mp.inputs["Vector"])

        def img(key, noncolor=False):
            if key not in maps: return None
            t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(maps[key], check_existing=True)
            if noncolor: t.image.colorspace_settings.name = "Non-Color"
            t.interpolation = "Cubic"
            nt.links.new(mp.outputs["Vector"], t.inputs["Vector"]); return t
        d = img("diff")
        if d:
            if "ao" in maps:
                ao = img("ao", True); mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
                mix.inputs["Factor"].default_value = 0.8
                nt.links.new(d.outputs["Color"], mix.inputs[6]); nt.links.new(ao.outputs["Color"], mix.inputs[7])
                nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
            else:
                nt.links.new(d.outputs["Color"], bsdf.inputs["Base Color"])
        r = img("rough", True)
        if r: nt.links.new(r.outputs["Color"], bsdf.inputs["Roughness"])
        n = img("nor", True)
        if n:
            nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 1.0
            nt.links.new(n.outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
        bsdf.inputs["Metallic"].default_value = 0
        done.append(f"{mat.name}->{aid}")
    # vật liệu không có bộ PBR: chỉnh độ nhám hợp lý cho Cycles
    for mat in bpy.data.materials:
        b = mat.name.split(".")[0]
        if b == "water" and mat.use_nodes:
            p = mat.node_tree.nodes.get("Principled BSDF")
            if p: p.inputs["Roughness"].default_value = 0.05
    return done


up = upgrade_materials()
# đèn dầu: thân/chụp thủy tinh không được chặn ánh sáng của chính ngọn đèn
lamp_root = OBJ.get("LAMP_01")
if lamp_root:
    for o in [lamp_root] + list(lamp_root.children_recursive):
        o.visible_shadow = False

print(f"[hq] vật liệu PBR: {len(up)}", up[:20])

# ---------------- ánh sáng theo preset của set.json ----------------
PRESETS = SET.get("lighting_presets") or SET["lighting"]
cur_light = {"name": None}
W = bpy.data.worlds.new("hq_world"); sc.world = W; W.use_nodes = True
wn = W.node_tree.nodes; wl = W.node_tree.links
bgn = wn["Background"]
env = wn.new("ShaderNodeTexEnvironment")
tint = wn.new("ShaderNodeMix"); tint.data_type = "RGBA"; tint.blend_type = "MULTIPLY"; tint.inputs["Factor"].default_value = 1.0
wl.new(env.outputs["Color"], tint.inputs[6]); wl.new(tint.outputs[2], bgn.inputs["Color"])
SUN = bpy.data.objects.new("hq_sun", bpy.data.lights.new("hq_sun", "SUN")); sc.collection.objects.link(SUN)
LAMP = bpy.data.objects.new("hq_lamp", bpy.data.lights.new("hq_lamp", "POINT")); sc.collection.objects.link(LAMP)
LAMP.data.shadow_soft_size = 0.025; LAMP.data.color = (1.0, 0.56, 0.22)
# làm mềm vùng sát đèn (Light Falloff "Smooth"): vật cách ngọn lửa vài tấc không cháy trắng, xa 1,5 m gần như không đổi
LAMP.data.use_nodes = True
_ln = LAMP.data.node_tree.nodes; _lf = _ln.new("ShaderNodeLightFalloff")
_lf.inputs["Strength"].default_value = 1.0; _lf.inputs["Smooth"].default_value = float(os.environ.get("HQ_LAMP_SMOOTH", 0.15))
LAMP.data.node_tree.links.new(_lf.outputs["Quadratic"], _ln["Emission"].inputs["Strength"])
LAMP_BASE_W = 45.0
LAMP_KEY_D, LAMP_KEY_K = 1.1, float(os.environ.get("HQ_LAMP_METER", 0.6))  # đo sáng theo mặt khi đèn gần
# đèn mắt (eye light) bám camera như engine: mềm, không đổ bóng
FILL = bpy.data.objects.new("hq_fill", bpy.data.lights.new("hq_fill", "AREA")); sc.collection.objects.link(FILL)
FILL.data.size = 1.2; FILL.data.color = (1.0, 0.9, 0.8); FILL.data.use_shadow = False


def dir_from(heading, elev):
    """heading 0 = bắc (+y data), ngược kim đồng hồ dương; data(x,y,z)->Blender giống hệt (Z-up)."""
    h = math.radians(heading); e = math.radians(elev)
    return Vector((-math.sin(h) * math.cos(e), math.cos(h) * math.cos(e), math.sin(e)))


def apply_lighting(name):
    if cur_light["name"] == name: return
    cur_light["name"] = name
    P = PRESETS[name]
    night = "moon" in P
    src = P.get("moon") or P.get("sun")
    d = dir_from(src.get("dir_heading", 200), src.get("elevation", 30))
    SUN.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    SUN.data.color = hexc(src.get("color", "#ffffff"))
    SUN.data.energy = src.get("intensity", 1.0) * (0.09 if night else 2.2)
    SUN.data.angle = math.radians(0.6 if night else 1.2)
    key = "night" if night else ("dusk" if "dusk" in name else "morning")
    if name == "night_moonless_horror": key = "night_dark"
    hd = MANIFEST["hdris_1k"].get(key)
    hp = ASSETS / "hdri" / f"{hd}_1k.hdr"
    if hd and hp.exists():
        env.image = bpy.data.images.load(str(hp), check_existing=True)
    else:  # thiếu HDRI: nền trắng nhân màu ambient, tránh màu tím "thiếu texture" của Cycles
        print(f"[hq] CẢNH BÁO: thiếu HDRI {hp} (chạy fetch_assets.py); dùng nền màu phẳng")
        env.image = None
        for l in list(env.outputs["Color"].links): bpy.data.worlds[0].node_tree.links.remove(l)
        tint.inputs[6].default_value = (1, 1, 1, 1)
    amb = P.get("ambient", {})
    tint.inputs[7].default_value = (*hexc(amb.get("color", "#ffffff")), 1)
    bgn.inputs["Strength"].default_value = amb.get("intensity", 0.5) * (0.12 if night else 0.9)
    cur_light["exp"] = math.log2(max(P.get("exposure", 1.0), 0.1)) + (0.45 if night else 0.0) + float(os.environ.get("HQ_EXPOSURE_ADD", 0))
    sc.view_settings.exposure = cur_light["exp"]


# ---------------- diễn viên ----------------
RIGS = {}
first = bake["frames"][0]
for aid, a in first["actors"].items():
    path = ASSETS / "actors" / f"{aid}.blend"
    if not path.exists():
        print(f"[hq] CẢNH BÁO: chưa có diễn viên HQ {aid} ({path}); bỏ qua"); continue
    with bpy.data.libraries.load(str(path), link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o]
    for o in objs:
        sc.collection.objects.link(o)
    rig = next(o for o in objs if o.type == "ARMATURE")
    body = next(o for o in objs if o.name.endswith(".body"))
    rig.rotation_mode = "QUATERNION"
    RIGS[aid] = {"rig": rig, "body": body, "objs": objs, "rt": Retarget(rig), "kb": body.data.shape_keys.key_blocks}
    for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
print(f"[hq] diễn viên HQ: {list(RIGS)}")
# Quần MakeHuman rộng hơn hình nhân engine; đèn dầu xách ngang đùi theo tọa độ engine có thể lọt vào giữa/trong ống quần và
# tắt sáng cả cảnh (final900 khung 457-471, độ sáng 6,8 thay vì 63). Shadow linking: riêng QUẦN không chắn đèn dầu;
# thân, mặt, áo vẫn đổ bóng đèn lên tường.
_noblock = bpy.data.collections.new("hq_lamp_noblock"); sc.collection.children.link(_noblock)
for R in RIGS.values():
    for o in R["objs"]:
        if o.name.endswith((".trousers", ".skirt")):
            _noblock.objects.link(o)
LAMP.light_linking.blocker_collection = _noblock
for co in _noblock.collection_objects:
    co.light_linking.link_state = "EXCLUDE"
# SSS Burley rẻ hơn random walk nhiều lần trên CPU; khác biệt khó thấy ở cỡ khung phim
for ng in list(bpy.data.node_groups) + [m.node_tree for m in bpy.data.materials if m.node_tree]:
    for n in ng.nodes:
        if n.type == "BSDF_PRINCIPLED" and os.environ.get("HQ_SSS", "BURLEY") == "BURLEY":
            n.subsurface_method = "BURLEY"

EXPR = {
    "fear": {"browInnerUp": 1, "browOuterUpLeft": 0.45, "browOuterUpRight": 0.45, "eyeWideLeft": 0.85, "eyeWideRight": 0.85,
             "mouthStretchLeft": 0.4, "mouthStretchRight": 0.4},
    "sad": {"browInnerUp": 0.75, "browDownLeft": 0.15, "browDownRight": 0.15, "mouthFrownLeft": 0.65, "mouthFrownRight": 0.65,
            "eyeSquintLeft": 0.2, "eyeSquintRight": 0.2},
    "angry": {"browDownLeft": 0.9, "browDownRight": 0.9, "noseSneerLeft": 0.4, "noseSneerRight": 0.4, "eyeSquintLeft": 0.4,
              "eyeSquintRight": 0.4, "mouthPressLeft": 0.5, "mouthPressRight": 0.5},
    "surprise": {"browInnerUp": 0.9, "browOuterUpLeft": 0.9, "browOuterUpRight": 0.9, "eyeWideLeft": 1, "eyeWideRight": 1, "jawOpen": 0.3},
    "suspicious": {"browDownLeft": 0.5, "browOuterUpRight": 0.4, "eyeSquintLeft": 0.5, "eyeSquintRight": 0.3, "mouthPressLeft": 0.3},
    "calm": {"mouthSmileLeft": 0.12, "mouthSmileRight": 0.12, "eyeSquintLeft": 0.1, "eyeSquintRight": 0.1},
}

# khẩu hình tiếng Việt: viseme theo âm vị (vi_visemes) + năng lượng từ bao biên âm thanh của engine
VIS = {}


def build_visemes():
    if not args.film_dir: return
    fd = ROOT / args.film_dir
    lip = json.load(open(fd / "gen" / "lipsync.json")); man = json.load(open(fd / "audio" / "manifest.json"))
    spk = {"MAI": "MAI", "ME": "MẸ"}
    for aid in RIGS:
        env_ = lip.get(aid) or []
        if not env_: continue
        lines = [v for k, v in sorted(man.items()) if v.get("speaker") == spk.get(aid, aid)]
        spans, cur = [], None
        for e in env_:
            if e["open"] > 0.03:
                if cur is None: cur = [e["t"], e["t"]]
                cur[1] = e["t"]
            elif cur and e["t"] - cur[1] > 0.25:
                spans.append(cur); cur = None
        if cur: spans.append(cur)
        merged = []
        for s in spans:
            if merged and s[0] - merged[-1][1] < 0.45: merged[-1][1] = s[1]
            else: merged.append(list(s))
        envd = {round(e["t"] * FPS): e["open"] for e in env_}
        track = {}
        for (t0, t1), ln in zip(merged, lines):
            words = vi_visemes.text_to_words_uniform(ln["text"], 0.0, t1 - t0 + 1 / FPS)
            tr = vi_visemes.build_track(words, FPS, start_frame=round(t0 * FPS))
            for k in tr:
                f = k["f"]; amp = max(0.35, min(1.0, envd.get(f, 0) / 0.45))
                track[f] = {v: w * (amp if v != "sil" else 1) for v, w in k["v"].items()}
        VIS[aid] = track
        print(f"[hq] viseme {aid}: {len(merged)} câu, {len(track)} khung")


build_visemes()


JAW_GAIN = 0.32  # jawOpen tối đa khi âm "a" (cùng giá trị với actor_sheet viseme_aa)


def face(aid, a, frame):
    R = RIGS[aid]; kb = R["kb"]
    vals = {}
    fz = a.get("face") or {}
    for ex, w in (fz.get("blend") or {}).items():
        for k, v in EXPR.get(ex, {}).items(): vals[k] = max(vals.get(k, 0), v * w)
    ey = a.get("eyes") or {}
    b = float(ey.get("blink") or 0)
    vals["eyeBlinkLeft"] = max(vals.get("eyeBlinkLeft", 0), b); vals["eyeBlinkRight"] = max(vals.get("eyeBlinkRight", 0), b)
    vt = VIS.get(aid, {}).get(frame)
    if vt:
        for v, w in vt.items():
            if v != "sil": vals["viseme_" + v] = w
        # độ há hàm theo âm vị (vi_visemes.JAW_OPEN) cộng lên viseme: chỉ viseme thì "a" há quá ít (Vision lô 3)
        vals["jawOpen"] = max(vals.get("jawOpen", 0), JAW_GAIN * vi_visemes.jaw_open(vt))
    else:
        mo = a.get("mouth") or {}
        o = float(mo.get("open") or 0)
        if o > 0.01: vals["viseme_aa"] = min(1, o * 1.4); vals["viseme_E"] = min(1, float(mo.get("wide") or 0))
        else: vals["mouthClose"] = vals.get("mouthClose", 0.12)
    for k in kb:
        if k.name[:1].islower() or k.name.startswith("viseme"):
            k.value = vals.get(k.name, 0.0)


# ---------------- camera ----------------
CAM = bpy.data.objects.new("hq_cam", bpy.data.cameras.new("hq_cam")); sc.collection.objects.link(CAM); sc.camera = CAM
CAM.data.sensor_fit = "VERTICAL"; CAM.data.clip_start = 0.05; CAM.data.clip_end = 300

# ---------------- render ----------------
rx, ry = map(int, args.res.split("x"))
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = args.samples
sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.03
sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 1; sc.cycles.transmission_bounces = 2; sc.cycles.transparent_max_bounces = 8
if os.environ.get("HQ_FAST_GI", "0") == "1":
    sc.cycles.use_fast_gi = True; sc.cycles.fast_gi_method = "ADD"; sc.cycles.ao_bounces_render = 1
    W.light_settings.distance = 4.0
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False; sc.cycles.blur_glossy = 1.0
sc.render.use_persistent_data = True
sc.render.resolution_x = rx; sc.render.resolution_y = ry; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "8"
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.film_transparent = False
if args.threads: sc.render.threads_mode = "FIXED"; sc.render.threads = args.threads
if not args.no_fog:
    # sương mỏng toàn cảnh (thể tích đồng nhất) – mật độ theo preset fog.far
    vol = wn.new("ShaderNodeVolumePrincipled")
    vol.inputs["Density"].default_value = 0.0
    wl.new(vol.outputs["Volume"], wn["World Output"].inputs["Volume"])
    FOGV = vol
else:
    FOGV = None
sc.cycles.volume_step_rate = 4.0


def set_fog(name):
    if not FOGV: return
    f = PRESETS[name].get("fog", {})
    far = f.get("far") or (2.5 / max(f.get("density", 0.02), 1e-4))
    FOGV.inputs["Density"].default_value = 0.9 / max(far, 5) * 0.35
    FOGV.inputs["Color"].default_value = (*hexc(f.get("color", "#888888")), 1)


def flicker(frame):
    return 1 + 0.10 * (0.6 * math.sin(frame * 0.9) + 0.4 * math.sin(frame * 2.3 + 1.7))


FILL_W = float(os.environ.get("HQ_FILL_W", 8.0))
missing = sorted({im.name + " <- " + im.filepath for im in bpy.data.images
                  if im.source == "FILE" and im.packed_file is None and not os.path.exists(bpy.path.abspath(im.filepath))})
for mname in missing:
    print(f"[hq] THIẾU ẢNH: {mname}")
if args.check:
    print(f"[hq] check: {len(missing)} ảnh thiếu"); sys.exit(1 if missing else 0)
frames = bake["frames"]
by_f = {fr["frame"]: fr for fr in frames}
if args.frames:
    todo = [int(x) for x in args.frames.split(",")]
else:
    f0 = args.f0 if args.f0 is not None else frames[0]["frame"]
    f1 = args.f1 if args.f1 is not None else frames[-1]["frame"] + 1
    todo = list(range(f0, f1, args.step))
def _depth(o):
    d = 0
    while o is not None and o.parent is not None:
        d += 1; o = o.parent
    return d


log = []
for f in todo:
    fr = by_f[f]
    out = OUT / f"hq_{f:06d}.png"
    if out.exists() and out.stat().st_size > 1000:
        continue
    t = time.time()
    ln = args.lighting or fr.get("lighting") or bake.get("lighting") or "night_oil_lamp"
    apply_lighting(ln); set_fog(ln)
    Mc = C4 @ m4(fr["camera"]["m"])
    CAM.matrix_world = Mc
    CAM.data.angle_y = math.radians(fr["camera"]["fov"])
    FILL.matrix_world = Mc @ Matrix.Translation((0.3, 0.35, 0.2))
    FILL.data.energy = FILL_W
    # gán ma trận thế giới theo thứ tự cây: CHA trước CON. Sắp theo tên ("_pivot" trước) làm con bị cha kéo lệch và lệch
    # cộng dồn khi render liên tục (đèn dầu trôi theo ngọn lửa -> cảnh tối ở final900 khung 457-471)
    for nm in sorted(fr["nodes"], key=lambda n: (_depth(OBJ.get(n)), "_pivot" not in n, "_leaf" not in n, n)):
        o = OBJ.get(nm)
        if o:
            o.matrix_world = t2b_matrix(m4(fr["nodes"][nm])); bpy.context.view_layer.update()
    lit = fr["lamp"]["lit"]
    fl = OBJ.get("LAMP_01_flame")
    if fl: LAMP.location = fl.matrix_world.translation
    LAMP.data.energy = LAMP_BASE_W * flicker(f) if lit else 0.0
    if os.environ.get("HQ_DEBUG"):
        want = t2b_matrix(m4(fr["nodes"]["LAMP_01_flame"])).translation if "LAMP_01_flame" in fr["nodes"] else None
        print(f"[hq-debug] f={f} lit={lit} lamp={tuple(round(x, 3) for x in LAMP.location)} bake={want} "
              f"parent={fl.parent.name if fl and fl.parent else None}")
    for aid, a in fr["actors"].items():
        if aid not in RIGS: continue
        R = RIGS[aid]
        vis = bool(a["visible"])
        hide = set(os.environ.get("HQ_HIDE_PARTS", "").split(",")) - {""}  # chẩn đoán: vd. body,shirt,trousers
        for o in R["objs"]: o.hide_render = (not vis) or any(o.name.endswith("." + h) for h in hide)
        if not vis: continue
        Mobj = R["rt"].pose(a, my_hip=0.53 * a["H"])
        sc_ = (0.936 * a["H"]) / max(R["rig"].get("hq_eye_z", 1.5), 0.5)  # khớp chiều cao mắt với engine
        R["rig"].matrix_world = Mobj @ Matrix.Scale(sc_, 4)
        face(aid, a, f)
    # lấy nét theo mắt diễn viên gần tâm khung nhất
    best, bd, eye_w = None, 1e9, None
    for aid, R in RIGS.items():
        if R["rig"].hide_render: continue
        bpy.context.view_layer.update()
        e = R["rig"].matrix_world @ R["rig"].pose.bones["eye.L"].head
        v = Mc.inverted() @ e
        if v.z < 0:
            off = math.hypot(v.x / -v.z, v.y / -v.z)
            if off < bd: bd, best, eye_w = off, (-v.z), e
    # đo sáng theo mặt: đèn dầu gần mặt hơn LAMP_KEY_D thì hạ phơi sáng theo luật bình phương (như người quay chỉnh khẩu),
    # giữ mặt không cháy trắng; tất định theo khung (không phụ thuộc thứ tự render)
    sc.view_settings.exposure = cur_light.get("exp", 0.0)
    if lit and eye_w is not None:
        d = max((LAMP.location - eye_w).length, 0.15)
        if d < LAMP_KEY_D:
            sc.view_settings.exposure -= LAMP_KEY_K * 2.0 * math.log2(LAMP_KEY_D / d)
    CAM.data.dof.use_dof = best is not None
    if best: CAM.data.dof.focus_distance = best; CAM.data.dof.aperture_fstop = 2.8
    # đèn mắt: công suất theo bình phương khoảng cách tới mặt (giữ độ rọi ổn định, không cháy cận cảnh)
    FILL.data.energy = FILL_W * min(1.0, ((best or 3.0) / 3.0) ** 2)
    sc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    dt = time.time() - t
    log.append({"frame": f, "sec": round(dt, 2)})
    print(f"[hq] khung {f} {dt:.1f}s", flush=True)
if args.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "hq_scene.blend"))
json.dump({"frames": log, "res": args.res, "samples": args.samples}, open(OUT / f"hq_times_{todo[0]}.json", "w"))
