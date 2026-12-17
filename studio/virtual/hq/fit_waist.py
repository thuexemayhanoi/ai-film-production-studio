"""Shrink a protruding trouser waistband under an oversized shirt (CP09 A10)."""
import os
from pathlib import Path
import sys
import bpy
from morph_math import smoothstep

aid = sys.argv[1]
path = Path(os.environ["STUDIO_ASSETS"])/"actors"/(aid+".blend")
bpy.ops.wm.open_mainfile(filepath=str(path))
pants = bpy.data.objects[aid+".trousers"]
top = max(v.co.z for v in pants.data.vertices)
for v in pants.data.vertices:
    w = smoothstep(top-.12,top-.035,v.co.z)*smoothstep(-.09,-.19,v.co.y)
    v.co.y += .029*w
pants.data.update()
bpy.ops.wm.save_as_mainfile(filepath=str(path))
