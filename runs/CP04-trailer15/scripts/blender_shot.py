"""Cảnh 3D thủ tục cho trailer CP04 (Blender/bpy, Cycles CPU, không tải tài sản ngoài).

Chạy:  python blender_shot.py --shot wide|glow|storm --out DIR [--frames 90] [--samples 16]
       (hoặc: blender -b -P blender_shot.py -- --shot ...)
Mọi chuyển động tất định theo số khung hình.
"""
import argparse
import math
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument("--shot", required=True, choices=["wide", "glow", "storm"])
ap.add_argument("--out", required=True)
ap.add_argument("--frames", type=int, default=90)
ap.add_argument("--samples", type=int, default=12)
ap.add_argument("--width", type=int, default=720)
ap.add_argument("--height", type=int, default=1280)
ap.add_argument("--only", type=str, default="", help="danh sách khung, vd 1,45,90 (thử nhanh)")
ap.add_argument("--range", type=str, default="", help="chỉ render khung a-b (chia việc cho nhiều runner)")
a = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
N = a.frames
sc.frame_start, sc.frame_end = 1, N
sc.render.fps = 30
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
try:
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
sc.cycles.max_bounces = 4
sc.cycles.glossy_bounces = 2
sc.cycles.transmission_bounces = 2
sc.cycles.volume_bounces = 0
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.render.use_persistent_data = True
sc.render.resolution_x, sc.render.resolution_y = a.width, a.height
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
sc.render.filepath = a.out.rstrip("/") + "/f_"
sc.view_settings.view_transform = "AgX"
for look in ("AgX - Punchy", "Punchy"):
    try:
        sc.view_settings.look = look
        break
    except Exception:
        pass

storm = a.shot == "storm"


def mat(name, color, rough=0.5, emit=None, strength=0.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


# ---------- Bầu trời ----------
world = bpy.data.worlds.new("W")
sc.world = world
world.use_nodes = True
wn = world.node_tree.nodes
bg = wn["Background"]
if storm:
    sky = wn.new("ShaderNodeTexGradient")
    ramp = wn.new("ShaderNodeValToRGB")
    tc = wn.new("ShaderNodeTexCoord")
    mp = wn.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0, math.radians(-90), 0)
    world.node_tree.links.new(tc.outputs["Generated"], mp.inputs["Vector"])
    world.node_tree.links.new(mp.outputs["Vector"], sky.inputs["Vector"])
    world.node_tree.links.new(sky.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (0.02, 0.03, 0.05, 1)
    ramp.color_ramp.elements[1].color = (0.10, 0.13, 0.18, 1)
    world.node_tree.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    # Chớp: cường độ nền vọt lên ở vài khung.
    s = bg.inputs["Strength"]
    for f, v in [(1, 1.6), (7, 1.6), (8, 12.0), (10, 2.5), (12, 9.0), (15, 1.6), (60, 1.6), (61, 7.0), (64, 1.6), (N, 1.6)]:
        s.default_value = v
        s.keyframe_insert("default_value", frame=f)
else:
    sky = wn.new("ShaderNodeTexSky")
    sky.sky_type = "NISHITA"
    sky.sun_elevation = math.radians(2.5 if a.shot == "wide" else 0.6)
    sky.sun_rotation = math.radians(185)
    sky.air_density = 2.2
    sky.dust_density = 3.5
    world.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.55 if a.shot == "wide" else 0.22

# ---------- Biển (Ocean modifier) ----------
bpy.ops.mesh.primitive_plane_add(size=2)
sea = bpy.context.active_object
oc = sea.modifiers.new("Ocean", "OCEAN")
oc.geometry_mode = "GENERATE"
oc.resolution = 9 if not storm else 11
oc.spatial_size = 40
oc.repeat_x = oc.repeat_y = 4
oc.size = 1.0
oc.wave_scale = 1.1 if not storm else 2.3
oc.choppiness = 1.0 if not storm else 1.7
oc.wind_velocity = 8 if not storm else 26
oc.random_seed = 3
oc.time = 1.0
oc.keyframe_insert("time", frame=1)
oc.time = 1.0 + N / 30 * (1.0 if not storm else 1.6)
oc.keyframe_insert("time", frame=N)
for fc in sea.animation_data.action.fcurves:
    for k in fc.keyframe_points:
        k.interpolation = "LINEAR"
sea.location = (-80, -80, 0)
bpy.ops.object.shade_smooth()
sea.data.materials.append(mat("Sea", (0.004, 0.018, 0.026), rough=0.06 if not storm else 0.12))

# ---------- Thuyền + ông lão ----------
def boat_group():
    parts = []
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.25))
    hull = bpy.context.active_object
    hull.scale = (2.6, 0.75, 0.32)
    bv = hull.modifiers.new("B", "BEVEL"); bv.width = 0.25; bv.segments = 4
    hull.data.materials.append(mat("Wood", (0.09, 0.045, 0.02), rough=0.8))
    parts.append(hull)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.035, depth=2.6, location=(0.6, 0, 1.6))
    mast = bpy.context.active_object; mast.data.materials.append(mat("Mast", (0.05, 0.03, 0.015), rough=0.8)); parts.append(mast)
    # ông lão: thân, đầu, nón lá
    dark = mat("Man", (0.02, 0.018, 0.016), rough=0.9)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.2, depth=0.75, location=(-0.9, 0, 0.88))
    body = bpy.context.active_object; body.rotation_euler = (0, math.radians(12), 0); body.data.materials.append(dark); parts.append(body)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.13, location=(-0.82, 0, 1.36))
    head = bpy.context.active_object; head.data.materials.append(dark); parts.append(head)
    bpy.ops.mesh.primitive_cone_add(radius1=0.34, depth=0.2, location=(-0.82, 0, 1.53))
    hat = bpy.context.active_object; hat.data.materials.append(mat("Hat", (0.22, 0.17, 0.09), rough=0.85)); parts.append(hat)
    # đèn bão treo cột
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.08, location=(0.6, 0.12, 1.9))
    lamp = bpy.context.active_object
    lamp.data.materials.append(mat("Lamp", (1, 0.6, 0.2), emit=(1.0, 0.55, 0.18), strength=30)); parts.append(lamp)
    bpy.ops.object.light_add(type="POINT", location=(0.6, 0.25, 1.9))
    lt = bpy.context.active_object; lt.data.energy = 60 if storm else 25; lt.data.color = (1.0, 0.6, 0.25); lt.data.shadow_soft_size = 0.1
    parts.append(lt)
    bpy.ops.object.empty_add(location=(0, 0, 0))
    root = bpy.context.active_object
    for p in parts:
        p.parent = root
    return root


boat = boat_group()
boat.location = (0, 0, 0.05)
# Thuyền nhấp nhô (tất định)
roll_amp, pitch_amp, bob = (0.035, 0.02, 0.06) if not storm else (0.14, 0.07, 0.22)
for f in range(1, N + 1, 3):
    t = f / 30
    boat.rotation_euler = (roll_amp * math.sin(t * 1.7), pitch_amp * math.sin(t * 1.1 + 0.7), 0)
    boat.location.z = 0.05 + bob * math.sin(t * 1.3)
    boat.keyframe_insert("rotation_euler", frame=f)
    boat.keyframe_insert("location", frame=f)

# ---------- Cá vàng ----------
if a.shot == "glow":
    gold = mat("Gold", (1.0, 0.55, 0.08), rough=0.3, metal=0.7, emit=(1.0, 0.5, 0.08), strength=0.0)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(0, 0, 0))
    body = bpy.context.active_object
    body.scale = (1.2, 0.42, 0.55)
    bpy.ops.object.transform_apply(scale=True)
    bpy.ops.mesh.primitive_cone_add(radius1=0.26, depth=0.4, location=(-0.5, 0, 0), rotation=(0, math.radians(90), 0))
    tail = bpy.context.active_object
    tail.scale = (1, 0.18, 1)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    bpy.ops.object.join()
    fish = body
    bpy.ops.object.shade_smooth()
    fish.data.materials.append(gold)
    fish.location = (2.2, -1.8, -0.6)
    em = gold.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    for f, v in [(1, 0.0), (25, 0.4), (60, 1.2), (N, 1.8)]:
        em.default_value = v; em.keyframe_insert("default_value", frame=f)
    for f, z in [(1, -0.6), (40, -0.25), (70, 0.05), (N, 0.15)]:
        fish.location.z = z; fish.keyframe_insert("location", frame=f)
    for f in range(1, N + 1, 3):
        fish.rotation_euler = (0, 0, math.radians(200) + 0.25 * math.sin(f / 30 * 4))
        fish.keyframe_insert("rotation_euler", frame=f)
    bpy.ops.object.light_add(type="POINT", location=(2.2, -1.8, 0.4))
    gl = bpy.context.active_object; gl.data.color = (1.0, 0.65, 0.2); gl.data.shadow_soft_size = 0.6
    for f, v in [(1, 0), (30, 30), (60, 110), (N, 160)]:
        gl.data.energy = v; gl.data.keyframe_insert("energy", frame=f)

# ---------- Ánh trăng/viền ----------
bpy.ops.object.light_add(type="SUN", location=(0, 0, 10))
sun = bpy.context.active_object
sun.data.energy = 1.3 if storm else 1.4
sun.data.color = (0.55, 0.65, 0.85) if storm else (1.0, 0.55, 0.3)
sun.rotation_euler = (math.radians(82), 0, math.radians(185))

# ---------- Camera ----------
bpy.ops.object.camera_add()
cam = bpy.context.active_object
sc.camera = cam
cam.data.lens = 35
cam.data.dof.use_dof = True
cam.data.dof.aperture_fstop = 2.8


def cam_key(f, loc, tgt, lens=None):
    cam.location = loc
    d = [tgt[i] - loc[i] for i in range(3)]
    yaw = math.atan2(d[1], d[0]) - math.pi / 2
    pitch = math.atan2(d[2], math.hypot(d[0], d[1]))
    cam.rotation_euler = (math.pi / 2 + pitch, 0, yaw)
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    if lens:
        cam.data.lens = lens; cam.data.keyframe_insert("lens", frame=f)


if a.shot == "wide":
    cam.data.dof.focus_distance = 11
    cam_key(1, (6.5, -9.5, 2.0), (0, 0, 0.9), 32)
    cam_key(N, (4.0, -10.5, 1.5), (0, 0, 0.9), 36)
elif a.shot == "glow":
    cam.data.dof.focus_distance = 7.0
    cam_key(1, (7.2, -6.6, 1.7), (1.4, -1.0, 0.4), 38)
    cam_key(N, (6.4, -6.0, 1.3), (1.6, -1.3, 0.4), 44)
else:
    cam.data.dof.focus_distance = 8.5
    cam_key(1, (-6.0, -6.4, 1.2), (0, 0, 1.1), 30)
    cam_key(N, (-5.0, -7.2, 2.2), (0, 0, 1.0), 28)
    # rung tay máy (noise có seed)
    rot = cam.animation_data.action.fcurves.find("rotation_euler", index=0)
    nz = rot.modifiers.new("NOISE"); nz.scale = 6; nz.strength = 0.02; nz.phase = 4

# ---------- Hậu kỳ trong compositor: glow ----------
sc.use_nodes = True
nt = sc.node_tree
rl = nt.nodes["Render Layers"]; cp = nt.nodes["Composite"]
gl_node = nt.nodes.new("CompositorNodeGlare")
gl_node.glare_type = "FOG_GLOW"
gl_node.quality = "MEDIUM"
gl_node.threshold = 0.85
gl_node.mix = -0.55
nt.links.new(rl.outputs["Image"], gl_node.inputs["Image"])
nt.links.new(gl_node.outputs["Image"], cp.inputs["Image"])

if a.only:
    for f in [int(x) for x in a.only.split(",")]:
        sc.frame_set(f)
        sc.render.filepath = a.out.rstrip("/") + f"/test_{a.shot}_{f:03d}.png"
        bpy.ops.render.render(write_still=True)
else:
    if a.range:
        r0, r1 = (int(x) for x in a.range.split("-"))
        sc.frame_start, sc.frame_end = r0, r1
    bpy.ops.render.render(animation=True)
print("DONE", a.shot)
