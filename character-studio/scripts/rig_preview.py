"""Original CPU-only 3D-joint previsualization; not a skinned Blender render."""
import argparse, hashlib, importlib.util, json, math, resource, subprocess, time, wave
from pathlib import Path
import numpy as np
import cv2

FPS, W, H, SECONDS = 24, 640, 360, 30
FACE = ('_neutral browDownLeft browDownRight browInnerUp browOuterUpLeft browOuterUpRight cheekPuff cheekSquintLeft cheekSquintRight eyeBlinkLeft eyeBlinkRight eyeLookDownLeft eyeLookDownRight eyeLookInLeft eyeLookInRight eyeLookOutLeft eyeLookOutRight eyeLookUpLeft eyeLookUpRight eyeSquintLeft eyeSquintRight eyeWideLeft eyeWideRight jawForward jawLeft jawOpen jawRight mouthClose mouthDimpleLeft mouthDimpleRight mouthFrownLeft mouthFrownRight mouthFunnel mouthLeft mouthLowerDownLeft mouthLowerDownRight mouthPressLeft mouthPressRight mouthPucker mouthRight mouthRollLower mouthRollUpper mouthShrugLower mouthShrugUpper mouthSmileLeft mouthSmileRight mouthStretchLeft mouthStretchRight mouthUpperUpLeft mouthUpperUpRight noseSneerLeft noseSneerRight').split()
assert len(FACE) == len(set(FACE)) == 52
# Metres, Z up; travel along X, lateral Y. Fixed bone lengths.
THIGH = SHIN = .46
UPPER_ARM, FOREARM = .30, .25

def smooth(x):
    x = min(1., max(0., x))
    return x*x*(3-2*x)

def step_track(t, side):
    # Alternating swing, exact planted world coordinate, no treadmill slide.
    foot = np.array([0., side*.13, .045])
    for k in range(10):
        begin = 1.+k*1.05 if k < 6 else 17.+(k-6)*1.05
        who = -1 if k%2==0 else 1
        if who != side or t < begin: continue
        end = begin+.75
        target = foot.copy()
        target[0] += .36 if k < 6 else -.27
        if t < end:
            u=(t-begin)/(end-begin)
            p=foot+(target-foot)*smooth(u)
            p[2]+=.105*math.sin(math.pi*u)**2
            return p,False
        foot=target
    return foot,True

def knee_ik(hip,ankle):
    d=ankle-hip; l=float(np.linalg.norm(d)); u=d/l
    if not 1e-5 < l < THIGH+SHIN: raise ValueError('Unreachable ankle')
    forward=np.array([1.,0.,0.]); n=forward-u*np.dot(u,forward); n/=np.linalg.norm(n)
    return hip+u*(l/2)+n*math.sqrt(THIGH**2-(l/2)**2)

def pose(t, jaw=0.):
    L,lc=step_track(t,-1); R,rc=step_track(t,1)
    fear=smooth((t-9)/4)*(1-.5*smooth((t-24)/5))
    center=(L+R)/2; x=center[0]; breathe=.009*math.sin(2*math.pi*t*.31)
    hip=np.array([x,0.,.934+breathe-.025*fear]); chest=hip+np.array([.015-.065*fear,0.,.39])
    neck=chest+np.array([0.,0.,.15]); head=neck+np.array([0.,0.,.105]); look=.8*smooth((t-9)/1.5)-1.15*smooth((t-15)/1.5)
    joints={'pelvis':hip,'chest':chest,'neck':neck,'head':head}
    for side,name,foot,contact in [(-1,'L',L,lc),(1,'R',R,rc)]:
        h=hip+np.array([0.,side*.11,0.]); shoulder=chest+np.array([0.,side*.205,.03]);
        walk=smooth((t-1)/.5)*(1-smooth((t-6.4)/.5))+smooth((t-17)/.5)*(1-smooth((t-20.9)/.5))
        swing=.18*math.sin(2*math.pi*t/2.1)*side*walk
        u=np.array([swing+.10*fear,side*.045,-.285]); v=np.array([.05+.10*fear,side*.03,-.235+.11*fear])
        elbow=shoulder+UPPER_ARM*u/np.linalg.norm(u); wrist=elbow+FOREARM*v/np.linalg.norm(v)
        joints.update({f'hip_{name}':h,f'knee_{name}':knee_ik(h,foot),f'ankle_{name}':foot,f'shoulder_{name}':shoulder,f'elbow_{name}':elbow,f'wrist_{name}':wrist})
    face=dict.fromkeys(FACE,0.); blink=max(0.,1.-abs((t%3.8)-1.9)/.115)
    face.update(browInnerUp=.55*fear,browDownLeft=.15*fear,browDownRight=.18*fear,eyeWideLeft=.5*fear,eyeWideRight=.48*fear,eyeBlinkLeft=blink,eyeBlinkRight=blink,jawOpen=min(.85,.04+.19*fear+jaw),mouthFrownLeft=.25*fear,mouthFrownRight=.21*fear,mouthStretchLeft=.2*fear,mouthStretchRight=.22*fear,eyeLookOutLeft=max(0.,look)*.45,eyeLookInRight=max(0.,look)*.45,eyeLookInLeft=max(0.,-look)*.45,eyeLookOutRight=max(0.,-look)*.45)
    return joints,face,(lc,rc),look

LINES=[('pelvis','chest',15),('chest','neck',9),('neck','head',11)]+[(a+'_'+s,b+'_'+s,w) for s in ('L','R') for a,b,w in [('hip','knee',10),('knee','ankle',8),('shoulder','elbow',7),('elbow','wrist',6)]]

def frame(j,face,look,t):
    # Lightweight orthographic 3D projection. This is a diagnostic silhouette.
    x0=.35*j['pelvis'][0]; scale=156
    def project(v):
        x,y,z=v; return (round(315+scale*(x-x0+.58*y)),round(313-scale*z+.21*scale*y))
    im=np.zeros((H,W,3),np.uint8); im[:]=(17,20,24)
    cv2.rectangle(im,(0,0),(W,265),(25,29,31),-1); cv2.rectangle(im,(430,42),(542,265),(10,12,14),-1)
    cv2.line(im,(430,42),(542,42),(57,67,68),2); cv2.line(im,(430,42),(430,265),(57,67,68),2)
    for q in range(0,W,100): cv2.line(im,(q,359),(320,260),(29,34,36),1)
    for q in (275,294,318,350): cv2.line(im,(0,q),(639,q),(30,36,39),1)
    cv2.ellipse(im,(project(j['pelvis'])[0],313),(49,8),0,0,360,(9,11,13),-1)
    for a,b,w in LINES:
        color=(80,91,98) if a.endswith('_R') else (95,110,122)
        cv2.line(im,project(j[a]),project(j[b]),(7,12,16),w+4,cv2.LINE_AA)
        cv2.line(im,project(j[a]),project(j[b]),color,w,cv2.LINE_AA)
    cv2.fillConvexPoly(im,np.array([project(j['shoulder_L']),project(j['shoulder_R']),project(j['hip_R']),project(j['hip_L'])]),(72,83,94),cv2.LINE_AA)
    for s in ('L','R'):
        p=project(j['ankle_'+s]); cv2.ellipse(im,(p[0]+6,p[1]+3),(12,5),0,0,360,(70,82,90),-1,cv2.LINE_AA)
    p=project(j['head']); cv2.ellipse(im,p,(17,23),0,0,360,(84,111,142),-1,cv2.LINE_AA)
    for s in (-1,1):
        e=(p[0]+s*6+round(look*3),p[1]-4); aperture=max(1,round(3*(1-face['eyeBlinkLeft'])+face['eyeWideLeft']*2)); cv2.ellipse(im,e,(3,aperture),0,0,360,(15,20,25),-1,cv2.LINE_AA)
    cv2.ellipse(im,(p[0]+round(look*2),p[1]+9),(5,max(1,round(7*face['jawOpen']))),0,0,360,(25,25,36),-1,cv2.LINE_AA)
    cv2.putText(im,'CP05 | 3D JOINT / FACE PREVIS',(15,24),cv2.FONT_HERSHEY_SIMPLEX,.55,(185,194,200),1,cv2.LINE_AA)
    cv2.putText(im,f'{t:05.2f}s   TECHNICAL PROXY - NOT REALISTIC CGI',(15,345),cv2.FONT_HERSHEY_SIMPLEX,.44,(175,183,189),1,cv2.LINE_AA)
    return im

def run(out, horror_script=None):
    start=time.perf_counter(); out.mkdir(parents=True,exist_ok=True)
    frames=[]; contacts=[]; feet=[]; max_error=0.; arm_error=0.; floor=1.; count_active=set(); sheet=[]
    # Original Vietnamese test line; eSpeak is a synthetic placeholder, not production Voice Director.
    voice=out/'voice.wav'; subprocess.run(['espeak','-v','vi','-s','130','-w',str(voice),'Ai đang đứng sau cánh cửa? Tôi nghe thấy tiếng bước chân.'],check=True)
    pcm=out/'voice48.wav'; subprocess.run(['ffmpeg','-v','error','-y','-i',str(voice),'-ar','48000','-ac','1','-c:a','pcm_s16le',str(pcm)],check=True)
    with wave.open(str(pcm),'rb') as wav: data=np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2').astype(np.float32)/32768
    speech_start=11.; speech_end=speech_start+len(data)/48000
    if speech_end>17.: raise ValueError('Speech overlaps retreat')
    temp=out/'silent.mp4'
    enc=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-an','-c:v','libx264','-threads','2','-preset','fast','-pix_fmt','yuv420p',str(temp)],stdin=subprocess.PIPE)
    try:
        for i in range(FPS*SECONDS):
            t=i/FPS; a=round((t-speech_start)*48000); b=a+2000
            signal=data[max(0,a):min(len(data),b)] if b>0 and a<len(data) else np.array([])
            jaw=min(.48,float(np.sqrt(np.mean(signal**2)))*2.0) if len(signal) else 0.
            j,f,c,look=pose(t,jaw); count_active.update(k for k,v in f.items() if v>0.)
            assert len(f)==52 and all(0<=v<=1 for v in f.values()) and all(np.isfinite(v).all() for v in j.values())
            for s in ('L','R'):
                max_error=max(max_error,abs(np.linalg.norm(j['hip_'+s]-j['knee_'+s])-THIGH),abs(np.linalg.norm(j['knee_'+s]-j['ankle_'+s])-SHIN)); floor=min(floor,j['ankle_'+s][2]-.045)
                arm_error=max(arm_error,abs(np.linalg.norm(j['shoulder_'+s]-j['elbow_'+s])-UPPER_ARM),abs(np.linalg.norm(j['elbow_'+s]-j['wrist_'+s])-FOREARM))
            contacts.append(c); feet.append([j['ankle_L'].tolist(),j['ankle_R'].tolist()]); frames.append({'frame':i,'t':round(t,6),'joints':{k:np.round(v,6).tolist() for k,v in j.items()},'face':{k:round(v,5) for k,v in f.items()},'contact':c,'jaw_audio_proxy':round(jaw,5)})
            im=frame(j,f,look,t); enc.stdin.write(im.tobytes())
            if i in [24,120,240,360,480,624]: sheet.append(im)
    finally:
        enc.stdin.close(); rc=enc.wait()
    if rc: raise RuntimeError('ffmpeg failed')
    p=np.array(feet); c=np.array(contacts); sliding=np.linalg.norm(np.diff(p,axis=0),axis=2)[c[:-1]&c[1:]]
    max_slide=float(sliding.max()) if len(sliding) else 0.
    assert max_error<1e-6 and arm_error<1e-6 and floor>=-1e-6 and max_slide<1e-6
    dialogue=np.zeros((SECONDS*48000,2),np.float32); onset=round(speech_start*48000); dialogue[onset:onset+len(data)]=data[:,None]*.40
    audio=dialogue; sound_lane='voice only'; ducking_ratio=None
    if horror_script is not None:
        spec=importlib.util.spec_from_file_location('approved_cp04_audio',horror_script); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        rows=module.catalog(); scenes=[dict(start=0,end=9,mood='calm',ambience='night-insects'),dict(start=9,end=16,mood='unease',events=[dict(family='bamboo-knock',offset=1)]),dict(start=16,end=17,mood='silence'),dict(start=17,end=23,mood='climax',events=[dict(family='wooden-door',offset=1)]),dict(start=23,end=30,mood='unease',ambience='wind-bamboo')]
        cues=module.plan(scenes,rows); audio=module.mix(cues,rows,SECONDS,dialogue); unducked=module.mix(cues,rows,SECONDS); active=np.abs(dialogue[:,0])>.03; ducking_ratio=float(np.sqrt(np.mean((audio-dialogue)[active]**2))/np.sqrt(np.mean(unducked[active]**2))); sound_lane='CP04 procedural score and detector ducking'; (out/'cue_sheet.json').write_text(json.dumps(cues,indent=2))
    assert np.isfinite(audio).all() and np.max(np.abs(audio))<1
    if ducking_ratio is not None: assert ducking_ratio<.8
    mix=out/'mix.wav'
    with wave.open(str(mix),'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(np.rint(audio*32767).astype('<i2').tobytes())
    def measure(path):
        proc=subprocess.run(['ffmpeg','-hide_banner','-nostats','-i',str(path),'-af','loudnorm=I=-14:TP=-3.0:LRA=11:print_format=json','-f','null','-'],capture_output=True,text=True,check=True)
        return json.loads(proc.stderr[proc.stderr.rfind('{'):proc.stderr.rfind('}')+1])
    controlled=out/'controlled.wav'; subprocess.run(['ffmpeg','-v','error','-y','-i',str(mix),'-af','acompressor=threshold=0.10:ratio=3:attack=5:release=120','-c:a','pcm_s24le',str(controlled)],check=True)
    m=measure(controlled); master=out/'master.wav'; norm='loudnorm=I=-14:TP=-3.0:LRA=11:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}:linear=true'.format(**m)
    subprocess.run(['ffmpeg','-v','error','-y','-i',str(controlled),'-af',norm,'-ar','48000','-c:a','pcm_s24le',str(master)],check=True)
    target=out/'cp05-character-previs.mp4'; subprocess.run(['ffmpeg','-v','error','-y','-i',str(temp),'-i',str(master),'-map','0:v','-map','1:a','-c:v','copy','-c:a','aac','-b:a','128k','-t',str(SECONDS),'-movflags','+faststart',str(target)],check=True)
    probe=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',str(target)])); vs=next(s for s in probe['streams'] if s['codec_type']=='video'); aus=next(s for s in probe['streams'] if s['codec_type']=='audio'); assert int(vs['nb_frames'])==720 and abs(float(probe['format']['duration'])-30)<.05 and aus['codec_name']=='aac'
    subprocess.run(['ffmpeg','-v','error','-i',str(target),'-f','null','-'],check=True)
    audio_qa=measure(target); lufs=float(audio_qa['input_i']); peak=float(audio_qa['input_tp']); assert abs(lufs+14)<=.6 and peak<=-1.5, (lufs,peak)
    cv2.imwrite(str(out/'contact-sheet.jpg'),np.vstack([np.hstack(sheet[:3]),np.hstack(sheet[3:])]))
    (out/'motion.json').write_text(json.dumps(frames,separators=(',',':')))
    qa={'status':'PASS_PROXY_TECHNICAL_ONLY','seconds':SECONDS,'frames':720,'fps':FPS,'resolution':[W,H],'face_channels':52,'animated_channels':len(count_active),'max_leg_length_error_m':max_error,'max_arm_length_error_m':arm_error,'sound_lane':sound_lane,'ducking_rms_ratio_during_voiced_samples':ducking_ratio,'delivery_lufs':lufs,'delivery_true_peak_dbtp':peak,'max_contact_slide_m_per_frame':max_slide,'min_sole_clearance_m':floor,'speech_start_s':speech_start,'speech_end_s':round(speech_end,3),'speech_engine':'eSpeak Vietnamese placeholder; envelope jaw only, phoneme sync NOT_RUN','decode':'PASS','blender':'NOT_AVAILABLE','skinned_character':'NOT_RUN','natural_motion_visual':'NOT_RUN','cinematic_render':'NOT_RUN','production_tts':'NOT_RUN','api_usd':0,'wall_s':round(time.perf_counter()-start,3),'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'mp4_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
    (out/'qa.json').write_text(json.dumps(qa,indent=2)+'\n'); print(json.dumps(qa,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',required=True,type=Path);p.add_argument('--horror-script',type=Path,help='Explicit path to reviewed CP04 horror.py');a=p.parse_args();run(a.out,a.horror_script)
