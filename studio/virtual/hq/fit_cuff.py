"""Restore the lower shin inside calf-length trousers when a mask ends at the cuff."""
import os
from pathlib import Path
import sys
import bpy

aid = sys.argv[1]
path = Path(os.environ["STUDIO_ASSETS"])/"actors"/(aid+".blend")
bpy.ops.wm.open_mainfile(filepath=str(path))
body = bpy.data.objects[aid+".body"]
shin = {g.index for g in body.vertex_groups if g.name.startswith("lowerleg02.")}
indices = [v.index for v in body.data.vertices if any(g.group in shin and g.weight>.35 for g in v.groups)]
if not indices:
    raise ValueError("Shin groups missing")
body.vertex_groups["hq_covered"].remove(indices)
bpy.ops.wm.save_as_mainfile(filepath=str(path))
