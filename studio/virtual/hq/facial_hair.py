"""Râu sợi thật (vòng 5) bằng hệ hạt lông (particle hair) mọc trên lưới cơ thể.

Vì sao hệ hạt: sợi gắn vào mặt tam giác của lưới nên đi theo cả xương lẫn shape key
(khẩu hình, há miệng, biểu cảm) — râu cằm không lơ lửng khi nhân vật nói. Không dùng tài sản ngoài.

Vùng râu lấy từ thuộc tính đỉnh 'hq_stubble' do mh_actor.add_stubble ghi (0 ở má trên/môi, 1 ở cằm/mép).
"""
import bpy

from hair_strands import hair_material

# kind -> (số sợi, độ dài m, hệ số hướng xuống, bán kính gốc m)
KINDS = {
    "stubble": (16000, 0.0022, 0.15, 0.00005),
    "stubble_heavy": (18000, 0.0030, 0.3, 0.00006),
    "mustache": (3500, 0.006, 0.4, 0.00007),
    "goatee": (6000, 0.030, 1.0, 0.00007),
    "beard_long": (14000, 0.085, 1.0, 0.00008),
}


def _region(kind, k, rz, ax, front):
    """Trọng số mật độ theo loại râu, cùng hệ mốc với mh_actor.add_stubble
    (rz: 0 ở mắt, ~1 ở cằm; ax: |x - tâm hai mắt| m; front: phía trước mặt)."""
    if kind.startswith("stubble"):
        return k
    lip = front and ax < 0.028 and 0.63 < rz < 0.79  # đo trên A12: k=0 (môi) ở rz 0,62–0,76
    if lip:
        return 0.0
    fade = lambda x, a, b: 1.0 if x <= a else max(0.0, 1 - (x - a) / (b - a))
    must = (0.48 < rz < 0.62) * fade(ax, 0.030, 0.040) if front else 0.0
    chin = (0.80 < rz < 1.12) * fade(ax, 0.030, 0.042) if front else 0.0
    if kind == "mustache":
        return must
    if kind == "goatee":
        return max(must, chin)
    if kind == "beard_long":  # ria + chòm cằm dài + hàm thưa; má trơn
        return max(must, chin, 0.55 * (0.78 < rz < 1.15))
    return 0.0


def add_facial_hair(body, rig, kind, grey=0.0, seed=1):
    if kind not in KINDS or "hq_stubble" not in body.data.color_attributes:
        return None
    count, length, down, root = KINDS[kind]
    attr = body.data.color_attributes["hq_stubble"]
    base = [0.0] * len(body.data.vertices) * 4
    attr.data.foreach_get("color", base)
    mw = body.matrix_world
    fr = body.get("hq_face_frame")
    if not fr:
        return None
    ex, ey, ez, d = fr
    # vị trí sau shape key macro (tắt modifier để giữ chỉ số đỉnh)
    state = [(m, m.show_viewport) for m in body.modifiers]
    for m, _ in state:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    em = body.evaluated_get(dg).to_mesh()
    pos = [mw @ v.co for v in em.vertices]
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in state:
        m.show_viewport = sv
    # chỉ đỉnh lưới thân thật (nhóm 'body' mà Mask "Hide helpers" giữ lại). Lọc theo nhóm xương head/jaw
    # từng cắt mất nhân trung và giữa cằm (râu A18 lô 4 vòng 5 hụt ở giữa).
    bg = body.vertex_groups.get("body")
    headv = None
    if bg is not None:
        bi = bg.index
        headv = {v.index for v in body.data.vertices if any(g.group == bi and g.weight > 0.5 for g in v.groups)}
    vg = body.vertex_groups.new(name="hq_facial_hair")
    vl = body.vertex_groups.new(name="hq_facial_hair_len")
    tot = 0.0
    for i, p in enumerate(pos):
        k = base[i * 4]
        if (headv is not None and i not in headv) or (k <= 0.02 and kind.startswith("stubble")):
            continue
        rz = (ez - p.z) / d
        w = _region(kind, k, rz, abs(p.x - ex), p.y < ey + 0.005)  # mặt trước chỉ trước tâm mắt ~1–2 cm (đo A12)
        if w > 0.02:
            vg.add([i], min(1.0, w), "REPLACE")
            tot += w
            # râu dài: dài nhất ở cằm, ngắn ở mép/má
            ln = 1.0
            if kind == "beard_long":
                ln = 0.22 if rz < 0.7 else max(0.35, min(1.0, (rz - 0.75) / 0.35))
            vl.add([i], ln, "REPLACE")
    if tot < 1.0:
        body.vertex_groups.remove(vg); body.vertex_groups.remove(vl)
        return None
    # Cấu hình đủ thông số TRƯỚC khi gắn vào modifier: hệ hạt sinh sợi ngay lần tính đầu với thông số mặc định
    # (~2 m) và không tự sinh lại trong chế độ nền (lần thử 3: sợi 2,0 m văng khắp khung).
    st = bpy.data.particles.new(body.name + "_facial_hair")
    st.type = "HAIR"
    st.count = count
    st.emit_from = "FACE"
    st.use_emit_random = True
    st.distribution = "RAND"
    st.use_advanced_hair = True
    # Độ dài sợi = độ lớn vận tốc (pháp tuyến + trục đối tượng). Setter hair_length chỉ co normal_factor,
    # không co object_align -> phải tự nhân độ dài vào cả hai (lần thử 4: sợi vẫn 0,3–2 m).
    length *= 0.30  # hiệu chỉnh đo thực: vận tốc 1 -> sợi ~3,3 lần (đo hair_keys trên A11)
    st.normal_factor = length * max(0.05, 1.0 - down)
    st.object_align_factor = (0.0, -0.08 * down * length, -down * length)  # nhìn -Y: rủ xuống, hơi chìa trước
    L0 = KINDS[kind][1]
    st.factor_random = length * (0.25 if L0 > 0.01 else 0.4)
    st.display_step = 3
    st.render_step = 3 if L0 < 0.02 else 5
    st.root_radius = 1.0
    st.tip_radius = 0.15
    st.radius_scale = root * 2
    st.child_type = "NONE"
    if L0 > 0.02:  # râu dài: thêm sợi con, gom nhẹ, gợn sóng
        st.child_type = "INTERPOLATED"
        st.child_percent = 3
        st.rendered_child_count = 3
        st.clump_factor = 0.25
        st.roughness_1 = 0.004
        st.roughness_endpoint = 0.006
    mod = body.modifiers.new("hq_facial_hair", "PARTICLE_SYSTEM")
    # ngay sau Armature, TRƯỚC Subdivision/Mask: subsurf viewport != render làm sợi gắn nhầm mặt
    arm = next((i for i, m in enumerate(body.modifiers) if m.type == "ARMATURE"), -1)
    body.modifiers.move(len(body.modifiers) - 1, arm + 1)
    ps = mod.particle_system
    tmp = ps.settings
    ps.settings = st
    if tmp and tmp != st and tmp.users == 0:
        bpy.data.particles.remove(tmp)
    ps.vertex_group_density = vg.name
    ps.vertex_group_length = vl.name
    ps.seed = seed
    # vật liệu: đen / bạc theo tỉ lệ tuổi (hệ hạt dùng một vật liệu: chọn theo đa số, muối tiêu khi lưng chừng)
    if grey >= 0.6:
        m = hair_material(body.name + "_beard_white", white=True)
    else:
        m = hair_material(body.name + "_beard", None)
        if grey > 0.15:  # muối tiêu: hạ melanin + ngẫu nhiên màu mạnh cho từng sợi
            hb = next(n for n in m.node_tree.nodes if n.type == "BSDF_HAIR_PRINCIPLED")
            hb.inputs["Melanin"].default_value = 0.8 - 0.5 * grey
            hb.inputs["Melanin Redness"].default_value = 0.0
            hb.inputs["Random Color"].default_value = 1.0
    body.data.materials.append(m)
    st.material_slot = m.name
    print(f"[facial_hair] {body.name}: {kind}, {count} sợi, dài {KINDS[kind][1] * 1000:.1f} mm, bạc {grey:.2f}")
    return mod


def add_hairline(body, rig, hair_obj, grey=0.0, seed=3):
    """Tóc tơ chân tóc (vòng 5): sợi ngắn mọc trên da ngay dưới mép tấm tóc, chải ngược về đỉnh,
    làm mềm đường nối cứng giữa tấm tóc và trán/thái dương (Vision lô 4: "mép mũ tóc cắt ngang trán")."""
    from mathutils.bvhtree import BVHTree
    fr = body.get("hq_face_frame")
    bg = body.vertex_groups.get("body")
    if not fr or hair_obj is None or bg is None:
        return None
    ex, ey, ez, d = fr
    dg = bpy.context.evaluated_depsgraph_get()
    hm = bpy.data.meshes.new_from_object(hair_obj.evaluated_get(dg), depsgraph=dg)
    hm.transform(hair_obj.matrix_world)
    bvh = BVHTree.FromPolygons([v.co.copy() for v in hm.vertices], [tuple(p.vertices) for p in hm.polygons])
    bpy.data.meshes.remove(hm)
    mw = body.matrix_world
    state = [(m, m.show_viewport) for m in body.modifiers]
    for m, _ in state:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()  # lấy lại SAU khi tắt modifier (giữ chỉ số đỉnh)
    em = body.evaluated_get(dg).to_mesh()
    pos = [mw @ v.co for v in em.vertices]
    nor = [(mw.to_3x3() @ v.normal).normalized() for v in em.vertices]
    body.evaluated_get(dg).to_mesh_clear()
    for m, sv in state:
        m.show_viewport = sv
    bi = bg.index
    vg = body.vertex_groups.new(name="hq_hairline")
    tot = 0.0
    for v in body.data.vertices:
        if not any(g.group == bi and g.weight > 0.5 for g in v.groups):
            continue
        p, n = pos[v.index], nor[v.index]
        if p.z < ez - 0.02 * (abs(p.x - ex) > 0.055) or p.z < ez + 0.012 and abs(p.x - ex) < 0.055:
            continue  # trán trên lông mày; thái dương/tóc mai thấp hơn một chút
        loc, _, _, dist = bvh.find_nearest(p)
        if loc is None or dist > 0.016:
            continue
        hit = bvh.ray_cast(p + n * 0.001, n, 0.03)[0]
        w = 0.12 if hit is not None else 1.0 - min(1.0, max(0.0, (dist - 0.004) / 0.012))
        if w > 0.05:
            vg.add([v.index], w, "REPLACE"); tot += w
    if tot < 2.0:
        body.vertex_groups.remove(vg)
        return None
    L = 0.009 * 0.30  # hiệu chỉnh vận tốc -> độ dài như add_facial_hair
    st = bpy.data.particles.new(body.name + "_hairline")
    st.type = "HAIR"; st.count = 9000; st.emit_from = "FACE"; st.use_emit_random = True; st.distribution = "RAND"
    st.use_advanced_hair = True
    st.normal_factor = L * 0.25
    st.object_align_factor = (0.0, 0.35 * L, 0.9 * L)  # chải ngược lên đỉnh, ra sau
    st.factor_random = L * 0.35
    st.display_step = 3; st.render_step = 3
    st.root_radius = 1.0; st.tip_radius = 0.1; st.radius_scale = 0.00008
    st.child_type = "NONE"
    mod = body.modifiers.new("hq_hairline", "PARTICLE_SYSTEM")
    arm = next((i for i, m in enumerate(body.modifiers) if m.type == "ARMATURE"), -1)
    body.modifiers.move(len(body.modifiers) - 1, arm + 1)
    ps = mod.particle_system
    tmp = ps.settings
    ps.settings = st
    if tmp and tmp != st and tmp.users == 0:
        bpy.data.particles.remove(tmp)
    ps.vertex_group_density = vg.name
    ps.seed = seed
    m = hair_material(body.name + "_hairline", white=grey >= 0.6)
    if 0.15 < grey < 0.6:
        hb = next(n for n in m.node_tree.nodes if n.type == "BSDF_HAIR_PRINCIPLED")
        hb.inputs["Melanin"].default_value = 0.8 - 0.5 * grey
        hb.inputs["Melanin Redness"].default_value = 0.0
        hb.inputs["Random Color"].default_value = 1.0
    body.data.materials.append(m)
    st.material_slot = m.name
    print(f"[hairline] {body.name}: 9000 sợi tơ chân tóc, trọng số {tot:.0f}")
    return mod
