#!/usr/bin/env python3
"""Validate/capture a QA-backed pilot cache. On cache miss never reuse old output."""
import argparse,json,hashlib,time,resource
from pathlib import Path
P=argparse.ArgumentParser();P.add_argument('--pilot',default='pilot');P.add_argument('--record',action='store_true');a=P.parse_args();b=Path(a.pilot)
def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for v in iter(lambda:f.read(1024*1024),b''):h.update(v)
 return h.hexdigest()
ts=time.monotonic()
keys=['shots.json','render_2d.py','make_pilot_audio.py','pilot-audio.m4a','dialogue.srt']
q=json.loads((b/'pilot-video-qa.json').read_text())
assert q['full_decode']=='PASS' and float(q['format']['duration'])==480
fn=b/'THE-LISTENING-WINDOW-8-MIN.mp4'
expected={'inputs':{n:sha(b/n) for n in keys},'output':fn.name,'output_sha256':sha(fn),'schema':'studio-pilot-cache-v1'}
cp=b/'cache-checkpoint.json'
if a.record:
 if cp.exists():assert json.loads(cp.read_text())==expected
 else:cp.write_text(json.dumps(expected,indent=2)+'\n')
else:
 if not cp.exists() or json.loads(cp.read_text())!=expected:raise SystemExit('CACHE MISS: run a new render with new checkpoint; old file is not valid for new inputs')
print(json.dumps({'status':'RECORDED' if a.record else 'HIT','elapsed_s':round(time.monotonic()-ts,3),'python_max_rss_mib':round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,1),'new_render_frames':0,'api_vnd':0}))
