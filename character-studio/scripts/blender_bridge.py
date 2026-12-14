"""Explicit, fail-closed rig bridge. Run in Blender, not regular Python. Never installs add-ons."""
import argparse, json, math, sys
from pathlib import Path


def validate_mapping(mapping, frames):
    targets=mapping['ik_targets']; facial=mapping['shape_keys']; frame0=frames[0]
    required={'ankle_L','ankle_R','wrist_L','wrist_R','pelvis','head'}
    if not required.issubset(targets) or not set(targets).issubset(frame0['joints']):
        raise ValueError('Map all required IK targets to known joint names')
    if len(set(targets.values()))!=len(targets): raise ValueError('Duplicate target')
    if set(facial)!=set(frame0['face']) or len(set(facial.values()))!=52:
        raise ValueError('Require an explicit, unique mapping for all 52 facial channels')
    if not mapping.get('asset_license') or not mapping.get('asset_source'):
        raise ValueError('Asset provenance required; verify manually before invoking')
    for i, f in enumerate(frames):
        if f['frame']!=i or set(f['face'])!=set(facial) or not set(targets).issubset(f['joints']):
            raise ValueError('Motion frame schema mismatch')
        if not all(math.isfinite(v) and 0<=v<=1 for v in f['face'].values()):
            raise ValueError('Invalid blendshape values')
        if any(len(f['joints'][k])!=3 or not all(math.isfinite(v) for v in f['joints'][k]) for k in targets):
            raise ValueError('Invalid joint coordinate')


def apply(motion_path, mapping_path, output):
    import bpy
    from mathutils import Vector
    if bpy.app.version<(4,3,0): raise RuntimeError('Blender >=4.3 required for this experimental bridge')
    source=Path(bpy.data.filepath).resolve(); output=output.resolve()
    if not bpy.data.filepath or output==source or output.exists() or output.suffix!='.blend':
        raise ValueError('Use a saved source .blend and a distinct, nonexistent output .blend')
    frames=json.loads(motion_path.read_text()); mapping=json.loads(mapping_path.read_text()); validate_mapping(mapping,frames)
    scene=bpy.context.scene; targets={k:scene.objects.get(name) for k,name in mapping['ik_targets'].items()}
    if any(o is None or o.type!='EMPTY' or o.parent or o.constraints or o.animation_data for o in targets.values()):
        raise ValueError('Use dedicated unparented, unanimated, unconstrained IK target empties; no rig destruction')
    mesh=scene.objects.get(mapping['face_mesh']); blocks=mesh.data.shape_keys.key_blocks if mesh and mesh.type=='MESH' and mesh.data.shape_keys else None
    if blocks is None or mesh.data.shape_keys.animation_data or any(blocks.get(n) is None or n=='Basis' for n in mapping['shape_keys'].values()):
        raise ValueError('Missing 52 unanimated shape keys; Basis is not a driven shape')
    scene.render.fps=24; scene.render.fps_base=1.; scene.frame_start=1; scene.frame_end=len(frames)
    for f in frames:
        frame=f['frame']+1
        for k,o in targets.items():
            o.location=Vector(f['joints'][k]); o.keyframe_insert(data_path='location',frame=frame,group='CP05 reference IK')
        for k,n in mapping['shape_keys'].items():
            blocks[n].value=f['face'][k]; blocks[n].keyframe_insert(data_path='value',frame=frame,group='CP05 face')
    # Key data at every output frame; actual deformation, skin, eyes, hands and
    # motion/contact must still be reviewed on the real rig before production.
    scene.frame_set(1); bpy.ops.wm.save_as_mainfile(filepath=str(output),copy=True)
    print(json.dumps({'status':'MAPPING_WRITTEN_NOT_VISUAL_QA','blender':bpy.app.version_string,'frames':len(frames),'targets':len(targets),'face_channels':len(mapping['shape_keys']),'output':str(output)}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--motion',required=True,type=Path);p.add_argument('--mapping',required=True,type=Path);p.add_argument('--output',required=True,type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None); apply(args.motion,args.mapping,args.output)
