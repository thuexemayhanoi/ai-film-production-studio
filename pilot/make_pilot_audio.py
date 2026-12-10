#!/usr/bin/env python3
"""Offline Flite voices, original synthesized score and effects."""
import argparse,json,math,re,subprocess,tempfile,time
from pathlib import Path
import numpy as np
P=argparse.ArgumentParser()
P.add_argument('--manifest',type=Path,default=Path('shots.json'))
P.add_argument('--out',type=Path,default=Path('.'))
P.add_argument('--wav',action='store_true')
A=P.parse_args();A.out.mkdir(parents=True,exist_ok=True)
S=48000;TAU=2*math.pi;T=time.monotonic()
M=json.loads(A.manifest.read_text());shots=M['shots']
D=float(M.get('duration_s',shots[-1]['end_s']));N=round(S*D)
R=np.random.default_rng(2186);mix=np.zeros((N,2),dtype=np.float32)
def run(cmd,**k):return subprocess.run(cmd,check=True,**k)
def tvec(d):return np.arange(round(S*d),dtype=np.float32)/np.float32(S)
def unit(t):return np.clip(t,0,1)
def env(t,d,a,r):return np.sin(np.pi/2*unit(t/a))**2*np.sin(np.pi/2*unit((d-t)/r))**2
def add(t,y,pan=0,g=1):
 i=max(0,round(t*S));n=min(len(y),N-i)
 if n>0:
  ang=(pan+1)*math.pi/4
  mix[i:i+n,0]+=g*math.cos(ang)*y[:n];mix[i:i+n,1]+=g*math.sin(ang)*y[:n]
def note(t,d,n,a,pad=True,pan=0):
 if d<=.05:return
 x=tvec(d);w=TAU*(440*2**((n-69)/12))*x
 if pad:
  y=.68*np.sin(w+.18*np.sin(x*.7))+.24*np.sin(w*1.003+.17)+.14*np.sin(w*1.997)
  e=env(x,d,min(d*.42,3.3),min(d*.42,4))
 else:
  y=(np.sin(w+.26*np.sin(w*1.999))+.19*np.sin(w*2.983))*np.exp(-x*2.1)
  e=env(x,d,.022,min(.42,d/3))
 add(t,y*e,pan,a)
# Slow harmonic changes with a descending stress phase and major resolution.
chords=[[45,52,55,59,64],[41,48,52,55,62],[48,55,59,62,67],[43,50,53,57,62],[38,45,48,53,57],[41,48,52,57,60],[43,50,55,57,62],[45,52,57,60,64]]
for i,tt in enumerate(np.arange(0,D,12.0)):
 t=float(tt);q=t/D;ns=chords[i%len(chords)] if q<.79 else chords[[5,2,7,2][i%4]]
 amp=.036 if q<.30 else .043 if q<.80 else .048
 for k,n in enumerate(ns):
  z=t+k*.17
  note(z,min(D-z+.02,15.3),n-(12 if k==0 else 0),amp*(1.14 if k==0 else .76),True,(-.60,-.28,0,.28,.60)[k])
 if .12<q<.96:
  for k,x in enumerate((.8,3.15,6.7,9.25)):
   z=t+x
   note(z,min(D-z,2.15),ns[2+(k+i)%3]+12,amp*.55,False,(-.45,.22,.45,-.17)[k])
 if .57<q<.80:
  for k in range(6):
   z=t+k*1.85
   note(z,min(D-z,2.0),ns[0]-12,amp*.66,False,-.08)
for f,ns in [(0.045,[69,64,67]),(.31,[72,67,65]),(.63,[64,69,65]),(.916,[67,72,76]),(.974,[72,67,72])]:
 for k,n in enumerate(ns):
  z=D*f+k*.59
  note(z,min(D-z,2.5),n,.025,False,(k-1)*.27)
events=[]
def fx(t,k,g=.1,pan=0):
 if not 0<=t<D-.03:return
 d=min({'turn':1.7,'step':.23,'ping':.52,'rumble':2.95,'radio':.18,'clunk':.55}[k],D-t);x=tvec(d)
 if k=='turn':
  nz=np.convolve(R.normal(0,1,len(x)).astype('f'),np.ones(32,dtype='f')/32,'same')
  y=(nz*.68+.10*np.sin(TAU*(38*x+3*x*x)))*env(x,d,d*.4,d*.47)
 elif k=='step':
  y=(.52*np.sin(TAU*(103*x-105*x*x))+.20*np.sin(TAU*227*x)+.14*R.normal(0,1,len(x)))*np.exp(-x*23)*env(x,d,.011,.04)
 elif k=='ping':
  y=(np.sin(TAU*802*x)+.16*np.sin(TAU*1317*x))*np.exp(-x*8)*env(x,d,.012,.09)
 elif k=='rumble':
  y=(.56*np.sin(TAU*(31*x-1.8*x*x))+.29*np.sin(TAU*54*x)+.16*np.sin(TAU*73*x))*env(x,d,.25,1.)
 elif k=='radio':
  y=(.27*R.normal(0,1,len(x))+.15*np.sin(TAU*1540*x))*env(x,d,.009,.06)
 else:
  y=(.67*np.sin(TAU*(129*x-39*x*x))+.21*np.sin(TAU*476*x))*np.exp(-x*10)*env(x,d,.011,.08)
 add(t,y,pan,g);events.append({'at_s':round(t,3),'sound':k})
for i,q in enumerate(shots):
 st=float(q['start_s']);en=float(q['end_s']);dur=en-st
 desc=' '.join(str(q.get(k,'')) for k in ('location','action','caption','camera','transition')).lower()
 if i:fx(st+.04,'turn',.075,(-1 if i%2 else 1)*.24)
 if any(w in desc for w in ('walk','step','corridor','bước','hành lang','hike')):
  for j in range(5):fx(st+min(1.05,dur*.14)+j*.63,'step',.087,(-1 if j%2 else 1)*.23)
 if any(w in desc for w in ('signal','beacon','light','console','đèn','tín hiệu','radio','relay')) and dur>4.5:fx(st+dur*.38,'ping',.068,.29 if i%2 else -.32)
 if any(w in desc for w in ('storm','quake','rumbl','shake','rung','slide','collapse','wind','gió')) and dur>5.5:fx(st+dur*.48,'rumble',.093,-.19)
 if any(w in desc for w in ('door','gate','airlock','cửa','dock','land')):fx(st+dur*.56,'clunk',.091,.24)
V=[]
for v in M.get('voice',M.get('voices',[])):
 V.append((float(v.get('at_s',v.get('offset_s',0))),v.get('who','NARRATOR'),v['text']))
for q in shots:
 for v in q.get('voice',q.get('voices',[])):
  V.append((float(v['at_s']) if 'at_s' in v else float(q['start_s'])+float(v.get('offset_s',0)),v.get('who','NARRATOR'),v['text']))
V=sorted(set((at,str(who),str(text)) for at,who,text in V));assert V,'No dialogue cues'
def stamp(t):
 n=round(t*1000);return f'{n//3600000:02}:{n//60000%60:02}:{n//1000%60:02},{n%1000:03}'
qav=[];srt=[];adj=[]
with tempfile.TemporaryDirectory(prefix='director-pilot-audio-') as d:
 wd=Path(d)
 for i,(at,who,text) in enumerate(V):
  gap=min(D-.07,V[i+1][0]-.08 if i+1<len(V) else D-.07)-at
  assert 0<=at<D and gap>.2,(at,text)
  (wd/'line.txt').write_text(text.replace('’',"'").replace('–','-').replace('—',', '),encoding='utf-8')
  w=who.strip().upper();voice={'AX':'rms','AX-01':'rms','MARA':'slt','IRI':'awb','REYES':'kal16'}.get(w,'slt')
  robot=voice=='rms'
  treatment=('highpass=f=153,lowpass=f=3630,equalizer=f=1360:t=q:w=1.4:g=2.1' if robot else 'highpass=f=84,lowpass=f=5700')+',acompressor=threshold=0.11:ratio=2.5:attack=12:release=90'
  rr=run(['ffmpeg','-nostdin','-v','error','-f','lavfi','-i',f'flite=textfile=line.txt:voice={voice}','-af',treatment,'-ac','1','-ar',str(S),'-f','f32le','-'],cwd=wd,capture_output=True)
  arr=np.frombuffer(rr.stdout,dtype='<f4').copy()
  n=np.flatnonzero(np.abs(arr)>.003)
  if len(n):arr=arr[max(0,n[0]-int(S*.027)):min(len(arr),n[-1]+int(S*.086)+1)]
  if len(arr)>S*gap:
   fac=len(arr)/(S*gap)*1.025
   if fac>1.56:raise ValueError(f'Too little time at {at}: {text} ({len(arr)/S:.2f}s; available {gap:.2f}s).')
   arr=np.frombuffer(run(['ffmpeg','-nostdin','-v','error','-f','f32le','-ar',str(S),'-ac','1','-i','-','-af',f'atempo={fac:.7f}','-f','f32le','-'],input=arr.tobytes(),capture_output=True).stdout,dtype='<f4').copy()
   adj.append({'at_s':at,'tempo':round(fac,2),'text':text})
  arr=arr[:round(gap*S)];end=at+len(arr)/S
  if robot:fx(at-.12,'radio',.071,-.15)
  k=max(0,round((at-.17)*S));b=round(at*S);e=b+len(arr);j=min(N,e+round(.34*S));g=.22
  if b>k:mix[k:b]*=np.linspace(1,g,b-k,dtype='f')[:,None]
  mix[b:e]*=g
  if j>e:mix[e:j]*=np.linspace(g,1,j-e,dtype='f')[:,None]
  fad=min(round(.024*S),len(arr)//2)
  if fad:arr[:fad]*=np.linspace(0,1,fad,dtype='f');arr[-fad:]*=np.linspace(1,0,fad,dtype='f')
  add(at,arr,-.09 if robot else .07,min(.42/(np.max(np.abs(arr))+1e-6),4.0))
  qav.append({'who':who,'flite':voice,'at_s':round(at,3),'end_s':round(end,3),'text':text})
  srt.append(f'{i+1}\n{stamp(at)} --> {stamp(end)}\n{who.upper()}: {text}\n')
 mix[:round(1.4*S)]*=np.linspace(0,1,round(1.4*S),dtype='f')[:,None]
 mix[-4*S:]*=np.linspace(1,0,4*S,dtype='f')[:,None]
 raw=wd/'premaster.f32';mix.astype('<f4',copy=False).tofile(raw)
 cmd=['ffmpeg','-y','-nostdin','-hide_banner','-f','f32le','-ar',str(S),'-ac','2','-i',str(raw)]
 base='loudnorm=I=-15:TP=-1.8:LRA=9'
 lev=run(cmd+['-af',base+':print_format=json','-f','null','-'],capture_output=True,text=True).stderr
 st=json.loads(re.findall(r'\{\s*"input_i".*?\}',lev,re.S)[-1])
 af=base+':linear=true:measured_I='+st['input_i']+':measured_TP='+st['input_tp']+':measured_LRA='+st['input_lra']+':measured_thresh='+st['input_thresh']+':offset='+st['target_offset']
 mp=A.out/'pilot-audio.m4a'
 run(cmd+['-v','error','-af',af,'-ar',str(S),'-t',str(D),'-c:a','aac','-b:a','128k','-movflags','+faststart',str(mp)])
 if A.wav:run(cmd+['-v','error','-af',af,'-ar',str(S),'-t',str(D),'-c:a','pcm_s16le',str(A.out/'pilot-audio.wav')])
 probe=json.loads(run(['ffprobe','-v','error','-show_entries','stream=codec_name,sample_rate,channels,duration,duration_ts:format=duration,size','-of','json',str(mp)],capture_output=True,text=True).stdout)
 assert abs(float(probe['format']['duration'])-D)<.03
 lev=run(['ffmpeg','-nostdin','-hide_banner','-i',str(mp),'-af','ebur128=peak=true','-f','null','-'],capture_output=True,text=True).stderr
 lufs=float(re.findall(r'I:\s*([-+\d.]+) LUFS',lev)[-1]);peak=float(re.findall(r'Peak:\s*([-+\d.]+) dBFS',lev)[-1])
 (A.out/'dialogue.srt').write_text('\n'.join(srt),encoding='utf-8')
 (A.out/'pilot-audio-qa.json').write_text(json.dumps({'audio':mp.name,'duration_s':D,'integrated_lufs':lufs,'true_peak_db':peak,'probe':probe,'score':'Original procedural ambient score and foley; no external assets','speech':'FFmpeg Flite local; 0 paid API','nominal_duck_db':round(20*math.log10(.22),1),'voices':qav,'effects':events,'tempo_adjustments':adj,'generation_wall_s':round(time.monotonic()-T,2)},ensure_ascii=False,indent=2),encoding='utf-8')
 print(f'{mp}: {D:.3f} s / {len(V)} Flite cues / {lufs:.1f} LUFS / {peak:.1f} dBTP / {time.monotonic()-T:.1f}s')
