"""Reusable Blender (Cycles CPU) helpers for the Cine3D upgrade: Poly Haven sets, MPFB actors, posing,
lip sync, cameras and render settings. Pure bpy, no add-ons needed at render time."""
import bpy, json, math, os, glob
from mathutils import Matrix, Vector, Euler, Quaternion

PH = os.path.expanduser("~/.cine3d/assets/polyhaven")


# ---------- render settings ----------
def cycles(scene, w=1920, h=1080, samples=48, threshold=0.03, fps=24, bounces=4, denoise=True, threads=0):
    r = scene.render; r.engine = "CYCLES"; r.resolution_x, r.resolution_y = w, h; r.resolution_percentage = 100
    r.fps = fps; r.use_persistent_data = True
    c = scene.cycles; c.device = "CPU"; c.samples = samples; c.use_adaptive_sampling = True
    c.adaptive_threshold = threshold; c.adaptive_min_samples = 8
    c.use_denoising = denoise; c.denoiser = "OPENIMAGEDENOISE"; c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.denoising_prefilter = "FAST"
    c.max_bounces = bounces; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 4
    c.transparent_max_bounces = 8; c.volume_bounces = 0; c.caustics_reflective = False; c.caustics_refractive = False
    c.blur_glossy = 1.0; c.sample_clamp_indirect = 6.0; c.light_sampling_threshold = 0.01
    c.texture_limit_render = "2048"
    if threads: r.threads_mode = "FIXED"; r.threads = threads
    scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "AgX - Medium High Contrast"
    r.image_settings.file_format = "JPEG"; r.image_settings.quality = 94


# ---------- materials ----------
def pbr(name, tex_id, scale=1.0, tint=None, rough_mul=1.0, bump=0.4):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; n = nt.nodes; l = nt.links; bsdf = n["Principled BSDF"]
    d = os.path.join(PH, "textures", tex_id)
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3
    l.new(tc.outputs["UV"], mp.inputs["Vector"])
    def img(pat, non_color=False):
        f = glob.glob(os.path.join(d, pat))
        if not f: return None
        t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f[0], check_existing=True)
        if non_color: t.image.colorspace_settings.name = "Non-Color"
        l.new(mp.outputs["Vector"], t.inputs["Vector"]); return t
    dif = img("*_diff_*"); rgh = img("*_rough_*", True); nor = img("*_nor_gl_*", True)
    if dif:
        if tint:
            mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"; mix.inputs[0].default_value = 1
            l.new(dif.outputs[0], mix.inputs[6]); mix.inputs[7].default_value = (*tint, 1); l.new(mix.outputs[2], bsdf.inputs["Base Color"])
        else: l.new(dif.outputs[0], bsdf.inputs["Base Color"])
    if rgh:
        mt = n.new("ShaderNodeMath"); mt.operation = "MULTIPLY"; mt.inputs[1].default_value = rough_mul
        l.new(rgh.outputs[0], mt.inputs[0]); l.new(mt.outputs[0], bsdf.inputs["Roughness"])
    if nor:
        nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = bump
        l.new(nor.outputs[0], nm.inputs["Color"]); l.new(nm.outputs[0], bsdf.inputs["Normal"])
    return m


def flat(name, rgb, rough=0.5, emit=None, strength=1.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = rough
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = strength
    return m


def box(name, size, loc, mat, uv_scale=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = name
    o.scale = size; bpy.ops.object.transform_apply(scale=True)
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.cube_project(cube_size=1.0); bpy.ops.object.mode_set(mode="OBJECT")
    o.data.materials.append(mat); return o


# ---------- Poly Haven models ----------
def append_model(aid, loc=(0, 0, 0), rot=(0, 0, 0), scale=1.0, res="1k", keep=None):
    f = os.path.join(PH, "models", aid, f"{aid}_{res}.blend")
    with bpy.data.libraries.load(f, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if keep is None or n in keep]
    root = bpy.data.objects.new(aid, None); bpy.context.scene.collection.objects.link(root)
    for o in dst.objects:
        if o is None: continue
        bpy.context.scene.collection.objects.link(o)
        if o.parent is None: o.parent = root
    root.location = loc; root.rotation_euler = [math.radians(a) for a in rot]; root.scale = (scale,) * 3
    return root


# ---------- MPFB actors ----------
def append_actor(blend, prefix):
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = [n for n in src.objects if n.startswith(prefix)]
    for o in dst.objects: bpy.context.scene.collection.objects.link(o)
    rig = next(o for o in dst.objects if o.type == "ARMATURE")
    body = next(o for o in dst.objects if o.name.endswith("_body"))
    return rig, body


def subdiv_body(body, render_levels=1):
    m = body.modifiers.new("Subsurf", "SUBSURF"); m.levels = 0; m.render_levels = render_levels
    # keep subsurf after armature
    while body.modifiers[-1].name != "Subsurf": bpy.ops.object.modifier_move_down(modifier="Subsurf")


def rest(rig):
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)
    bpy.context.view_layer.update()


def turn(rig, bone, axis, deg):
    """Rotate a pose bone about an armature-space axis through its head (applied in call order)."""
    pb = rig.pose.bones[bone]; M = pb.matrix.copy(); h = M.translation.copy()
    ax = Vector({"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}[axis]) if isinstance(axis, str) else Vector(axis)
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, ax) @ Matrix.Translation(-h) @ M
    bpy.context.view_layer.update()


def aim(rig, bone, direction, weight=1.0):
    """Swing a bone (minimal rotation about its head) so it points along an armature-space direction."""
    pb = rig.pose.bones[bone]; v = (pb.tail - pb.head).normalized(); d = Vector(direction).normalized()
    q = v.rotation_difference(d)
    if weight != 1.0: q = Quaternion((1, 0, 0, 0)).slerp(q, weight)
    ax, ang = q.to_axis_angle()
    if abs(ang) > 1e-5: turn(rig, bone, ax, math.degrees(ang))


def apply_pose(rig, pose):
    """pose entries: [bone, axis, deg] or ["aim", bone, [x,y,z]]. '.X' = both sides, .R mirrored."""
    for e in pose:
        if e[0] == "aim":
            _, bone, d = e[:3]; w = e[3] if len(e) > 3 else 1.0
            if bone.endswith(".X"):
                aim(rig, bone[:-2] + ".L", d, w); aim(rig, bone[:-2] + ".R", (-d[0], d[1], d[2]), w)
            else: aim(rig, bone, d, w)
            continue
        bone, axis, deg = e
        if bone.endswith(".X"):
            b = bone[:-2]
            turn(rig, b + ".L", axis, deg)
            mir = {"x": 1, "y": -1, "z": -1}[axis]
            turn(rig, b + ".R", axis, deg * mir)
        else:
            turn(rig, bone, axis, deg)


def fcurves(idb):
    """F-curves of an ID's action (Blender 4.4+ slotted/layered actions and the legacy API)."""
    ad = idb.animation_data
    if not ad or not ad.action: return []
    act = ad.action
    if hasattr(act, "layers") and act.layers:
        out = []
        for layer in act.layers:
            for st in layer.strips:
                cb = st.channelbag(ad.action_slot) if ad.action_slot else None
                if cb: out.extend(cb.fcurves)
        return out
    return list(act.fcurves)


def key_pose(rig, frame, bones=None, skip=()):
    for pb in rig.pose.bones:
        if (bones and pb.name not in bones) or pb.name in skip: continue
        pb.keyframe_insert("rotation_quaternion", frame=frame)
        if pb.name == "root": pb.keyframe_insert("location", frame=frame)


# ---------- lip sync (Rhubarb shapes → MPFB Microsoft visemes + ARKit units) ----------
RHUBARB_MAP = {
    "A": {"p_b_m_21": 1.0, "mouthClose": 0.3},
    "B": {"s_z_15": 0.7, "d_t_n_19": 0.3},
    "C": {"ey_eh_uh_04": 0.9, "jawOpen": 0.1},
    "D": {"aa_02": 1.0, "jawOpen": 0.15},
    "E": {"ao_03": 0.8, "ow_08": 0.3},
    "F": {"w_uw_07": 1.0},
    "G": {"f_v_18": 1.0},
    "H": {"l_14": 0.9},
    "X": {"sil_00": 1.0},
}


def lipsync_curves(cues, t0, fps, gain=1.0, blend=0.06):
    """Return {shape_key: [(frame, value)]} with short attack/release cross-fades."""
    out = {}
    names = {k for m in RHUBARB_MAP.values() for k in m}
    for c in cues:
        s, e, v = t0 + c["start"], t0 + c["end"], c["value"]
        target = RHUBARB_MAP.get(v, {})
        for k in names:
            val = target.get(k, 0.0) * gain
            seq = out.setdefault(k, [])
            seq.append(((s + min(blend, (e - s) / 2)) * fps, val))
            seq.append(((e - min(blend, (e - s) / 3)) * fps, val))
    return out


def key_shapes(obj, curves):
    kb = obj.data.shape_keys.key_blocks
    for k, seq in curves.items():
        if k not in kb: continue
        for f, v in seq:
            kb[k].value = v; kb[k].keyframe_insert("value", frame=f)


# ---------- camera ----------
def camera(name, loc, target, lens=35, dof=None, fstop=2.8, sensor=36):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = sensor
    o = bpy.data.objects.new(name, cd); bpy.context.scene.collection.objects.link(o)
    o.location = loc; look_at(o, target)
    if dof is not None:
        cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
        if isinstance(dof, bpy.types.Object): cd.dof.focus_object = dof
        else: cd.dof.focus_distance = dof
    return o


def look_at(o, target):
    d = Vector(target) - o.location; o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def shelves(x, y, z_top, z_min=0.05, step=0.03):
    """Heights of horizontal surfaces under (x, y) from z_top down (ray casts against the evaluated scene)."""
    dg = bpy.context.evaluated_depsgraph_get(); sc = bpy.context.scene; out = []; z = z_top
    while z > z_min:
        hit, loc, nor, *_ = sc.ray_cast(dg, Vector((x, y, z)), Vector((0, 0, -1)))
        if not hit: break
        if nor.z > 0.9: out.append(round(loc.z, 3))
        z = loc.z - step
    return out
