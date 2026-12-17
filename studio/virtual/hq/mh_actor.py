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
from morph_math import target, smoothstep
import bmesh
import addon_utils
from mathutils import Matrix, Vector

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
        if os.getenv("HQ_CP08") != "1":
            if "|" in k:
                # The paired random values were tuned when MPFB ignored them.
                # Limit the accumulated displacement near eyelids, lips and teeth.
                group = k.split("/")[0]
                gain = {"mouth": .30, "eyes": .36, "chin": .46, "cheek": .5}.get(group, .64)
                if "age-" not in k and group in ("head", "mouth", "eyes", "chin", "cheek", "nose", "forehead", "ears", "eyebrows"):
                    v *= gain
            k, v = target(k, v)
        L.append(f"modifier {k} {v:.6f}")
    for kind in ["eyes", "eyebrows", "eyelashes", "teeth", "tongue", "hair"]:
        name = spec.get(kind, {"teeth": "teeth_base", "tongue": "tongue01"}.get(kind))
        if name:
            L.append(f"{kind} {name} {uuid_of(kind, name)}")
    for cl in spec.get("mh_clothes", []) + ([spec["shoes"]] if spec.get("shoes") else []):  # quần áo MakeHuman CC0 (vd. đồng phục bảo vệ) thay cho áo/quần sinh từ thân
        L.append(f"clothes {cl} {uuid_of('clothes', cl)}")
    L.append(f"skinMaterial skins/{spec['skin']}/{spec['skin']}.mhmat")
    L.append(f"eyesMaterial eyes/materials/{spec.get('eye_mat', 'brown')}.mhmat")
    L.append("skeleton default.mhskel")
    return "\n".join(L) + "\n"


def hex_rgb(h):
    h = h.lstrip("#")
    return [((int(h[i:i + 2], 16) / 255) ** 2.2) for i in (0, 2, 4)]


def grey_brows(obj, rgb):
    """Mày bạc: thay màu gốc (texture tối, nhân màu chỉ làm tối thêm) bằng xám theo tóc, giữ kênh alpha của texture."""
    c = min(0.6, rgb[0] * 1.25)
    for slot in obj.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes:
            continue
        for n in mat.node_tree.nodes:
            if n.type == "BSDF_PRINCIPLED":
                bc = n.inputs["Base Color"]
                for l in list(bc.links):
                    mat.node_tree.links.remove(l)
                bc.default_value = (c, c, c * 1.02, 1)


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
                    mix.inputs[7].default_value = (*[c * 1.5 for c in rgb], 1)
                    nt.links.new(n.outputs["Color"], bw.inputs[0])
                    # Preserve alpha, reduce contrast of painted stripes under fine strands.
                    ramp = nt.nodes.new("ShaderNodeMapRange")
                    ramp.inputs["To Min"].default_value = 0.16
                    ramp.inputs["To Max"].default_value = 0.54
                    nt.links.new(bw.outputs[0], ramp.inputs[0])
                    nt.links.new(ramp.outputs[0], mix.inputs[6])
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


BONES_SHIRT = ("spine", "clavicle", "shoulder01", "upperarm", "lowerarm", "breast")  # vòng 2: bỏ neck01 -> cổ áo không phồng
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
    sh = outfit.get("shirt", {}); tr = outfit.get("trousers", {})
    z_knee = (jw["lowerleg01.L"].z + jw["lowerleg01.R"].z) / 2 if "lowerleg01.L" in jw else z_crotch - 0.40
    z_hem = {"hip": z_crotch - 0.01, "knee": z_knee - 0.06, "calf": (z_knee + z_ankle) / 2,
             "ankle": z_ankle + 0.07}[sh.get("hem", "hip")]
    robe = z_hem < z_crotch - 0.02
    short_sleeve = sh.get("sleeve", "long") == "short"
    t_len = tr.get("length", "long")
    z_tr_bot = {"long": z_ankle + 0.005, "calf": (z_knee + z_ankle) / 2, "knee": z_knee - 0.04,
                "shorts": z_knee + 0.10, "none": 9.0}[t_len]
    parts = [p for p in ("trousers", "shirt") if not (p == "trousers" and t_len == "none")]
    for part in parts:  # quần trước: áo phải phủ ngoài cạp/mông quần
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
            if part == "shirt" and short_sleeve:
                wl = sum(w for gi, w in d.items() if groups.get(gi, "").startswith("lowerarm"))
                if wl > 0.35:
                    continue
            z_cut = z_crotch - 0.01 if robe else z_hem  # áo dài: thân áo tới hông, vạt dựng riêng (add_skirt)
            if part == "shirt" and (ws > 0.45 or (wt > 0.15 and z > z_cut)) and z > z_cut:
                keep.add(v.index)
            # cạp quần: lấy cả bụng dưới (trọng số spine ~1) nhưng loại cánh tay buông ngang hông -> không khuyết chữ U lộ bụng
            wa = sum(w for gi, w in d.items() if groups.get(gi, "").startswith(("lowerarm", "upperarm", "wrist")))
            if part == "trousers" and (wt > 0.4 or (z < z_waist + 0.07 and wa < 0.3)) and z < z_waist + 0.07 and z > z_tr_bot and wn < 0.2:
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
                # nam: vải rủ thẳng từ ngực xuống (thu vào ít) -> không lộ chân ngực thành dáng ngực nữ (B05 vòng 5)
                drape_loose(bm, dl, groups, jw, clear_t, taper=0.04 if outfit.get("_male") else 0.12)
                if outfit.get("_male"):  # núm ngực in lên áo nam (lô 1 vòng 5): mượt vùng ngực trước rồi chỉ đẩy chỗ xuyên da
                    zc0, zc1 = z_crotch + 0.20, jw["neck01"].z - 0.05
                    chest = [v for v in bm.verts if v.is_valid and zc0 < v.co.z < zc1 and abs(v.co.x) < 0.17 and v.normal.y < -0.3]
                    for k in range(14):
                        bmesh.ops.smooth_vert(bm, verts=chest, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
                    for v in chest:
                        loc, nrm, _, _ = BODY_BVH.find_nearest(v.co)
                        if loc is not None and (v.co - loc).dot(nrm) < clear_t * 0.6:
                            v.co = loc + nrm * clear_t * 0.6
        if part == "shirt" and TROUSER_BVH is not None:
            push_out([v for v in bm.verts if v.co.z < z_waist + 0.09], TROUSER_BVH, 0.010, max_dist=0.04)  # phủ hết cạp quần
        if part == "trousers":
            TROUSER_BVH = BVHTree.FromBMesh(bm)
        if part == "shirt" and outfit.get("_male") and os.getenv("HQ_CP08") != "1":
            # A12: bumps at ±10 cm even BEFORE posing. Use the sternum line as
            # a guide across the chest, blending out at the collar and arm holes.
            h = jw["neck01"].z - z_waist
            width = abs(jw["upperarm01.L"].x)
            center = [v.co.copy() for v in bm.verts if abs(v.co.x) < width*.17 and v.co.y < 0]
            for v in bm.verts:
                x, y, z = v.co
                u, t = abs(x)/width, (z-z_waist)/h
                w = smoothstep(.06, .32, t) * smoothstep(.85, .59, t) * smoothstep(.97, .68, u)
                if not w or y >= 0 or not center:
                    continue
                nearest = sorted(center, key=lambda p: abs(p.z-z))[:8]
                depth = sum(p.y for p in nearest)/len(nearest)
                w *= smoothstep(.4, .77, y/depth)
                panel = depth + width*.27*u*u
                v.co.y += w*(panel-y)
            bm.normal_update()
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
    if robe:
        out.append(add_skirt(aid, rig, body, me, groups, jw, z_crotch, z_hem, hex_rgb(sh.get("color", "#5a4a3a"))))
    # cao độ đỉnh theo lưới đã áp shape key (trẻ em/dáng người): lưới gốc mang tỉ lệ người lớn -> mask lệch, hở đùi
    bpy.data.meshes.remove(me)
    vis = [m.show_viewport for m in body.modifiers]
    for m in body.modifiers:
        m.show_viewport = False  # chỉ shape key: giữ đủ đỉnh (mask "Hide helpers" xoá đỉnh làm lệch chỉ số)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    ev = body.evaluated_get(dg).to_mesh()
    zs = [v.co.z for v in ev.vertices] if len(ev.vertices) == len(body.data.vertices) else None
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in zip(body.modifiers, vis):
        m.show_viewport = sv
    print(f"[outfit] {aid}: mask theo lưới shape key {'có' if zs else 'KHÔNG (lệch số đỉnh)'}")
    out.sort(key=lambda o: (o.name.endswith('trousers'), o.name.endswith('skirt')))  # [áo, vạt, quần]
    if sh.get("buttons", True):
        add_buttons(aid, out[0], jw, z_crotch)
    # che thân dưới quần áo (tránh da xuyên qua khi cử động): ẩn đỉnh có trọng số vùng áo/quần cao, trừ cổ/tay/chân
    vg = body.vertex_groups.new(name="hq_covered")
    z_collar = jw["neck01"].z - 0.10 if "neck01" in jw else 9.0
    for v in body.data.vertices:
        ws = bone_w(v, groups, BONES_SHIRT); wt = bone_w(v, groups, BONES_TROUSER); wn = bone_w(v, groups, BONES_NO)
        z = zs[v.index] if zs else v.co.z
        if short_sleeve and bone_w(v, groups, ("lowerarm", "upperarm")) > 0.2:
            continue  # tay áo ngắn: giữ da cánh tay (nhìn vào lòng tay áo không thấy hốc đen)
        legs_hidden = (t_len != "none" and z_tr_bot + 0.085 < z < z_waist - 0.03) or (robe and z_hem + 0.10 < z < z_waist - 0.03)
        # giữ da dưới viền cổ áo (lô 1 vòng 5: nhìn qua cổ áo thấy hốc đen vì da ngực trên đã bị ẩn)
        if wn < 0.05 and ((ws > 0.85 and z_crotch + 0.08 < z < z_collar) or (wt > 0.9 and legs_hidden)):
            vg.add([v.index], 1.0, "REPLACE")
    mk = body.modifiers.new("hq_cover", "MASK"); mk.vertex_group = "hq_covered"; mk.invert_vertex_group = True
    body.modifiers.move(len(body.modifiers) - 1, 0)  # mask trước armature/subsurf
    return out


def add_skirt(aid, rig, body, me, groups, jw, z_crotch, z_hem, rgb, seg=48, step=0.04):
    """Vạt áo dài (áo nhà sư, áo ma, áo cô dâu): loft các vòng bao lồi hai chân theo tầng, rủ không thu vào,
    xòe dần; bắt đầu trong gấu thân áo (không khe hở). Trọng số: hông -> trung bình hai đùi (không tách đôi khi bước)."""
    excl = ("upperarm", "lowerarm", "wrist", "finger", "metacarpal", "thumb", "hand")
    pts = []
    for v in me.vertices:
        wa = sum(g.weight for g in v.groups if groups.get(g.group, "").startswith(excl))
        if wa < 0.05:
            pts.append(v.co.copy())
    z_top = z_crotch + 0.07
    nz = max(2, int((z_top - z_hem) / step) + 1)
    rings, prev = [], None
    for i in range(nz):
        z = z_top - (z_top - z_hem) * i / (nz - 1)
        sl = [(p.x, p.y) for p in pts if abs(p.z - z) < 0.025]
        hull = _hull(sl) if len(sl) >= 6 else None
        cx = sum(p[0] for p in hull) / len(hull) if hull else 0.0
        cy = sum(p[1] for p in hull) / len(hull) if hull else 0.0
        t = i / (nz - 1)
        rr = []
        for k in range(seg):
            th = 2 * math.pi * k / seg; d = (math.cos(th), math.sin(th))
            R = (_ray_hull((cx, cy), d, hull) if hull else None) or (prev[k] if prev else 0.16)
            rr.append(R + 0.028 + 0.05 * t)
        for _ in range(4):  # làm tròn theo vòng
            rr = [(rr[k - 1] + 2 * rr[k] + rr[(k + 1) % seg]) / 4 for k in range(seg)]
        if prev:  # vải rủ: không thu vào nhỏ hơn vòng trên
            rr = [max(rr[k], prev[k]) for k in range(seg)]
        prev = rr
        rings.append([(cx + rr[k] * math.cos(2 * math.pi * k / seg), cy + rr[k] * math.sin(2 * math.pi * k / seg), z)
                      for k in range(seg)])
    bm = bmesh.new()
    vv = [[bm.verts.new(p) for p in ring] for ring in rings]
    for i in range(len(vv) - 1):
        for k in range(seg):
            bm.faces.new((vv[i][k], vv[i][(k + 1) % seg], vv[i + 1][(k + 1) % seg], vv[i + 1][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    cm = bpy.data.meshes.new(f"{aid}.skirt"); bm.to_mesh(cm); bm.free()
    ob = bpy.data.objects.new(f"{aid}.skirt", cm); bpy.context.scene.collection.objects.link(ob); ob.parent = rig
    cm.polygons.foreach_set("use_smooth", [True] * len(cm.polygons))
    gp = ob.vertex_groups.new(name="pelvis.L"); gq = ob.vertex_groups.new(name="pelvis.R")
    gl = ob.vertex_groups.new(name="upperleg01.L"); gr = ob.vertex_groups.new(name="upperleg01.R")
    for v in cm.vertices:
        t = max(0.0, min(1.0, (z_top - v.co.z) / 0.40))
        if t < 1:
            gp.add([v.index], 0.5 * (1 - t), "REPLACE"); gq.add([v.index], 0.5 * (1 - t), "REPLACE")
        if t > 0:
            gl.add([v.index], 0.5 * t, "REPLACE"); gr.add([v.index], 0.5 * t, "REPLACE")
    sol = ob.modifiers.new("solid", "SOLIDIFY"); sol.thickness = 0.004; sol.offset = 1
    am = ob.modifiers.new("rig", "ARMATURE"); am.object = rig
    ss = ob.modifiers.new("subd", "SUBSURF"); ss.levels = 1; ss.render_levels = 1
    ob.data.materials.append(fabric_material(f"{aid}_skirt_fabric", rgb))
    print(f"[skirt] {aid}: {nz} vòng x {seg}, z {z_hem:.2f}-{z_top:.2f}")
    return ob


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
    for k in range(28 if taper < 0.1 else 10):  # áo nam: mượt mạnh hơn, núm/ngực không in lên vải (lô 1 vòng 5)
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


def skin_detail(body, spec=None):
    """Thêm vi chi tiết da (lỗ chân lông, độ nhám biến thiên) cho vật liệu da SSS của MPFB."""
    for slot in body.material_slots:
        mat = slot.material
        if not mat or not mat.use_nodes: continue
        nt = mat.node_tree
        for g in [n for n in nt.nodes if n.type == "GROUP"]:  # nhóm da SSS của MPFB: chỉnh tham số có sẵn
            # vòng 2: bớt "sáp" — ít trộn màu phẳng, ít SSS, lỗ chân lông rõ, tương phản texture cao hơn
            vals = {"Pore strength": 0.62, "SSS strength": 0.2, "Clearcoat": 0.0, "Roughness": 0.52,
                    "colorMixInStrength": 0.22, "Contrast": 0.14, "Brightness": -0.03}
            for k, v in vals.items():
                if k in g.inputs: g.inputs[k].default_value = v
            gt = g.node_tree  # vòng 7: texture da MH 'old/middleage' cam đỏ bão hoà (Vision: 'da cam như sáp') -> giảm bão hoà
            bc = next((n for n in gt.nodes if n.type == "BRIGHTCONTRAST"), None) if gt and gt.users == 1 else None
            if bc and bc.outputs[0].links and not any(n.type == "HUE_SAT" for n in gt.nodes):
                age_m = (spec or {}).get("macro", {}).get("age", 0.5)
                hs = gt.nodes.new("ShaderNodeHueSaturation")
                hs.inputs["Saturation"].default_value = 0.97 if age_m < 0.6 else 0.93 if age_m < 0.85 else 0.9
                hs.inputs["Hue"].default_value = 0.503 if age_m >= 0.6 else 0.5  # nhích khỏi cam đỏ về vàng
                dst = [l.to_socket for l in bc.outputs[0].links]
                gt.links.new(bc.outputs[0], hs.inputs["Color"])
                for so in dst: gt.links.new(hs.outputs["Color"], so)
            if "colorMixIn" in g.inputs:  # màu trộn lốm đốm (má/mũi hồng hơn, vùng khác ngả vàng), không phẳng
                tc0 = nt.nodes.new("ShaderNodeTexCoord")
                nz0 = nt.nodes.new("ShaderNodeTexNoise"); nz0.inputs["Scale"].default_value = 14.0; nz0.inputs["Detail"].default_value = 3
                nt.links.new(tc0.outputs["Object"], nz0.inputs["Vector"])
                cr = nt.nodes.new("ShaderNodeValToRGB")
                tan = (spec or {}).get("skin_tone") == "tan"
                cr.color_ramp.elements[0].position = 0.35
                cr.color_ramp.elements[0].color = (0.36, 0.27, 0.20, 1) if tan else (0.50, 0.33, 0.22, 1)
                cr.color_ramp.elements[1].position = 0.7
                cr.color_ramp.elements[1].color = (0.42, 0.29, 0.22, 1) if tan else (0.60, 0.31, 0.25, 1)
                if tan:
                    g.inputs["colorMixInStrength"].default_value = 0.34; g.inputs["Roughness"].default_value = 0.58  # lô 7: rám nắng cam bão hoà như sáp nến -> nâu xám hơn, trộn ít hơn
                nt.links.new(nz0.outputs["Fac"], cr.inputs["Fac"]); nt.links.new(cr.outputs["Color"], g.inputs["colorMixIn"])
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
            # (đã thử lớp phủ bóng giác mạc vòng 5: tròng nâu ngả xanh xám -> bỏ; giữ catchlight bằng đèn)


def link_mouth_keys(body):
    """Răng/lưỡi có shape key cùng tên (jawOpen, viseme_*) nhưng không ai điều khiển: hàm dưới đứng yên khi miệng mở,
    lộ lợi hồng như thè lưỡi (Vision lô 6). Gắn driver kiểu AVERAGE (không biểu thức Python) theo key của thân."""
    bk = body.data.shape_keys.key_blocks if body.data.shape_keys else {}
    n = 0
    for o in bpy.data.objects:
        if o.type != "MESH" or o.parent != body.parent or not o.data.shape_keys:
            continue
        if o.name == body.name or "high-poly" in o.name or "eye" == o.name.split(".")[-1][:3] and "brow" not in o.name \
                and "lash" not in o.name:
            continue  # vòng 7: lông mày, lông mi, tóc cũng có key cùng tên mà chưa ai lái (sợ đọc thành giận, chớp mắt hở mi)
        for k in o.data.shape_keys.key_blocks[1:]:
            if k.name not in bk:
                continue
            k.slider_max = max(k.slider_max, 2.0)
            fc = k.driver_add("value"); dr = fc.driver; dr.type = "AVERAGE"
            v = dr.variables.new(); v.type = "SINGLE_PROP"; v.name = "src"
            v.targets[0].id_type = "KEY"; v.targets[0].id = body.data.shape_keys
            v.targets[0].data_path = f'key_blocks["{k.name}"].value'
            n += 1
    print(f"[mouth] {body.name}: {n} driver răng/lưỡi/mày/mi/tóc theo thân")


def _eval_positions(o):
    """Vị trí đỉnh sau shape key, chưa qua modifier (lưới gốc tỉ lệ người lớn, không khớp rig với trẻ em/người cao)."""
    vis = [m.show_viewport for m in o.modifiers]
    for m in o.modifiers: m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    ev = o.evaluated_get(dg).to_mesh(); P = [o.matrix_world @ v.co for v in ev.vertices]
    o.evaluated_get(dg).to_mesh_clear()
    for m, sv in zip(o.modifiers, vis): m.show_viewport = sv
    return P if len(P) == len(o.data.vertices) else None


def face_morph(aid, body, rig, spec):
    """Vòng 7: tỉ lệ khuôn mặt riêng theo cast_id, vượt biên ±1 của modifier MakeHuman (Vision 6 vòng: 'cùng base mesh,
    mặt như sinh đôi'). Trường dịch chuyển trơn: hàm rộng/hẹp, gò má, mặt dài/ngắn, sống mũi, mày, cằm, sọ.
    Vùng quanh nhãn cầu giữ nguyên (mắt không tách hốc). Cộng cùng độ dịch vào mọi shape key -> vẫn diễn được;
    mày, mi, tóc tấm, răng, lưỡi đi cùng trường."""
    import random
    r = random.Random("face" + aid)
    g = lambda s, lo, hi: max(lo, min(hi, r.gauss(0, s)))
    male = spec["macro"]["gender"] > 0.5
    kid = spec["macro"]["age"] < 0.42
    amp = 0.55 if kid else 1.0
    P = {"jaw": g(0.05, -0.09, 0.09) + (0.02 if male else -0.03), "cheek": g(0.06, -0.08, 0.10),
         "length": g(0.045, -0.07, 0.08), "nose": g(0.45, -0.8, 0.9), "nose_w": g(0.10, -0.15, 0.2),
         "brow": g(0.0022, -0.003, 0.0045) + (0.0012 if male else -0.001), "chin": g(0.0035, -0.006, 0.007),
         "skull": g(0.03, -0.05, 0.05), "mouth_w": g(0.07, -0.12, 0.12)}
    # bỏ hạng 'môi dày/mỏng' (dời dọc vùng môi): lưới khoang miệng phía sau môi bị kéo theo, xuyên qua da môi
    # thành vệt sẫm dưới mũi / mảng hồng khi mở miệng (vòng 7 lô 1, A01)
    a_ = spec["macro"]["age"]; yrs = 25 + (a_ - 0.5) / 0.5 * 65 if a_ > 0.5 else 25
    AG = max(0.0, min(1.0, (yrs - 32) / 38))
    HOL = AG * max(0.0, min(1.0, (0.45 - spec["macro"].get("weight", 0.5)) / 0.2)) * max(0.0, min(1.0, (yrs - 55) / 20))
    P.update(spec.get("face_morph", {})); P.update(json.loads(os.environ.get("HQ_FACE_TEST", "{}")))
    eL = rig.matrix_world @ rig.data.bones["eye.L"].head_local
    eR = rig.matrix_world @ rig.data.bones["eye.R"].head_local
    cx, ez, ey = (eL.x + eR.x) / 2, (eL.z + eR.z) / 2, (eL.y + eR.y) / 2
    neck = rig.matrix_world @ rig.data.bones["neck01"].head_local
    H = max(0.6, (ez - neck.z) / 0.13)  # kích thước đầu tương đối (trẻ em đầu nhỏ)
    sm = lambda a, b, x: 0.0 if x <= a else 1.0 if x >= b else (lambda t: t * t * (3 - 2 * t))((x - a) / (b - a))
    gs = lambda x, s: math.exp(-(x / s) ** 2)

    if os.getenv("HQ_CP08") != "1":
        sm = smoothstep
        amp *= 0.65  # paired MH targets now contribute to the same features
    def disp(p):
        wh = sm(neck.z + 0.03 * H, neck.z + 0.08 * H, p.z)
        if wh <= 0: return None
        de = min((p - eL).length, (p - eR).length)
        we = sm(0.02 * H, 0.04 * H, de)
        dx, rz = p.x - cx, (p.z - ez) / H
        front = sm(ey + 0.03 * H, ey - 0.0, p.y)  # 1 = mặt trước
        d = Vector((0.0, 0.0, 0.0))
        d.x += P["jaw"] * dx * sm(-0.06, -0.11, rz) * sm(0.025 * H, 0.045 * H, abs(dx))  # góc hàm (không phình quanh miệng: A03 'má sưng')
        d.x += P["cheek"] * dx * gs(rz + 0.035, 0.03) * sm(0.025 * H, 0.05 * H, abs(dx))  # gò má
        if rz < -0.04: d.z += P["length"] * (rz + 0.04) * H                           # mặt dài/ngắn (dưới sống mũi)
        nz = gs((rz + 0.035) / 0.03, 1.0) * gs(dx / (0.02 * H), 1.0) * front
        d.y -= P["nose"] * 0.006 * H * nz                                              # sống mũi cao/tẹt
        d.x += P["nose_w"] * dx * gs(rz + 0.058, 0.014) * gs(dx / (0.03 * H), 1.0) * front  # cánh mũi
        d.y -= P["brow"] * gs(rz - 0.022, 0.012) * gs(dx / (0.055 * H), 1.0) * front  # cung mày
        d.y -= P["chin"] * sm(-0.09, -0.13, rz) * gs(dx / (0.03 * H), 1.0) * front    # cằm nhô/lẹm
        d.x += P["skull"] * dx * sm(0.01, 0.06, rz)                                    # sọ rộng/hẹp
        if AG > 0:  # tuổi: rãnh mũi-má sâu, má chảy xệ, hàm bạnh (Vision: '48 tuổi trông 30-35')
            for sg in (1, -1):
                ax_, az_, bx_, bz_ = sg * 0.019, -0.048, sg * 0.031, -0.088
                vx, vz = bx_ - ax_, bz_ - az_
                t_ = max(0.0, min(1.0, ((dx / H - ax_) * vx + (rz - az_) * vz) / (vx * vx + vz * vz)))
                qx, qz = ax_ + vx * t_ - dx / H, az_ + vz * t_ - rz
                dd = math.hypot(qx, qz)
                outer = 1.0 if sg * (dx / H - (ax_ + vx * t_)) > 0 else 0.0
                d.y += AG * 0.0022 * H * gs(dd, 0.005) * front  # vòng 7 lô 6: 0,0035 'khắc sâu thành vết' (C03)
                d.y -= AG * 0.0015 * H * gs(dd - 0.007, 0.006) * outer * front
            d.z -= AG * 0.004 * H * gs(rz + 0.075, 0.035) * sm(0.03 * H, 0.05 * H, abs(dx))
            d.x += AG * 0.022 * dx * sm(-0.08, -0.12, rz) * sm(0.03 * H, 0.05 * H, abs(dx))  # 0,05: 'nửa dưới mặt phình như sưng' (C01)
            if HOL > 0:  # già + gầy: má hóp dưới gò má, gò má nhô (Vision: cụ ông 'mặt tròn, cằm mềm')
                cb = sm(0.028 * H, 0.04 * H, abs(dx)) * (1 - sm(0.055 * H, 0.068 * H, abs(dx)))
                d.y += HOL * 0.006 * H * gs(rz + 0.062, 0.018) * cb
                d.y -= HOL * 0.0025 * H * gs(rz + 0.028, 0.01) * cb
                d.x -= HOL * 0.06 * dx * gs(rz + 0.065, 0.025) * sm(0.03 * H, 0.05 * H, abs(dx))
        mz = rz + 0.077                                                                # quanh khe miệng
        wm = gs(mz, 0.016) * gs(dx / (0.032 * H), 1.0) * front
        d.x += P["mouth_w"] * dx * wm                                                  # miệng rộng/hẹp
        return d * wh * we * amp

    n = 0
    for o in [body] + [o for o in bpy.data.objects if o.type == "MESH" and o.parent == rig and o != body]:
        if "high-poly" in o.name or "low-poly" in o.name: continue  # nhãn cầu: vùng quanh mắt đứng yên
        Pw = _eval_positions(o)
        if Pw is None: continue
        ks = o.data.shape_keys.key_blocks if o.data.shape_keys else None
        inv = o.matrix_world.to_3x3().inverted()
        for i, p in enumerate(Pw):
            d = disp(p)
            if d is None or d.length < 1e-6: continue
            dl = inv @ d
            if ks:
                for k in ks: k.data[i].co += dl
            else:
                o.data.vertices[i].co += dl
            if o == body: n += 1
    body["hq_face_morph"] = json.dumps({k: round(v, 4) for k, v in P.items()})
    print(f"[face] {aid}: {n} đỉnh, " + ", ".join(f"{k}={v:+.3f}" for k, v in P.items()))


def fringe_lift(hob, rig):
    """Vòng 7: tóc bob/mái lệch CC0 (bob01, bob02, braid01, short03) có mái che kín một mắt nên trước đây bị thay bằng
    long01/ponytail01 -> nữ trùng tóc (Vision: A06/A07/A08 như một). Vén mái: đỉnh tóc nằm trong 'cửa sổ mặt'
    (elip quanh mắt-mũi-miệng, phía trước) bị đẩy ra mép elip theo hướng lên/ra ngoài, giữ thứ tự -> mái vén lên trán,
    hai bên ôm má. Cộng vào mọi shape key của tấm tóc."""
    eL = rig.matrix_world @ rig.data.bones["eye.L"].head_local
    eR = rig.matrix_world @ rig.data.bones["eye.R"].head_local
    cx, ez, ey = (eL.x + eR.x) / 2, (eL.z + eR.z) / 2, (eL.y + eR.y) / 2
    H = max(0.6, abs(eL.x - eR.x) / 0.064)
    a, b, zc = 0.060 * H, 0.080 * H, ez - 0.028 * H
    Pw = _eval_positions(hob)
    if Pw is None: return
    ks = hob.data.shape_keys.key_blocks if hob.data.shape_keys else None
    inv = hob.matrix_world.to_3x3().inverted()
    n = 0
    for i, p in enumerate(Pw):
        if p.y > ey + 0.045 * H: continue
        u, w = (p.x - cx) / a, (p.z - zc) / b
        r = math.hypot(u, w)
        if r >= 1.25: continue
        du, dw = u, w + 0.35 * (1.0 - min(1.0, r))  # gần tâm: ưu tiên vén lên
        L = math.hypot(du, dw) or 1.0
        r2 = 1.05 + (r / 1.25) * 0.20
        q = Vector((cx + du / L * r2 * a, p.y + 0.004 * (1.25 - r), zc + dw / L * r2 * b))
        d = inv @ (q - p)
        if ks:
            for k in ks: k.data[i].co += d
        else:
            hob.data.vertices[i].co += d
        n += 1
    print(f"[fringe] {hob.name}: vén {n} đỉnh mái khỏi mặt")


def build_morph(aid, body, rig, spec):
    """Vòng 7: dáng người đọc được dưới áo rộng (Vision 6 vòng: 'heavy/stocky/athletic trông như nhau'). Từ macro
    cân nặng/cơ bắp: bụng nhô + eo, hông, bắp tay, cổ dày (béo); vai rộng, bắp tay, cổ (cơ); thân/tay/cổ thon (gầy).
    Dịch chuyển trên lưới đã áp shape key, cộng vào mọi key; áo may sau từ thân nên ôm theo."""
    m = spec["macro"]; age = m["age"]
    fat = max(0.0, (m.get("weight", 0.5) - 0.55) / 0.45)
    bulk = max(0.0, (m.get("muscle", 0.5) - 0.6) / 0.4)
    thin = max(0.0, (0.42 - m.get("weight", 0.5)) / 0.2)
    if age < 0.42: fat, bulk, thin = fat * 0.5, bulk * 0.3, thin * 0.6
    if m["gender"] < 0.5: bulk *= 0.6  # nữ dáng khỏe: vai rộng vừa phải
    fat, bulk, thin = min(1.0, fat), min(1.0, bulk), min(1.0, thin)
    bm = spec.get("build_morph", {}); fat = bm.get("fat", fat); bulk = bm.get("bulk", bulk); thin = bm.get("thin", thin)
    if fat + bulk + thin < 0.05: return
    male = m["gender"] >= 0.5
    # nam gầy: thon eo/bụng nhưng giữ vai (Vision lô 3: A12 thon cả vai -> đọc thành nữ)
    thin_prof = (lambda rz: gs(rz - 0.3, 0.22)) if male else (lambda rz: gs(rz - 0.45, 0.5))
    B = lambda n: rig.matrix_world @ rig.data.bones[n].head_local
    hip, neck, head, sp3 = B("upperleg01.L").z, B("neck01"), B("head"), B("spine03")
    cx = (B("upperleg01.L").x + B("upperleg01.R").x) / 2
    sy = sp3.y
    T = neck.z - hip  # chiều dài thân
    Pw = _eval_positions(body)
    if Pw is None: return
    gi = {g.index: g.name for g in body.vertex_groups}
    gs = lambda x, s: math.exp(-(x / s) ** 2)
    arms = {}
    for side in ("L", "R"):
        arms[side] = (B(f"upperarm01.{side}"), B(f"lowerarm01.{side}"), B(f"wrist.{side}"))

    def seg_push(p, a, b, k):
        ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
        c = a + ab * t; r = p - c
        return r * k * math.sin(math.pi * min(1.0, max(0.0, t * 0.9 + 0.1)))

    kb = body.data.shape_keys.key_blocks
    n = 0
    for i, p in enumerate(Pw):
        v = body.data.vertices[i]
        wa = wl = wn = 0.0
        for g in v.groups:
            nm = gi.get(g.group, "")
            if nm.startswith(("upperarm", "lowerarm", "shoulder")): wa += g.weight
            elif nm.startswith("neck"): wn += g.weight
        d = Vector((0.0, 0.0, 0.0))
        dx = p.x - cx; rz = (p.z - hip) / T  # 0 = hông, 1 = gốc cổ
        if wa > 0.4:  # cánh tay: dày/thon quanh trục xương
            side = "L" if p.x > cx else "R"
            ua, la, wr = arms[side]
            k = 0.16 * fat + 0.12 * bulk - 0.10 * thin
            d += seg_push(p, ua, la, k) + seg_push(p, la, wr, k * 0.55)
        elif -0.25 < rz < 1.02 and abs(dx) < 0.26:
            # thân: eo/hông rộng, bụng nhô, vai rộng
            d.x += dx * (0.13 * fat * gs(rz - 0.32, 0.32) + 0.06 * fat * gs(rz + 0.05, 0.18)
                         + 0.09 * bulk * gs(rz - 0.9, 0.16) - 0.08 * thin * thin_prof(rz))
            if p.y < sy + 0.02:  # bụng (mặt trước)
                d.y -= (0.075 * fat * gs(rz - 0.28, 0.2) + 0.02 * bulk * gs(rz - 0.75, 0.12)) * gs(dx / 0.15, 1.0)
            else:  # lưng: hơi dày khi béo
                d.y += 0.02 * fat * gs(rz - 0.5, 0.3) * gs(dx / 0.15, 1.0)
        if wn > 0.3 and p.z < head.z:  # chỉ cổ: thử 1 lấn lên hàm -> da môi co vào, lợi răng xuyên da (A01 vòng 7)
            c = Vector((cx, neck.y, p.z)); r = p - c; r.z = 0
            fade = max(0.0, min(1.0, (head.z - p.z) / 0.03))
            d += r * (0.14 * fat + 0.12 * bulk - 0.08 * thin) * min(1.0, wn) * fade
        if d.length < 1e-6: continue
        for k in kb: k.data[i].co += d
        n += 1
    print(f"[build] {aid}: béo {fat:.2f} cơ {bulk:.2f} gầy {thin:.2f}, {n} đỉnh")


def hair_veil(hob, rig, amount=1.0):
    """Vòng 7: ma 'tóc dài phủ mặt' (D02; Vision: hồ sơ ghi phủ mặt mà tóc gọn sau tai). Ngược fringe_lift: hai rèm tóc
    hai bên khép vào giữa trước mặt, rủ dài xuống ngực; để hở một khe dọc giữa mặt."""
    eL = rig.matrix_world @ rig.data.bones["eye.L"].head_local
    eR = rig.matrix_world @ rig.data.bones["eye.R"].head_local
    cx, ez, ey = (eL.x + eR.x) / 2, (eL.z + eR.z) / 2, (eL.y + eR.y) / 2
    Pw = _eval_positions(hob)
    if Pw is None: return
    # thử 1–2: dời chính tấm tóc -> hai bên đầu hói lộ má/tai. Làm bản sao làm 'rèm', tấm gốc giữ nguyên.
    veil = hob.copy(); veil.data = hob.data.copy(); veil.name = hob.name + "_veil"
    for c in hob.users_collection: c.objects.link(veil)
    hob = veil
    vg = veil.vertex_groups.new(name="veil")
    ks = hob.data.shape_keys.key_blocks if hob.data.shape_keys else None
    inv = hob.matrix_world.to_3x3().inverted()
    n = 0
    for i, p in enumerate(Pw):
        dx = p.x - cx
        if p.y > ey + 0.11 or abs(dx) < 0.012 or p.z > ez + 0.06: continue
        wz = max(0.0, min(1.0, (ez + 0.06 - p.z) / 0.05))       # dưới trán
        wy = max(0.0, min(1.0, (ey + 0.11 - p.y) / 0.09)) ** 0.7  # phía trước tai, chuyển dần (thử 1: rách lộ má)
        w = wz * wy * amount
        tx = math.copysign(0.016 + 0.25 * max(0.0, abs(dx) - 0.016), dx)  # khép vào giữa, chừa khe
        q = Vector((cx + dx + (tx - dx) * w, p.y - 0.03 * w - 0.004, p.z - 0.04 * w * max(0.0, min(1.0, (ez - p.z + 0.06) / 0.1))))
        d = inv @ (q - p)
        if ks:
            for k in ks: k.data[i].co += d
        else:
            hob.data.vertices[i].co += d
        if w > 0.15: vg.add([i], 1.0, "REPLACE")
        n += 1
    mk = veil.modifiers.new("chi_rem", "MASK"); mk.vertex_group = "veil"
    veil.modifiers.move(len(veil.modifiers) - 1, 0)  # mặt nạ trước Armature
    print(f"[veil] {hob.name}: {n} đỉnh tóc phủ mặt")


def warp_head(body, rig, amount=1.0):
    """Thực thể biến dạng (lô 10: modifier MakeHuman quá nhẹ, mặt/thân vẫn bình thường): biến dạng thẳng trên lưới,
    cộng cùng độ dịch vào mọi shape key -> vẫn diễn được. Nửa mặt trái xệ xuống, sọ lệch nghiêng, hàm kéo dài lệch."""
    kb = body.data.shape_keys.key_blocks
    eye = rig.matrix_world @ rig.data.bones["eye.L"].head_local
    eyer = rig.matrix_world @ rig.data.bones["eye.R"].head_local
    cx = (eye.x + eyer.x) / 2; ez = eye.z
    neck = rig.matrix_world @ rig.data.bones["neck01"].head_local
    # vùng tính trên lưới đã áp shape key (lưới gốc tỉ lệ khác rig -> thử 1 không đỉnh nào lọt vùng)
    vis = [m.show_viewport for m in body.modifiers]
    for m in body.modifiers: m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    ev = body.evaluated_get(dg).to_mesh(); P = [v.co.copy() for v in ev.vertices]
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in zip(body.modifiers, vis): m.show_viewport = sv
    def disp(p):
        if p.z < neck.z + 0.05: return None
        w = min(1.0, (p.z - neck.z - 0.05) / 0.08)
        side = max(0.0, min(1.0, (p.x - cx) / 0.06 + 0.5))  # 1 = một bên mặt
        d = Vector((0.0, 0.0, 0.0))
        rz = p.z - ez
        d.z -= 0.022 * side * math.exp(-(rz / 0.07) ** 2)                 # nửa mặt xệ
        d.x += 0.018 * (rz / 0.12)                                          # sọ nghiêng lệch
        if rz < -0.04: d.z -= 0.03 * min(1.0, (-0.04 - rz) / 0.06) * (0.6 + 0.8 * side)  # hàm kéo dài lệch
        d.y += 0.006 * math.sin(p.x * 70 + p.z * 45)                        # mặt gợn lồi lõm
        return d * w * amount
    n = 0
    for i, p in enumerate(P):
        d = disp(p)
        if d is None: continue
        for k in kb:
            k.data[i].co += d
        n += 1
    # mắt, mày, mi, răng, lưỡi đi cùng trường biến dạng (thử 1: nhãn cầu tách khỏi hốc mắt, mày lơ lửng)
    for o in bpy.data.objects:
        if o.type != "MESH" or o.parent != rig or o == body: continue
        if not any(t in o.name.lower() for t in ("eye", "brow", "lash", "teeth", "tongue", "high-poly", "low-poly")): continue
        ks = o.data.shape_keys.key_blocks if o.data.shape_keys else None
        for i, v in enumerate(o.data.vertices):
            d = disp(o.matrix_world @ (ks[0].data[i].co if ks else v.co))
            if d is None: continue
            if ks:
                for k in ks: k.data[i].co += d
            else:
                v.co += d
    print(f"[warp] {body.name}: biến dạng {n} đỉnh đầu")


def faceless_smooth(body, rig, iters=70):
    """Ma không mặt (lô 9: vẫn thấy mũi, miệng, mí như mặt nạ thạch cao; biểu cảm sợ làm méo hình):
    làm mượt mạnh vùng mặt trước trên lưới đã áp shape key, cộng cùng độ dịch vào mọi key, rồi tắt key biểu cảm."""
    kb = body.data.shape_keys.key_blocks
    eye = rig.matrix_world @ rig.data.bones["eye.L"].head_local
    eyer = rig.matrix_world @ rig.data.bones["eye.R"].head_local
    cx, ey = (eye.x + eyer.x) / 2, (eye.y + eyer.y) / 2
    vis = [m.show_viewport for m in body.modifiers]
    for m in body.modifiers: m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    ev = body.evaluated_get(dg).to_mesh(); P = [v.co.copy() for v in ev.vertices]
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in zip(body.modifiers, vis): m.show_viewport = sv
    if len(P) != len(body.data.vertices):
        print("[faceless] lệch số đỉnh, bỏ qua"); return
    def wgt(p):
        if p.y > ey + 0.012: return 0.0
        dz = p.z - (eye.z - 0.035)
        r = ((p.x - cx) / 0.066) ** 2 + (dz / 0.085) ** 2
        return max(0.0, min(1.0, (1.0 - r) * 3.0))
    W = [wgt(p) for p in P]
    idx = [i for i, w in enumerate(W) if w > 0]
    nb = {i: set() for i in idx}
    for e in body.data.edges:
        a, b = e.vertices
        if a in nb: nb[a].add(b)
        if b in nb: nb[b].add(a)
    Q = [p.copy() for p in P]
    for _ in range(iters):
        new = {}
        for i in idx:
            if nb[i]:
                avg = sum((Q[j] for j in nb[i]), Vector()) / len(nb[i])
                new[i] = Q[i].lerp(avg, 0.6 * W[i])
        for i, q in new.items(): Q[i] = q
    # tắt key biểu cảm TRƯỚC, đo lại lưới (không còn mí nhắm/môi khép), rồi cộng độ dịch tới hình đã làm mượt:
    # thử 1 tắt key sau khi cộng -> mí và môi mở lại thành hốc đỏ
    n = 0
    for k in kb:
        if k.name[:1].islower() and "-" not in k.name:
            k.mute = True; n += 1
    for m in body.modifiers: m.show_viewport = False
    dg.update(); ev = body.evaluated_get(dg).to_mesh(); P0 = [v.co.copy() for v in ev.vertices]
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in zip(body.modifiers, vis): m.show_viewport = sv
    for k in kb:
        for i in idx:
            k.data[i].co += Q[i] - P0[i]
    for o in bpy.data.objects:  # không mặt: không răng, lưỡi
        if o.parent == rig and o.type == "MESH" and any(t in o.name.lower() for t in ("teeth", "tongue")):
            o.hide_render = True; o.hide_viewport = True
    print(f"[faceless] {body.name}: làm phẳng {len(idx)} đỉnh mặt, tắt {n} key biểu cảm")


def add_khan_van(aid, rig, dark=False):
    """Khăn vấn (khăn xếp quấn quanh đầu kiểu cô dâu xưa): vòng xuyến dẹt, vân xoắn chéo, gắn xương đầu."""
    hb = rig.data.bones["head"]
    top = rig.matrix_world @ hb.tail_local
    eye = rig.matrix_world @ rig.data.bones["eye.L"].head_local
    # ôm sát đầu ngang chân tóc trán (thử 1: đặt cao + to -> vòng hào quang lơ lửng)
    zc = eye.z + (top.z - eye.z) * (0.45 if dark else 0.47)  # vòng 7: 0,52 vẫn 'trôi nổi'
    bpy.ops.mesh.primitive_torus_add(major_radius=0.078 if dark else 0.07, minor_radius=0.026 if dark else 0.024,
                                     major_segments=64, minor_segments=16,
                                     location=(top.x, top.y + 0.022, zc), rotation=(math.radians(-20), 0, 0))
    k = bpy.context.object; k.name = f"{aid}.khan_van"; k.scale = (1.0, 1.2, 1.3)  # dải vải dày ôm đầu, không phải vành dẹt
    mat = bpy.data.materials.new(f"{aid}_khan_van"); mat.use_nodes = True; nt = mat.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.75 if dark else 0.45
    if "Sheen Weight" in b.inputs: b.inputs["Sheen Weight"].default_value = 0.0 if dark else 0.4  # lĩnh đen: hết ánh bạc
    tc = nt.nodes.new("ShaderNodeTexCoord"); wv = nt.nodes.new("ShaderNodeTexWave"); wv.wave_type = "BANDS"
    wv.bands_direction = "DIAGONAL"; wv.inputs["Scale"].default_value = 9.0; wv.inputs["Distortion"].default_value = 1.5
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    c0, c1 = ((0.012, 0.011, 0.012, 1), (0.05, 0.045, 0.045, 1)) if dark else ((0.25, 0.02, 0.03, 1), (0.55, 0.08, 0.07, 1))
    ramp.color_ramp.elements[0].color = c0; ramp.color_ramp.elements[1].color = c1  # khăn xếp quan: lĩnh đen
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.4
    nt.links.new(wv.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    k.data.materials.append(mat)
    # vòng 7: Vision 'mấn vỡ ô vuông' = mặt phẳng lộ cạnh -> tô mịn + chia lưới (thử co ôm sọ bằng Shrinkwrap: thành mũ chỏm, bỏ)
    for pl in k.data.polygons: pl.use_smooth = True
    sd = k.modifiers.new("min", "SUBSURF"); sd.levels = 1; sd.render_levels = 2
    k.parent = rig; k.parent_type = "BONE"; k.parent_bone = "head"
    k.matrix_parent_inverse = (rig.matrix_world @ rig.pose.bones["head"].matrix @ Matrix.Translation((0, hb.length, 0))).inverted()
    print(f"[hat] {aid}: khăn vấn")
    return k


def add_hat(aid, rig, kind):
    """Nón lá: chóp nón dựng thủ tục (lá cọ đan = vân sọc + bump), gắn xương đầu."""
    if kind in ("khan_van", "khan_xep"):
        return add_khan_van(aid, rig, dark=kind == "khan_xep")
    if kind != "non_la":
        return None
    hb = rig.data.bones["head"]
    top = rig.matrix_world @ hb.tail_local
    # nâng nón cho mặt trong chóp nón phủ trên tóc (tấm tóc + sợi): không để sợi tóc xuyên qua đỉnh nón (B02 vòng 5)
    cx, cy, cz0, R, D = top.x, top.y + 0.01, top.z - 0.005, 0.21, 0.15  # vành trên lông mày (lô 6: vành che mắt); lô 7: nón quá to
    lift = 0.0
    for o in bpy.data.objects:
        if not (o.name.startswith(aid + ".") and o.type == "CURVES"):
            continue
        for q in (o.matrix_world @ a.vector for a in o.data.attributes["position"].data):
            r = ((q.x - cx) ** 2 + (q.y - cy) ** 2) ** 0.5
            if r < R * 0.8 and q.z > cz0 - D / 2:
                lift = max(lift, q.z - (cz0 - D / 2 + D * (1 - r / R)) + 0.008)
    lift = min(lift, 0.03)  # lô 7: nâng nhiều trông như đặt hờ trên đầu
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=R, radius2=0.004, depth=D, location=(cx, cy, cz0 + lift))
    print(f"[hat] {aid}: nón lá nâng {lift * 100:.1f} cm cho tóc")
    hat = bpy.context.object; hat.name = f"{aid}.non_la"
    sol = hat.modifiers.new("solid", "SOLIDIFY"); sol.thickness = 0.003
    mat = bpy.data.materials.new(f"{aid}_non_la"); mat.use_nodes = True; nt = mat.node_tree
    b = nt.nodes["Principled BSDF"]; b.inputs["Roughness"].default_value = 0.7
    tc = nt.nodes.new("ShaderNodeTexCoord"); wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "RINGS"; wv.inputs["Scale"].default_value = 60.0; wv.inputs["Distortion"].default_value = 0.6
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.42, 0.33, 0.17, 1); ramp.color_ramp.elements[1].color = (0.68, 0.58, 0.36, 1)
    nt.links.new(wv.outputs["Fac"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.3
    nt.links.new(wv.outputs["Fac"], bump.inputs["Height"]); nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])
    hat.data.materials.append(mat)
    hat.parent = rig; hat.parent_type = "BONE"; hat.parent_bone = "head"
    hat.matrix_parent_inverse = (rig.matrix_world @ rig.pose.bones["head"].matrix @ Matrix.Translation((0, hb.length, 0))).inverted()  # gồm cả hướng xương: xương đầu nghiêng làm nón dựng đứng
    return hat


def add_horns(aid, rig):
    """Sừng cho quỷ dân gian HƯ CẤU (không mô phỏng tượng/thần linh có thật)."""
    hb = rig.data.bones["head"]
    top = rig.matrix_world @ hb.tail_local
    mat = bpy.data.materials.new(f"{aid}_horn"); mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.06, 0.05, 0.04, 1)
    b.inputs["Roughness"].default_value = 0.45
    out = []
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.022, radius2=0.002, depth=0.13,
                                        location=(top.x + sx * 0.055, top.y - 0.02, top.z - 0.01),
                                        rotation=(math.radians(-20), math.radians(sx * 25), 0))
        h = bpy.context.object; h.name = f"{aid}.horn{sx}"; h.data.materials.append(mat)
        h.parent = rig; h.parent_type = "BONE"; h.parent_bone = "head"
        h.matrix_parent_inverse = (rig.matrix_world @ rig.pose.bones["head"].matrix @ Matrix.Translation((0, hb.length, 0))).inverted()  # gồm cả hướng xương: xương đầu nghiêng làm nón dựng đứng
        out.append(h)
    return out


def _tint_material(mat, rgb=None, alpha=None, emit=None, black=False):
    if mat is None or mat.node_tree is None:
        return
    nt = mat.node_tree
    outn = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
    if outn is None or not outn.inputs["Surface"].is_linked:
        return
    src = outn.inputs["Surface"].links[0].from_socket
    if black:  # bóng đen: hấp thụ gần hết, viền mờ nhẹ
        bs = nt.nodes.new("ShaderNodeEmission"); bs.inputs["Color"].default_value = (0.0007, 0.0009, 0.0015, 1)
        alpha = 0.65
        src = bs.outputs[0]
    if rgb is not None:  # nhân màu: đưa qua emission-free mix bằng Mix Shader với diffuse màu đích
        dif = nt.nodes.new("ShaderNodeBsdfPrincipled"); dif.inputs["Base Color"].default_value = (*rgb, 1)
        dif.inputs["Roughness"].default_value = 0.6
        mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs["Fac"].default_value = 0.55
        nt.links.new(src, mx.inputs[1]); nt.links.new(dif.outputs[0], mx.inputs[2]); src = mx.outputs[0]
    if emit is not None:
        em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*emit[:3], 1)
        em.inputs["Strength"].default_value = emit[3]
        ad = nt.nodes.new("ShaderNodeAddShader"); nt.links.new(src, ad.inputs[0]); nt.links.new(em.outputs[0], ad.inputs[1])
        src = ad.outputs[0]
    if alpha is not None:
        # trong suốt theo VIỀN (Fresnel/facing): giữa mặt gần đặc (không lộ khoang miệng của lưới MakeHuman),
        # viền người mờ như bóng ma. fac = 1 - alpha_edge * facing^1.6 (0 = trong suốt, 1 = đặc)
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
        pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; pw.inputs[1].default_value = 1.6
        nt.links.new(lw.outputs["Facing"], pw.inputs[0])
        mu = nt.nodes.new("ShaderNodeMath"); mu.operation = "MULTIPLY"; mu.inputs[1].default_value = min(1.0, alpha * 3.5)
        nt.links.new(pw.outputs[0], mu.inputs[0])
        inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        inv.use_clamp = True; nt.links.new(mu.outputs[0], inv.inputs[1])
        mx = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(inv.outputs[0], mx.inputs["Fac"])
        nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(src, mx.inputs[2]); src = mx.outputs[0]
        if hasattr(mat, "surface_render_method"):
            mat.surface_render_method = "BLENDED"
    nt.links.new(src, outn.inputs["Surface"])


def apply_fx(aid, rig, body, spec):
    """Hiệu ứng nhân vật siêu nhiên nướng vào vật liệu/hình (thấy được ở mọi renderer đọc .blend)."""
    fx = spec.get("fx") or {}
    if not fx:
        return
    objs = [o for o in bpy.data.objects if o.name.startswith(aid + ".") and o.type == "MESH"]
    kb = body.data.shape_keys.key_blocks if body.data.shape_keys else {}
    if fx.get("faceless"):  # ma không mặt: nhắm kín mắt, giấu mày/mi, môi khép phẳng
        for o in objs:
            if any(t in o.name.lower() for t in ("eyebrow", "eyelash", "high-poly", "low-poly")):
                o.hide_render = True; o.hide_viewport = True
        for k in ("eyeBlinkLeft", "eyeBlinkRight", "mouthClose", "mouthPressLeft", "mouthPressRight"):
            if k in kb:
                kb[k].value = 1.0; kb[k].slider_max = max(kb[k].slider_max, 1.0)
        faceless_smooth(body, rig)
    if fx.get("warp"):
        warp_head(body, rig, fx["warp"])
    for k, v in (fx.get("bake_keys") or {}).items():  # nét mặt nướng sẵn (người bị nhập: lệch, bất thường)
        if k in kb:
            kb[k].value = v
    if fx.get("eye") == "white":
        spec_hsv = [0.5, 0.0, 1.6]
        eye_tone(dict(spec, eye_hsv=spec_hsv))
    elif fx.get("eye") == "black":
        eye_tone(dict(spec, eye_hsv=[0.5, 0.0, 0.03]))
    if fx.get("horns"):
        add_horns(aid, rig)
        objs = [o for o in bpy.data.objects if o.name.startswith(aid + ".") and o.type == "MESH"]
    # ma trong suốt: trước đây ẩn răng/lưỡi -> há miệng thành mảng tím xám phẳng (Vision lô 8: D01/D03/D04).
    # Alpha chỉ mạnh ở viền (Fresnel), chính diện gần đặc: giữ răng/lưỡi, vật liệu nhận nửa alpha như vải.
    seen = set()
    for o in objs:
        for sl in o.material_slots:
            m = sl.material
            if not m or m.name in seen:
                continue
            seen.add(m.name)
            is_skin = o == body
            a = fx.get("alpha")
            if a and not is_skin and "hair" not in m.name.lower() and not any(t in o.name for t in ("high-poly", "eyebrow", "eyelash")):
                a = round(a * 0.5, 3)  # vải đặc hơn da: không lộ chân/thân bên trong áo
            _tint_material(m, rgb=fx.get("skin_tint") if is_skin else fx.get("cloth_tint"),
                           alpha=a, emit=fx.get("emit"), black=fx.get("shadow", False))
    if fx.get("wet"):  # chết đuối: mọi bề mặt ướt — nhám thấp, vải sẫm lại, tóc sợi bóng bết
        for o in [o for o in bpy.data.objects if o.name.startswith(aid + ".") and o.type in ("MESH", "CURVES")]:
            for sl in o.material_slots:
                m = sl.material
                if not m or not m.use_nodes: continue
                for n in m.node_tree.nodes:
                    if n.type == "BSDF_PRINCIPLED":
                        n.inputs["Roughness"].default_value = 0.12 if o != body else 0.22
                        bc = n.inputs["Base Color"]
                        if not bc.is_linked and o != body:
                            bc.default_value = tuple(c * 0.65 for c in bc.default_value[:3]) + (1,)
                    elif n.type == "BSDF_HAIR_PRINCIPLED":
                        n.inputs["Roughness"].default_value = 0.22
                    elif n.type == "GROUP" and "Roughness" in n.inputs:
                        n.inputs["Roughness"].default_value = 0.25
    rig["hq_fx"] = json.dumps(fx)
    print(f"[fx] {aid}: {fx}")


def add_stubble(body, rig, strength=0.5):
    """Râu lún phún (nam trưởng thành): thuộc tính màu đỉnh 'hq_stubble' vùng cằm/mép/má dưới/tóc mai + chấm voronoi,
    trộn shader tối xanh xám lên da. Không dùng tài sản ngoài."""
    groups = {g.index: g.name for g in body.vertex_groups}
    mw = body.matrix_world
    eye = (rig.matrix_world @ rig.data.bones["eye.L"].head_local + rig.matrix_world @ rig.data.bones["eye.R"].head_local) / 2
    hv = []
    # vị trí sau shape key (macro tuổi/giới làm mặt dịch xuống so với lưới gốc): tắt modifier để giữ chỉ số đỉnh
    state = [(m, m.show_viewport) for m in body.modifiers]
    for m, _ in state:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get(); em = body.evaluated_get(dg).to_mesh()
    pos = [mw @ v.co for v in em.vertices]
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in state:
        m.show_viewport = sv
    for v in body.data.vertices:
        w = sum(g.weight for g in v.groups if groups.get(g.group, "").startswith(("head", "jaw")))
        if w > 0.5:
            hv.append((v.index, pos[v.index]))
    if not hv:
        return
    d = max(0.07, max(p.z for _, p in hv) - eye.z)  # mắt ở giữa đầu: mắt→đỉnh ≈ mắt→cằm
    body["hq_face_frame"] = [eye.x, eye.y, eye.z, d]  # facial_hair.py dùng cùng hệ mốc (vòng 5)
    attr = body.data.color_attributes.new("hq_stubble", "FLOAT_COLOR", "POINT")
    vals = [0.0] * len(body.data.vertices)
    for i, p in hv:
        rz = (eye.z - p.z) / d  # 0 ở mắt, 1 ở cằm
        ax = abs(p.x)
        if p.y > eye.y + 0.06:  # sau tai
            continue
        k = 0.0
        if 0.42 < rz < 1.25:
            k = min(1.0, (rz - 0.42) / 0.1)
            if rz > 1.08:
                k *= max(0.0, 1 - (rz - 1.08) / 0.17)
            lip = ax < 0.026 and 0.6 < rz < 0.86 and p.y < eye.y - 0.06  # môi
            if lip:
                k = 0.0
            if ax > 0.065 and rz < 0.75:
                k *= 0.5
        vals[i] = k
    # làm mềm mép (trung bình láng giềng) để không thành mảng loang
    nb = [[] for _ in body.data.vertices]
    for e in body.data.edges:
        a, b = e.vertices; nb[a].append(b); nb[b].append(a)
    hidx = [i for i, _ in hv]
    for _ in range(3):
        vals = vals[:]
        new = {i: (vals[i] * 2 + sum(vals[j] for j in nb[i])) / (2 + len(nb[i])) for i in hidx if nb[i]}
        for i, v in new.items():
            vals[i] = v
    attr.data.foreach_set("color", [c for k in vals for c in (k, k, k, 1.0)])
    if strength <= 0:  # chỉ cần mốc mặt + vùng (tóc tơ chân tóc), không phủ shader chân râu
        return
    for slot in body.material_slots:
        mat = slot.material
        if not mat or not mat.node_tree:
            continue
        nt = mat.node_tree
        out = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not out or not out.inputs["Surface"].is_linked:
            continue
        src = out.inputs["Surface"].links[0].from_socket
        ca = nt.nodes.new("ShaderNodeAttribute"); ca.attribute_name = "hq_stubble"; ca.attribute_type = "GEOMETRY"
        tc = nt.nodes.new("ShaderNodeTexCoord")
        vo = nt.nodes.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 2600.0
        nt.links.new(tc.outputs["Object"], vo.inputs["Vector"])
        dots = nt.nodes.new("ShaderNodeMapRange"); dots.inputs["From Min"].default_value = 0.42; dots.inputs["From Max"].default_value = 0.12
        nt.links.new(vo.outputs["Distance"], dots.inputs["Value"])
        fac = nt.nodes.new("ShaderNodeMath"); fac.operation = "MULTIPLY"; fac.use_clamp = True
        nt.links.new(ca.outputs["Fac"], fac.inputs[0]); fac.inputs[1].default_value = strength
        col = nt.nodes.new("ShaderNodeMix"); col.data_type = "RGBA"
        nt.links.new(dots.outputs["Result"], col.inputs["Factor"])
        col.inputs[6].default_value = (0.13, 0.115, 0.11, 1)   # nền: da sạm xanh chân râu
        col.inputs[7].default_value = (0.025, 0.025, 0.028, 1)  # chấm râu
        dk = nt.nodes.new("ShaderNodeBsdfDiffuse"); nt.links.new(col.outputs[2], dk.inputs["Color"])
        mx = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fac.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1]); nt.links.new(dk.outputs[0], mx.inputs[2])
        nt.links.new(mx.outputs[0], out.inputs["Surface"])
        break


def darken_socks(spec):
    """Giày CC0 có tất liền lưới (dải texture góc phải trên): gán vật liệu vải sẫm cho các mặt thuộc vùng UV tất."""
    sh = spec.get("shoes")
    if not sh:
        return
    for o in bpy.data.objects:
        if o.type != "MESH" or not o.name.endswith("." + sh) or not o.data.uv_layers:
            continue
        uv = o.data.uv_layers.active.data
        tex_name = ""
        for slot in o.material_slots:
            for n in (slot.material.node_tree.nodes if slot.material and slot.material.node_tree else []):
                if n.type == "TEX_IMAGE" and n.image and "diffuse" in n.image.name:
                    tex_name = n.image.name
        A = None
        if tex_name:
            img = bpy.data.images[tex_name]; w, h = img.size
            import numpy as _np
            px = _np.empty(w * h * 4, dtype=_np.float32); img.pixels.foreach_get(px); A = px.reshape(h, w, 4)
        socks = []
        for poly in o.data.polygons:
            us = [uv[li].uv for li in poly.loop_indices]
            u = sum(x.x for x in us) / len(us); v = sum(x.y for x in us) / len(us)
            if A is not None:
                c = A[int((v % 1) * (A.shape[0] - 1)), int((u % 1) * (A.shape[1] - 1))]
                lum = 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
                if lum > 0.35:  # tất sáng; da giày tối
                    socks.append(poly)
        if not socks:
            continue
        o.data.materials.append(fabric_material(o.name + "_socks", (0.03, 0.028, 0.026)))
        idx = len(o.data.materials) - 1
        for poly in socks:
            poly.material_index = idx
        print(f"[mh_actor] tất sẫm: {len(socks)} mặt trên {o.name}")


def build(aid, spec):
    t0 = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    work = ASSETS / "actors"; work.mkdir(parents=True, exist_ok=True)
    mhm = work / f"{aid}.mhm"; mhm.write_text(make_mhm(aid, spec))
    s = HumanService.get_default_deserialization_settings()
    s["clothes_deep_search"] = False; s["bodypart_deep_search"] = True; s["subdiv_levels"] = 1
    body = HumanService.deserialize_from_mhm(str(mhm), s)
    # The shoe mask hides the feet. Body bounds alone overestimated height corrections.
    # Fit the assembled rig once, retaining natural proportions and all attachment offsets.
    FaceService.load_targets(body, load_microsoft_visemes=False, load_meta_visemes=True, load_arkit_faceunits=True)
    FaceService.interpolate_targets(body)
    link_mouth_keys(body)
    rig = body.parent
    if os.environ.get("HQ_FACE_MORPH", "1") != "0":
        face_morph(aid, body, rig, spec)
    if os.environ.get("HQ_BUILD_MORPH", "1") != "0":
        build_morph(aid, body, rig, spec)
    if (spec.get("fx") or {}).get("hair_veil") and spec.get("hair"):
        hob = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("." + spec["hair"])), None)
        if hob: hair_veil(hob, rig, spec["fx"]["hair_veil"])
    elif spec.get("hair") in ("bob01", "bob02", "braid01", "short03"):
        hob = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("." + spec["hair"])), None)
        if hob: fringe_lift(hob, rig)
    for o in bpy.data.objects:
        if spec.get("hair") and o.name.endswith("." + spec["hair"]) and spec.get("hair_tint"):
            tint_hair(o, spec["hair_tint"])
        # lông mày bạc theo tóc (lô 7: tóc/râu bạc mà mày đen kẻ chì)
        if o.type == "MESH" and "eyebrow" in o.name.lower() and spec.get("hair_tint") and spec["hair_tint"][0] > 0.18:
            grey_brows(o, spec["hair_tint"])
    if spec.get("hair") and os.environ.get("HQ_STRANDS", "1") != "0" and not spec.get("no_strands"):
        from hair_strands import add_strands  # tóc sợi Curves mọc theo tấm tóc CC0
        hob = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("." + spec["hair"])), None)
        add_strands(hob, rig, spec.get("hair_tint", [0.035, 0.028, 0.024]), seed=sum(map(ord, aid)))
    skin_detail(body, spec)
    if spec["macro"]["age"] > 0.3:  # răng người lớn: MakeHuman thu nhỏ răng theo tuổi trẻ -> phóng 8% quanh tâm (vòng 5: 12% vẫn 'răng trẻ em')
        # lưỡi phóng cùng tâm răng: nếu không, hàm dưới (key jawOpen của răng cũng x1.08) hạ sâu hơn lưỡi
        # -> lưỡi nhô trên hàm răng dưới như thè lưỡi khi nói "a" (Vision lô 6: C02/C03/C04)
        tee = next((o for o in bpy.data.objects if o.type == "MESH" and "teeth" in o.name.lower()), None)
        c = sum((v.co for v in tee.data.vertices), Vector()) / max(1, len(tee.data.vertices)) if tee else None
        for o in bpy.data.objects:
            if c is not None and o.type == "MESH" and ("teeth" in o.name.lower() or "tongue" in o.name.lower()):
                # giữ nguyên độ dịch của shape key (jawOpen, viseme): phóng cả độ dịch làm hàm dưới hạ quá sâu,
                # lợi/răng dưới đâm xuyên da cằm khi nói "a" (thử C03 sau khi gắn driver)
                vs = o.data.vertices
                old = [v.co.copy() for v in vs]
                for v in vs: v.co = c + (v.co - c) * 1.08
                for kb in (o.data.shape_keys.key_blocks if o.data.shape_keys else []):
                    for i, d in enumerate(kb.data): d.co = c + (old[i] - c) * 1.08 + (d.co - old[i])
    if os.environ.get("HQ_EYE_TONE", "1") != "0":
        eye_tone(spec)
    clothes = make_outfit(aid, rig, body, dict(spec.get("outfit", {}), _male=spec["macro"]["gender"] > 0.5)) \
        if not spec.get("mh_clothes") else []
    apply_fx(aid, rig, body, spec)
    if spec.get("hat"):  # sau fx: khăn/nón đặc, không nhận alpha + phát sáng của ma (lô 10: khăn xếp D11 bạc trắng)
        add_hat(aid, rig, spec["hat"])
    darken_socks(spec)
    fx = spec.get("fx") or {}
    if spec["macro"]["gender"] > 0.5 and spec["macro"]["age"] >= 0.45 and not fx.get("faceless") \
            and not fx.get("shadow"):  # lô 10: ma trong suốt nam không râu đọc ra nữ -> cho mọc râu (vật liệu sợi riêng)  # lô 9: bóng đen D09 có vệt sáng ở cằm = lớp chân râu shader
        fh = spec.get("facial_hair", "stubble")
        # vòng 5: chân râu shader chỉ còn là bóng mờ dưới sợi thật (shader mạnh trông như vết bầm — Vision lô 4)
        add_stubble(body, rig, 0.3 if fh and os.environ.get("HQ_FACIAL_HAIR", "1") != "0" else 0.8)
        if fh and fh != "none" and os.environ.get("HQ_FACIAL_HAIR", "1") != "0":
            from facial_hair import add_facial_hair
            from hair_strands import grey_ratio
            add_facial_hair(body, rig, fh, grey_ratio(spec.get("facial_hair_tint") or spec.get("hair_tint")),
                            seed=sum(map(ord, aid)))
    if spec.get("hair") and not fx.get("faceless") and os.environ.get("HQ_HAIRLINE", "1") != "0":
        if "hq_face_frame" not in body:  # nữ/trẻ em chưa qua add_stubble: tính mốc mặt (không thêm shader râu)
            add_stubble(body, rig, 0.0)
        from facial_hair import add_hairline
        from hair_strands import grey_ratio
        hob = next((o for o in bpy.data.objects if o.type == "MESH" and o.name.endswith("." + spec["hair"])), None)
        add_hairline(body, rig, hob, grey_ratio(spec.get("hair_tint")), seed=sum(map(ord, aid)) + 7)
    if spec.get("height_m"):
        dg = bpy.context.evaluated_depsgraph_get()
        head_z = max((body.matrix_world @ v.co).z for v in body.evaluated_get(dg).data.vertices)
        sole_z = min((o.matrix_world @ v.co).z for o in bpy.data.objects
                     if o == body or (spec.get("shoes") and o.name.endswith("." + spec["shoes"]))
                     for v in o.evaluated_get(dg).data.vertices)
        scale = spec["height_m"] / (head_z - sole_z)
        rig.scale = (scale,) * 3
        rig.location.z = -sole_z * scale
        bpy.context.view_layer.update()
        print(f"[fit] {aid}: {head_z-sole_z:.4f} -> {spec['height_m']} m, sole={sole_z:.4f}")
    rig["hq_actor"] = aid
    rig["hq_spec"] = json.dumps(spec)
    rig["hq_eye_z"] = float(((rig.matrix_world @ rig.data.bones["eye.L"].head_local).z))
    rig["hq_hip_z"] = float(((rig.matrix_world @ rig.data.bones["upperleg01.L"].head_local).z))
    out = work / f"{aid}.blend"
    bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)  # không mang dữ liệu diễn viên trước
    bpy.ops.wm.save_as_mainfile(filepath=str(out))
    keys = len(body.data.shape_keys.key_blocks)
    print(f"[mh_actor] {aid}: {len(bpy.data.objects)} đối tượng, {keys} shape key, áo/quần {[c.name for c in clothes]}, "
          f"{time.time() - t0:.1f}s -> {out}")


if __name__ == "__main__":
    cast = json.load(open(HERE / "cast_hq.json"))["actors"]
    ids = [a for a in sys.argv[1:] if not a.startswith("-")] or list(cast)
    for aid in ids:
        build(aid, cast[aid])
