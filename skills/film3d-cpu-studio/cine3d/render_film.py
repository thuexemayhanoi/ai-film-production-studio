"""Cine3D · Blender/Cycles CPU film runner (upgrade path: MPFB2 actors + Poly Haven sets + Rhubarb lip sync).

usage: python render_film.py <film.json> [--stills t,t,..] [--from s --to s] [--out DIR] [--q draft|final]
The film folder (script, voice, lips, film.json) stays private and is never committed.
film.json keys: fps, duration, set{name,args}, actor{blend,prefix,base_pose,hip}, acting[{t,pose}], face[{t,keys}],
lines[{t,lips}], blink{seed,every}, breath, shots[{t0,t1,from,to,from2,to2,lens,fstop,focus}], render{...}.
"""
import bpy, importlib, json, math, os, random, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "sets"))
import scene_lib as L
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
film_path = next(a for a in argv if a.endswith(".json"))
def opt(k, d=None):
    return argv[argv.index("--" + k) + 1] if "--" + k in argv else d
F = json.load(open(film_path)); FD = os.path.dirname(os.path.abspath(film_path)); fps = F.get("fps", 24)
q = opt("q", "final"); out = opt("out", os.path.join(FD, "frames"))
t_start = time.time()

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
R = dict(F.get("render", {})); R.update(F.get("render_" + q, {}))
L.cycles(sc, R.get("w", 1920), R.get("h", 1080), samples=R.get("samples", 64), threshold=R.get("threshold", 0.02), fps=fps,
         bounces=R.get("bounces", 4))
sc.frame_start, sc.frame_end = 1, int(round(F["duration"] * fps))
sc.view_settings.exposure = R.get("exposure", 0.0)
for _k, _v in R.get("cycles", {}).items(): setattr(sc.cycles, _k, _v)

setmod = importlib.import_module(F["set"]["name"])
args = {k: (os.path.join(FD, v) if isinstance(v, str) and v.endswith((".jpg", ".png")) else v) for k, v in F["set"].get("args", {}).items()}
A = setmod.build(sc, **args)

# ---------- actor ----------
act = F["actor"]
rig, body = L.append_actor(os.path.join(FD, act["blend"]), act["prefix"])
L.subdiv_body(body, 1)
base = json.load(open(os.path.join(HERE, "poses", act["base_pose"] + ".json")))["pose"]
L.rest(rig); L.apply_pose(rig, base)
hip = rig.matrix_world @ rig.pose.bones["upperleg01.L"].head
tgt = Vector(act.get("hip", A["seat_hip"])); rig.location.z += tgt.z - hip.z; rig.location.y += tgt.y - hip.y
bpy.context.view_layer.update()
face_meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(act["prefix"]) and o.data.shape_keys]


def t2f(t): return 1 + t * fps


# acting: every key = base pose + deltas, keyed on all bones (smooth Bezier between keys)
breath = F.get("breath", 0.0)
keys = sorted(F.get("acting", [{"t": 0, "pose": []}]), key=lambda k: k["t"])
for k in keys:
    L.rest(rig); L.apply_pose(rig, base); L.apply_pose(rig, k.get("pose", []))
    L.key_pose(rig, t2f(k["t"]), skip={"spine03"})
# breathing: spine03 is never keyed; a driver adds a slow chest rise (4.2 s cycle)
if breath:
    pb = rig.pose.bones["spine03"]; pb.rotation_mode = "QUATERNION"
    d = pb.driver_add("rotation_quaternion", 1).driver; d.type = "SCRIPTED"
    d.expression = f"sin(frame/{fps}*6.2832/4.2)*{breath}"
# smooth interpolation
for fc in L.fcurves(rig):
    for kp in fc.keyframe_points:
        kp.interpolation = "BEZIER"; kp.easing = "AUTO"; kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"

# ---------- face: expressions, blinks, gaze, lip sync ----------
def key_shape(name, f, v):
    for o in face_meshes:
        kb = o.data.shape_keys.key_blocks.get(name)
        if kb: kb.value = v; kb.keyframe_insert("value", frame=f)

for fk in F.get("face", []):
    for name, v in fk["keys"].items(): key_shape(name, t2f(fk["t"]), v)
rnd = random.Random(F.get("blink", {}).get("seed", 7)); t = 1.2
while t < F["duration"] - 0.3:
    for name in ("eyeBlinkLeft", "eyeBlinkRight"):
        key_shape(name, t2f(t - 0.06), 0.0); key_shape(name, t2f(t + 0.04), 1.0); key_shape(name, t2f(t + 0.16), 0.0)
    t += rnd.uniform(*F.get("blink", {}).get("every", [2.4, 4.6]))
lip_names = sorted({k for m in L.RHUBARB_MAP.values() for k in m})
for ln in F.get("lines", []):
    cues = json.load(open(os.path.join(FD, ln["lips"])))["mouthCues"]
    curves = L.lipsync_curves(cues, ln["t"], fps, gain=ln.get("gain", 0.85))
    s0, s1 = ln["t"] - 0.1, ln["t"] + cues[-1]["end"] + 0.1
    for name in lip_names: key_shape(name, t2f(s0), 0.0)
    for name, seq in curves.items():
        for f, v in seq: key_shape(name, f + 1, v)
    for name in lip_names: key_shape(name, t2f(s1), 0.0)

# ---------- cameras ----------
head_empty = bpy.data.objects.new("focus_head", None); sc.collection.objects.link(head_empty)
head_empty.parent = rig; head_empty.parent_type = "BONE"; head_empty.parent_bone = "head"
def pt(spec, frame):
    """A point: [x,y,z] or {"bone": name, "off": [dx,dy,dz]} evaluated on the animated rig at `frame`."""
    if isinstance(spec, dict):
        sc.frame_set(int(round(frame))); pb = rig.pose.bones[spec.get("bone", "head")]
        return tuple(rig.matrix_world @ ((pb.head + pb.tail) / 2) + Vector(spec.get("off", (0, 0, 0))))
    return tuple(spec)

sc.frame_set(1); hb = rig.pose.bones["head"]
print(json.dumps({"head_at_t0": [round(v, 3) for v in rig.matrix_world @ hb.head]}))
for i, s in enumerate(F["shots"]):
    s = dict(s); f0_, f1_ = t2f(s["t0"]), t2f(s["t1"])
    for k in ("from", "from2"):
        if k in s and isinstance(s[k], dict): s[k] = pt(s[k], f0_ if k == "from" else f1_)
    s["to"] = pt(s["to"], f0_)
    if "to2" in s: s["to2"] = pt(s["to2"], f1_)
    cam = L.camera(f"shot{i+1}", s["from"], s["to"], lens=s.get("lens", 35),
                   dof=head_empty if s.get("focus", "head") == "head" else s.get("focus"), fstop=s.get("fstop", 2.8))
    f0, f1 = t2f(s["t0"]), t2f(s["t1"])
    if "from2" in s:
        cam.keyframe_insert("location", frame=f0); cam.keyframe_insert("rotation_euler", frame=f0)
        cam.location = s["from2"]; L.look_at(cam, s.get("to2", s["to"]))
        cam.keyframe_insert("location", frame=f1); cam.keyframe_insert("rotation_euler", frame=f1)
        for fc in L.fcurves(cam):
            for kp in fc.keyframe_points: kp.interpolation = "SINE"; kp.easing = "EASE_IN_OUT"
    m = sc.timeline_markers.new(f"s{i+1}", frame=int(round(f0))); m.camera = cam
sc.camera = bpy.data.objects["shot1"]; sc.frame_set(1)
print(json.dumps({"setup_s": round(time.time() - t_start, 1), "frames": sc.frame_end}))

# ---------- render ----------
os.makedirs(out, exist_ok=True)


def principled_nodes():
    seen = set()
    def walk(nt):
        if nt is None or nt.name in seen: return
        seen.add(nt.name)
        for n in nt.nodes:
            if n.type == "BSDF_PRINCIPLED": yield n
            if n.type == "GROUP": yield from walk(n.node_tree)
    for m in bpy.data.materials:
        if m.use_nodes: yield m, from_list(walk(m.node_tree))

def from_list(g): return list(g)


def apply_cfg(c):
    cy = sc.cycles
    for k, v in c.items():
        if k in ("name", "sss", "res", "hide", "prefilter"): continue
        setattr(cy, k, v)
    if "prefilter" in c: cy.denoising_prefilter = c["prefilter"]
    for o in bpy.data.objects:
        o.hide_render = any(h in o.name for h in c.get("hide", []))
    if "res" in c: sc.render.resolution_x, sc.render.resolution_y = c["res"]
    if "sss" in c:
        for m, nodes in principled_nodes():
            for n in nodes:
                if n.inputs["Subsurface Weight"].default_value > 0 or n.inputs["Subsurface Weight"].is_linked:
                    if not hasattr(n, "_sss0"): pass
                    if not c["sss"]:
                        for l in list(n.inputs["Subsurface Weight"].links): m.node_tree.links.remove(l) if l in m.node_tree.links.values() else None
                        n.inputs["Subsurface Weight"].default_value = 0.0


if opt("bench"):
    cfgs = json.load(open(opt("bench")))
    for t in [float(x) for x in opt("at", "16.2").split(",")]:
        sc.frame_set(int(round(t2f(t))))
        for c in cfgs:
            apply_cfg(c); sc.render.filepath = os.path.join(out, f"bench_{t:05.1f}_{c['name']}.jpg"); t0 = time.time()
            bpy.ops.render.render(write_still=True)
            print(json.dumps({"bench": c["name"], "t": t, "s": round(time.time() - t0, 1)}), flush=True)
    sys.exit(0)
if opt("stills"):
    for t in [float(x) for x in opt("stills").split(",")]:
        f = int(round(t2f(t))); sc.frame_set(f)
        sc.render.filepath = os.path.join(out, f"still_{t:06.2f}.jpg"); t0 = time.time()
        bpy.ops.render.render(write_still=True); print(json.dumps({"still": t, "s": round(time.time() - t0, 1)}))
else:
    a, b = float(opt("from", 0)), float(opt("to", F["duration"]))
    sc.frame_start, sc.frame_end = int(round(t2f(a))), int(round(t2f(b))) - 1
    sc.render.filepath = os.path.join(out, "f_"); t0 = time.time()
    bpy.ops.render.render(animation=True)
    n = sc.frame_end - sc.frame_start + 1
    print(json.dumps({"rendered": n, "wall_s": round(time.time() - t0, 1), "s_per_frame": round((time.time() - t0) / n, 2)}))
