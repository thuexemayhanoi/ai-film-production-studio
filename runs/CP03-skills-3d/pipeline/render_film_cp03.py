"""CP03 · 3D film runner with the vendored skills (opt-in lane). cine3d/blender/render_film.py stays untouched.

usage: python render_film_cp03.py <film.json> [--q test|final] [--stills t,t] [--from s --to s] [--out DIR]
env:   CINE3D_BLENDER = path to video-youtube/cine3d/blender (scene_lib.py, sets/, poses/)

Same film.json schema as render_film.py, plus optional keys:
  face_curves : merged face-curves/1 JSON for the whole film (3d-animator lipsync.py + idle layer, see make_face.py)
  craft       : {"follow": true, "anticipate": [pose names], "overshoot": [pose names]}   (acting-body lane)
  camera      : {"rig": true, "frame_ratio": 0.32, "drift": 0.004}                          (camera lane)
  look        : {"portal": true, "rim": 60, "catch": 3, "key_mul": 1.0, "fill_mul": 0.6, "bloom": true, "vignette": 0.25}
Skill sources (vendor/skills/…): animation-direction (anim_lib.py), 3d-animator (apply_face_curves.py),
blender-agent-skills/blender-lighting-lookdev (recipes), cartoon-motion + 3d-animator/references/performance.md (timing rules).
"""
import bpy, importlib, json, math, os, random, runpy, sys, time, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
VEND = os.path.join(STUDIO, "vendor", "skills")
CINE = os.environ.get("CINE3D_BLENDER", "/home/claude/vy_probe/cine3d/blender")
for p in (CINE, os.path.join(CINE, "sets"), os.path.join(VEND, "animation-direction", "scripts")):
    sys.path.insert(0, p)
import scene_lib as L
import anim_lib as AL
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
film_path = next(a for a in argv if a.endswith(".json"))
def opt(k, d=None): return argv[argv.index("--" + k) + 1] if "--" + k in argv else d
F = json.load(open(film_path)); FD = os.path.dirname(os.path.abspath(film_path)); fps = F.get("fps", 24)
q = opt("q", "final"); out = opt("out", os.path.join(FD, "frames_cp03")); t_start = time.time()
CR = F.get("craft", {}); CAM = F.get("camera", {}); LOOK = F.get("look", {})
log = {"skills": []}

# ---------- render settings + set (identical to render_film.py) ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
R = dict(F.get("render", {})); R.update(F.get("render_" + q, {}))
L.cycles(sc, R.get("w", 1920), R.get("h", 1080), samples=R.get("samples", 64), threshold=R.get("threshold", 0.02), fps=fps,
         bounces=R.get("bounces", 4))
sc.frame_start, sc.frame_end = 1, int(round(F["duration"] * fps))
sc.view_settings.exposure = R.get("exposure", 0.0) + F.get("look", {}).get("exposure", 0.0)
for _k, _v in R.get("cycles", {}).items(): setattr(sc.cycles, _k, _v)
setmod = importlib.import_module(F["set"]["name"])
args = {k: (os.path.join(FD, v) if isinstance(v, str) and v.endswith((".jpg", ".png")) else v) for k, v in F["set"].get("args", {}).items()}
A = setmod.build(sc, **args)

act = F["actor"]
rig, body = L.append_actor(os.path.join(FD, act["blend"]), act["prefix"])
L.subdiv_body(body, 1)
base = json.load(open(os.path.join(CINE, "poses", act["base_pose"] + ".json")))["pose"]
L.rest(rig); L.apply_pose(rig, base)
hip = rig.matrix_world @ rig.pose.bones["upperleg01.L"].head
tgt = Vector(act.get("hip", A["seat_hip"])); rig.location.z += tgt.z - hip.z; rig.location.y += tgt.y - hip.y
bpy.context.view_layer.update()
def t2f(t): return 1 + t * fps

# ---------- acting: blocking keys + craft layer (anticipation, overshoot/settle, follow-through) ----------
GROUPS = {
 "torso": lambda n: n.startswith(("spine", "pelvis", "root", "clavicle", "breast", "upperleg", "lowerleg", "foot")),
 "head":  lambda n: n.startswith(("neck", "head")),
 "arms":  lambda n: n.startswith(("shoulder", "upperarm", "lowerarm", "wrist", "finger", "metacarpal", "thumb")),
}
DELAY = {"torso": 0, "head": AL.FOLLOW_DELAY_24["head"], "arms": AL.FOLLOW_DELAY_24["hands"]}   # frames @24
names = {g: {pb.name for pb in rig.pose.bones if f(pb.name)} for g, f in GROUPS.items()}

def scaled(pose, s):
    """Rotation entries scaled by s; aim entries kept (cannot be extrapolated safely)."""
    return [[e[0], e[1], e[2] * s] if e[0] != "aim" else e for e in pose]

def set_pose(pose):
    L.rest(rig); L.apply_pose(rig, base); L.apply_pose(rig, pose)

def key_group(frame, group):
    L.key_pose(rig, frame, bones=names[group], skip={"spine03"} if F.get("breath") else set())

keys = sorted(F.get("acting", [{"t": 0, "pose": []}]), key=lambda k: k["t"])
anticip = set(CR.get("anticipate", [])); oversh = set(CR.get("overshoot", []))
prev = None; n_craft = {"anticipation": 0, "overshoot": 0, "follow": 0}
for i, k in enumerate(keys):
    f = t2f(k["t"]); pose = k.get("pose", []); name = k.get("name", "")
    changed = prev is not None and pose != prev["pose"]
    rnd = random.Random(zlib.crc32(f"{k['t']}{name}".encode()))
    jitter = {g: (rnd.choice((-1, 0, 1)) if g != "torso" else 0) for g in DELAY}   # vary delay per event (not mechanical)
    if changed and name in anticip and f - 6 > t2f(prev["t"]):      # small counter-move 5-6 frames before a big change
        set_pose(prev["pose"] + scaled(pose, -0.12)); key_group(f - 6, "torso"); key_group(f - 6, "head"); n_craft["anticipation"] += 1
    if changed and name in oversh:                                   # arrive past the target, settle back (prop template)
        o = AL.OVERSHOOT["prop"]; set_pose(scaled(pose, o[0]))
        for g in DELAY: key_group(f + DELAY[g] + jitter[g] if CR.get("follow") else f, g)
        set_pose(pose)
        for g in DELAY: key_group(f + DELAY[g] + jitter[g] + 8 if CR.get("follow") else f + 8, g)
        n_craft["overshoot"] += 1
    else:
        set_pose(pose)
        for g in DELAY:
            fd = f + (DELAY[g] + jitter[g] if (CR.get("follow") and changed) else 0)
            key_group(fd, g)
        n_craft["follow"] += int(bool(CR.get("follow") and changed))
    prev = k
if F.get("breath"):
    pb = rig.pose.bones["spine03"]; pb.rotation_mode = "QUATERNION"
    d = pb.driver_add("rotation_quaternion", 1).driver; d.type = "SCRIPTED"
    d.expression = f"sin(frame/{fps}*6.2832/4.2)*{F['breath']}"
for fc in L.fcurves(rig):
    for kp in fc.keyframe_points:
        kp.interpolation = "BEZIER"; kp.easing = "AUTO"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
log["skills"].append({"lane": "acting-body", "source": "animation-direction OVERSHOOT/FOLLOW_DELAY + 3d-animator performance.md", **n_craft})

# ---------- face: merged ARKit curves (3d-animator lipsync.py) applied with apply_face_curves.py ----------
face_meshes = [o.name for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(act["prefix"]) and o.data.shape_keys]
if F.get("face_curves"):
    sys_argv = sys.argv
    sys.argv = ["apply_face_curves.py", "--", "--curves", os.path.join(FD, F["face_curves"]), "--mesh", *face_meshes,
                "--armature", rig.name, "--head-bone", "head", "--neck-bone", "neck01", "--eye-bones", "eye.L,eye.R",
                "--start-frame", "1", "--report", os.path.join(FD, "face_apply_report.json")]
    runpy.run_path(os.path.join(VEND, "3d-animator", "scripts", "apply_face_curves.py"), run_name="__main__")
    sys.argv = sys_argv
    log["skills"].append({"lane": "face-lipsync", "source": "3d-animator lipsync.py + apply_face_curves.py", "meshes": len(face_meshes)})

# ---------- look-dev (blender-lighting-lookdev recipes: portal, rim, catchlight, negative fill) ----------
if LOOK:
    for o in bpy.data.objects:
        if o.type != "LIGHT": continue
        if o.name == "window_spill" and LOOK.get("portal"): o.data.cycles.is_portal = True; o.data.energy *= 1.0
        if o.name == "lamp_key": o.data.energy *= LOOK.get("key_mul", 1.0)
        if o.name == "bounce": o.data.energy *= LOOK.get("fill_mul", 1.0)
    hb = rig.pose.bones["head"]; head0 = rig.matrix_world @ hb.head
    actor_col = bpy.data.collections.new("actor_link"); sc.collection.children.link(actor_col)
    for o in bpy.data.objects:
        if o.name.startswith(act["prefix"]) and o.type == "MESH": actor_col.objects.link(o)
    if LOOK.get("rim"):   # cool moon rim from behind-left (window side), linked to the actor only
        bpy.ops.object.light_add(type="AREA", location=(head0.x - 0.9, head0.y + 0.9, head0.z + 0.55)); r = bpy.context.object
        r.name = "rim_moon"; r.data.size = 0.6; r.data.energy = LOOK["rim"]; r.data.color = (0.62, 0.74, 1.0); L.look_at(r, head0)
        r.light_linking.receiver_collection = actor_col
    # catchlights are made per close shot in the camera block (parented to that camera, on only during its shot)
    log["skills"].append({"lane": "lighting", "source": "blender-lighting-lookdev (Interior: portal; Character: rim + catchlight)", **LOOK})

# ---------- cameras: animation-direction rig (position / aim / focus as three objects) ----------
def bone_pt(bone, off, frame):
    sc.frame_set(int(round(frame))); pb = rig.pose.bones[bone]
    return rig.matrix_world @ ((pb.head + pb.tail) / 2) + Vector(off)

def resolve(spec, frame):
    if isinstance(spec, dict): return bone_pt(spec.get("bone", "head"), spec.get("off", (0, 0, 0)), frame)
    return Vector(spec)


# anim_lib's key()/ease_move() use the legacy Action.fcurves API (removed in Blender 5.x slotted actions):
# keep anim_lib for the rig, the framing math and the profile table, key with keyframe_insert here instead.
PROFILES = {"camera": ("BEZIER", "EASE_IN_OUT"), "product": ("CUBIC", "EASE_IN_OUT"), "linear": ("LINEAR", "AUTO")}
def ease_move5(obj, path, fa, fb, va, vb, index, profile="camera"):
    for fr, v in ((fa, va), (fb, vb)):
        getattr(obj, path)[index] = v; obj.keyframe_insert(path, index=index, frame=fr)
    ip, ez = PROFILES[profile]
    for fc in L.fcurves(obj):
        if fc.data_path == path and fc.array_index == index:
            for kp in fc.keyframe_points: kp.interpolation = ip; kp.easing = ez; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"

markers = []; shots = F["shots"]
for i, s in enumerate(shots):
    f0, f1 = t2f(s["t0"]), t2f(s["t1"]); nm = f"shot{i+1}"
    lens = s.get("lens", 35)
    if CAM.get("fit") and s.get("fit", True) is not False:   # subject size (m) -> fill of 9:16 frame height, at the real distance
        to_ = s["to"]; kind = ("head" if isinstance(to_, dict) and to_.get("bone") == "head" else "chest" if isinstance(to_, dict) else "set")
        size, fill = s["fit"] if isinstance(s.get("fit"), list) else CAM["fit"][kind]
        dist = (Vector(s["from"]) - resolve(to_, f0)).length
        lens = max(18.0, min(85.0, AL.lens_for_framing(size, dist, fill=fill, sensor_mm=36.0 * sc.render.resolution_y / sc.render.resolution_x)))
        s["lens_fit"] = round(lens, 1)
    rigd = AL.camera_rig(nm, scene=sc, location=tuple(s["from"]), lens=lens, fstop=s.get("fstop", 2.8))
    cam, aim, focus, dolly, shake = rigd["camera"], rigd["aim"], rigd["focus"], rigd["dolly"], rigd["shake"]
    AL.aim_at(cam, aim, damped=False)                         # level horizon for character work (Track To, up Y)
    to = s["to"]; is_bone = isinstance(to, dict)
    # aim: framing offset for 9:16 (head in the upper third, 5-10 % headroom) and smoothed follow of the subject
    drop = CAM.get("frame_ratio", 0.0) * (0.42 if lens >= 45 else 0.7) if is_bone and to.get("bone") == "head" else 0.0
    step = 6
    for fr in range(int(f0), int(f1) + step, step):
        p = resolve(to, min(fr, f1)) - Vector((0, 0, drop)); aim.location = p; aim.keyframe_insert("location", frame=fr)
    for fc in L.fcurves(aim):
        for kp in fc.keyframe_points: kp.interpolation = "BEZIER"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
    # focus on the eyes (not the head centre), parented so it tracks exactly
    focus.parent = rig; focus.parent_type = "BONE"; focus.parent_bone = "head" if is_bone else "spine02"
    focus.location = (0, 0.05, 0.03) if is_bone else (0, 0.1, 0)
    if not is_bone: focus.parent = None; focus.location = resolve(to, f0)
    # move: starts 4 frames after the cut (offset from the actor), lands 8 frames before the next cut, then holds
    if "from2" in s:
        fa, fb = f0 + 4, max(f0 + 12, f1 - 8)
        for ax in range(3): ease_move5(dolly, "location", fa, fb, s["from"][ax], s["from2"][ax], ax)
    elif s.get("push"):                                        # slow push-in: +3-8 % frame height per second
        dirv = (resolve(to, f0) - Vector(s["from"])).normalized(); d = s["push"] * (s["t1"] - s["t0"])
        end = Vector(s["from"]) + dirv * d
        for ax in range(3): ease_move5(dolly, "location", f0 + 3, f1 - 6, s["from"][ax], end[ax], ax)
    if CAM.get("drift"):                                       # barely-there operator float on the shake layer, never on aim
        rnd = random.Random(i + 11)
        for fr in range(int(f0), int(f1) + 12, 12):
            shake.location = (rnd.uniform(-1, 1) * CAM["drift"], 0, rnd.uniform(-1, 1) * CAM["drift"] * 0.6)
            shake.keyframe_insert("location", frame=fr)
    m = sc.timeline_markers.new(f"s{i+1}", frame=int(round(f0))); m.camera = cam; markers.append((int(round(f0)), cam))
    if LOOK.get("catch") and is_bone and s.get("catch", True):                          # eye catchlight riding with this camera, on only in its shot
        bpy.ops.object.light_add(type="AREA", location=(0, 0, 0)); c = bpy.context.object; c.name = f"catch_{nm}"
        c.data.size = 0.25; c.data.color = (1.0, 0.86, 0.7); c.parent = cam; c.location = (0.16, 0.10, 0.0)
        c.light_linking.receiver_collection = bpy.data.collections["actor_link"]
        c.light_linking.blocker_collection = bpy.data.collections["actor_link"]   # only the actor may shadow it: props near the lens made it pop on/off (CP03 QA, frame 564)
        for fr, e in ((1, 0.0), (int(f0), LOOK["catch"]), (int(f1), 0.0)):
            c.data.energy = e; c.data.keyframe_insert("energy", frame=fr)
        for fc in L.fcurves(c.data):
            for kp in fc.keyframe_points: kp.interpolation = "CONSTANT"
sc.camera = markers[0][1]; sc.frame_set(1)
log["skills"].append({"lane": "camera", "source": "animation-direction camera_rig + lens_for_framing", "lens_fit": [x.get("lens_fit") for x in shots], **{k: v for k, v in CAM.items() if k != "fit"}})

# ---------- lens look (compositor): soft bloom on practicals + gentle vignette ----------
if LOOK.get("bloom") or LOOK.get("vignette"):
    try:
        ng = bpy.data.node_groups.new("CP03 Lens Look", "CompositorNodeTree")
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
        n, l = ng.nodes, ng.links
        rl = n.new("CompositorNodeRLayers"); rl.scene = sc; cur = rl.outputs["Image"]
        if LOOK.get("bloom"):
            gl = n.new("CompositorNodeGlare")
            gl.inputs["Type"].default_value = "Bloom"; gl.inputs["Quality"].default_value = "Low"
            gl.inputs["Threshold"].default_value = LOOK.get("bloom_threshold", 3.0); gl.inputs["Strength"].default_value = 0.25
            l.new(cur, gl.inputs["Image"]); cur = gl.outputs["Image"]
        if LOOK.get("vignette"):
            em = n.new("CompositorNodeEllipseMask"); em.inputs["Size"].default_value = (0.95, 0.85)
            bl = n.new("CompositorNodeBlur"); bl.inputs["Size"].default_value = (120, 120)
            l.new(em.outputs["Mask"], bl.inputs["Image"])
            mx = n.new("CompositorNodeMixRGB") if hasattr(bpy.types, "CompositorNodeMixRGB") else n.new("ShaderNodeMix")
            try:
                mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
                mx.inputs[0].default_value = LOOK["vignette"]; l.new(cur, mx.inputs[6]); l.new(bl.outputs[0], mx.inputs[7]); cur = mx.outputs[2]
            except Exception:
                mx.blend_type = "MULTIPLY"; mx.inputs[0].default_value = LOOK["vignette"]; l.new(cur, mx.inputs[1]); l.new(bl.outputs[0], mx.inputs[2]); cur = mx.outputs[0]
        go = n.new("NodeGroupOutput"); l.new(cur, go.inputs[0])
        sc.compositing_node_group = ng; sc.render.use_compositing = True
        log["lens_look"] = "ok"
    except Exception as e:
        log["lens_look"] = f"skipped: {e!r}"[:200]
print(json.dumps({"setup_s": round(time.time() - t_start, 1), "frames": sc.frame_end, **log}, default=str))

# ---------- render ----------
os.makedirs(out, exist_ok=True)
if opt("nocomp"): sc.render.use_compositing = False
if opt("nocatch"):
    for o in bpy.data.objects:
        if o.name.startswith("catch_"): o.hide_render = True
if opt("dump"):      # debug: camera world position, focus distance and head position per frame, no render
    a, b = [int(x) for x in opt("dump").split(",")]
    if opt("dump-catch"):
        for fr in range(a, b + 1):
            sc.frame_set(fr); dg = bpy.context.evaluated_depsgraph_get(); c = bpy.data.objects[opt("dump-catch")]
            p0 = c.matrix_world.translation.copy(); fwd = c.matrix_world.to_quaternion() @ Vector((0, 0, -1)); hits = {}
            for nm, bone, off in (("face", "head", (0, -0.08, 0.02)), ("chest", "spine03", (0, -0.12, 0))):
                tgt = rig.matrix_world @ rig.pose.bones[bone].head + Vector(off); d = (tgt - p0)
                hit, loc, nor, idx, ob, mx = sc.ray_cast(dg, p0, d.normalized(), distance=d.length)
                hits[nm] = [ob.name if hit else None, round((loc - p0).length, 3) if hit else None, round(d.length, 3), round(d.normalized().dot(fwd), 3)]
            print(json.dumps({"f": fr, "catch_pos": [round(v, 4) for v in p0], "fwd": [round(v, 3) for v in fwd], "hits": hits}))
        sys.exit(0)
    if opt("dump-mesh"):   # max vertex displacement per actor mesh between consecutive frames + biggest bone jumps
        import numpy as np
        prev = {}; prevb = {}
        for fr in range(a, b + 1):
            sc.frame_set(fr); dg = bpy.context.evaluated_depsgraph_get(); row = {}
            for o in bpy.data.objects:
                if o.type != "MESH" or not o.name.startswith(act["prefix"]): continue
                ev = o.evaluated_get(dg); m = ev.to_mesh(); co = np.empty(len(m.vertices) * 3); m.vertices.foreach_get("co", co); ev.to_mesh_clear()
                co = co.reshape(-1, 3)
                if o.name in prev and len(prev[o.name]) == len(co): row[o.name.replace(act["prefix"] + "_", "")] = round(float(np.abs(co - prev[o.name]).max()), 4)
                prev[o.name] = co
            bones = {pb.name: (rig.matrix_world @ pb.tail) for pb in rig.pose.bones if pb.name.startswith(("upperarm", "lowerarm", "wrist", "head", "spine", "clavicle"))}
            jumps = sorted(((round((v - prevb[k]).length, 4), k) for k, v in bones.items() if k in prevb), reverse=True)[:3] if prevb else []
            prevb = bones
            print(json.dumps({"f": fr, "mesh": row, "bone_jumps": jumps}))
        sys.exit(0)
    for fr in range(a, b + 1):
        sc.frame_set(fr); cam = sc.camera; cw = cam.matrix_world.translation; fo = cam.data.dof.focus_object
        fd = (fo.matrix_world.translation - cw).length if fo else -1
        hd = rig.matrix_world @ rig.pose.bones["head"].head
        print(json.dumps({"f": fr, "cam": cam.name, "pos": [round(v, 4) for v in cw], "rot": [round(v, 4) for v in cam.matrix_world.to_euler()],
                          "focus": round(fd, 4), "head": [round(v, 4) for v in hd],
                          "lights": {o.name: round(o.data.energy, 2) for o in bpy.data.objects if o.type == "LIGHT" and (o.data.energy > 0 or o.name.startswith("catch"))},
                          "hidden": [o.name for o in bpy.data.objects if o.hide_render]}))
    sys.exit(0)
if opt("stills"):
    for t in [float(x) for x in opt("stills").split(",")]:
        sc.frame_set(int(round(t2f(t)))); sc.render.filepath = os.path.join(out, f"still_{t:06.2f}.jpg"); t0 = time.time()
        bpy.ops.render.render(write_still=True); print(json.dumps({"still": t, "s": round(time.time() - t0, 1)}))
else:
    a, b = float(opt("from", 0)), float(opt("to", F["duration"]))
    sc.frame_start, sc.frame_end = int(round(t2f(a))), int(round(t2f(b))) - 1
    sc.render.filepath = os.path.join(out, "f_"); t0 = time.time()
    bpy.ops.render.render(animation=True)
    n_ = sc.frame_end - sc.frame_start + 1
    print(json.dumps({"rendered": n_, "wall_s": round(time.time() - t0, 1), "s_per_frame": round((time.time() - t0) / n_, 2)}))
