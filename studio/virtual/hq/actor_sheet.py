#!/usr/bin/env python3
"""Ảnh nghiệm thu diễn viên HQ: cận mặt (trung tính + biểu cảm), toàn thân ngày/đêm. Cycles CPU.
Dùng: /opt/bpyenv/bin/python studio/virtual/hq/actor_sheet.py MAI --out DIR [--samples 64] [--res 960x540]"""
import argparse
import os
import pathlib
import time

import bpy
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("actor"); ap.add_argument("--out", required=True)
ap.add_argument("--samples", type=int, default=64); ap.add_argument("--res", default="960x540")
ap.add_argument("--only", default="")
ap.add_argument("--shots", default="", help="danh sách tên shot chính xác, phẩy (vd. face_neutral,body_day)")
a = ap.parse_args([x for x in __import__("sys").argv[1:]])
ASSETS = pathlib.Path(os.environ.get("STUDIO_ASSETS", "/opt/studio_assets"))
OUT = pathlib.Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(ASSETS / "actors" / f"{a.actor}.blend"))
sc = bpy.context.scene
rig = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
body = [o for o in bpy.data.objects if o.name.endswith(".body")][0]
eye = (rig.matrix_world @ rig.pose.bones["eye.L"].head + rig.matrix_world @ rig.pose.bones["eye.R"].head) / 2

import sys as _s; _s.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from hq_rig import Retarget
from expressions import FEAR, channels, apply
for pb in rig.pose.bones: pb.rotation_mode = "QUATERNION"
_rt = Retarget(rig)
_rt.relaxed(arm_out_deg=8, elbow_deg=12)  # tay buông sát thân hơn (vòng 2)
_rt.curl_fingers()  # vòng 5: ngón tay khép tự nhiên


def look(o, at):
    o.rotation_euler = (Vector(at) - o.location).to_track_quat("-Z", "Y").to_euler()


def light(name, kind, loc, at, power, size=1.0, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, kind); ld.energy = power; ld.color = color
    if kind == "AREA": ld.size = size
    o = bpy.data.objects.new(name, ld); sc.collection.objects.link(o); o.location = loc; look(o, at); return o


w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bpy.ops.mesh.primitive_plane_add(size=30)
floor = bpy.context.object
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.09, 0.075, 0.06, 1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.9
floor.data.materials.append(fm)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples; sc.cycles.use_denoising = True
rx, ry = map(int, a.res.split("x")); sc.render.resolution_x = rx; sc.render.resolution_y = ry
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.render.use_persistent_data = True
polished = rig.get("hq_revision") == "CP10"
if a.samples <= 8:
    sc.cycles.max_bounces = 3
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    for tree in bpy.data.node_groups:
        for node in tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                node.subsurface_method = "BURLEY"
kb = body.data.shape_keys.key_blocks
for o in bpy.data.objects:  # chẩn đoán: HQ_HIDE=body,trousers ẩn bộ phận
    if any(o.name.endswith("." + h) for h in os.environ.get("HQ_HIDE", "").split(",") if h): o.hide_render = True
EXPR = {
    "neutral": {"mouthClose": 0.15},
    "fear": FEAR,
    "sad": {"browInnerUp": 0.75, "browDownLeft": 0.15, "browDownRight": 0.15, "mouthFrownLeft": 0.7, "mouthFrownRight": 0.7,
            "eyeSquintLeft": 0.25, "eyeSquintRight": 0.25, "mouthPressLeft": 0.3, "mouthPressRight": 0.3},
    "angry": {"browDownLeft": 0.9, "browDownRight": 0.9, "noseSneerLeft": 0.45, "noseSneerRight": 0.45, "eyeSquintLeft": 0.4,
              "eyeSquintRight": 0.4, "mouthPressLeft": 0.5, "mouthPressRight": 0.5, "jawForward": 0.2},
    "viseme_aa": {"viseme_aa": 1.0, "jawOpen": 0.18},
    "viseme_PP": {"viseme_PP": 1.0}, "viseme_O": {"viseme_O": 1.0},
}
BASE = channels(kb)


def set_expr(d):
    apply(BASE, d)


def clear_lights():
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)


def rig_day():
    clear_lights(); bg.inputs[0].default_value = (0.55, 0.65, 0.85, 1); bg.inputs[1].default_value = 0.6
    s = light("sun", "SUN", eye + Vector((-3, -4, 5)), eye, 4.0, color=(1, 0.95, 0.88)); s.data.angle = 0.05


def rig_night():
    clear_lights(); bg.inputs[0].default_value = (0.05, 0.07, 0.12, 1); bg.inputs[1].default_value = 0.25
    light("moon", "SUN", eye + Vector((3, 4, 6)), eye, 0.25, color=(0.6, 0.72, 1.0))
    lp = light("lamp", "POINT", eye + Vector((-0.35, -0.45, -0.35)), eye, 13 if polished else 18, color=(1.0, 0.58, 0.25)); lp.data.shadow_soft_size = 0.03
    light("catch", "AREA", eye + Vector((-0.12, -0.9, 0.05)), eye, 2.4, 0.30, (0.75, 0.82, 1.0))  # ánh mắt: không thành hốc đen


def rig_face():
    clear_lights(); bg.inputs[0].default_value = (0.02, 0.02, 0.025, 1); bg.inputs[1].default_value = 1
    light("key", "AREA", eye + Vector((-0.9, -1.1, 0.5)), eye, 36 if polished else 43, 0.8, (1, 0.96, 0.93))
    light("fill", "AREA", eye + Vector((1.2, -0.9, 0)), eye, 10 if polished else 15, 1.1, (0.8, 0.86, 1))
    light("rim", "AREA", eye + Vector((0.5, 1.2, 0.6)), eye, 39 if polished else 60, 0.5)


def shot(name, cam_loc, at, lens, fstop=None, focus=None):
    if polished:
        # Preserve vertical FOV for square review renders. Keep headwear in frame.
        lens *= (16/9) / (rx/ry)
        if name.startswith("face_"):
            lens *= .92
            if a.actor=="D14":
                lens *= .68
                at = Vector(at)+Vector((0,0,.06))
            if a.actor in ("D04","D11"):
                lens *= .86
            fstop = None
            dark = name.startswith("face_night")
            if "eyes" not in sc.objects: light("eyes","AREA",eye+Vector((.18,-.68,.12)),eye,.58 if dark else 1.3,.16,(.96,.98,1))
            if dark:
                light("edge","AREA",eye+Vector((.54,.54,.32)),eye,13,.56,(.38,.59,1.0))
                bg.inputs[0].default_value = (.11,.16,.24,1)
            if a.actor=="D09":
                bg.inputs[0].default_value = (.29,.35,.46,1)

    if a.only and a.only not in name: return
    if a.shots and name not in a.shots.split(","): return
    cam.location = cam_loc; look(cam, at); cam.data.lens = lens
    cam.data.dof.use_dof = fstop is not None
    if fstop: cam.data.dof.aperture_fstop = fstop; cam.data.dof.focus_distance = focus or (Vector(at) - Vector(cam_loc)).length
    t = time.time(); sc.render.filepath = str(OUT / f"{a.actor}_{name}.png"); bpy.ops.render.render(write_still=True)
    print(f"[sheet] {name} {time.time() - t:.1f}s")


face_cam = eye + Vector((-0.13, -0.98, 0.02)); face_at = eye + Vector((0, 0, -0.01))  # cả đầu: đỉnh tóc tới cằm
rig_face()
for nm, ex in EXPR.items():
    set_expr(ex); shot(f"face_{nm}", face_cam, face_at, 70, 2.8)
set_expr(EXPR["neutral"])
shot("face_34", eye + Vector((-0.72, -0.66, 0.14)), eye + Vector((0, 0.02, 0.0)), 70, 2.8)  # 3/4: tóc, tai, sống mũi
K = max(0.55, eye.z / 1.50)  # khung toàn thân theo chiều cao (trẻ em, thực thể cao 2 m)
V = lambda x, y, z: Vector((x * K, y * K, z * K))
rig_day(); shot("body_day", V(-0.9, -4.3, 1.0), V(0, 0, 0.85), 45)
shot("body_chest", V(-0.35, -1.5, 1.2), V(0, 0, 1.1), 70)
shot("body_waist", V(-0.3, -1.4, 0.95), V(0, 0, 0.9), 70)
shot("body_side", V(-4.1, -1.15, 1.0), V(0, 0, 0.85), 44)
shot("body_back", V(0.8, 3.8, 1.2), V(0, 0, 1.0), 50)
rig_night(); shot("body_night", V(-0.9, -4.3, 1.0), V(0, 0, 0.85), 45)
set_expr(EXPR["fear"]); shot("face_night_fear", face_cam, face_at, 70, 2.8)
