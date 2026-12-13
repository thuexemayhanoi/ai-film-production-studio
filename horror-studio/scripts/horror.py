"""CPU-only deterministic horror score/foley generator. No models or network."""
import argparse, hashlib, json, math, os, subprocess, time, wave
from pathlib import Path
import numpy as np

SR = 48000
# 15 distinct synthesis families x 12 authored variation slots.
FAMILIES = {
    'dark-drone': ('music', 55, 24, 'drone'),
    'dissonant-strings': ('music', 110, 20, 'strings'),
    'slow-pulse': ('music', 66, 18, 'pulse'),
    'rising-tension': ('music', 82, 16, 'rise'),
    'vietnamese-moonlit-bell': ('music', 196, 24, 'bell'),
    'wind-bamboo': ('ambience', 145, 14, 'wind'),
    'rain-tile-roof': ('ambience', 650, 15, 'rain'),
    'night-insects': ('ambience', 1900, 14, 'insect'),
    'wooden-door': ('foley', 160, 3, 'creak'),
    'bare-footsteps': ('foley', 85, 4, 'steps'),
    'heart-beat': ('foley', 54, 5, 'heart'),
    'bamboo-knock': ('foley', 340, 3, 'knock'),
    'temple-gong-inspired': ('foley', 96, 8, 'gong'),
    'wooden-mo-inspired': ('foley', 480, 5, 'knock'),
    'spectral-impact': ('foley', 42, 5, 'impact'),
}


def catalog():
    rows = []
    for k, (family, (kind, hz, duration, mode)) in enumerate(FAMILIES.items()):
        for i in range(12):
            rows.append(dict(id=f'HOR-{k*12+i+1:03d}', family=family, kind=kind,
                             mode=mode, hz=round(hz*2**((i%6-3)/12), 3),
                             seconds=duration*(0.85+0.05*i), seed=2700+k*12+i,
                             rate=0.7+0.09*i, pan=(i%5-2)*0.22,
                             source='original procedural synthesis; no sampled recordings'))
    return rows


def synth(r):
    n = round(r['seconds']*SR)
    t = np.arange(n, dtype=np.float64)/SR
    f, v = r['hz'], r['rate']
    rng = np.random.default_rng(r['seed'])
    noise = rng.uniform(-1, 1, n)
    sin = lambda hz: np.sin(2*np.pi*hz*t)
    phase = lambda x: np.exp(-np.mod(t, x)*9)
    mode = r['mode']
    if mode == 'drone':
        x = (sin(f)+0.37*sin(f*1.013)+0.21*sin(f*1.498))*(0.6+0.4*sin(0.08*v))
    elif mode == 'strings':
        x = sum(sin(f*h+0.4*sin(5*v))/h for h in range(1, 6))*(0.6+0.4*sin(0.24*v))
        x += 0.35*sin(f*1.05946)
    elif mode == 'pulse':
        x = (sin(f)+0.18*sin(2*f))*phase(1.4/v)
    elif mode == 'rise':
        x = np.sin(2*np.pi*(f*t+3*v*t*t))*(t/t[-1])**1.6 + 0.2*noise*(t/t[-1])
    elif mode == 'bell':
        step = 2.1/v
        k = np.floor(t/step).astype(int)
        ratios = np.array([1, 9/8, 5/4, 3/2, 5/3])
        u = np.mod(t, step)
        x = sum(np.sin(2*np.pi*f*ratios[k%5]*h*u)*np.exp(-u*h*1.5)/h for h in (1, 2, 3))
    elif mode == 'wind':
        x = noise*(0.35+0.3*sin(0.4*v)) + 0.15*sin(f+4*sin(0.1))
        x = np.convolve(x, np.ones(97)/97, 'same')
    elif mode == 'rain':
        x = noise*(0.4+0.6*phase(0.11/v))
    elif mode == 'insect':
        x = (sin(f)+0.2*sin(f*1.4))*phase(0.4/v)*(0.5+0.5*sin(2.3*v))
    elif mode == 'creak':
        x = np.sin(2*np.pi*(f*t+45*v*t*t))*np.exp(-t*0.8)*(0.5+0.5*sin(3*v))+0.03*noise
    elif mode == 'steps':
        x = (sin(f)+0.45*noise)*phase(0.85/v)**3
    elif mode == 'heart':
        u = np.mod(t, 1.15/v)
        x = sin(f)*(np.exp(-u*26)+0.55*np.exp(-np.maximum(u-0.18, 0)*30)*(u>=0.18))
    elif mode == 'knock':
        x = (sin(f)+0.35*sin(f*2.7)+0.12*noise)*phase(1.3/v)**4
    elif mode == 'gong':
        x = sum(sin(f*h)*np.exp(-t*(0.27+h*0.17))/h for h in (1, 1.53, 2.14, 3.3))
    elif mode == 'impact':
        x = (sin(f)+0.45*noise)*np.exp(-t*2.5)
    else:
        raise ValueError(mode)
    fade = np.minimum(1, np.minimum(t/0.045, (t[-1]-t)/0.12))
    x *= fade
    x /= max(float(np.max(np.abs(x))), 1e-9)
    pan = r['pan']
    return (0.62*np.column_stack((x*math.sqrt((1-pan)/2), x*math.sqrt((1+pan)/2)))).astype(np.float32)


def write_wav(path, a):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.rint(np.clip(a, -0.999, 0.999)*32767).astype('<i2').tobytes())
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plan(scenes, rows):
    by_family = {f: [r for r in rows if r['family']==f] for f in FAMILIES}
    cues = []
    previous_end = 0
    for i, s in enumerate(scenes):
        start, end, mood = s['start'], s['end'], s['mood']
        if not (start == previous_end and end > start and mood in ('calm','unease','tension','climax','silence')):
            raise ValueError('Scenes must be contiguous, positive and use known moods')
        previous_end = end
        if mood == 'silence':
            continue
        bed = {'calm':'vietnamese-moonlit-bell','unease':'dark-drone','tension':'dissonant-strings','climax':'rising-tension'}[mood]
        for family, offset, gain in [(bed,0,-19), (s.get('ambience','wind-bamboo'),0,-26)]:
            if family not in by_family:
                raise ValueError('Unknown family')
            r = by_family[family][i%12]
            cues.append(dict(id=r['id'], start=start+offset, end=end, gain_db=gain))
        for e in s.get('events',[]):
            offset=e['offset']
            if not 0 <= offset < end-start:
                raise ValueError('Event outside scene')
            r=by_family[e['family']][i%12]
            cues.append(dict(id=r['id'], start=start+offset, end=min(end,start+offset+r['seconds']), gain_db=-14))
    return cues


def mix(cues, rows, seconds, dialogue=None):
    n=round(seconds*SR)
    bed=np.zeros((n,2),dtype=np.float32)
    table={r['id']:r for r in rows}
    for c in cues:
        a,b=round(c['start']*SR),round(c['end']*SR)
        if not 0<=a<b<=n:
            raise ValueError('Invalid cue range')
        x=synth(table[c['id']]); size=b-a
        if len(x)<size: x=np.tile(x,(math.ceil(size/len(x)),1))
        x=x[:size].copy(); fade=min(SR//5,size//2)
        if fade:
            ramp=np.linspace(0,1,fade,dtype=np.float32)
            x[:fade]*=ramp[:,None]; x[-fade:]*=ramp[::-1,None]
        bed[a:b]+=x*10**(c['gain_db']/20)
    if dialogue is not None:
        if dialogue.shape != bed.shape: raise ValueError('Dialogue must be stereo 48 kHz and match film length')
        # 20 ms RMS detector, gradual 120 ms attack / 400 ms release.
        block=960; state=1.0; gain=np.empty(n,dtype=np.float32)
        for a in range(0,n,block):
            b=min(n,a+block); rms=float(np.sqrt(np.mean(dialogue[a:b]**2)))
            target=0.22 if rms>0.012 else 1.0
            tau=0.12 if target<state else 0.40
            new=target+(state-target)*math.exp(-(b-a)/SR/tau)
            gain[a:b]=np.linspace(state,new,b-a); state=new
        bed*=gain[:,None]; bed+=dialogue
    return bed


def benchmark(out):
    begin=time.perf_counter(); out=Path(out); out.mkdir(parents=True,exist_ok=True)
    rows=catalog(); assert len(rows)==len({r['id'] for r in rows})==180
    scenes=[dict(start=0,end=15,mood='calm',ambience='night-insects'),
            dict(start=15,end=33,mood='unease',events=[dict(family='bamboo-knock',offset=7)]),
            dict(start=33,end=51,mood='tension',ambience='rain-tile-roof',events=[dict(family='wooden-door',offset=8)]),
            dict(start=51,end=55,mood='silence'),
            dict(start=55,end=68,mood='climax',events=[dict(family='spectral-impact',offset=6)]),
            dict(start=68,end=75,mood='unease',events=[dict(family='temple-gong-inspired',offset=1)])]
    cues=plan(scenes,rows); audio=mix(cues,rows,75)
    assert audio.shape==(75*SR,2) and np.isfinite(audio).all()
    assert np.max(np.abs(audio[51*SR:55*SR]))==0
    assert np.max(np.abs(audio))<1
    # Controlled ducking test (synthetic detector tone, NOT speech or film voice).
    short=[dict(id='HOR-001',start=0,end=3,gain_db=-19)]
    d=np.zeros((SR*3,2),np.float32); t=np.arange(SR)/SR
    d[SR:SR*2]=(.06*np.sin(2*np.pi*220*t))[:,None]
    plain=mix(short,rows,3); duck=mix(short,rows,3,d)-d
    ratio=float(np.sqrt(np.mean(duck[SR+SR//2:2*SR]**2))/np.sqrt(np.mean(plain[SR+SR//2:2*SR]**2)))
    assert ratio<0.35
    raw=out/'pilot_raw.wav'; write_wav(raw,audio)
    master=out/'pilot_master.wav'
    f1=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(raw),'-af','loudnorm=I=-14:TP=-1.7:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True,check=True)
    m=json.loads(f1.stderr[f1.stderr.rfind('{'):f1.stderr.rfind('}')+1]); opts=f"loudnorm=I=-14:TP=-1.7:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true"
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(raw),'-af',opts,'-ar',str(SR),'-c:a','pcm_s24le',str(master)],check=True)
    f2=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(master),'-af','loudnorm=I=-14:TP=-1.7:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True,check=True)
    q=json.loads(f2.stderr[f2.stderr.rfind('{'):f2.stderr.rfind('}')+1]); loud,peak=float(q['input_i']),float(q['input_tp'])
    assert abs(loud+14)<=0.6 and peak<=-1.5, (loud,peak)
    result=dict(status='PASS_AUDIO_TECHNICAL_ONLY',seconds=75,catalog_count=len(rows),cue_count=len(cues),ducking_ratio=round(ratio,4),lufs=loud,true_peak_dbtp=peak,wall_seconds=round(time.perf_counter()-begin,3),master_sha256=hashlib.sha256(master.read_bytes()).hexdigest(),api_usd=0,film_qa='NOT_RUN',human_motion='NOT_RUN',speech='NOT_RUN',ci_run_id=os.environ.get('GITHUB_RUN_ID') if os.environ.get('GITHUB_ACTIONS')=='true' else None,ci_commit=os.environ.get('GITHUB_SHA') if os.environ.get('GITHUB_ACTIONS')=='true' else None)
    for name,data in [('catalog.json',rows),('cue_sheet.json',cues),('qa.json',result)]: (out/name).write_text(json.dumps(data,indent=2)+'\n')
    print(json.dumps(result,indent=2))


def main():
    p=argparse.ArgumentParser(); p.add_argument('command',choices=['catalog','benchmark','library']); p.add_argument('--out',type=Path,required=True); p.add_argument('--approved-ci-evidence',type=Path); p.add_argument('--approve-batch',action='store_true')
    a=p.parse_args(); a.out.mkdir(parents=True,exist_ok=True)
    if a.command=='benchmark': benchmark(a.out); return
    rows=catalog(); (a.out/'catalog.json').write_text(json.dumps(rows,indent=2)+'\n')
    if a.command=='library':
        if not a.approve_batch or not a.approved_ci_evidence or not a.approved_ci_evidence.is_file(): p.error('Verified CI evidence and explicit operator approval required before bulk synthesis')
        evidence=json.loads(a.approved_ci_evidence.read_text())
        if evidence.get('status')!='PASS_AUDIO_TECHNICAL_ONLY' or evidence.get('catalog_count')!=180 or not evidence.get('ci_run_id') or not evidence.get('ci_commit'): p.error('CI benchmark not passed')
        entries=[]
        for r in rows:
            x=synth(r); assert np.isfinite(x).all() and np.max(np.abs(x))<1
            name=r['id']+'-'+r['family']+'.wav'; digest=write_wav(a.out/name,x)
            entries.append(dict(**r,file=name,sha256=digest,sample_rate=SR))
        assert len({e['sha256'] for e in entries})==180
        (a.out/'manifest.json').write_text(json.dumps(entries,indent=2)+'\n')

if __name__=='__main__': main()
