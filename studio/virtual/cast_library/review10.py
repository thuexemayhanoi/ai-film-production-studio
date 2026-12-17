"""Record an explicit review of four Cycles stills and each decoded motion frame."""
import argparse
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from evidence_report import HERE, ROOT, WORK, digest, get, verify, EXPECTED, STILLS
from qa_policy import CRITERIA, GRADES, verdict


def checked_review(actor, result, sheet, note):
    cid,aid=actor['cast_id'],actor['actor_id']
    folder=WORK/cid
    if (cid,aid)!=(result['cast_id'],result['actor_id']) or result["frames"]!=67:
        raise ValueError('Identity or timeline mismatch '+cid)
    for stage in ('build','still','motion'):
        if verify(folder,stage)!=result['stages'][stage]:
            raise ValueError('Evidence changed '+cid)
    files = result['stages']
    if (set(files['still']['hashes'])!={aid+'_'+s+'.png' for s in STILLS}
            or set(files['motion']['hashes'])!={'metrics.json','motion.mp4'}):
        raise ValueError('Incomplete renders '+cid)
    scores=note['scores']
    if set(scores)!=set(CRITERIA) or not note['observation'].strip() or note['reviewed_frames']!=67:
        raise ValueError('Missing review '+cid)
    review=dict(revision='CP10',scores=scores,defects=[note['observation']],
                evidence=sheet['sheet'],sheet_sha256=sheet['sha256'],
                video_sha256=files['motion']['hashes']['motion.mp4'],
                motion_reviewed=True,severity=note['severity'],blockers=result['flags'],
                judge='Codex · 4 ảnh Cycles và bảng 67/67 khung từ MP4 dựng bằng OpenGL, kèm số đo',
                scope='Cử chỉ, giữ im lặng và không lộ môi hoặc mắt' if cid in ('D08','D09')
                else 'Động tác mẫu, chớp mắt, sợ và các hình miệng PP, aa, O')
    if 'cycles' in note:
        proof=note['cycles']
        packed=Path(os.environ['CAST_EXPORT'])/(cid+'.blend')
        clip=folder/'cycles.mp4'
        if (proof['sheet_sha256']!=digest(ROOT/proof['sheet']) or proof['sha256']!=digest(clip)
                or proof['blend_sha256']!=digest(packed) or proof['frames']!=67):
            raise ValueError('Cycles evidence changed '+cid)
        n = subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0',
             '-show_entries','stream=nb_read_frames','-of','csv=p=0',str(clip)])
        if int(n)!=67:
            raise ValueError("Incomplete Cycles clip")
        review['cycles']=proof
    grade,fails=verdict(scores,review)
    review.update(grade=grade,fails=fails)
    return review


def record(n):
    regfile=HERE/'CAST_REGISTRY.json'
    registry=get(regfile)
    directory=HERE/'qa'/'cp10'
    sheet=get(directory/f'batch_{n:02}.json')
    notes=get(directory/f'notes_{n:02}.json')
    if (sheet['sha256']!=digest(ROOT/sheet['sheet']) or sheet['sha256']!=notes['reviewed_sha256']
            or sheet['samples']!=list(range(67)) or sheet['frames_per_action']!=EXPECTED):
        raise ValueError('Unreviewed contact sheet')
    actors=registry['actors'][5*n-5:5*n]
    if len(actors)!=5 or set(notes['actors'])!={a['cast_id'] for a in actors}:
        raise ValueError('Batch mismatch')
    when=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
    for actor,result in zip(actors,sheet['actors'],strict=True):
        cid=actor['cast_id']
        review=checked_review(actor,result,sheet,notes['actors'][cid])
        if all(actor['qa'].get(k)==v for k,v in review.items()):
            continue
        actor['qa']=dict(review,when=when)
        status='QA_PASS' if review['grade'] in GRADES.values() else 'QA_FAILED' if review['grade']=='FAIL' else 'BLOCKED'
        actor['status']=status
        actor['history'].append([when,status])
        print(cid,review['grade'])
    tmp=regfile.with_suffix('.tmp')
    tmp.write_text(json.dumps(registry,ensure_ascii=False,indent=1))
    tmp.replace(regfile)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('batches',nargs='+',type=int,choices=range(1,11))
    for n in ap.parse_args().batches:
        record(n)
