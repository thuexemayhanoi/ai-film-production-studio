"""Non-destructive second pass on a fitted CP09 rig. Basis and all relative
keys receive the same rest displacement, preserving identity and speech deltas.
"""
import sys
import os
from pathlib import Path
import math
import json
import bpy
import numpy as np
from mathutils import Vector, Matrix


def co(points):
    arr = np.empty((len(points),3),np.float32)
    points.foreach_get('co',arr.ravel())
    return arr


def write(points, arr):
    points.foreach_set('co',np.ascontiguousarray(arr,dtype='f').ravel())


def weight(x,lo,hi):
    t = np.clip((x-lo)/(hi-lo),0,1)
    return t*t*(3-2*t)


def mixed(obj):
    vis = [m.show_viewport for m in obj.modifiers]
    for m in obj.modifiers:
        m.show_viewport = False
    dg = bpy.context.evaluated_depsgraph_get()
    p = co(obj.evaluated_get(dg).data.vertices)
    for m,v in zip(obj.modifiers,vis):
        m.show_viewport = v
    return p


def shift(obj,delta):
    for k in obj.data.shape_keys.key_blocks:
        write(k.data,co(k.data)+delta)
    write(obj.data.vertices,co(obj.data.shape_keys.key_blocks[0].data))
    obj.data.update()


def face(rig,body,spec,cid):
    if cid in ("D08","D09","D13"):
        return
    eye = rig.data.bones['eye.L'].head_local
    size = max(.76, min(1.18, eye.x/.032))
    for ob in rig.children:
        brow = '.eyebrow' in ob.name
        if not (brow or ob == body):
            continue
        p = mixed(ob)
        x,y,z = (p.T-np.array([[0],[eye.y],[eye.z]]))/size
        w = np.abs(x)
        d = np.zeros_like(p)
        # Rounded transition from gonion to chin, well outside the lips.
        factor = .103 if cid in ("A11","C07","B01","A07","C02","A03") else .056
        if not brow:
            falloff = weight(z,-.006,-.055)*weight(z,-.145,-.093)*weight(y,.115,.025)
            d[:,0] -= p[:,0]*factor*falloff*weight(w,.027,.061)
        # Lift only the medial brow at rest when its ends already slope upward.
        upper = weight(z,.004,.017)*weight(z,.059,.027)*weight(y,.035,.009)
        inner = weight(w,.051,.014)
        if brow:
            upper = np.ones_like(z)
        d[:,2] += size*upper*inner*(.0038 if cid in ('A01','B03','B06','A15','C06') else .0014)
        shift(ob,d)
        key = ob.data.shape_keys.key_blocks.get("browInnerUp")
        if key:
            raised = co(key.data)
            raised[:,2] += size*upper*inner*.0072
            raised[:,1] -= size*upper*inner*.0008
            write(key.data,raised)
        ob.data.update()
    for ob in rig.children:
        if '.teeth' in ob.name:
            # The lower incisors rose above the lower lip in the open vowel.
            points = mixed(ob)
            center = np.median(points[:,2])
            d = np.zeros_like(points)
            d[:,1] = size*.0016
            d[:,2] = size*(weight(points[:,2], center-.003, center+.002)-1)*.0018
            shift(ob,d)


def shader(obj, cid, spec):
    if obj.type not in ('MESH','CURVES') or not obj.active_material:
        return
    tree = obj.active_material.node_tree
    if not tree:
        return
    for n in list(tree.nodes):
        if n.type=='GROUP' and obj.name.endswith('.body'):
            for param,value in [('SSS strength',.085),('Pore strength',.76),('colorMixInStrength',.125),
                                ('Roughness',.53),('Contrast',.11),('Brightness',-.012)]:
                if param in n.inputs:
                    n.inputs[param].default_value=value
            for h in n.node_tree.nodes:
                if h.type=="HUE_SAT":
                    h.inputs['Saturation'].default_value = .82 if spec['macro']['age']>.57 else .94
        if cid.startswith("D") and cid!='D09' and obj.name.endswith('.body'):
            if n.type=='MIX_SHADER' and not n.inputs[0].is_linked:
                n.inputs[0].default_value *= .60
            if n.type=='EMISSION':
                n.inputs['Strength'].default_value *= .35
        if obj.name.endswith('high-poly') and not spec.get('fx',{}).get('eye'):
            if n.type=='HUE_SAT':
                n.inputs['Value'].default_value=.84
            if n.type=='BSDF_PRINCIPLED':
                n.inputs['Roughness'].default_value=.18
                n.inputs['Coat Weight'].default_value=.28
        if obj.name.endswith('.teeth_base') and cid=='A19' and n.type=='MIX_RGB' and n.blend_type=='MULTIPLY':
            n.inputs[2].default_value = (.11,.06,.035,1.)
        if obj.type=='CURVES' and n.type=='BSDF_HAIR_PRINCIPLED':
            n.inputs['Roughness'].default_value=.39
            n.inputs['Random Roughness'].default_value=.31
            n.inputs['IOR'].default_value=1.48
    for ps in obj.particle_systems:
        if 'beard' in ps.name:
            ps.settings.radius_scale *= .73
            ps.settings.hair_length *= .84


def groom(obj):
    # Lift selected flyaways normal to the guide cap. Correlated arc per
    # strand, with both the root and the first tangent left in place.
    data=obj.data
    attr=data.attributes["position"].data
    points=np.empty((len(attr),3),'f')
    attr.foreach_get('vector',points.ravel())
    offsets=np.array([c.first_point_index for c in data.curves]+[len(attr)])
    count=np.diff(offsets)
    phase=(np.arange(len(points))-np.repeat(offsets[:-1],count))/np.repeat(np.maximum(count-1,1),count)
    vec=points-np.array((0.,np.median(points[:,1]),np.quantile(points[:,2],.56)))
    vec[:,2]=np.maximum(0.,vec[:,2])
    vec/=np.maximum(.001,np.linalg.norm(vec,axis=1)[:,None])
    rnd=np.random.default_rng(101)
    lift=np.repeat(rnd.uniform(.0007,.0045,len(count))*(1+1.25*(rnd.random(len(count))<.07)),count)
    points+=vec*(lift*phase**1.6)[:,None]
    attr.foreach_set('vector',points.ravel())
    data.update_tag()


def garment(rig, obj, cid):
    p=co(obj.data.vertices)
    x,y,z=p.T
    width=abs(rig.data.bones["upperarm01.L"].head_local.x)
    neck=rig.data.bones["neck01"].head_local.z
    # Narrow the standing collar. Do not pull along the sleeves or shoulder.
    w=weight(z,neck-.16,neck-.04)*weight(abs(x),width*.92,width*.55)
    x*=1-.18*w
    z-=.009*w*weight(abs(x),.042,.077)
    if cid in ('A10','A15','C04'):
        # Short, smooth transition over the waistband.
        waist=rig.data.bones['spine04'].head_local.z
        low=weight(z,waist+.15,waist-.04)*weight(abs(x),.28,.13)
        y+=.018*weight(y,-.125,-.22)*low
    write(obj.data.vertices,p)
    obj.data.update()


def refine(aid,cid):
    prev = Path(os.environ['CP09_ASSETS'])/'actors'/(aid+'.blend')
    dest = Path(os.environ['STUDIO_ASSETS'])/'actors'/(aid+'.blend')
    if dest.resolve()==prev.resolve():
        raise ValueError("Use a separate output directory")
    bpy.ops.wm.open_mainfile(filepath=str(prev))
    rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
    spec=json.loads(rig['hq_spec'])
    body=bpy.data.objects[aid+'.body']
    face(rig,body,spec,cid)
    for obj in list(rig.children):
        shader(obj,cid,spec)
        if obj.name.endswith('.shirt'):
            garment(rig,obj,cid)
        if obj.type=='CURVES' and '.strands' in obj.name:
            groom(obj)
        if obj.name.endswith('_veil'):
            obj.hide_render=obj.hide_viewport=True
    if cid in ("C09","C10","D02","D04","D08","D11","D14"):
        from wardrobe import tailor
        tailor(rig,cid,spec)
    rig['cast_id']=cid
    rig['hq_revision']='CP10'
    bpy.ops.wm.save_as_mainfile(filepath=str(dest),relative_remap=True)


if __name__=='__main__':
    refine(sys.argv[1],sys.argv[2])
