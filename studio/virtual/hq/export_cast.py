"""Bake the reviewed 10 fps rig poses and corrective robe shapes into a portable
Blender copy. No changes to the film rig, no add-on or text handler on playback.
"""
import hashlib
import json
import os
from pathlib import Path
import sys

import bpy
from mathutils import Vector
import numpy as np

from actions import Actions
from motion_probe import CLIPS, FPS
from robe import Robe


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_pose(rig):
    return np.array([tuple(rig.matrix_world @ rig.pose.bones[k].tail) for k in
                     ("head", "finger2-3.R", "lowerleg02.L", "lowerleg02.R", "root")])


def export(aid, folder, dst):
    source = Path(os.environ["STUDIO_ASSETS"])/"actors"/(aid+".blend")
    metrics = folder/"metrics.json"
    for stage, files in (("build", [source]), ("motion", [metrics, folder/"motion.mp4"])):
        record = json.loads((folder/(stage+".json")).read_text())
        if any(sha(f) != record["hashes"][f.name] for f in files):
            raise ValueError(f"Stale {stage}")
    data = json.loads(metrics.read_text())
    bpy.ops.wm.open_mainfile(filepath=str(source))
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type=="ARMATURE")
    body = next(o for o in scene.objects if o.name.endswith(".body"))
    act = Actions(rig,body)
    act.rt.bind.translation.z -= data["sole_offset_m"]
    act.sit_adjust = data["seat_adjust_m"]
    h = rig["hq_eye_z"]/.935
    seat_z = (act.hip-act.lengths[0]*.99)*act.scale - .048*h
    seat_edge = act.lengths[0]*act.scale-.095*h
    robes = [Robe(rig,o) for o in scene.objects if o.name.endswith(".skirt")]
    scene.render.fps = FPS
    scene.render.fps_base = 1
    scene.frame_start = 1
    scene.frame_end = sum(n for _,n in CLIPS)
    scene.timeline_markers.clear()
    rig["cast_id"] = folder.name
    rig["qa_seat_edge_z_m"] = (seat_edge, seat_z)
    if "switch_xyz" in data:
        rig["qa_switch_xyz"]=data["switch_xyz"]
    rig["qa_video_sha256"] = sha(folder/"motion.mp4")
    rig["qa_release"] = "CP10 - motion study only"
    samples, robe_frames, face_frames = [], [], []
    for action,count in CLIPS:
        scene.timeline_markers.new(action.upper(),frame=len(samples)+1)
        for i in range(count):
            t = i/(count if action in ("walk","run") else count-1)
            rig.matrix_world = act.pose(action,t)
            bpy.context.view_layer.update()
            q = data["frames"][len(samples)]
            if (action,i) != (q["action"],q["frame"]):
                raise ValueError("Pose order changed")
            samples.append(check_pose(rig))
            face_frames.append({k.name:k.value for k,_ in act.base})
            front = rig.matrix_world.inverted() @ Vector((0,seat_edge,seat_z))
            robes_at_frame = []
            for robe in robes:
                robe.pose((front.y,front.z) if action=="sit" else None)
                robes_at_frame.append(np.array([v.co[:] for v in robe.obj.data.vertices], dtype="f"))
            robe_frames.append(robes_at_frame)
            f = len(samples)
            rig.keyframe_insert("location",frame=f)
            for b in rig.pose.bones:
                if b.name == "root":
                    b.keyframe_insert("location",frame=f)
                if b.name.startswith("finger"):
                    b.keyframe_insert("rotation_euler",frame=f)
                if b.name.split(".")[0] in ("spine01","spine02","spine03","spine04","spine05",
                                            "clavicle","shoulder01","neck01","neck02","neck03",
                                            "root","upperleg01","upperleg02","lowerleg01","lowerleg02",
                                            "foot","upperarm01","upperarm02","lowerarm01","lowerarm02","wrist","head"):
                    b.keyframe_insert("rotation_quaternion",frame=f)
            for key, _ in act.base:
                if key.name.startswith(("eyeBlink","eyeWide","mouthFrown","mouthStretch","brow","viseme_","jawOpen")):
                    key.keyframe_insert("value",frame=f)
    for r,robe in enumerate(robes):
        ob = robe.obj
        ob.data.vertices.foreach_set("co",robe.rest.astype("f").ravel())
        ob.shape_key_add(name="Basis",from_mix=False)
        for f, shapes in enumerate(robe_frames,1):
            key = ob.shape_key_add(name=f"Cloth {f:02}",from_mix=False)
            key.data.foreach_set("co",shapes[r].ravel())
            for n,val in ((f-1,0.),(f,1.),(f+1,0.)):
                key.value = val
                key.keyframe_insert("value",frame=n)
    rig.animation_data.action.name = folder.name+" | CP10"
    scene.frame_set(1)
    bpy.ops.file.pack_all()
    if bpy.utils.blend_paths(absolute=True,packed=False):
        raise ValueError("Unpacked dependencies")
    dst.mkdir(parents=True,exist_ok=True)
    path = dst/(folder.name+".blend")
    if path.resolve() == source.resolve():
        raise ValueError("Must export to a separate directory")
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene = bpy.context.scene
    rig = next(o for o in scene.objects if o.type=="ARMATURE")
    if bpy.utils.blend_paths(absolute=True,packed=False) or len(scene.timeline_markers)!=len(CLIPS):
        raise ValueError("Invalid portable copy")
    keys = next(o for o in scene.objects if o.name.endswith(".body")).data.shape_keys.key_blocks
    garments = [o for o in scene.objects if o.name.endswith(".skirt")]
    err = 0.
    for frame, expected in enumerate(samples,1):
        scene.frame_set(frame)
        if any(abs(keys[k].value-v) > 1e-5 for k,v in face_frames[frame-1].items()):
            raise ValueError(f"Facial channel changed at {frame}")
        for ob in garments:
            cloth = ob.data.shape_keys.key_blocks[1:]
            if any(abs(k.value-float(i==frame)) > 1e-5 for i,k in enumerate(cloth,1)):
                raise ValueError(f"Wrong cloth pose at {frame}")
        err = max(err,float(np.linalg.norm(expected-check_pose(rig),axis=1).max()))
    if err > .0001:
        raise ValueError(f"Replayed pose drift {err} m")
    print(f"[export] {folder.name} {len(samples)} frames {err*1000:.5f} mm max drift",flush=True)


if __name__ == "__main__":
    export(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
