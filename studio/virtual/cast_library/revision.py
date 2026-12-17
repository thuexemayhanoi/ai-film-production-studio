"""Resume one CP10 stage using fitted CP09 rigs instead of regenerating people."""
from pathlib import Path
import argparse
import os
import subprocess
import json
import hashlib
from offline import HERE, HQ, queue, sha


def read(file):
    return json.loads(file.read_text())


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("stage",choices=["build","still","motion","export"])
    ap.add_argument("--jobs",type=int,default=4)
    ap.add_argument("--ids",nargs="+")
    args=ap.parse_args()
    roles={a['cast_id']:a['actor_id'] for a in read(HERE/'CAST_REGISTRY.json')['actors']}
    ids=args.ids or list(roles)
    if set(ids)-roles.keys() or args.jobs<1:
        ap.error("unknown cast_id or invalid worker count")
    work=Path(os.environ['CAST_WORK'])
    previous=Path(os.environ['CP09_ASSETS'])
    root=Path(os.environ['STUDIO_ASSETS'])
    py=os.environ["BPY"]
    version=subprocess.check_output([py,"-c","import bpy; print(bpy.app.version_string)"])
    tasks=[]
    for cid in dict.fromkeys(ids):
        aid=roles[cid]
        folder=work/cid
        folder.mkdir(exist_ok=True,parents=True)
        blend=root/'actors'/(aid+'.blend')
        source=previous/'actors'/blend.name
        stage=args.stage
        record=folder/(stage+'.json')
        deps=[source,HQ/'polish.py']
        if cid in ('C09','C10','D02','D04','D08','D11','D14'):
            deps.append(HQ/'wardrobe.py')
        cmd=[py,str(HQ/'polish.py'),aid,cid]
        if cid in ('C09','C10','D02','D07','D08'):
            deps.append(HQ/'refit10.py')
            cmd[1]=str(deps[-1])
        if cid in ('A10','A15','C04'):
            deps.append(HQ/'waist10.py')
            cmd[1]=str(deps[-1])
        if cid=='D09':
            deps.append(HQ/'shadow10.py')
            cmd[1]=str(deps[-1])
        def fingerprint():
            payload=[cmd,[sha(f) for f in deps],version.decode()]
            return hashlib.sha256(json.dumps(payload).encode()).hexdigest()
        if stage=='build':
            outputs=[blend]
        else:
            built=read(folder/'build.json')
            if built['key']!=fingerprint() or built['hashes'][blend.name]!=sha(blend):
                raise ValueError('rebuild '+cid)
            deps.extend([blend,HQ/'hq_rig.py',HQ/'expressions.py'])
            if stage=='still':
                shots=['face_neutral','face_viseme_aa','face_night_fear','body_day']
                deps.append(HQ/'actor_sheet.py')
                cmd=[py,str(deps[-1]),aid,'--out',str(folder),'--shots',','.join(shots),'--samples','3','--res','256x256']
                outputs=[folder/(aid+'_'+s+'.png') for s in shots]
            else:
                deps.extend(HQ/(s+'.py') for s in ['robe_base','actions','morph_math','shaded','motion_probe'])
                if cid in ('A18','C01','C02','D05'):
                    deps.append(HQ/'robe.py')
                cmd=[py,str(HQ/'motion_probe.py'),aid,str(folder)]
                outputs=[folder/'metrics.json',folder/'motion.mp4']
                if stage=='export':
                    motion=read(folder/'motion.json')
                    if motion['key']!=fingerprint() or any(sha(p)!=motion['hashes'][p.name] for p in outputs):
                        raise ValueError("stale motion "+cid)
                    deps.extend(outputs+[HQ/'export_cast.py'])
                    cmd=[py,str(deps[-1]),aid,str(folder),os.environ["CAST_EXPORT"]]
                    outputs=[Path(os.environ["CAST_EXPORT"])/(cid+'.blend')]
        key=fingerprint()
        if record.exists():
            old=read(record)
            if old['key']==key and all(p.exists() and old['hashes'].get(p.name)==sha(p) for p in outputs):
                continue
        tasks.append((cmd,record,key,outputs))
    queue(tasks,args.jobs)


if __name__=='__main__':
    main()
