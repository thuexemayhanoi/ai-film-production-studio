"""Cycles spot check of portable animation and packed materials. Requires only bpy."""
import argparse
import math
from pathlib import Path

import bpy
from mathutils import Vector

parser = argparse.ArgumentParser()
parser.add_argument("blend",type=Path)
parser.add_argument("out",type=Path)
parser.add_argument("--frames",type=int,nargs="+",default=range(1,68))
parser.add_argument("--samples",type=int,default=4)
args = parser.parse_args()
bpy.ops.wm.open_mainfile(filepath=str(args.blend.resolve()))
args.out.mkdir(parents=True,exist_ok=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = args.samples
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 3
sc.cycles.diffuse_bounces = 1
sc.cycles.glossy_bounces = 1
sc.render.use_persistent_data = True
sc.render.resolution_x,sc.render.resolution_y = 480,360
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"
rig = next(o for o in sc.objects if o.type=="ARMATURE")
h = rig["hq_eye_z"]/.935
edge,seat = rig["qa_seat_edge_z_m"]
sc.world = bpy.data.worlds.new("Studio")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.11,.155,.22,1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = .55


def block(xyz,size,rgb,bevel=0):
    bpy.ops.mesh.primitive_cube_add(size=1,location=xyz)
    obj = bpy.context.object
    obj.scale = size
    bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
    obj.data.materials.append(bpy.data.materials.new("matte"))
    obj.active_material.use_nodes = True
    bsdf = obj.active_material.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb,1)
    bsdf.inputs["Roughness"].default_value = .81
    if bevel:
        mod = obj.modifiers.new("Rounded edge","BEVEL")
        mod.width = bevel
        mod.segments = 3
    return obj


def aim(obj,xyz,at):
    obj.location = xyz
    obj.rotation_euler = (Vector(at)-Vector(xyz)).to_track_quat("-Z","Y").to_euler()


block((0,0,-.05),(80,80,.10),(.12,.125,.13))
wood = (.24,.091,.046)
props = [block((0,edge+.095*h,seat-.02),(.27*h,.19*h,.04),wood,.009)]
for x in (-1,1):
    for y in (-1,1):
        props.append(block((x*.11*h,edge+(.095+y*.07)*h,(seat-.04)/2),
                           (.038,.038,seat-.04),wood,.003))
sc.frame_set(47)
tip = rig.matrix_world @ rig.pose.bones["finger2-3.R" if rig.get("hq_revision")=="CP10" else "finger3-3.R"].tail
if "qa_switch_xyz" in rig:
    tip = Vector(rig["qa_switch_xyz"])
switch = block(tip+Vector((0,-.013,0)),(.08,.026,.08),(.92,.38,.03),.009)
post = block((tip.x,tip.y-.043,tip.z*.51),(.115,.034,tip.z*1.02+.09),(.06,.085,.10),.005)
for pos,power,size,col in [((-.95,-1.32,1.5),230,1.2,(1.,.84,.69)),((.8,.8,1.55),270,1.,(.66,.8,1.)),
                           ((.9,-1.26,.85),95,1.2,(.82,.91,1.))]:
    bpy.ops.object.light_add(type="AREA")
    obj = bpy.context.object
    aim(obj,Vector(pos)*h,(0,0,.66*h))
    obj.data.energy = power*.51*(h/1.6)**2
    obj.data.size = size*h
    obj.data.color = col
bpy.ops.object.camera_add()
cam = sc.camera = bpy.context.object
cam.data.lens = 55
for f in args.frames:
    path = args.out/f"{f:03d}.png"
    if path.is_file() and path.stat().st_size > 1024:
        continue
    sc.frame_set(f)
    for obj in props:
        obj.hide_render = not 26<=f<=40
    switch.hide_render = post.hide_render = not 41<=f<=51
    if f>=52:
        target = Vector((0,-.07,rig["hq_eye_z"]-.018))
        aim(cam,target+Vector((-.16,-.75,.03)),target)
    else:
        target = Vector((0,rig.matrix_world.translation.y,h*.5))
        if 26<=f<=40:
            target.y += .08*h
        if 41<=f<=51:
            target.y -= .13*h
        delta = ((-.44,-2.36,.12) if f<=5 else (-2.17,-1.03,.22))
        aim(cam,target+Vector(delta)*h,target)
    sc.render.filepath = str(path.resolve())
    bpy.ops.render.render(write_still=True)
