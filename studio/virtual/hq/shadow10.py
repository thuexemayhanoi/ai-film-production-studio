"""The silent silhouette should never articulate a line in a shared clip."""
import sys
import bpy
from polish import refine

aid,cid = sys.argv[1:]
refine(aid,cid)
for obj in bpy.data.objects:
    keys = getattr(obj.data,'shape_keys',None)
    if keys:
        for k in keys.key_blocks:
            if k.name.startswith(('jawOpen','viseme_','mouth','tongue')):
                k.mute = True
bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,relative_remap=True)
