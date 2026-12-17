"""Short Cycles dialogue check on a CP10 rig with measured word times."""
import argparse
from pathlib import Path

import bpy
from mathutils import Vector
from actions import Actions
from expressions import apply, FEAR
from vi_visemes import build_track, jaw_open, load_words


def aim(obj, at):
    obj.rotation_euler = (at-obj.location).to_track_quat("-Z","Y").to_euler()


def render(args):
    track=build_track(load_words(str(args.words)),args.fps)
    bpy.ops.wm.open_mainfile(filepath=str(args.rig.resolve()))
    sc=bpy.context.scene
    rig=next(o for o in sc.objects if o.type=='ARMATURE')
    if rig.get('cast_id') in ('D08','D09') or rig.get('qa_video_sha256'):
        raise ValueError('Use a speaking character before baking the test reel')
    body=next(o for o in rig.children if o.name.endswith('.body'))
    act=Actions(rig,body)
    sc.render.engine='CYCLES'
    sc.cycles.samples=3
    sc.cycles.use_denoising=True
    sc.cycles.max_bounces=3
    sc.render.use_persistent_data=True
    sc.render.resolution_x,sc.render.resolution_y=448,336
    sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='PNG'
    sc.view_settings.view_transform='AgX'
    sc.view_settings.look='AgX - Medium High Contrast'
    sc.world=bpy.data.worlds.new('Night')
    sc.world.use_nodes=True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.024,.04,.079,1)
    target=Vector((0,-.076,rig["hq_eye_z"]-.026))
    for offset,power,size,col in [
            ((-.47,-.52,.08),6.2,.47,(1,.52,.26)),
            ((.34,.32,.23),16,.45,(.38,.61,1)),
            ((.15,-.55,.23),2.2,.36,(.76,.87,1))]:
        bpy.ops.object.light_add(type='AREA',location=target+Vector(offset))
        lamp=bpy.context.object
        aim(lamp,target)
        lamp.data.energy=power
        lamp.data.size=size
        lamp.data.color=col
    bpy.ops.object.camera_add(location=target+Vector((-.09,-.78,.03)))
    cam=sc.camera=bpy.context.object
    aim(cam,target)
    cam.data.lens=61
    args.out.mkdir(parents=True,exist_ok=True)
    for f in args.frames:
        t=f/args.fps
        rig.matrix_world=act.pose('face',.2+.82*f/args.count)
        vis=track[f]['v'] if f<len(track) else {}
        alarm=.14+.82*min(1.,max(0.,(t-1.22)/.9))
        blink=max(0.,1-abs(t-1.33)/.115)
        vals={k:w*alarm for k,w in FEAR.items()}
        vals.update({'viseme_'+k:w for k,w in vis.items() if k!='sil'})
        vals['jawOpen']=.18*jaw_open(vis)+.075*alarm
        vals['eyeBlinkLeft']=vals['eyeBlinkRight']=blink
        apply(act.base,vals)
        bpy.context.view_layer.update()
        sc.render.filepath=str(args.out.resolve()/f'{f:03d}.png')
        bpy.ops.render.render(write_still=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('rig',type=Path)
    p.add_argument('words',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('--fps',type=int,default=12)
    p.add_argument('--count',type=int,default=36)
    p.add_argument('--frames',type=int,nargs='+')
    args=p.parse_args()
    args.frames=args.frames or range(args.count)
    render(args)
