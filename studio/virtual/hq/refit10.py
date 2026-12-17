"""Second pass for contacts found in the CP10 full-cast review."""
import sys
from pathlib import Path
import bpy
import numpy as np
from polish import refine, mixed, shift, weight, co, write


def fit(cid):
    body = bpy.data.objects[cid+'.body']
    if cid in ('D02','D08'):
        # Pull the lower blouse over the upper edge of the hip panel.
        shirt = bpy.data.objects[cid+'.shirt']
        p = co(shirt.data.vertices)
        p[:,2] -= .033*weight(p[:,2],p[:,2].min()+.13,p[:,2].min())
        write(shirt.data.vertices,p)
        shirt.data.update()
    if cid=='D08':
        # Recess the underlying face behind the blank shell across all morphs.
        p = mixed(body)
        x,y,z = p.T
        mask = weight(abs(x),.078,.044)*weight(y,-.084,-.125)*weight(z,1.41,1.465)*weight(z,1.624,1.573)
        delta = np.zeros_like(p)
        delta[:,1] = mask*.025
        shift(body,delta)
        bpy.data.objects['D08.porcelain'].location.y -= .005
    if cid=='C10':
        p = mixed(body)
        x,y,z = p.T
        delta = np.zeros_like(p)
        delta[:,1] = .027*weight(z,1.295,1.363)*weight(z,1.503,1.427)*weight(abs(x),.14,.047)*weight(y,-.057,-.098)
        shift(body,delta)
    if cid=='C09':
        for part in bpy.data.objects:
            if part.name.startswith('C09.pocket'):
                for v in part.data.vertices:
                    v.co.y -= .006
                part.data.update()
    if cid=='D07':
        obj = bpy.data.objects['D07.skirt']
        p = co(obj.data.vertices)
        p[:,0] *= .71
        p[:,1] *= .82
        write(obj.data.vertices,p)
        obj.data.update()


if __name__=='__main__':
    aid,cid = sys.argv[1:]
    refine(aid,cid)
    fit(cid)
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(bpy.data.filepath)),relative_remap=True)
