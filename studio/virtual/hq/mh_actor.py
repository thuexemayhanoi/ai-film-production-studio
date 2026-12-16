#!/usr/bin/env python3
"""Dựng diễn viên HQ từ MakeHuman (CC0) bằng MPFB2 trong Blender (bpy) và lưu .blend vào kho tài sản.

Dùng (Python có bpy, ví dụ /opt/bpyenv/bin/python):
    python studio/virtual/hq/mh_actor.py MAI [ME ...]
Kết quả: $STUDIO_ASSETS/actors/<ID>.blend (mặc định /opt/studio_assets). Tài sản ngoài Git.

Mỗi diễn viên gồm: thân MakeHuman (khung xương 'default' có xương mắt), da SSS theo tuổi/giới,
mắt high-poly, lông mày/mi, răng, lưỡi, tóc, 52 face unit kiểu ARKit + 15 viseme (Meta) làm shape key,
và trang phục áo bà ba/quần ống rộng sinh từ chính lưới thân (cùng trọng số da nên không xuyên).
"""
import glob
import json
import math
import os
import pathlib
import sys
import time

import bpy
import bmesh
import addon_utils
from mathutils import Vector

HERE = pathlib.Path(__file__).resolve().parent
ASSETS = pathlib.Path(os.environ.get("STUDIO_ASSETS", "/opt/studio_assets"))
MH = pathlib.Path(os.environ.get("MH_SYSASSETS", "/opt/mh/sysassets"))

addon_utils.enable("bl_ext.user_default.mpfb", default_set=True)
from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402
from bl_ext.user_default.mpfb.services.faceservice import FaceService  # noqa: E402


def uuid_of(kind, name):
    f = glob.glob(str(MH / kind / name / "*.mhclo"))[0]
    for line in open(f):
        if line.startswith("uuid"):
            return line.split()[1]
    return ""


def make_mhm(aid, spec):
    m = spec["macro"]
    L = ["version v1.1.1", f"name {aid}",
         f"modifier macrodetails/Gender {m['gender']:.6f}", f"modifier macrodetails/Age {m['age']:.6f}",
         "modifier macrodetails/African 0.000000", "modifier macrodetails/Asian 1.000000",
         "modifier macrodetails/Caucasian 0.000000",
         f"modifier macrodetails-universal/Muscle {m.get('muscle', 0.5):.6f}",
         f"modifier macrodetails-universal/Weight {m.get('weight', 0.5):.6f}",
         f"modifier macrodetails-height/Height {m.get('height', 0.5):.6f}",
         f"modifier macrodetails-proportions/BodyProportions {m.get('proportions', 0.5):.6f}"]
    for k, v in spec.get("modifiers", {}).items():
        L.append(f"modifier {k} {v:.6f}")
    for kind in ["eyes", "eyebrows", "eyelashes", "teeth", "tongue", "hair"]:
        name = spec.get(kind, {"teeth": "teeth_base", "tongue": "tongue01"}.get(kind))
        if name:
            L.append(f"{kind} {name} {uuid_of(kind, name)}")
    L.append(f"skinMaterial skins/{spec['skin']}/{spec['skin']}.mhmat")
    L.append(f"eyesMaterial eyes/materials/{spec.get('eye_mat', 'brown')}.mhmat")
    L.append("skeleton default.mhskel")
    return "\n".join(L) + "\n"


def hex_rgb(h):
    h = h.lstrip("#")
    return [((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4)]


def tint_hair(obj, rgb):
    """Ép màu tóc: giữ độ tương phản sợi từ texture, đổi sắc về màu đích (đen/xám)."""
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for n in nt.nodes:
            if n.type == "TEX_IMAGE":
                for link in list(n.outputs["Color"].links):
                    to = link.to_socket
                    bw = nt.nodes.new("ShaderNodeRGBToBW")
                    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
                    mix.inputs["Factor"].default_value = 1.0
                    mix.inputs[7].default_value = (*[c * 3.2 for c in rgb], 1)
                    nt.links.new(n.outputs["Color"], bw.inputs[0])
                    nt.links.new(bw.outputs[0], mix.inputs[6])
                    nt.links.new(mix.outputs[2], to)
        for n in nt.nodes:
            if n.type == "BSDF_PRINCIPLED":
                n.inputs["Roughness"].default_value = 0.62
                if "Coat Weight" in n.inputs:
                    n.inputs["Coat Weight"].default_value = 0.0
                if "Specular IOR Level" in n.inputs:
                    n.inputs["Specular IOR Level"].default_value = 0.3
                if "Anisotropic" in n.inputs:
                    n.inputs["Anisotropic"].default_value = 0.6


def fabric_material(name, rgb, kind="cotton"):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    maps_file = ASSETS / "tex" / "rough_linen" / "maps.json"
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (6, 6, 6)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    col = (*rgb, 1)
    if maps_file.exists():
        maps = json.load(open(maps_file))
        if "diff" in maps:
            img = nt.nodes.new("ShaderNodeTexImage"); img.image = bpy.data.images.load(maps["diff"]); img.projection = "BOX"; img.projection_blend = 0.3
            nt.links.new(mp.outputs["Vector"], img.inputs["Vector"])
            bw = nt.nodes.new("ShaderNodeRGBToBW"); nt.links.new(img.outputs["Color"], bw.inputs[0])
            # vân sợi chỉ biến thiên quanh màu vải gốc (0.75–1.15), không làm sáng màu
            rmp = nt.nodes.new("ShaderNodeMapRange"); rmp.inputs["From Min"].default_value = 0.35; rmp.inputs["From Max"].default_value = 0.85
            rmp.inputs["To Min"].default_value = 0.75; rmp.inputs["To Max"].default_value = 1.15
            nt.links.new(bw.outputs[0], rmp.inputs["Value"])
            mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs["Factor"].default_value = 1
            mix.inputs[6].default_value = col
            nt.links.new(rmp.outputs["Result"], mix.inputs[7]); nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
        if "nor" in maps:
            ni = nt.nodes.new("ShaderNodeTexImage"); ni.image = bpy.data.images.load(maps["nor"]); ni.image.colorspace_settings.name = "Non-Color"
            ni.projection = "BOX"; ni.projection_blend = 0.3
            nt.links.new(mp.outputs["Vector"], ni.inputs["Vector"])
            nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = 0.6
            nt.links.new(ni.outputs["Color"], nm.inputs["Color"])
            # nếp nhăn vải lớn (nhiễu kéo dài theo chiều dọc) chồng lên vân sợi
            nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.5; nz.inputs["Detail"].default_value = 4
            mp2 = nt.nodes.new("ShaderNodeMapping"); mp2.inputs["Scale"].default_value = (2.2, 2.2, 0.6)
            nt.links.new(tc.outputs["Object"], mp2.inputs["Vector"]); nt.links.new(mp2.outputs["Vector"], nz.inputs["Vector"])
            bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.55; bump.inputs["Distance"].default_value = 0.03
            nt.links.new(nz.outputs["Fac"], bump.inputs["Height"]); nt.links.new(nm.outputs["Normal"], bump.inputs["Normal"])
            nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    else:
        bsdf.inputs["Base Color"].default_value = col
    bsdf.inputs["Roughness"].default_value = 0.88
    # vải bông/lanh gần như không bóng: phản xạ gương thấp, nếu không vải sẫm dưới đèn mắt/đèn dầu ngả xám bạc
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.08
        bsdf.inputs["Sheen Tint"].default_value = (*[min(1, c * 1.5) for c in rgb], 1)
    return mat


BONES_SHIRT = ("spine", "clavicle", "shoulder01", "upperarm", "lowerarm", "breast", "neck01")
BONES_TROUSER = ("pelvis", "upperleg", "lowerleg")
BONES_NO = ("wrist", "finger", "metacarpal", "thumb", "head", "neck02", "neck03", "foot", "toe", "jaw", "eye")


def bone_w(v, groups, keys):
    s = 0.0
    for g in v.groups:
        nm = groups[g.group]
        if nm.startswith(keys):
            s += g.weight
    return s


def make_outfit(aid, rig, body, outfit):
    """Áo bà ba + quần ống rộng sinh từ lưới thân: chọn vùng theo trọng số xương, đẩy theo pháp tuyến, làm dày."""
    for m in body.modifiers:
        m.show_viewport = m.type not in ("ARMATURE", "SUBSURF")
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(body.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    for m in body.modifiers:
        m.show_viewport = True
    groups = {g.index: g.name for g in body.vertex_groups}
    jw = {b.name: (rig.matrix_world @ b.head_local) for b in rig.data.bones}
    z_crotch = (jw["upperleg01.L"].z + jw["upperleg01.R"].z) / 2 - 0.06
    z_waist = jw["spine04"].z if "spine04" in jw else z_crotch + 0.22
    z_ankle = (jw["foot.L"].z + jw["foot.R"].z) / 2
    global BODY_BVH
    from mathutils.bvhtree import BVHTree
    bb = bmesh.new(); bb.from_mesh(me)
    # thân "làm mượt" để đẩy vải ra: không in lại núm vú, rốn, xương nhỏ lên áo
    for k in range(8):
        bmesh.ops.smooth_vert(bb, verts=bb.verts[:], factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    BODY_BVH = BVHTree.FromBMesh(bb); bb.free()
    out = []
    global TROUSER_BVH
    TROUSER_BVH = None
    for part in ("trousers", "shirt"):  # quần trước: áo phải phủ ngoài cạp/mông quần
        bm = bmesh.new(); bm.from_mesh(me)
        dl = bm.verts.layers.deform.active
        keep = set()
        for v in bm.verts:
            d = v[dl]
            ws = sum(w for gi, w in d.items() if groups.get(gi, "").startswith(BONES_SHIRT))
            wt = sum(w for gi, w in d.items() if groups.get(gi, "").startswith(BONES_TROUSER))
            wn = sum(w for gi, w in d.items() if groups.get(gi, "").startswith(BONES_NO))
            z = v.co.z
            if wn > 0.35:
                continue
            if part == "shirt" and (ws > 0.45 or (wt > 0.15 and z > z_crotch - 0.01)) and z > z_crotch - 0.01:
                keep.add(v.index)
            if part == "trousers" and (wt > 0.4 or (z < z_waist + 0.07 and ws < 0.95)) and z < z_waist + 0.07 and z > z_ankle + 0.035 and wn < 0.2:
                keep.add(v.index)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.index not in keep], context="VERTS")
        # bỏ mảnh vụn, giữ thân áo/quần chính
        bm.normal_update()
        for v in bm.verts:
            z = v.co.z
            if part == "shirt":
                off = 0.022 + 0.018 * max(0.0, min(1.0, (z_waist - z) / 0.25))
                if abs(v.co.x) > 0.22:  # tay áo rộng dần về cổ tay
                    off += 0.012 * min(1.0, (abs(v.co.x) - 0.22) / 0.3)
            else:
                off = 0.008 + 0.040 * max(0.0, min(1.0, (z_crotch - z) / max(0.3, z_crotch - z_ankle)))
            v.co += v.normal * off
        # vải buông: làm mượt mạnh (bắc cầu qua chỗ lõm như dưới ngực, lưng eo) rồi đẩy ra ngoài da
        # tối thiểu `clear` theo điểm gần nhất trên thân (BVH) -> áo rộng, không ôm đường cong cơ thể
        clear_t = 0.016 if part == "shirt" else 0.009
        it = 36 if part == "shirt" else 10
        for k in range(it):
            bmesh.ops.smooth_vert(bm, verts=bm.verts[:], factor=0.7, use_axis_x=True, use_axis_y=True, use_axis_z=True)
            if k % 3 == 2 or k == it - 1:
                for v in bm.verts:
                    loc, nrm, _, dist = BODY_BVH.find_nearest(v.co)
                    if loc is None: continue
                    d = (v.co - loc).dot(nrm)
                    if d < clear_t:
                        v.co = loc + nrm * clear_t
        if part == "shirt":
            if os.environ.get("HQ_DRAPE_STAGE", "9") != "0":
                drape_loose(bm, dl, groups, jw, clear_t)
        if part == "shirt" and TROUSER_BVH is not None:
            push_out([v for v in bm.verts if v.co.z < z_waist - 0.01], TROUSER_BVH, 0.010, max_dist=0.04)
        if part == "trousers":
            TROUSER_BVH = BVHTree.FromBMesh(bm)
        cm = bpy.data.meshes.new(f"{aid}.{part}")
        bm.to_mesh(cm); bm.free()
        ob = bpy.data.objects.new(f"{aid}.{part}", cm)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = rig
        for g in body.vertex_groups:
            ob.vertex_groups.new(name=g.name)
        cm.polygons.foreach_set("use_smooth", [True] * len(cm.polygons))
        sol = ob.modifiers.new("solid", "SOLIDIFY"); sol.thickness = 0.004; sol.offset = 1
        am = ob.modifiers.new("rig", "ARMATURE"); am.object = rig
        ss = ob.modifiers.new("subd", "SUBSURF"); ss.levels = 1; ss.render_levels = 1
        col = hex_rgb(outfit.get(part, {}).get("color", "#5a4a3a"))
        ob.data.materials.append(fabric_material(f"{aid}_{part}_fabric", col))
        out.append(ob)
    bpy.data.meshes.remove(me)
    out.sort(key=lambda o: o.name.endswith('trousers'))  # [áo, quần]
    add_buttons(aid, out[0], jw, z_crotch)
    # che thân dưới quần áo (tránh da xuyên qua khi cử động): ẩn đỉnh có trọng số vùng áo/quần cao, trừ cổ/tay/chân
    vg = body.vertex_groups.new(name="hq_covered")
    for v in body.data.vertices:
        ws = bone_w(v, groups, BONES_SHIRT); wt = bone_w(v, groups, BONES_TROUSER); wn = bone_w(v, groups, BONES_NO)
        z = v.co.z
        if wn < 0.05 and ((ws > 0.85 and z > z_crotch + 0.08) or (wt > 0.9 and z_ankle + 0.12 < z < z_waist - 0.03)):
            vg.add([v.index], 1.0, "REPLACE")
    mk = body.modifiers.new("hq_cover", "MASK"); mk.vertex_group = "hq_covered"; mk.invert_vertex_group = True
    body.modifiers.move(len(body.modifiers) - 1, 0)  # mask trước armature/subsurf
    return out


def push_out(verts, bvh, clear, max_dist=None):
    """Đẩy đỉnh ra ngoài bề mặt `bvh` ít nhất `clear` theo pháp tuyến điểm gần nhất (chỉ trong `max_dist`)."""
    for v in verts:
        loc, nrm, _, dist = bvh.find_nearest(v.co, max_dist) if max_dist else bvh.find_nearest(v.co)
        if loc is not None and (v.co - loc).dot(nrm) < clear:
            v.co = loc + nrm * clear


def _hull(pts):
    """Bao lồi 2D (monotone chain), trả về đa giác ngược chiều kim đồng hồ."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _ray_hull(c, d, hull):
    """Khoảng cách từ tâm c theo hướng d tới biên bao lồi."""
    best = None
    n = len(hull)
    for i in range(n):
        a, b = hull[i], hull[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12: continue
        wx, wy = a[0] - c[0], a[1] - c[1]
        t = (wx * ey - wy * ex) / den
        u = (wx * d[1] - wy * d[0]) / den
        if t > 0 and -1e-6 <= u <= 1 + 1e-6:
            best = t if best is None else max(best, t)
    return best


def drape_loose(bm, dl, groups, jw, clear_t, taper=0.12):
    """Vải buông của áo bà ba: (1) mỗi lát ngang đẩy ra bao lồi (bắc cầu khe ngực, rãnh sống lưng);
    (2) theo chiều dọc vải rủ từ điểm nhô nhất phía trên (bỏ đường cong chân ngực, eo), thu vào tối đa `taper`/m."""
    arm_keys = ("upperarm", "lowerarm")
    z_arm = jw["neck01"].z - 0.04  # trên đỉnh ngực, dưới cổ; tay áo loại bằng trọng số xương tay
    torso = []
    for v in bm.verts:
        wa = sum(w for gi, w in v[dl].items() if groups.get(gi, "").startswith(arm_keys))
        if wa < 0.25 and v.co.z < z_arm:
            torso.append(v)
    print(f"[drape] z_arm={z_arm:.3f} torso={len(torso)}/{len(bm.verts)}")
    if len(torso) < 50:
        return
    # lưới MakeHuman dày đặc quanh núm vú/rốn: gộp đỉnh gần nhau để làm mượt đều, không còn vòng gờ
    bmesh.ops.remove_doubles(bm, verts=torso, dist=0.008)
    torso = [v for v in torso if v.is_valid]
    bmesh.ops.dissolve_degenerate(bm, dist=0.0005, edges=bm.edges[:])
    torso = [v for v in torso if v.is_valid]
    # xoá u nhỏ (núm vú, xương đòn) trước khi bao lồi, nếu không bao lồi sẽ giữ chúng thành chóp nhọn
    for k in range(10):
        bmesh.ops.smooth_vert(bm, verts=torso, factor=0.6, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    cx = sum(v.co.x for v in torso) / len(torso); cy = sum(v.co.y for v in torso) / len(torso)
    # (1) bao lồi theo lát 1.5 cm
    slices = {}
    for v in torso:
        slices.setdefault(int(v.co.z / 0.015), []).append(v)
    for vs in slices.values():
        if len(vs) < 6: continue
        hull = _hull([(round(v.co.x, 5), round(v.co.y, 5)) for v in vs])
        if len(hull) < 3: continue
        sx = sum(p[0] for p in hull) / len(hull); sy = sum(p[1] for p in hull) / len(hull)
        for v in vs:
            dx, dy = v.co.x - sx, v.co.y - sy
            r = math.hypot(dx, dy)
            if r < 1e-6: continue
            R = _ray_hull((sx, sy), (dx / r, dy / r), hull)
            if R and R > r:
                v.co.x = sx + dx / r * R; v.co.y = sy + dy / r * R
    if os.environ.get("HQ_DRAPE_STAGE", "9") == "1":
        return
    # (2) rủ dọc theo góc quanh trục thân
    cols = {}
    for v in torso:
        th = math.atan2(v.co.y - cy, v.co.x - cx)
        cols.setdefault(int((th + math.pi) / math.radians(4)), []).append(v)
    for vs in cols.values():
        vs.sort(key=lambda v: -v.co.z)
        hang = None; zprev = None
        for v in vs:
            dx, dy = v.co.x - cx, v.co.y - cy
            r = math.hypot(dx, dy)
            if hang is not None:
                hang -= taper * (zprev - v.co.z)
                if r < hang and r > 1e-6:
                    v.co.x = cx + dx / r * hang; v.co.y = cy + dy / r * hang; r = hang
            hang = r if hang is None else max(hang, r)
            zprev = v.co.z
    if os.environ.get("HQ_DRAPE_STAGE", "9") == "2":
        return
    # nới thêm 7 mm quanh trục để vải không chạm u nhỏ, làm mượt vết chia cột/lát, giữ khoảng hở với da
    for v in torso:
        dx, dy = v.co.x - cx, v.co.y - cy
        r = math.hypot(dx, dy)
        if r > 1e-6:
            v.co.x += dx / r * 0.007; v.co.y += dy / r * 0.007
    for k in range(6):
        bmesh.ops.smooth_vert(bm, verts=torso, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=False)
    # vòng lưới dày quanh núm vú của MakeHuman vẫn còn gờ 2–3 mm -> làm mượt nhiều lượt, xen đẩy ra khỏi da
    for k in range(12):
        bmesh.ops.smooth_vert(bm, verts=torso, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        if k % 6 == 5:
            for v in torso:
                loc, nrm, _, dist = BODY_BVH.find_nearest(v.co)
                if loc is not None and (v.co - loc).dot(nrm) < clear_t * 0.6:
                    v.co = loc + nrm * clear_t * 0.6
    for k in range(3):
        bmesh.ops.smooth_vert(bm, verts=torso, factor=0.4, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()


def add_buttons(aid, shirt, jw, z_crotch):
    """Hàng cúc áo bà ba giữa ngực: đĩa nhỏ gắn 3 đỉnh vải (theo vải khi cử động)."""
    me = shirt.data
    z_top = jw["neck01"].z - 0.06 if "neck01" in jw else z_crotch + 0.45
    z_bot = z_crotch + 0.07
    mat = bpy.data.materials.new(f"{aid}_button"); mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.03, 0.025, 0.02, 1); b.inputs["Roughness"].default_value = 0.35
    verts = me.vertices
    for i in range(5):
        z = z_top + (z_bot - z_top) * i / 4
        cand = [v for v in verts if abs(v.co.x) < 0.02 and abs(v.co.z - z) < 0.03]
        if not cand: continue
        v = min(cand, key=lambda v: v.co.y)  # mặt trước (MH nhìn -Y)
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.007, depth=0.003, location=v.co + v.normal * 0.0085)
        bt = bpy.context.object; bt.name = f"{aid}.button{i}"
        bt.rotation_euler = v.normal.to_track_quat("Z", "Y").to_euler()
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bt.data.materials.append(mat)
        # cúc đi theo xương như đỉnh vải gần nhất (cùng trọng số), không dùng parent đỉnh
        bt.parent = shirt.parent; bt.matrix_parent_inverse = shirt.parent.matrix_world.inverted()
        names = {g.index: g.name for g in shirt.vertex_groups}
        for g in v.groups:
            vg = bt.vertex_groups.get(names[g.group]) or bt.vertex_groups.new(name=names[g.group])
            vg.add(list(range(len(bt.data.vertices))), g.weight, "REPLACE")
        am = bt.modifiers.new("rig", "ARMATURE"); am.object = shirt.parent


def skin_detail(body):
    """Thêm vi chi tiết da (lỗ chân lông, độ nhám biến thiên) cho vật liệu da SSS của MPFB."""
    for slot in body.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes: continue
        nt = mat.node_tree
        for g in [n for n in nt.nodes if n.type == "GROUP"]:  # nhóm da SSS của MPFB: chỉnh tham số có sẵn
            vals = {"Pore strength": 0.38, "SSS strength": 0.32, "Clearcoat": 0.04, "Roughness": 0.5,
                    "colorMixInStrength": 0.4, "Contrast": 0.06}
            for k, v in vals.items():
                if k in g.inputs: g.inputs[k].default_value = v
            if "colorMixIn" in g.inputs: g.inputs["colorMixIn"].default_value = (0.52, 0.34, 0.24, 1.0)
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf or bsdf.inputs["Normal"].is_linked: continue
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vor = nt.nodes.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 900.0
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 160.0; nz.inputs["Detail"].default_value = 6
        nt.links.new(tc.outputs["Object"], vor.inputs["Vector"]); nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "ADD"
        nt.links.new(vor.outputs["Distance"], mx.inputs[0]); nt.links.new(nz.outputs["Fac"], mx.inputs[1])
        bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.12; bump.inputs["Distance"].default_value = 0.0004
        nt.links.new(mx.outputs[0], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if not bsdf.inputs["Roughness"].is_linked:
            rr = nt.nodes.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.38; rr.inputs["To Max"].default_value = 0.58
            nt.links.new(nz.outputs["Fac"], rr.inputs["Value"]); nt.links.new(rr.outputs["Result"], bsdf.inputs["Roughness"])


def eye_tone(spec):
    """Tròng mắt 'brown' của MakeHuman ngả đỏ dưới đèn ấm (bảng mặt sheet5): kéo về nâu đen người Việt."""
    hsv = spec.get("eye_hsv", [0.545, 0.95, 0.5])  # hue (0.5 = giữ), saturation, value
    for mat in bpy.data.materials:
        nt = mat.node_tree
        if nt is None:
            continue
        for tex in [n for n in nt.nodes if n.type == "TEX_IMAGE" and n.image and n.image.name.lower().endswith("_eye.png")]:
            for link in list(tex.outputs["Color"].links):
                hs = nt.nodes.new("ShaderNodeHueSaturation")
                hs.inputs["Hue"].default_value, hs.inputs["Saturation"].default_value, hs.inputs["Value"].default_value = hsv
                nt.links.new(tex.outputs["Color"], hs.inputs["Color"]); nt.links.new(hs.outputs["Color"], link.to_socket)
                print(f"[eye_tone] {mat.name} hsv={hsv}")


def build(aid, spec):
    t0 = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    work = ASSETS / "actors"; work.mkdir(parents=True, exist_ok=True)
    mhm = work / f"{aid}.mhm"; mhm.write_text(make_mhm(aid, spec))
    s = HumanService.get_default_deserialization_settings()
    s["clothes_deep_search"] = False; s["bodypart_deep_search"] = True; s["subdiv_levels"] = 1
    body = HumanService.deserialize_from_mhm(str(mhm), s)
    FaceService.load_targets(body, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    FaceService.interpolate_targets(body)
    rig = body.parent
    for o in bpy.data.objects:
        if spec.get("hair") and o.name.endswith("." + spec["hair"]) and spec.get("hair_tint"):
            tint_hair(o, spec["hair_tint"])
    skin_detail(body)
    if os.environ.get("HQ_EYE_TONE", "1") != "0":
        eye_tone(spec)
    clothes = make_outfit(aid, rig, body, spec.get("outfit", {}))
    rig["hq_actor"] = aid
    rig["hq_spec"] = json.dumps(spec)
    rig["hq_eye_z"] = float(((rig.matrix_world @ rig.data.bones["eye.L"].head_local).z))
    rig["hq_hip_z"] = float(((rig.matrix_world @ rig.data.bones["upperleg01.L"].head_local).z))
    out = work / f"{aid}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    keys = len(body.data.shape_keys.key_blocks)
    print(f"[mh_actor] {aid}: {len(bpy.data.objects)} đối tượng, {keys} shape key, áo/quần {[c.name for c in clothes]}, "
          f"{time.time() - t0:.1f}s -> {out}")


if __name__ == "__main__":
    cast = json.load(open(HERE / "cast_hq.json"))["actors"]
    ids = [a for a in sys.argv[1:] if not a.startswith("-")] or list(cast)
    for aid in ids:
        build(aid, cast[aid])
