"""Make room under the blouse for the waistband on the heavy builds."""
import sys
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree
from polish import refine, weight, co, write

aid,cid = sys.argv[1:]
refine(aid,cid)
pants = bpy.data.objects[aid+'.trousers']
p = co(pants.data.vertices)
x,y,z = p.T
top = z.max()
waist = weight(z,top-.228,top-.085)
y += (.037 if cid=="A10" else .10)*waist*weight(y,-.102,-.27)
x *= 1-.042*waist*weight(y,-.04,-.14)
write(pants.data.vertices,p)
pants.data.update()
# Soften the abrupt change in curvature at the widest horizontal band.
shirt = bpy.data.objects[aid+'.shirt']
p = co(shirt.data.vertices)
x,y,z = p.T
if cid!="A10":
    y += .023*weight(y,-.195,-.305)*weight(z,top+.115,top)
write(shirt.data.vertices,p)
shirt.data.update()
# Reseat the discs on the evaluated blouse after the belly adjustment.
dg = bpy.context.evaluated_depsgraph_get()
tree = BVHTree.FromObject(shirt,dg)
for obj in bpy.data.objects:
    if not obj.name.startswith(aid+'.button'):
        continue
    coords = co(obj.data.vertices)
    x,y,z = coords.mean(0)
    pos,normal,_,_ = tree.ray_cast((x,-1,z),(0,1,0))
    if pos:
        coords[:,1] += pos.y-y-.001
        write(obj.data.vertices,coords)
        obj.data.update()
bpy.ops.wm.save_as_mainfile(filepath=str(Path(bpy.data.filepath)),relative_remap=True)
