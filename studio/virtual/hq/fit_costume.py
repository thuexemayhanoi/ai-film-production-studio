"""Small, role-specific adjustments to the already fitted CP09 .blend."""
from pathlib import Path
import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix
from morph_math import smoothstep


def open_brim(hat):
    # primitive_cone_add closes both ends. A solid bottom casts an opaque disc
    # across the eye line. Keep the top, open the wide end and tilt it back.
    bm = bmesh.new()
    bm.from_mesh(hat.data)
    bottom = [f for f in bm.faces if len(f.verts) > 4 and f.normal.z < -.99]
    if len(bottom) != 1:
        raise ValueError("Unexpected hat topology")
    bmesh.ops.delete(bm, geom=bottom, context="FACES_ONLY")
    bm.to_mesh(hat.data)
    bm.free()
    hat.data.transform(Matrix.Rotation(math.radians(-10), 4, 'X'))
    hat.data.update()


def enamel(teeth):
    # Select the low-saturation enamel in the original UV map. Preserve the
    # original gum texture, including its alpha, and the dielectric highlights.
    tree = teeth.active_material.node_tree
    bsdf = tree.nodes["Principled BSDF"]
    source = bsdf.inputs["Base Color"].links[0].from_socket
    sep = tree.nodes.new("ShaderNodeSeparateColor")
    sep.mode = 'HSV'
    tree.links.new(source, sep.inputs[0])
    mask = tree.nodes.new("ShaderNodeMapRange")
    mask.inputs[1].default_value = .20
    mask.inputs[2].default_value = .55
    mask.inputs[3].default_value = 1.
    mask.inputs[4].default_value = 0.
    tree.links.new(sep.outputs[1], mask.inputs[0])
    dye = tree.nodes.new("ShaderNodeMixRGB")
    dye.blend_type = 'MULTIPLY'
    dye.inputs[2].default_value = (.052, .026, .018, 1.)
    tree.links.new(mask.outputs[0], dye.inputs[0])
    tree.links.new(source, dye.inputs[1])
    tree.links.new(dye.outputs[0], bsdf.inputs["Base Color"])
    teeth["enamel_tint"] = (.22, .15, .12)


def overlap(skirt):
    # D13 has a stretched torso. Blend the extended panel back into the
    # original loft well above the hem. Keep ring topology for the pose solver.
    top = max(v.co.z for v in skirt.data.vertices)
    for v in skirt.data.vertices:
        w = smoothstep(top-.32,top,v.co.z)
        v.co.z += .135*w
        v.co.x *= 1-.19*w
        v.co.y *= 1-.10*w
    skirt.data.update()


aid = sys.argv[1]
path = Path(os.environ["STUDIO_ASSETS"])/"actors"/(aid+".blend")
bpy.ops.wm.open_mainfile(filepath=str(path))
if aid == "A19":
    enamel(bpy.data.objects[aid+".teeth_base"])
elif aid == "D13":
    overlap(bpy.data.objects[aid+".skirt"])
else:
    open_brim(bpy.data.objects[aid+".non_la"])
bpy.ops.wm.save_as_mainfile(filepath=str(path))
