"""CP06 · Dựng phim kinh dị "Bốn Mươi Chín Ngày" bằng Blender (bpy 4.2, Cycles CPU) + người tả thực MPFB2.

Bối cảnh (nhà gỗ, bàn thờ, cửa sổ song, hành lang), ánh sáng (đèn dầu chập chờn, trăng, chớp) và chuyển động đều sinh
bằng code — không dùng asset ngoài ngoài gói CC0 của MakeHuman. Từ vựng hành động lấy đúng từ screenplay.json.

Chạy:
  python3 horror_shots.py --mpfb SRC --packs a.zip,b.zip --screenplay sp.json --mode stills --out DIR
  python3 horror_shots.py ... --mode anim --shot H03 --fps 12 --out DIR      # PNG từng khung → DIR/H03/
"""
import argparse, json, math, os, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import bpy
from mathutils import Vector
import mpfblib as M

ap = argparse.ArgumentParser()
ap.add_argument("--mpfb"); ap.add_argument("--packs"); ap.add_argument("--screenplay", required=True)
ap.add_argument("--mode", default="stills", choices=["stills", "anim"]); ap.add_argument("--shot", default="all")
ap.add_argument("--fps", type=int, default=12); ap.add_argument("--samples", type=int, default=16)
ap.add_argument("--res", default="960x540"); ap.add_argument("--out", required=True)
a = ap.parse_args()
OUT = Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
SP = json.loads(Path(a.screenplay).read_text())
KNEE = float(os.environ.get("KNEE_SIGN", "0"))      # gập gối khi đi; 0 = tắt (dấu trục chưa xác minh, tránh gối gập ngược)
ARM_DOWN = float(os.environ.get("ARM_DOWN", "40"))  # độ hạ tay khỏi tư thế chữ A (probe 3: 60° là quá)
FPS = a.fps
R = {"t0": time.time()}

M.install(a.mpfb, a.packs.split(","))
bpy.ops.wm.read_factory_settings(use_empty=True); M.enable()
sc = bpy.context.scene
sc.render.fps = FPS


# ---------------------------------------------------------------- vật liệu & hình khối
def mat(name, col, rough=0.6, metal=0.0, emit=None, estr=0.0, spec=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal; b.inputs["Specular IOR Level"].default_value = spec
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = estr
    return m


def wood(name, col, scale=6.0, rough=0.55):
    m = mat(name, col, rough); nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    w = nt.nodes.new("ShaderNodeTexWave"); w.inputs["Scale"].default_value = scale; w.inputs["Distortion"].default_value = 6
    w.inputs["Detail"].default_value = 3; w.bands_direction = "X"
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 40
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = 0.55
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (col[0] * 0.55, col[1] * 0.55, col[2] * 0.55, 1); ramp.color_ramp.elements[1].color = (*col, 1)
    nt.links.new(w.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], mx.inputs[6])
    nt.links.new(n.outputs["Color"], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15
    nt.links.new(w.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    return m


def box(name, size, loc, m, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True); o.data.materials.append(m); return o


def cyl(name, r, h, loc, m, verts=16, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=h, location=loc, vertices=verts, rotation=rot); o = bpy.context.object
    o.name = name; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o


def sphere(name, r, loc, m, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=16, ring_count=8); o = bpy.context.object
    o.name = name; o.scale = scale; o.data.materials.append(m); bpy.ops.object.shade_smooth(); return o


def face_dir(dx, dy):
    """rot_z để người MPFB (mặc định nhìn về −Y) nhìn theo hướng (dx, dy)."""
    return math.atan2(dx, -dy)


# ---------------------------------------------------------------- nhân vật
def recolor(root, keys, rgb, fac):
    """Thay màu (không nhân) cho vải/tóc: váy trắng tang, tóc đen. Giữ normal map của asset."""
    n = 0
    for ob in root.children_recursive:
        if ob.type != "MESH" or not any(k in ob.name.lower() for k in keys):
            continue
        for slot in ob.material_slots:
            m = slot.material
            if not m or not m.use_nodes:
                continue
            nt = m.node_tree; b = next((x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"), None)
            if not b:
                continue
            inp = b.inputs["Base Color"]
            if inp.is_linked:
                src = inp.links[0].from_socket
                mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MIX"; mx.inputs[0].default_value = fac
                nt.links.new(src, mx.inputs[6]); mx.inputs[7].default_value = (*rgb, 1); nt.links.new(mx.outputs[2], inp)
            else:
                inp.default_value = (*rgb, 1)
            n += 1
    return n


chong = M.make_person("Chong", gender=1.0, age=0.5, asian=0.9, weight=0.45, height=0.55, muscle=0.55, hair=("short02", "short04"),
                      clothes=("male_casualsuit04",), skin=("middleage_asian_male", "young_asian_male", "asian_male"))
ma = M.make_person("Ma", gender=0.0, age=0.42, asian=0.95, weight=0.4, height=0.45, muscle=0.35, hair=("long01",),
                   clothes=("toigo_shift_dress", "shift_dress"), skin=("young_asian_female", "asian_female"))
R["equip"] = {"chong": chong["equipped"], "ma": ma["equipped"]}
R["recolor"] = {"dress": recolor(ma["rig"], ("dress",), (0.86, 0.85, 0.82), 0.92),
                "hair_ma": recolor(ma["rig"], ("long01",), (0.02, 0.018, 0.016), 0.85),
                "shirt": recolor(chong["rig"], ("casualsuit",), (0.30, 0.27, 0.22), 0.55)}
CH, MA = chong["rig"], ma["rig"]


def bone_world(rig, bone, at="mid"):
    ev = rig.evaluated_get(bpy.context.evaluated_depsgraph_get())
    pb = ev.pose.bones[bone]; mw = ev.matrix_world
    h, t = mw @ pb.head, mw @ pb.tail
    return {"head": h, "tail": t, "mid": (h + t) / 2}[at]


def set_rest(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "XYZ"; pb.rotation_euler = (0, 0, 0)


def key_bones(rig, rots, f):
    for bone, r in rots.items():
        pb = rig.pose.bones.get(bone)
        if pb is None:
            continue
        pb.rotation_mode = "XYZ"; pb.rotation_euler = tuple(math.radians(v) for v in r)
        pb.keyframe_insert("rotation_euler", frame=f)


def body_pose(t, act, gait=0.0, phase=0.0, breathe=1.0, head=(0, 0, 0), raise_arm=0.0, sex="m"):
    """Tư thế theo thời gian: tay buông tự nhiên, thở, đầu, dáng đi; raise_arm 0..1 nâng đèn tay phải."""
    br = math.sin(2 * math.pi * 0.22 * t) * 1.3 * breathe
    w = 2 * math.pi * 0.9 * t + phase
    sw = math.sin(w) * gait
    rots = {
        "spine03": (br, sw * 2, 0), "spine01": (-br * 0.5, 0, 0),
        "upperarm01.L": (4 - sw * 9, 0, -ARM_DOWN + 2), "upperarm01.R": (4 + sw * 9 + raise_arm * 52, 0, ARM_DOWN - 2 - raise_arm * 12),
        "lowerarm01.L": (0, 0, 0), "lowerarm01.R": (0, 0, 0),
        "upperleg01.L": (sw * 16, 0, 0), "upperleg01.R": (-sw * 16, 0, 0),
        "lowerleg01.L": (KNEE * max(0.0, math.sin(w - 1.1)) * 20 * gait, 0, 0),
        "lowerleg01.R": (KNEE * max(0.0, -math.sin(w - 1.1)) * 20 * gait, 0, 0),
        "neck01": (head[0] * 0.4, head[1] * 0.4, head[2] * 0.4), "head": (head[0] * 0.6 + br * 0.3, head[1] * 0.6, head[2] * 0.6),
    }
    return rots


# ---------------------------------------------------------------- chân dung thờ (render chính mặt người chồng)
def render_portrait():
    sc.frame_set(1); set_rest(CH)
    for b, r in body_pose(0, "idle", breathe=0).items():
        if b in CH.pose.bones:
            CH.pose.bones[b].rotation_euler = tuple(math.radians(v) for v in r)
    MA.location = (40, 40, 0); CH.location = (0, 0, 0); CH.rotation_euler.z = 0
    bpy.context.view_layer.update()
    hm = bone_world(CH, "head")
    bpy.ops.object.camera_add(location=(hm.x, hm.y - 1.25, hm.z + 0.02)); c = bpy.context.object
    c.rotation_euler = (math.radians(90), 0, 0); c.data.lens = 85; sc.camera = c
    bpy.ops.object.light_add(type="AREA", location=(hm.x - 0.8, hm.y - 1.0, hm.z + 0.6)); L = bpy.context.object
    L.data.energy = 120; L.data.size = 1.2; L.rotation_euler = (math.radians(60), 0, math.radians(-40))
    w = bpy.data.worlds.new("pw"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.34, 0.32, 1)
    M.fast_cycles(sc, samples=24, res=(320, 420)); sc.render.filepath = str(OUT / "portrait.png")
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(c); bpy.data.objects.remove(L)
    return bpy.data.images.load(str(OUT / "portrait.png"))


t = time.time(); PORTRAIT = render_portrait(); R["portrait_s"] = round(time.time() - t, 1)

# ---------------------------------------------------------------- bối cảnh nhà gỗ
FLOOR = wood("floor", (0.11, 0.07, 0.045), 3.0)
WALL = mat("wall", (0.16, 0.155, 0.13), 0.9, spec=0.2)
BEAM = wood("beam", (0.08, 0.05, 0.03), 8.0)
LACQ = mat("lacquer", (0.16, 0.02, 0.015), 0.28, spec=0.6)
BRASS = mat("brass", (0.55, 0.38, 0.12), 0.35, 1.0)
CERAM = mat("ceramic", (0.82, 0.8, 0.74), 0.25)
EMBER = mat("ember", (0.1, 0.02, 0.0), 0.5, emit=(1.0, 0.25, 0.05), estr=40)
SKY = mat("sky", (0, 0, 0), 1.0, emit=(0.012, 0.018, 0.035), estr=1.0)
GLASS = mat("lampglass", (0.9, 0.85, 0.7), 0.05, emit=(1.0, 0.55, 0.2), estr=6)
H = 3.0
box("floor", (26, 16, 0.1), (-4, -0.4, -0.05), FLOOR)
box("ceiling", (26, 16, 0.1), (-4, -0.4, H + 0.05), BEAM)
box("wall_back", (8.4, 0.2, H), (0, 3.3, H / 2), WALL)
box("wall_front", (8.4, 0.2, H), (0, -4.1, H / 2), WALL)
# tường trái có lối vào hành lang y∈[0.5,1.9]
box("wall_L1", (0.2, 4.6, H), (-4.1, -1.8, H / 2), WALL); box("wall_L2", (0.2, 1.4, H), (-4.1, 2.6, H / 2), WALL)
box("wall_L3", (0.2, 1.4, 0.8), (-4.1, 1.2, H - 0.4), WALL)
# tường phải có cửa sổ y∈[-1.1,0.1], z∈[1.0,2.0]
box("wall_R1", (0.2, 2.9, H), (4.1, -2.55, H / 2), WALL); box("wall_R2", (0.2, 3.2, H), (4.1, 1.7, H / 2), WALL)
box("wall_R3", (0.2, 1.2, 1.0), (4.1, -0.5, 0.5), WALL); box("wall_R4", (0.2, 1.2, 1.0), (4.1, -0.5, 2.5), WALL)
for i in range(6):
    cyl(f"bar{i}", 0.018, 1.0, (4.1, -1.05 + i * 0.21, 1.5), BEAM, 8)
box("sill", (0.3, 1.3, 0.06), (4.05, -0.5, 0.98), BEAM)
box("sky", (0.1, 30, 20), (12, -0.5, 5), SKY)
# hành lang x∈[-10,-4]
box("cor_wall_a", (6, 0.15, H), (-7.1, 0.43, H / 2), WALL); box("cor_wall_b", (6, 0.15, H), (-7.1, 1.97, H / 2), WALL)
box("cor_end", (0.15, 1.6, H), (-10.1, 1.2, H / 2), WALL)
for x in (-5.5, -7.5, -9.5):
    box(f"cor_beam{x}", (0.18, 1.5, 0.18), (x, 1.2, H - 0.12), BEAM)
# cột và xà gỗ
for x, y in [(-2.6, -1.6), (2.6, -1.6), (-2.6, 1.9), (2.6, 1.9)]:
    cyl(f"col{x}{y}", 0.13, H, (x, y, H / 2), BEAM, 20)
for y in (-1.6, 1.9):
    box(f"xa{y}", (5.6, 0.2, 0.22), (0, y, H - 0.2), BEAM)
# bàn thờ
box("altar", (1.7, 0.6, 0.95), (0, 2.9, 0.475), LACQ)
box("altar_top", (1.1, 0.4, 0.28), (0, 3.0, 1.09), LACQ)
box("frame", (0.36, 0.04, 0.46), (0, 3.02, 1.5), mat("frame", (0.03, 0.02, 0.015), 0.4))
bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 2.995, 1.5), rotation=(math.radians(90), 0, 0)); photo = bpy.context.object
photo.scale = (0.29, 0.38, 1); photo.name = "photo"
PH = bpy.data.materials.new("photo"); PH.use_nodes = True; nt = PH.node_tree; b = nt.nodes["Principled BSDF"]
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = PORTRAIT
hsv = nt.nodes.new("ShaderNodeHueSaturation"); hsv.inputs["Saturation"].default_value = 0.15
nt.links.new(tex.outputs["Color"], hsv.inputs["Color"]); nt.links.new(hsv.outputs[0], b.inputs["Base Color"])
nt.links.new(hsv.outputs[0], b.inputs["Emission Color"]); b.inputs["Roughness"].default_value = 0.15
photo.data.materials.append(PH); PHOTO_EMIT = b.inputs["Emission Strength"]
cyl("incense_pot", 0.075, 0.11, (0, 2.72, 1.005), BRASS, 24)
for i, dx in enumerate((-0.025, 0, 0.025)):
    cyl(f"stick{i}", 0.0025, 0.26, (dx, 2.72, 1.18), mat(f"st{i}", (0.6, 0.1, 0.08), 0.8), 6)
    sphere(f"ember{i}", 0.006, (dx, 2.72, 1.31), EMBER)
cyl("bowl", 0.07, 0.06, (0.38, 2.72, 0.98), CERAM, 24); sphere("rice", 0.07, (0.38, 2.72, 1.0), CERAM, (1, 1, 0.55))
sphere("egg", 0.028, (0.38, 2.72, 1.06), mat("egg", (0.85, 0.75, 0.6), 0.4), (1, 1, 1.3))
for dx in (-0.62, 0.62):
    cyl(f"candle{dx}", 0.025, 0.2, (dx, 2.75, 1.05), mat(f"cdl{dx}", (0.6, 0.05, 0.04), 0.5), 12)

# đèn dầu (cầm tay người chồng) + ánh sáng
lamp_grp = []
lamp_glass = cyl("lamp_glass", 0.035, 0.12, (0, 0, 0), GLASS, 16); lamp_grp.append(lamp_glass)
lamp_base = cyl("lamp_base", 0.05, 0.05, (0, 0, -0.08), BRASS, 16); lamp_base.parent = lamp_glass; lamp_base.location = (0, 0, -0.08)
bpy.ops.object.light_add(type="POINT", location=(0, 0, 0)); LAMP = bpy.context.object; LAMP.parent = lamp_glass
LAMP.data.color = (1.0, 0.56, 0.24); LAMP.data.shadow_soft_size = 0.03
for o in (lamp_glass, lamp_base):
    o.visible_shadow = False
bpy.ops.object.empty_add(location=(0, 0, 1)); MOON_T = bpy.context.object
bpy.ops.object.light_add(type="SPOT", location=(9, -0.6, 3.8)); MOON = bpy.context.object
MOON.data.color = (0.55, 0.66, 1.0); MOON.data.spot_size = math.radians(38); MOON.data.spot_blend = 0.6; MOON.data.shadow_soft_size = 0.4
c = MOON.constraints.new("TRACK_TO"); c.target = MOON_T; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
bpy.ops.object.light_add(type="AREA", location=(7, -0.5, 3.0)); FLASH_OUT = bpy.context.object
FLASH_OUT.data.size = 5; FLASH_OUT.data.color = (0.75, 0.82, 1.0); FLASH_OUT.rotation_euler = (0, math.radians(-70), 0)
bpy.ops.object.light_add(type="AREA", location=(-7.6, 1.2, 2.85)); FLASH_COR = bpy.context.object
FLASH_COR.data.size = 1.2; FLASH_COR.data.color = (0.75, 0.82, 1.0)
bpy.ops.object.light_add(type="AREA", location=(0, 2.0, 2.9)); FILL = bpy.context.object  # trần, rất yếu, chống đen kịt
FILL.data.size = 6; FILL.data.color = (0.5, 0.55, 0.7)

W = bpy.data.worlds.new("night"); sc.world = W; W.use_nodes = True
W.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.005, 0.009, 1)
W.mist_settings.start = 1.2; W.mist_settings.depth = 13; W.mist_settings.falloff = "QUADRATIC"

bpy.ops.object.camera_add(location=(0, -3, 1.6)); CAM = bpy.context.object; sc.camera = CAM
bpy.ops.object.empty_add(location=(0, 0, 1.2)); CAM_T = bpy.context.object
c = CAM.constraints.new("TRACK_TO"); c.target = CAM_T; c.track_axis = "TRACK_NEGATIVE_Z"; c.up_axis = "UP_Y"
CAM.data.sensor_width = 36

# hậu kỳ trong compositor: sương theo độ sâu + hào quang đèn
rw, rh = (int(v) for v in a.res.split("x"))
M.fast_cycles(sc, samples=a.samples, res=(rw, rh))
sc.cycles.use_light_tree = True
sc.view_settings.look = "AgX - High Contrast"; sc.view_settings.exposure = 0.75
vl = sc.view_layers[0]; vl.use_pass_mist = True
sc.use_nodes = True; tr = sc.node_tree; tr.nodes.clear()
rl = tr.nodes.new("CompositorNodeRLayers"); comp = tr.nodes.new("CompositorNodeComposite")
mm = tr.nodes.new("CompositorNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = 0.6
mix = tr.nodes.new("CompositorNodeMixRGB"); mix.inputs[2].default_value = (0.03, 0.035, 0.045, 1)
gl = tr.nodes.new("CompositorNodeGlare"); gl.glare_type = "FOG_GLOW"; gl.quality = "MEDIUM"; gl.threshold = 0.7; gl.size = 7
tr.links.new(rl.outputs["Mist"], mm.inputs[0]); tr.links.new(mm.outputs[0], mix.inputs[0])
tr.links.new(rl.outputs["Image"], mix.inputs[1]); tr.links.new(mix.outputs[0], gl.inputs[0]); tr.links.new(gl.outputs[0], comp.inputs[0])

# ---------------------------------------------------------------- dàn dựng từng shot
POS = {"center": (0.0, 0.0), "altar": (0.0, 2.0), "window": (2.9, -0.5), "corridor": (-6.5, 1.2)}
LENS = {"wide": 22, "medium": 35, "close_face": 55, "insert_altar": 45, "low_angle": 20, "pov_dolly": 26, "over_shoulder": 32}
FAR = (40.0, 40.0)


def lerp(p, q, u):
    return tuple(p[i] + (q[i] - p[i]) * u for i in range(len(p)))


def ease(u):
    u = min(1.0, max(0.0, u)); return u * u * (3 - 2 * u)


def flicker(t, base):
    return base * (0.86 + 0.08 * math.sin(13.1 * t) + 0.05 * math.sin(29.3 * t + 1.3) + 0.03 * math.sin(51.7 * t + 0.4))


def flash(t, t0, peak):
    """Tia chớp kép: loé 0,08 s, tắt, loé lại 0,25 s sau rồi tắt dần."""
    d = t - t0
    if d < 0:
        return 0.0
    return peak * (math.exp(-d / 0.05) + 0.7 * (d > 0.22) * math.exp(-(d - 0.22) / 0.12))


def plan(sh):
    """Trả về hàm state(t) cho shot: vị trí/hướng/tư thế hai nhân vật, camera, đèn."""
    sid, T = sh["id"], sh["dur"]; ev = sh.get("events", [])
    thunder = [e["t"] for e in ev if e["type"] in ("thunder", "scare")]
    L = {"lamp": 32, "moon": 700, "fill": 2.0, "flash_out": 0, "flash_cor": 0, "photo": 0.25, "moon_t": (2.6, -0.5, 1.0)}
    st = {}

    def S(t):
        s = {"ch": dict(pos=POS["center"], face=(0, 1), act="idle", gait=0, head=(0, 0, 0), raise_arm=0.0, vis=True),
             "ma": dict(pos=FAR, face=(0, -1), act="absent", head=(0, 0, 0), vis=False),
             "cam": ((0, -3, 1.6), (0, 0, 1.2)), "lens": LENS.get(sh["camera"]["type"], 30), "L": dict(L), "lamp_on_cam": False}
        u = t / T
        if sid == "H01":
            k = ease((t - 0.5) / 8.0); p = lerp((-2.2, -2.2), (-0.25, 1.0), k)
            s["ch"].update(pos=p, face=(0.55, 1), gait=1.0 if 0.5 < t < 8.5 else 0.0)
            s["cam"] = (lerp((3.1, -3.7, 1.75), (2.6, -3.0, 1.62), ease(u)), (p[0] * 0.8, p[1] * 0.8 + 0.3, 1.15))
            s["L"].update(moon=250, fill=3)
        elif sid == "H02":
            s["ch"].update(pos=(-0.5, 2.05), face=(0.15, 1), head=(24, 0, 0), raise_arm=0.25)
            s["cam"] = ((0.6, 1.5, 1.32), (0.0, 2.99, 1.42)); s["L"].update(photo=7.0, moon=200, lamp=26)
        elif sid == "H03":
            s["ch"].update(pos=(2.85, -0.5), face=(1, 0), raise_arm=ease(t / 2.5))
            s["ma"].update(pos=(5.4, -0.3), face=(-1, 0), vis=t >= 4.5, act="appear")
            s["cam"] = (lerp((1.55, -1.3, 1.78), (1.95, -1.05, 1.72), ease(u)), (4.2, -0.45, 1.42))
            s["L"].update(moon=1800, moon_t=(4.6, -0.4, 1.2))
        elif sid == "H04":
            turn = 35 * ease((t - 3.6) / 2.2)
            s["ch"].update(pos=(2.85, -0.5), face=(1, 0), raise_arm=0.55, head=(0, turn, 0), breathe=1.8)
            s["cam"] = "face"; s["L"].update(moon=900, lamp=18)
        elif sid == "H05":
            k = ease(t / 9.0)
            s["ch"].update(pos=FAR, vis=False)
            cp = lerp((-3.3, 1.2, 1.62), (-7.0, 1.2, 1.58), k)
            bob = 0.012 * math.sin(2 * math.pi * 1.6 * t) * (1 - k)
            s["cam"] = ((cp[0], cp[1] + 0.006 * math.sin(3.1 * t), cp[2] + bob), (-10.0, 1.2, 1.3))
            s["lamp_on_cam"] = True; s["L"].update(lamp=14, moon=0, flash_cor=flash(t, 4.2, 90) + flash(t, 9.0, 420))
            if 4.15 <= t < 4.9:
                s["ma"].update(pos=(-9.5, 1.2), face=(1, 0), vis=True, act="stand_still")
            if t >= 9.0:
                s["ma"].update(pos=(-8.35, 1.2), face=(1, 0), vis=True, act="head_tilt", head=(0, 0, 26 * ease((t - 9.0) / 0.6)))
        elif sid == "H06":
            s["ch"].update(pos=(-3.45, 1.2), face=(1, -0.3), breathe=0.3)
            s["cam"] = ((-1.25, 0.55, 1.5), (-3.45, 1.2, 1.3)); s["L"].update(lamp=8, moon=120, fill=0.6)
        elif sid == "H07":
            k = ease((t - 0.5) / 5.5); p = lerp((-2.7, 1.2), (0.25, -0.55), k)
            s["ma"].update(pos=p, face=(1, -0.6), vis=True, act="step_closer")
            s["ch"].update(pos=(0.85, -1.05), face=(-1, 1), raise_arm=0.7, head=(0, -20, 0))
            s["cam"] = (lerp((1.55, -1.95, 0.42), (2.05, -2.45, 0.5), ease(u)), (p[0], p[1], 1.42))
            s["L"].update(moon=4500, fill=6, moon_t=(-0.4, 0.2, 1.0), flash_out=flash(t, 6.0, 2500))
        elif sid == "H08":
            s["ch"].update(pos=FAR, vis=False)
            s["ma"].update(pos=(0.3, 2.42), face=(-0.3, 1), vis=True, act="stand_still", head=(16, 0, 0))
            s["cam"] = (lerp((-0.8, 1.3, 1.36), (-0.45, 1.85, 1.4), ease(u)), (0.1, 2.95, 1.38))
            s["L"].update(photo=0.35, moon=3200, fill=4, moon_t=(0.0, 2.8, 1.3), lamp=0)
        elif sid == "H09":
            fade = 1 - ease((t - 5.0) / 3.5)
            s["ma"].update(pos=(0.3, 2.12), face=(0, 1), vis=True, act="stand_still", head=(20, 0, 0))
            s["ch"].update(pos=(-1.35, 1.25), face=(0.5, 1), vis=t < 8.6, raise_arm=0.2)
            s["cam"] = (lerp((0.0, -0.8, 1.65), (0.25, -3.5, 2.15), ease(u)), (0.0, 2.4, 1.15))
            s["L"].update(lamp=30 * fade, moon=4000, fill=5, moon_t=(0.0, 2.6, 1.0), photo=0.3)
        for e in thunder:
            if sid in ("H01",):
                s["L"]["flash_out"] += flash(t, e, 1500)
        return s
    return S


def place(rig, pos, face):
    rig.location = (pos[0], pos[1], 0); rig.rotation_euler = (0, 0, face_dir(*face))


def hide_all(rig, hidden, f):
    for ob in [rig] + list(rig.children_recursive):
        ob.hide_render = hidden; ob.keyframe_insert("hide_render", frame=f)


def setup_shot(sh):
    for ob in bpy.data.objects:
        ob.animation_data_clear()
    for L in bpy.data.lights:
        L.animation_data_clear()
    PH.node_tree.animation_data_clear(); GLASS.node_tree.animation_data_clear()
    set_rest(CH); set_rest(MA)
    S = plan(sh); n = max(1, round(sh["dur"] * FPS)); sc.frame_start, sc.frame_end = 1, n
    # pass 1: nhân vật + đèn
    for f in range(1, n + 1):
        t = (f - 1) / FPS; s = S(t)
        for rig, k in ((CH, "ch"), (MA, "ma")):
            c = s[k]; place(rig, c["pos"], c["face"])
            rig.keyframe_insert("location", frame=f); rig.keyframe_insert("rotation_euler", frame=f)
            ph = 0.0 if k == "ch" else 1.3
            key_bones(rig, body_pose(t, c.get("act"), c.get("gait", 0), ph, c.get("breathe", 1.0) if k == "ch" else 0.35,
                                     c.get("head", (0, 0, 0)), c.get("raise_arm", 0.0)), f)
            hide_all(rig, not c["vis"], f)
        Ls = s["L"]
        LAMP.data.energy = flicker(t, Ls["lamp"]); LAMP.data.keyframe_insert("energy", frame=f)
        GLASS_E = GLASS.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        GLASS_E.default_value = 6 * Ls["lamp"] / 32 * (LAMP.data.energy / max(Ls["lamp"], 1e-3)); GLASS_E.keyframe_insert("default_value", frame=f)
        MOON.data.energy = Ls["moon"]; MOON.data.keyframe_insert("energy", frame=f)
        MOON_T.location = Ls["moon_t"]; MOON_T.keyframe_insert("location", frame=f)
        FILL.data.energy = Ls["fill"]; FILL.data.keyframe_insert("energy", frame=f)
        FLASH_OUT.data.energy = Ls["flash_out"]; FLASH_OUT.data.keyframe_insert("energy", frame=f)
        FLASH_COR.data.energy = Ls["flash_cor"]; FLASH_COR.data.keyframe_insert("energy", frame=f)
        PHOTO_EMIT.default_value = Ls["photo"]; PHOTO_EMIT.keyframe_insert("default_value", frame=f)
        CAM.data.lens = s["lens"]; CAM.data.keyframe_insert("lens", frame=f)
    # pass 2: đèn theo bàn tay (sau khi tư thế được đánh giá), camera theo mặt
    for f in range(1, n + 1):
        sc.frame_set(f); t = (f - 1) / FPS; s = S(t)
        if s["lamp_on_cam"]:
            ce = CAM.location; lamp_glass.location = (ce.x - 0.45, ce.y - 0.28, ce.z - 0.42)
        else:
            w = bone_world(CH, "wrist.R", "tail"); lamp_glass.location = (w.x, w.y, w.z - 0.07)
        lamp_glass.keyframe_insert("location", frame=f)
        if s["cam"] == "face":
            hm = bone_world(CH, "head"); fwd = Vector((1, 0, 0))
            CAM.location = (hm.x + 0.78, hm.y - 0.3, hm.z + 0.03); CAM_T.location = (hm.x, hm.y, hm.z + 0.02)
        else:
            CAM.location, CAM_T.location = s["cam"]
        CAM.keyframe_insert("location", frame=f); CAM_T.keyframe_insert("location", frame=f)
    CAM.data.dof.use_dof = sh["camera"]["type"] in ("close_face", "insert_altar")
    CAM.data.dof.focus_object = CAM_T; CAM.data.dof.aperture_fstop = 2.2
    return n


shots = SP["shots"] if a.shot == "all" else [s for s in SP["shots"] if s["id"] == a.shot]
R["shots"] = {}
if a.mode == "stills":
    MOMENT = {"H05": 9.35, "H07": 6.2, "H03": 6.0, "H04": 6.0, "H09": 7.0}
    for sh in shots:
        n = setup_shot(sh); f = min(n, 1 + round(MOMENT.get(sh["id"], sh["dur"] / 2) * FPS))
        sc.frame_set(f); sc.render.filepath = str(OUT / f"{sh['id']}.png")
        t = time.time(); bpy.ops.render.render(write_still=True); R["shots"][sh["id"]] = {"frame": f, "s": round(time.time() - t, 1)}
        print("STILL", sh["id"], R["shots"][sh["id"]], flush=True)
    # kiểm tra dấu gập gối: người chồng nghiêng 90° trước camera, chân trái gập +35°, phải −35°
    for ob in bpy.data.objects:
        ob.animation_data_clear()
    set_rest(CH); place(CH, (0, 0), (1, 0)); MA.location = FAR + (0,); CH.hide_render = False
    for ob in CH.children_recursive:
        ob.hide_render = False
    M.pose(CH, "lowerleg01.L", (35, 0, 0)); M.pose(CH, "lowerleg01.R", (-35, 0, 0))
    M.pose(CH, "upperarm01.L", (0, 0, -ARM_DOWN)); M.pose(CH, "upperarm01.R", (0, 0, ARM_DOWN))
    CAM.location = (0, -3.2, 1.0); CAM_T.location = (0, 0, 0.9); CAM.data.lens = 35; CAM.data.dof.use_dof = False
    MOON.data.energy = 0; LAMP.data.energy = 0; FILL.data.energy = 400; FILL.location = (0, -2, 2.9)
    sc.render.filepath = str(OUT / "knee.png"); bpy.ops.render.render(write_still=True)
else:
    sh = shots[0]; n = setup_shot(sh); d = OUT / sh["id"]; d.mkdir(exist_ok=True)
    sc.render.filepath = str(d / "f_"); sc.render.image_settings.file_format = "PNG"
    t = time.time(); bpy.ops.render.render(animation=True)
    R["shots"][sh["id"]] = {"frames": n, "s": round(time.time() - t, 1), "s_per_frame": round((time.time() - t) / n, 2)}
R["total_s"] = round(time.time() - R.pop("t0"), 1)
(OUT / f"shots_{a.mode}_{a.shot}.json").write_text(json.dumps(R, ensure_ascii=False, indent=1))
print("SHOTS DONE", json.dumps(R, ensure_ascii=False))
os._exit(0)  # tránh segfault khi bpy thoát (probe 2)
