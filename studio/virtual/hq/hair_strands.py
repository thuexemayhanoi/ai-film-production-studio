"""Tóc sợi (Blender Curves + Principled Hair BSDF) mọc theo tấm tóc MakeHuman CC0.

Tấm tóc (hair card) của MakeHuman có texture alpha vẽ sợi chạy dọc trục V. Ta rải gốc sợi ở chỗ alpha đặc, cho sợi
bò trên bề mặt tấm theo hướng dP/dV (quay ra xa đỉnh đầu), lệch ra ngoài vài mm để có khối. Giữ tấm tóc làm lớp nền
tối (không thủng da đầu), sợi phủ lên trên cho viền tóc có sợi tơ khi nhìn gần. Gắn vào xương đầu (cứng theo đầu).
"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _alpha_image(obj):
    for slot in obj.material_slots:
        m = slot.material
        if not m or not m.node_tree:
            continue
        for n in m.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                img = n.image
                w, h = img.size
                if w == 0:
                    continue
                px = np.empty(w * h * 4, dtype=np.float32); img.pixels.foreach_get(px)
                return px.reshape(h, w, 4)[:, :, 3], img
    return None, None


def _sample_alpha(A, u, v):
    if A is None:
        return 1.0
    h, w = A.shape
    return float(A[int((v % 1.0) * (h - 1)), int((u % 1.0) * (w - 1))])


def hair_material(name, rgb):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    hb = nt.nodes.new("ShaderNodeBsdfHairPrincipled")
    lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    try:
        hb.parametrization = "MELANIN"
        grey = lum > 0.15
        hb.inputs["Melanin"].default_value = 0.25 if grey else 0.97  # tóc đen Á Đông; tóc bạc: ít melanin + tint xám
        hb.inputs["Melanin Redness"].default_value = 0.02 if grey else 0.04
        if grey and "Tint" in hb.inputs:
            hb.inputs["Tint"].default_value = (0.78, 0.78, 0.8, 1)
        hb.inputs["Roughness"].default_value = 0.46  # ít lấp lánh nhiễu ở đỉnh đầu
        hb.inputs["Radial Roughness"].default_value = 0.4
        hb.inputs["Random Roughness"].default_value = 0.2
        if "Random Color" in hb.inputs:
            hb.inputs["Random Color"].default_value = 0.12
    except Exception:
        pass
    nt.links.new(hb.outputs[0], out.inputs["Surface"])
    return m


def add_strands(hair_obj, rig, rgb, density=1.0, seed=7, max_strands=26000):
    """Sinh đối tượng Curves từ tấm tóc. Trả về object (hoặc None nếu không có lưới/UV)."""
    if hair_obj is None or not hair_obj.data.uv_layers:
        return None
    rng = random.Random(seed)
    A, _ = _alpha_image(hair_obj)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(hair_obj.evaluated_get(dg), depsgraph=dg)
    me.transform(hair_obj.matrix_world)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    uvl = bm.loops.layers.uv.active
    bvh = BVHTree.FromBMesh(bm)
    crown = Vector((0, 0, max(v.co.z for v in bm.verts)))
    cz = sum(v.co.x for v in bm.verts) / len(bm.verts), sum(v.co.y for v in bm.verts) / len(bm.verts)
    crown.x, crown.y = cz[0], cz[1] + 0.01
    # tiếp tuyến theo V cho từng tam giác
    tang, areas = [], []
    for f in bm.faces:
        p0, p1, p2 = (l.vert.co for l in f.loops)
        t0, t1, t2 = (l[uvl].uv for l in f.loops)
        du1, dv1 = t1.x - t0.x, t1.y - t0.y
        du2, dv2 = t2.x - t0.x, t2.y - t0.y
        det = du1 * dv2 - du2 * dv1
        if abs(det) < 1e-12:
            tang.append(None); areas.append(0.0); continue
        e1, e2 = p1 - p0, p2 - p0
        dpdv = (e2 * du1 - e1 * du2) / det
        if dpdv.length < 1e-9:
            tang.append(None); areas.append(0.0); continue
        d = dpdv.normalized()
        c = (p0 + p1 + p2) / 3
        if d.dot(c - crown) < 0:  # sợi chạy ra xa đỉnh đầu
            d = -d
        tang.append(d); areas.append(f.calc_area())
    tot = sum(areas)
    if tot <= 0:
        bm.free(); bpy.data.meshes.remove(me); return None
    n_target = min(max_strands, int(tot * 140000 * density))
    cum = np.cumsum(areas) / tot
    strands = []
    tries = 0
    while len(strands) < n_target and tries < n_target * 6:
        tries += 1
        fi = int(np.searchsorted(cum, rng.random()))
        f = bm.faces[min(fi, len(bm.faces) - 1)]
        if tang[f.index] is None:
            continue
        a, b = rng.random(), rng.random()
        if a + b > 1:
            a, b = 1 - a, 1 - b
        ls = f.loops
        p = ls[0].vert.co * (1 - a - b) + ls[1].vert.co * a + ls[2].vert.co * b
        uv = ls[0][uvl].uv * (1 - a - b) + ls[1][uvl].uv * a + ls[2][uvl].uv * b
        if _sample_alpha(A, uv.x, uv.y) < 0.5:
            continue
        off = f.normal * rng.uniform(0.0008, 0.0045)
        d = tang[f.index].copy()
        pts = [p + off]
        L = rng.uniform(0.035, 0.11)
        step = 0.009
        for k in range(int(L / step)):
            q = pts[-1] - off + d * step
            loc, nrm, idx, dist = bvh.find_nearest(q)
            if loc is None or dist > 0.02 or tang[idx] is None:
                break
            nd = tang[idx]
            if nd.dot(d) < 0:
                nd = -nd
            d = (d * 0.6 + nd * 0.4).normalized()
            off = off * 0.9 + nrm * rng.uniform(0.0, 0.0006)
            pts.append(loc + off + Vector((rng.gauss(0, 0.0004), rng.gauss(0, 0.0004), rng.gauss(0, 0.0004))))
        if len(pts) >= 3:
            strands.append(pts)
    bm.free(); bpy.data.meshes.remove(me)
    if not strands:
        return None
    hc = bpy.data.hair_curves.new(hair_obj.name + ".strands")
    hc.add_curves([len(s) for s in strands])
    flat = [c for s in strands for v in s for c in v]
    hc.position_data.foreach_set("vector", flat)
    if "radius" not in hc.attributes:
        hc.attributes.new("radius", "FLOAT", "POINT")
    rad = []
    for s in strands:
        n = len(s)
        rad += [0.0004 * (1 - 0.6 * i / (n - 1)) for i in range(n)]  # thon về ngọn
    hc.attributes["radius"].data.foreach_set("value", rad)
    ob = bpy.data.objects.new(hair_obj.name + ".strands", hc)
    bpy.context.scene.collection.objects.link(ob)
    hc.materials.append(hair_material(hair_obj.name + "_strand", rgb))
    # gắn cứng vào xương đầu
    head = "head" if "head" in rig.data.bones else None
    if head:
        mw = ob.matrix_world.copy()
        ob.parent = rig; ob.parent_type = "BONE"; ob.parent_bone = head
        ob.matrix_world = mw
    # tấm tóc thành lớp nền tối, mờ dần: sợi là bề mặt chính
    for slot in hair_obj.material_slots:
        m = slot.material
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED":
                    n.inputs["Roughness"].default_value = 0.8
                    if "Specular IOR Level" in n.inputs:
                        n.inputs["Specular IOR Level"].default_value = 0.1
    print(f"[hair] {hair_obj.name}: {len(strands)} sợi, {len(flat) // 3} điểm")
    return ob
