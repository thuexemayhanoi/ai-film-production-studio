"""Local-only validation and adapter; no provider, secrets, uploads or inference."""
import argparse,json,re,hashlib,csv
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('manifest');p.add_argument('--to',required=True);a=p.parse_args()
src=Path(a.manifest);m=json.loads(src.read_text());d=Path(a.to);d.mkdir(parents=True,exist_ok=True)
assert re.fullmatch(r'[A-Za-z0-9 ]{1,100}',m['title'])
assert 1<=m['fps']<=60 and 1<=m['duration_s']<=1800
ids=set();last=0;lines=[]
assert m['render_policy']=={'paid_api':False,'allow_network_during_render':False,'render_style':m['render_policy']['render_style']}
for s in m['shots']:
 assert s['id'] not in ids and re.fullmatch(r'S\d{2,3}',s['id']);ids.add(s['id'])
 assert s['start_s']==last and s['end_s']>last
 assert s['camera'] in ('wide','tracking','medium','close','low') and s['transition'] in ('cut','fade')
 assert all(n in m['visual_ids'] for n in s['actors'])
 for n in s.get('voice',[]):
  assert n['who'] in m['visual_ids'] and s['start_s']<=n['at_s']<s['end_s']
  assert not lines or n['at_s']>lines[-1]['at_s']
  lines.append(n)
 last=s['end_s']
assert last==m['duration_s']
def write(name,content):
 path=d/name
 if path.exists() and path.read_text()!=content:raise SystemExit(f'Destination exists with different data: {name}')
 if not path.exists():path.write_text(content)
write('LOCAL-RENDER-MANIFEST.json',json.dumps(m,indent=2,ensure_ascii=False)+'\n')
handoff={'format':'offline-shot-handoff-v1','backend':'Lemo/Blender or Remotion; reviewing agent maps to local entrypoint, no vendor API','inputs_are_data':True,'shots':m['shots'],'visual_ids':m['visual_ids'],'duration_s':m['duration_s'],'fps':m['fps'],'requires_renderer_specific_asset_mapping':True}
write('LEMO-REVIEW-HANDOFF.json',json.dumps(handoff,indent=2,ensure_ascii=False)+'\n')
write('MANIFEST-CHECK.json',json.dumps({'status':'PASS','shots':len(ids),'seconds':last,'voice':len(lines),'manifest_sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'api_vnd':0},indent=2)+'\n')
print((d/'MANIFEST-CHECK.json').read_text(),end='')
