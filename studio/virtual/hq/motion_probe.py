"""Offscreen mesh dailies. Use Cycles separately to judge skin, strand hair and lighting.
Run with bpy + ModernGL + Pillow via cast_library/offline.py motion.
"""
import json
import math
import os
from pathlib import Path
import subprocess
import sys

import bpy
from mathutils import Vector, Matrix
import moderngl
import numpy as np
from PIL import Image, ImageDraw

from actions import Actions

SIZE = 448
FPS = 10
CLIPS = [("stand", 5), ("walk", 12), ("run", 8), ("sit", 15), ("touch", 11), ("face", 16)]


def material(obj, spec):
    name = obj.name.split(".", 1)[-1]
    if name == "body":
        return (.78, .54, .41)
    if name.startswith("teeth"):
        return tuple(obj.get("enamel_tint", (.97, .93, .85)))
    if name.startswith("tongue"):
        return (.63, .17, .19)
    if "poly" in name:
        return (.44, .39, .34)
    if name.startswith("shoe"):
        return (.19, .18, .17)
    if name in ("shirt", "trousers", "skirt"):
        rgb = spec.get("outfit", {}).get("shirt" if name == "skirt" else name, {}).get("color", "#475269")
        return tuple(max(.14, c/255) for c in bytes.fromhex(rgb.lstrip("#")))
    if name == spec.get("hair"):
        return tuple(max(.12, math.sqrt(c)) for c in spec.get("hair_tint") or [.03]*3)
    return (.14, .12, .13)


def vertices(mesh):
    p = np.empty((len(mesh.vertices), 3), dtype="f")
    mesh.vertices.foreach_get("co", p.ravel())
    return p


class Renderer:
    def __init__(self):
        self.gl = moderngl.create_standalone_context(backend="egl")
        self.fbo = self.gl.simple_framebuffer((SIZE, SIZE))
        self.fbo.use()
        self.gl.enable(moderngl.DEPTH_TEST)
        self.program = self.gl.program(vertex_shader="""#version 330
            uniform mat4 model, view;
            in vec3 pos, norm;
            out vec3 N, P;
            void main() {
                N = mat3(model)*norm;
                vec4 p = model*vec4(pos,1);
                P = p.xyz;
                gl_Position = view*p;
            }""", fragment_shader="""#version 330
            in vec3 N, P;
            uniform vec3 diff;
            out vec4 color;
            void main() {
                vec3 n=normalize(N);
                float lum=.47+.54*max(0.,dot(n,normalize(vec3(-.6,-.8,1.))));
                lum+=.28*max(0.,dot(n,normalize(vec3(.5,1.,.35))));
                vec3 albedo=diff;
                if(diff.r<0.) {
                    vec2 a=abs(fract(P.xy*4.)-.5);
                    albedo=mix(vec3(.21,.26,.31),vec3(.35,.41,.48),step(.483,max(a.x,a.y)));
                }
                color=vec4(albedo*lum,1.);
            }""")
        self.cache = {}

    def begin(self, at, direction, height):
        self.fbo.clear(.11, .145, .19, 1)
        eye = Vector(at)+Vector(direction).normalized()*4
        view = Matrix.LocRotScale(eye,(Vector(at)-eye).to_track_quat("-Z","Y"), None).inverted()
        proj = Matrix.Diagonal((2/height, 2/height, -.1, 1.))
        self.program["view"].write(np.array(proj @ view, dtype="f").T.copy())

    def draw(self, o, rgb):
        mesh = o.data
        if not mesh.vertices or not mesh.polygons:
            return
        pos = vertices(mesh)
        if o.name not in self.cache:
            tris = np.empty(len(mesh.loop_triangles)*3, dtype="i")
            mesh.loop_triangles.foreach_get("vertices", tris)
            idx = self.gl.buffer(tris)
            buf = self.gl.buffer(reserve=pos.nbytes*2)
            vao = self.gl.vertex_array(self.program, [(buf, "3f 3f", "pos", "norm")], idx)
            self.cache[o.name] = (vao, buf, idx)
        vao, buf, idx = self.cache[o.name]
        normals = np.empty_like(pos)
        mesh.vertices.foreach_get("normal", normals.ravel())
        buf.write(np.concatenate([pos, normals], axis=1))
        self.program["model"].write(np.array(o.matrix_world, dtype="f").T.copy())
        self.program["diff"].value = rgb
        vao.render()
        return pos

    def frame(self):
        return Image.frombytes("RGB", (SIZE,SIZE), self.fbo.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)


def box(name, loc, size):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    obj = bpy.context.object
    obj.name = name
    obj.scale = size
    return obj


def main(aid, out):
    bpy.ops.wm.open_mainfile(filepath=str(Path(os.environ["STUDIO_ASSETS"])/"actors"/(aid+".blend")))
    rig = next(o for o in bpy.data.objects if o.type=="ARMATURE")
    body = next(o for o in bpy.data.objects if o.name.endswith(".body"))
    spec = json.loads(rig["hq_spec"])
    for obj in bpy.data.objects:
        for mod in obj.modifiers:
            if mod.type == "PARTICLE_SYSTEM":
                mod.show_viewport = False
    act = Actions(rig, body)
    h = rig["hq_eye_z"]/.935
    meshes = [(o,material(o,spec)) for o in bpy.data.objects if o.type=="MESH" and not o.hide_render]
    # Zero the sole once at rest. Do not re-ground individual gait frames.
    rig.matrix_world = act.pose("stand", 0)
    dg = bpy.context.evaluated_depsgraph_get()
    sole = min((o.matrix_world @ v.co).z for o, _ in meshes
               for v in o.evaluated_get(dg).data.vertices)
    act.rt.bind.translation.z -= sole
    from robe import Robe
    robes = [Robe(rig, obj) for obj,_ in meshes if obj.name.endswith(".skirt")]
    from shaded import Studio
    gl = Studio(SIZE,spec,aid)
    floor = box("grid", (0,0,-.05), (12,12,.1))
    seat_z = (act.hip-act.lengths[0]*.99)*act.scale - .048*h
    stool = box("seat", (0,act.lengths[0]*act.scale,seat_z/2), (.27*h,.19*h,seat_z))
    # Solve pelvis height against a fixed seat. Limit correction: a hanging
    # garment must not lift the entire actor above the stool.
    for _ in range(2):
        rig.matrix_world = act.pose("sit", .5)
        dg = bpy.context.evaluated_depsgraph_get()
        gaps = []
        for obj, _ in meshes:
            if not obj.name.endswith((".body", ".trousers", ".shirt", ".female_elegantsuit01")):
                continue
            ob = obj.evaluated_get(dg)
            m = np.asarray(ob.matrix_world)
            x,y,z = m[:3,:3] @ vertices(ob.data).T + m[:3,3:4]
            points = z[(np.abs(x)<stool.scale.x/2)&(np.abs(y-stool.location.y)<stool.scale.y/2)]
            if len(points):
                gaps.append(points.min()-seat_z)
        if not gaps:
            break
        adjust = act.sit_adjust + (min(gaps)-.001)/act.scale
        act.sit_adjust = max(-.075 if spec.get("mh_clothes") else -.035, min(.035, adjust))

    def bone(name):
        return rig.matrix_world @ rig.pose.bones[name].tail
    rig.matrix_world = act.pose("touch", .6)
    bpy.context.view_layer.update()
    def fingertip():
        # Measure contact on the deformed skin near the distal phalanx.
        ob = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
        p = vertices(ob.data)
        m = np.asarray(ob.matrix_world)
        world = p @ m[:3,:3].T + m[:3,3]
        distance = np.linalg.norm(world-np.array(bone("finger2-3.R")),axis=1)
        near = world[distance < .025]
        if not len(near):
            raise ValueError("Index fingertip outside the visible mesh")
        return Vector(near[np.argmin(near[:,1])])
    tip = fingertip()
    switch = box("contact", (tip.x,tip.y-.013,tip.z), (.08,.026,.08))
    log = []
    proc = subprocess.Popen(["ffmpeg","-loglevel","error","-y","-f","rawvideo","-pixel_format","rgb24",
        "-video_size",f"{SIZE}x{SIZE}","-framerate",str(FPS),"-i","pipe:0","-vf","scale=out_color_matrix=bt709",
        "-vcodec","libx264","-threads","1","-preset","veryfast","-crf","16","-pix_fmt","yuv420p",
        "-colorspace","bt709","-color_primaries","bt709","-color_trc","bt709","-movflags","+faststart",
        str(out/"motion.mp4")], stdin=subprocess.PIPE)
    for action, count in CLIPS:
        last = {}
        for f in range(count):
            t = f/(count if action in ("walk","run") else count-1)
            rig.matrix_world = act.pose(action, t)
            bpy.context.view_layer.update()
            if robes:
                inv = rig.matrix_world.inverted()
                front = inv @ Vector((0,stool.location.y-stool.scale.y/2,seat_z))
                for robe in robes:
                    robe.pose((front.y,front.z) if action=="sit" else None)
                bpy.context.view_layer.update()
            dg = bpy.context.evaluated_depsgraph_get()
            close = action=="face"
            side = action in ("sit","walk","run")
            if close:
                gl.begin((0,-.045,rig["hq_eye_z"]-.02), (-.12,-1,.04), .51 if aid=="D14" else .36)
            else:
                gl.begin((0,-act.travel,h*.5), (-1,-.48,.12) if side or action=="touch" else (-.56,-1,.08), h*1.27)
            gl.draw(floor, (-1,0,0))
            if action=="sit":
                gl.draw(stool, (.64,.38,.19))
            contact = (fingertip()-tip).length if action=="touch" else math.inf
            if action=="touch":
                gl.draw(switch, (.13,.95,.56) if contact<.01 else (1,.5,.13))
            foot = math.inf
            seat_gap = math.inf
            penetration=0.
            for obj, rgb in meshes:
                o = obj.evaluated_get(dg)
                p = gl.draw(o, rgb)
                if p is None:
                    continue
                m = np.array(o.matrix_world,dtype="f")
                z = p @ m[2,:3]+m[2,3]
                foot = min(foot, float(z.min()))
                if action=="touch":
                    x = p @ m[0,:3]+m[0,3]
                    y = p @ m[1,:3]+m[1,3]
                    hits = y[(np.abs(x-tip.x)<.04)&(np.abs(z-tip.z)<.04)&(y>tip.y-.026)]
                    if len(hits):
                        penetration = max(penetration,tip.y-float(hits.min()))
                if action=="sit":
                    y = p @ m[1,:3]+m[1,3]
                    x = p @ m[0,:3]+m[0,3]
                    selected = z[(np.abs(x)<stool.scale.x/2)&(np.abs(y-stool.location.y)<stool.scale.y/2)]
                    if len(selected):
                        seat_gap = min(seat_gap, float(selected.min())-seat_z)
            planted = {s:bone("lowerleg02."+s) for s in act.planted}
            slide = max(((v-last[k]).length for k,v in planted.items() if k in last),default=0.)
            last = planted
            row = dict(action=action, frame=f, floor_mm=round(foot*1000,1), ankle_step_mm=round(slide*1000,1))
            if action=="sit" and math.isfinite(seat_gap):
                row["seat_mm"] = round(float(seat_gap)*1000,1)
            if action=="touch":
                row["switch_penetration_mm"] = round(penetration*1000,1)
                row["target_mm"] = round(contact*1000,1)
            log.append(row)
            img = gl.frame()
            ImageDraw.Draw(img).text((12,10), f"{rig.get('cast_id',aid)}    {action.upper()}    {f+1}/{count}    |    CP10", fill="white")
            proc.stdin.write(img.tobytes())
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError("ffmpeg")
    (out/"metrics.json").write_text(json.dumps(dict(switch_xyz=list(tip),sole_offset_m=sole, seat_adjust_m=float(act.sit_adjust), backend=gl.gl.info["GL_RENDERER"], fps=FPS, frames=log), indent=1))


if __name__ == "__main__":
    main(sys.argv[1], Path(sys.argv[2]))
