#!/usr/bin/env python3
"""AFPS voice director: a dialogue script -> cast, per-line voices with emotion/pace/pauses, timeline, subtitles,
mouth curves, music + SFX mix and QA. CPU only, offline after the first model download, 0 paid API.

  python voice/director.py render SCRIPT.md --out DIR [--series NAME] [--recast] [--max-seconds S] [--no-lipsync]
  python voice/director.py batch  A.md B.md ... --out-root DIR [--series NAME]     # one engine load for all scripts
  python voice/director.py cast   SCRIPT.md [--series NAME]                         # show / fix the cast, no audio

Engines (each in its own venv, called as a subprocess): Vietnamese -> VieNeu-TTS v3 Turbo; English and the other
Qwen languages -> Qwen3-TTS CustomVoice 0.6B. Run this file with the voice venv (numpy, scipy, soundfile) and FFmpeg.
Env: VIENEU_PY, QWEN_PY, VOICE_CACHE, EARSHOT, ESPEAK. Script format and design notes: voice/README.md.
"""
import argparse, hashlib, json, math, os, re, shlex, shutil, subprocess, sys, tempfile, time, unicodedata
import numpy as np, soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
VIENEU_PY = os.environ.get('VIENEU_PY', '/root/.vieneu-tts/venv/bin/python')
QWEN_PY = os.environ.get('QWEN_PY', '/root/afps/qwen3-venv/bin/python')
CACHE = os.environ.get('VOICE_CACHE', '/root/afps/voice-cache')
EARSHOT = os.environ.get('EARSHOT', '/root/studio/earshot-venv/bin/earshot')
SR = 48000
RETAKE_CER, FAIL_CER, MAX_RETAKES = .15, .25, 2   # ASR round-trip: retake above .15, fail above .25 after retakes
CACHE_VERSION = 'afps-voice-1'           # bump to invalidate every cached clip
ENGINE_VERSION = {'vieneu': 'vieneu 3.8.7 v3turbo onnx', 'qwen3': 'Qwen3-TTS-12Hz-0.6B-CustomVoice @022e286b'}
QWEN_LANG = {'en': 'English', 'zh': 'Chinese', 'ja': 'Japanese', 'ko': 'Korean', 'de': 'German', 'fr': 'French',
             'ru': 'Russian', 'pt': 'Portuguese', 'es': 'Spanish', 'it': 'Italian'}

# ---------------------------------------------------------------- delivery vocabulary (own design)
# temperature (VieNeu sampling), gain dB, tempo, VieNeu inline cue, Qwen instruction
EMO = {
    'calm':      (.32, 0.0, 1.00, None, 'calm and measured'),
    'narrate':   (.35, 0.0, .97, None, 'warm storytelling narrator, unhurried'),
    'happy':     (.50, 1.0, 1.04, None, 'cheerful, smiling while speaking'),
    'laugh':     (.55, 1.0, 1.00, '[cười]', 'laughing while speaking'),
    'sad':       (.35, -2.0, .93, None, 'sad and subdued'),
    'sigh':      (.35, -1.0, .95, '[thở dài]', 'sighing, tired'),
    'angry':     (.55, 2.5, 1.06, None, 'angry, sharp and clipped'),
    'shout':     (.60, 4.0, 1.05, None, 'shouting loudly'),
    'whisper':   (.30, -6.0, .95, None, 'whispering softly'),
    'surprised': (.50, 1.5, 1.05, None, 'surprised, exclaiming'),
    'scared':    (.50, 0.0, 1.08, None, 'scared, voice trembling'),
    'proud':     (.45, 1.0, .96, None, 'smug and pompous, showing off'),
    'sarcastic': (.45, 0.0, .97, None, 'dry and sarcastic'),
    'curious':   (.42, 0.0, 1.00, None, 'curious, asking politely'),
    'hesitant':  (.40, -1.0, .94, '[hắng giọng]', 'hesitant, clearing the throat first'),
}
SYN = {'vui': 'happy', 'mừng': 'happy', 'cười': 'laugh', 'buồn': 'sad', 'thở dài': 'sigh', 'giận': 'angry',
       'tức': 'angry', 'hét': 'shout', 'quát': 'shout', 'thì thầm': 'whisper', 'thầm': 'whisper', 'ngạc nhiên': 'surprised',
       'sợ': 'scared', 'run': 'scared', 'khoe': 'proud', 'tự đắc': 'proud', 'mỉa': 'sarcastic', 'mỉa mai': 'sarcastic',
       'tò mò': 'curious', 'ngập ngừng': 'hesitant', 'bình thản': 'calm', 'kể': 'narrate', 'kể chuyện': 'narrate'}
PACE = {'rất nhanh': 1.15, 'very fast': 1.15, 'nhanh': 1.08, 'fast': 1.08, 'chậm': .92, 'slow': .92, 'rất chậm': .85,
        'very slow': .85}


def norm(s):
    return unicodedata.normalize('NFC', s.strip())


def sha(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


# ---------------------------------------------------------------- script
LINE = re.compile(r'^([A-ZĐÀ-Ỹ0-9_]{1,24})\s*(?:\(([^)]*)\))?\s*:\s*(.+)$')
PAUSE = re.compile(r'^\[(?:pause|nghỉ)\s+([\d.]+)\s*s?\]$', re.I)
SFX = re.compile(r'^\{sfx:\s*([^}]*)\}$', re.I)


def parse(path):
    H = {'title': os.path.basename(path), 'lang': 'vi', 'series': None, 'cast': {}, 'music': {}}
    items = []
    for raw in open(path, encoding='utf-8'):
        s = norm(raw)
        if not s or s.startswith('//'): continue
        if s.startswith('#'):
            k, _, v = s[1:].strip().partition(':'); k, v = k.strip().lower(), v.strip()
            if k.startswith('cast '):
                who = k.split(None, 1)[1].upper(); toks = shlex.split(v)   # voice="Ngọc Linh" or voice=Ngọc_Linh
                kv = {a: b.replace('_', ' ') if a == 'voice' else b for a, b in (t.split('=', 1) for t in toks if '=' in t)}
                H['cast'][who] = {'hints': [t for t in toks if '=' not in t], **kv}
            elif k == 'music': H['music'] = dict(t.split('=', 1) for t in v.split() if '=' in t)
            elif k in ('title', 'lang', 'series'): H[k] = v
            continue
        m = PAUSE.match(s)
        if m: items.append({'kind': 'pause', 'dur': float(m.group(1))}); continue
        m = SFX.match(s)
        if m:
            toks = m.group(1).split(); k = next((i for i, t in enumerate(toks) if re.match(r'^(at|gain)=', t)), len(toks))
            kv = dict(t.split('=', 1) for t in toks[k:] if '=' in t)    # "es:sound=x/y" stays part of the source
            items.append({'kind': 'sfx', 'src': ' '.join(toks[:k]), **kv}); continue
        m = LINE.match(s)
        if not m: raise SystemExit(f'{path}: cannot read line: {s!r}')
        who, dirs, text = m.group(1), [d.strip().lower() for d in (m.group(2) or '').split(',') if d.strip()], m.group(3).strip()
        L = {'kind': 'line', 'who': who, 'text': text, 'emotion': None, 'pace': 1.0, 'pause': None, 'lang': None, 'at': None}
        for d in dirs:
            if '=' in d:
                k, v = [x.strip() for x in d.split('=', 1)]
                if k in ('pace', 'speed'): L['pace'] = float(v)
                elif k in ('pause', 'nghỉ'): L['pause'] = float(v)
                elif k in ('at', 'lang', 'take'): L[k] = float(v) if k == 'at' else v
                elif k == 'overlap': L['pause'] = -float(v)
            elif d in EMO: L['emotion'] = d
            elif d in SYN: L['emotion'] = SYN[d]
            elif d in PACE: L['pace'] = PACE[d]
            elif d in QWEN_LANG or d == 'vi': L['lang'] = d
        items.append(L)
    return H, items


# ---------------------------------------------------------------- casting (series registry = voice consistency)
def catalog():
    return json.load(open(os.path.join(HERE, 'voices.json')))


def reg_path(series):
    return os.path.join(HERE, 'cast', f'{series}.json')


def cast(H, items, series, recast=False, allow_unverified=False):
    rp = reg_path(series); R = json.load(open(rp)) if os.path.exists(rp) else {'series': series, 'characters': {}}
    C = R['characters']; V = catalog(); notes = []
    used = {(c['engine'], c['voice']) for c in C.values()}
    whos = list(dict.fromkeys([i['who'] for i in items if i['kind'] == 'line']))
    pans = [0, -.25, .25, -.4, .4, -.12, .12]
    for who in whos:
        hint = H['cast'].get(who, {}); hints = [h.lower() for h in hint.get('hints', [])]
        lang = hint.get('lang') or next((h for h in hints if h in QWEN_LANG), None) or H['lang']
        engine = 'vieneu' if lang == 'vi' else 'qwen3'
        if who in C and not recast:
            if hint.get('voice') and hint['voice'] != C[who]['voice']:
                notes.append(f'{who}: script asks voice {hint["voice"]}, registry keeps {C[who]["voice"]} (use --recast)')
            continue
        gender = 'female' if any(h in ('female', 'nữ', 'woman', 'girl') for h in hints) else \
                 'male' if any(h in ('male', 'nam', 'man', 'boy') for h in hints) else None
        narrator = 'narrator' in hints or 'dẫn' in hints or who in ('KE', 'NARRATOR', 'NGUOIKE')
        old = any(h in ('old', 'già', 'elder') for h in hints); young = any(h in ('young', 'trẻ', 'child', 'teen') for h in hints)
        region = next((h for h in hints if h in ('bắc', 'nam', 'trung')), 'bắc')
        voice = hint.get('voice')
        if not voice:
            pool = [v for v in V[engine] if (v['card_listed'] or allow_unverified) and (engine, v['id']) not in used]
            def score(v):
                st = (v.get('style') or '').lower(); s = 0
                if gender and v['gender'] == gender: s += 10
                if engine == 'vieneu' and (v.get('region') or '').lower() == region: s += 3
                if narrator and ('kể chuyện' in st or 'đọc truyện' in st): s += 4
                if not narrator and 'tự nhiên' in st: s += 2
                if 'tin tức' in st: s -= 1
                if engine == 'qwen3' and QWEN_LANG.get(lang) == v['native']: s += 6
                if old and ('kể chuyện' in st or 'seasoned' in st or 'mellow' in st): s += 1
                if young and ('young' in st or 'youthful' in st or 'tự nhiên' in st): s += 1
                return (s, int(sha(series, who, v['id'])[:6], 16) % 997)      # deterministic tie-break
            if not pool: raise SystemExit(f'{who}: no free {engine} voice left (card-listed); add a consented clone')
            voice = max(pool, key=score)['id']
        tempo = float(hint.get('pace', .94 if old else 1.04 if young else 1.0))
        C[who] = {'engine': engine, 'voice': voice, 'lang': lang, 'tempo': tempo, 'gain_db': float(hint.get('gain', 0)),
                  'temperature': float(hint.get('temp', .4)), 'pan': pans[len(C) % len(pans)] if not narrator else 0,
                  'narrator': narrator, 'hints': hints, 'locked': True, 'since': time.strftime('%Y-%m-%d')}
        used.add((engine, voice)); notes.append(f'{who}: cast {engine}/{voice}')
    os.makedirs(os.path.dirname(rp), exist_ok=True); json.dump(R, open(rp, 'w'), ensure_ascii=False, indent=1)
    return C, notes


# ---------------------------------------------------------------- synthesis with a content-addressed cache
def plan(H, items, C):
    jobs = []
    for n, L in enumerate(i for i in items if i['kind'] == 'line'):
        c = C[L['who']]; emo = L['emotion'] or ('narrate' if c['narrator'] else 'calm')
        temp, _, _, cue, instr = EMO[emo]; temp = round(temp + (c['temperature'] - .4), 3)
        text = L['text']
        if c['engine'] == 'vieneu' and cue and cue not in text: text = f'{cue} {text}'
        key = sha(CACHE_VERSION, ENGINE_VERSION[c['engine']], c['voice'], text, temp, instr if c['engine'] == 'qwen3' else None,
                  str(L.get('take', '1')))
        L.update(n=n, emotion=emo, engine=c['engine'], voice=c['voice'], tts_text=text, temperature=temp, instruct=instr,
                 key=key, raw=os.path.join(CACHE, c['engine'], key[:2], key + '.wav'),
                 lang=L['lang'] or c['lang'])
        jobs.append(L)
    return jobs


def synthesize(jobs, log):
    todo = {}
    for L in jobs:
        if os.path.exists(L['raw']): L['cache'] = 'hit'; continue
        L['cache'] = 'miss'; os.makedirs(os.path.dirname(L['raw']), exist_ok=True)
        todo.setdefault(L['engine'], {})[L['key']] = L            # same text+voice twice -> one synthesis
    for engine, js in todo.items():
        spec = [{'out': L['raw'], 'text': L['tts_text'], 'voice': L['voice'], 'temperature': L['temperature'],
                 'seed': int(L['key'][:8], 16), 'language': QWEN_LANG.get(L['lang'], 'English'), 'instruct': L['instruct']}
                for L in js.values()]
        f = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(spec, f, ensure_ascii=False); f.close()
        py, worker = (VIENEU_PY, 'vieneu_worker.py') if engine == 'vieneu' else (QWEN_PY, 'qwen3_worker.py')
        env = {**os.environ, 'HF_HOME': os.environ.get('HF_HOME', '/root/afps/models')} if engine == 'qwen3' else None
        t = time.time(); r = subprocess.run([py, os.path.join(HERE, 'engines', worker), f.name], capture_output=True, text=True, env=env)
        os.unlink(f.name)
        if r.returncode: raise SystemExit(f'{engine} worker failed:\n{r.stderr[-1500:]}')
        st = json.loads(r.stdout[r.stdout.index('{'):]); st['wall_s'] = round(time.time() - t, 1); log.append(st)
    for L in jobs:
        if not os.path.exists(L['raw']):
            twin = next((J for J in jobs if J['key'] == L['key'] and os.path.exists(J['raw'])), None)
            if not twin: raise SystemExit(f'line {L["n"]}: no audio produced')


# ---------------------------------------------------------------- per-line post: trim, tempo, level (cached too)
def ff(*a):
    return subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-y', *a], capture_output=True, text=True)


def lufs(path):
    j = ff('-i', path, '-af', 'loudnorm=I=-20:TP=-2:LRA=11:print_format=json', '-f', 'null', '-').stderr
    try: return float(json.loads(j[j.rindex('{'):j.rindex('}') + 1])['input_i'])
    except Exception: return -30.0


def post(L, C):
    c = C[L['who']]; _, g_emo, t_emo, _, _ = EMO[L['emotion']]
    tempo = round(c['tempo'] * t_emo * L['pace'], 3); gain = c['gain_db'] + g_emo
    pk = sha(L['key'], tempo, gain, 'post-2'); out = os.path.join(CACHE, 'post', pk[:2], pk + '.wav'); L['clip'] = out
    if os.path.exists(out): return
    os.makedirs(os.path.dirname(out), exist_ok=True)
    a, sr = sf.read(L['raw'], dtype='float32', always_2d=True); a = a.mean(1)
    if sr != SR:
        from scipy.signal import resample_poly
        g = math.gcd(SR, sr); a = resample_poly(a, SR // g, sr // g).astype(np.float32)
    env = np.convolve(np.abs(a), np.ones(480) / 480, 'same'); on = np.where(env > 10 ** (-45 / 20))[0]
    if len(on): a = a[max(0, on[0] - 2400):min(len(a), on[-1] + 3360)]
    fade = np.minimum(1, np.arange(len(a)) / 240); a = a * fade * fade[::-1]
    tmp = out + '.tmp.wav'; sf.write(tmp, a, SR)
    level = lufs(tmp); g_db = (-20.0 - level) + gain
    af = f'volume={g_db:.2f}dB' + (f',atempo={tempo}' if abs(tempo - 1) > .005 else '') + ',alimiter=limit=0.89:level=false'
    r = ff('-i', tmp, '-af', af, '-ar', str(SR), '-ac', '1', out); os.remove(tmp)
    if r.returncode: raise SystemExit(r.stderr[-800:])


# ---------------------------------------------------------------- timeline
def gap(prev, L, C):
    if L['pause'] is not None: return L['pause']
    if prev is None: return .5
    g = .35 if prev['who'] == L['who'] else .5
    if C[L['who']]['narrator'] or C[prev['who']]['narrator']: g += .25
    t = prev['text'].rstrip()
    if t.endswith('...') or t.endswith('…'): g += .35
    elif t.endswith('?'): g += .15
    elif t.endswith('!'): g += .05
    return g


def timeline(items, jobs, C, max_seconds=None):
    t, prev, out, sfx, extra = .6, None, [], [], 0.0
    it = iter(jobs)
    for i in items:
        if i['kind'] == 'pause': extra += i['dur']; continue
        if i['kind'] == 'sfx': sfx.append({**i, 'after': out[-1]['n'] if out else None, 'anchor_t': t}); continue
        L = next(it); d = sf.info(L['clip']).duration
        t0 = L['at'] if L['at'] is not None else (t if prev is None else prev['t1'] + gap(prev, L, C) + extra)
        extra = 0.0
        if max_seconds and t0 > max_seconds: break
        L.update(t0=round(t0, 3), t1=round(t0 + d, 3), dur=round(d, 3)); out.append(L); prev = L; t = L['t1']
    return out, sfx


# ---------------------------------------------------------------- subtitles (script text, not ASR)
def tc(s, vtt=False):
    h, m = int(s // 3600), int(s % 3600 // 60); x = s % 60
    return f'{h:02d}:{m:02d}:{x:06.3f}'.replace('.', '.' if vtt else ',')


def wrap(text, width=42):
    if len(text) <= width: return text
    words = text.split(); best = None
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:]); sc = abs(len(a) - len(b))
        if max(len(a), len(b)) <= width + 8 and (best is None or sc < best[0]): best = (sc, a + '\n' + b)
    return best[1] if best else text


def subtitles(lines, out):
    srt, vtt = [], ['WEBVTT', '']
    for k, L in enumerate(lines, 1):
        txt = re.sub(r'\[(?:cười|thở dài|hắng giọng)\]\s*', '', L['text']).strip()
        end = max(L['t1'] + .25, L['t0'] + 1.0)
        if k < len(lines): end = min(end, lines[k]['t0'] - .04)
        srt += [str(k), f'{tc(L["t0"])} --> {tc(end)}', wrap(txt), '']
        vtt += [f'{tc(L["t0"], 1)} --> {tc(end, 1)}', f'<v {L["who"]}>{wrap(txt)}', '']
    open(out + '.srt', 'w').write('\n'.join(srt)); open(out + '.vtt', 'w').write('\n'.join(vtt))


# ---------------------------------------------------------------- ASR (QA + word timings) and lip-sync curves
def asr(lines, model='small'):
    res, need = {}, []
    for L in lines:
        cp = os.path.join(CACHE, 'asr', sha(L['clip'], model) + '.json')
        if os.path.exists(cp): res[L['clip']] = json.load(open(cp))
        else: need.append(L)
    if need:
        for a in _asr(need, model):
            json.dump(a, open(os.path.join(CACHE, 'asr', sha(a['wav'], model) + '.json'), 'w'), ensure_ascii=False); res[a['wav']] = a
    return [res[L['clip']] for L in lines]


def _asr(lines, model):
    os.makedirs(os.path.join(CACHE, 'asr'), exist_ok=True)
    spec = [{'wav': L['clip'], 'lang': 'vi' if L['lang'] == 'vi' else L['lang']} for L in lines]
    f = tempfile.NamedTemporaryFile('w', suffix='.json', delete=False); json.dump(spec, f); f.close()
    r = subprocess.run([VIENEU_PY, os.path.join(HERE, 'engines', 'asr_worker.py'), f.name], capture_output=True, text=True,
                       env={**os.environ, 'ASR_MODEL': model})
    os.unlink(f.name)
    if r.returncode: raise SystemExit('asr failed: ' + r.stderr[-800:])
    return json.loads(r.stdout[r.stdout.index('['):])


def cer(ref, hyp):
    f = lambda s: re.sub(r'\s+', ' ', re.sub(r'[^\w\s]', ' ', re.sub(r'\[[^\]]*\]', ' ', s.lower()))).strip()
    a, b = f(ref), f(hyp)
    if not a: return 0.0
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return round(d[-1] / len(a), 3)


def lipsync(lines, A, out_dir, dur):
    fd = os.path.join(out_dir, 'face'); os.makedirs(fd, exist_ok=True); rows = []
    for L, a in zip(lines, A):
        wf = os.path.join(fd, f'l{L["n"]:03d}.words.json'); json.dump(a['words'], open(wf, 'w'), ensure_ascii=False)
        tag = {'laugh': 'laughing', 'angry': 'angry', 'sad': 'sad', 'happy': 'happy', 'shout': 'shouting', 'whisper': 'whispering',
               'surprised': 'surprised', 'scared': 'scared', 'proud': 'smug'}.get(L['emotion'])
        text = re.sub(r'\[(?:cười|thở dài|hắng giọng)\]\s*', '', L['text'])
        rows.append({'id': f'l{L["n"]:03d}', 'audio': os.path.abspath(L['clip']), 'text': (f'[{tag}] ' if tag else '') + text,
                     'lang': 'vi' if L['lang'] == 'vi' else L['lang'], 'words': os.path.basename(wf), 'speaker': L['who']})
    man = os.path.join(fd, 'lines.json'); json.dump(rows, open(man, 'w'), ensure_ascii=False, indent=1)
    r = subprocess.run([sys.executable, os.path.join(HERE, 'third_party', 'lipsync', 'lipsync.py'), '--manifest', man,
                        '--out-dir', fd], capture_output=True, text=True)
    fps, n = 60, int(dur * 60) + 1; M = {}
    for L in lines:
        p = os.path.join(fd, f'l{L["n"]:03d}.json')
        if not os.path.exists(p): continue
        c = json.load(open(p)); C_ = c['curves']; g = lambda k, j: C_[k][j] if k in C_ else 0.0
        m = M.setdefault(L['who'], {'fps': fps, 'open': [0.0] * n, 'wide': [0.0] * n, 'blink': [0.0] * n, 'visemes': []})
        k0 = round((L['t0'] - c['lead_in']) * fps)
        for j in range(c['frames']):
            k = k0 + j
            if 0 <= k < n:
                m['open'][k] = round(max(0.0, g('jawOpen', j) - .5 * g('mouthClose', j)), 3)
                m['wide'][k] = round((g('mouthStretchLeft', j) + g('mouthStretchRight', j) - g('mouthFunnel', j) - g('mouthPucker', j)) / 2, 3)
                m['blink'][k] = round((g('eyeBlinkLeft', j) + g('eyeBlinkRight', j)) / 2, 3)
        m['visemes'] += [{'v': v['v'], 't0': round(L['t0'] + v['t0'], 3), 't1': round(L['t0'] + v['t1'], 3)} for v in c.get('visemes', [])]
    for m in M.values():                       # 3-frame median on jaw open: removes single-frame chatter flagged by lipsync QA
        o = np.array(m['open']); o[1:-1] = np.median(np.stack([o[:-2], o[1:-1], o[2:]]), 0); m['open'] = [round(float(x), 3) for x in o]
    json.dump(M, open(os.path.join(out_dir, 'mouth.json'), 'w'))
    msg = (r.stdout.strip().splitlines() or [''])[-1]
    q = open(os.path.join(fd, 'qa.md')).read() if os.path.exists(os.path.join(fd, 'qa.md')) else ''
    rows = [l.split('|') for l in q.splitlines() if l.startswith('| l')]
    hard = [x[1].strip() for x in rows if len(x) > 10 and (x[7].strip().startswith('0/') and x[7].strip() != '0/0' or
                                                          int((x[10].strip() or '0')) > 1)]
    return (not hard), msg + (f' | chatter<=1 smoothed in mouth.json' if r.returncode and not hard else '')


def mouth_sync(out):
    """Correlation of each character's jaw curve with its own stem energy at 60 fps (QA: >= .5 expected)."""
    M = json.load(open(os.path.join(out, 'mouth.json'))); r = {}
    for w, m in M.items():
        a, sr = sf.read(os.path.join(out, 'stems', f'{w}.wav')); hop = sr // 60; n = min(len(m['open']), len(a) // hop)
        rms = np.sqrt(np.mean(a[:n * hop].reshape(n, hop) ** 2, 1)); o = np.array(m['open'][:n]); sp = rms > .01
        r[w] = {'corr': round(float(np.corrcoef(rms, o)[0, 1]), 2), 'open_when_speaking': round(float((o[sp] > .1).mean()), 2),
                'open_when_silent': round(float((o[~sp] > .1).mean()), 3)}
    return r


# ---------------------------------------------------------------- music bed (own procedural score) + SFX + master
def music_bed(dur, seed=7, bpm=84):
    rng = np.random.default_rng(seed); t = np.arange(int(dur * SR)) / SR; out = np.zeros((len(t), 2), np.float32)
    scale = [0, 2, 4, 7, 9]; root = 146.83; beat = 60 / bpm
    for k, f in enumerate([root / 2, root * 1.5 / 2]):                      # soft pad (fifth)
        pad = .05 * np.sin(2 * np.pi * f * t + k) * (.6 + .4 * np.sin(2 * np.pi * t / 7.3 + k))
        out[:, 0] += pad; out[:, 1] += pad * .9
    n = 0
    while n * beat < dur:                                                    # plucked pentatonic motif
        if rng.random() < .72:
            st = scale[rng.integers(5)] + 12 * rng.integers(0, 2); f = root * 2 ** (st / 12); s0 = int(n * beat * SR)
            L = int(1.2 * SR); tt = np.arange(L) / SR; env = np.exp(-tt * 3.2) * np.minimum(1, tt / .004)
            w = (np.sin(2 * np.pi * f * tt) + .3 * np.sin(4 * np.pi * f * tt)) * env * .08
            e = min(len(t), s0 + L); pan = rng.uniform(-.4, .4)
            out[s0:e, 0] += w[:e - s0] * (1 - pan); out[s0:e, 1] += w[:e - s0] * (1 + pan)
        n += 1 if rng.random() < .7 else .5
    fade = np.minimum(1, np.minimum(t / 2, (dur - t) / 3)).clip(0, 1)[:, None]
    return out * fade


def sfx_clip(src, base_dir, out_dir):
    if src.startswith('es:'):
        p = os.path.join(out_dir, 'sfx', sha(src)[:12] + '.wav'); os.makedirs(os.path.dirname(p), exist_ok=True)
        if not os.path.exists(p):
            req = src[3:]; args = [EARSHOT, 'make', '-o', p] + (['--sound', req[6:]] if req.startswith('sound=') else [req])
            if subprocess.run(args, capture_output=True).returncode: return None
        src = p
    else: src = src if os.path.isabs(src) else os.path.join(base_dir, src)
    if not os.path.exists(src): return None
    a, sr = sf.read(src, dtype='float32', always_2d=True)
    if sr != SR:
        from scipy.signal import resample_poly
        g = math.gcd(SR, sr); a = resample_poly(a, SR // g, sr // g, axis=0).astype(np.float32)
    return a if a.shape[1] == 2 else np.repeat(a[:, :1], 2, 1)


def place(buf, x, t, gain_db=0.0, pan=0.0):
    s = int(t * SR)
    if s >= len(buf) or s + len(x) <= 0: return
    x = x[max(0, -s):]; s = max(0, s); e = min(len(buf), s + len(x)); g = 10 ** (gain_db / 20)
    if x.ndim == 1: buf[s:e, 0] += x[:e - s] * g * (1 - max(0, pan)); buf[s:e, 1] += x[:e - s] * g * (1 + min(0, pan))
    else: buf[s:e] += x[:e - s] * g


def master(dialog, music, fx, out):
    env = np.convolve(np.abs(dialog).mean(1), np.ones(2400) / 2400, 'same')
    speech = (env > 10 ** (-38 / 20)).astype(np.float32)
    k = int(.35 * SR); speech = np.convolve(speech, np.ones(k) / k, 'same').clip(0, 1)   # attack/release ~0.35 s
    duck = 1 - speech * (1 - 10 ** (-11 / 20))                               # music -11 dB under dialogue
    mix = dialog + music * duck[:, None] + fx * (1 - speech * .35)[:, None]
    raw = out + '.raw.wav'; sf.write(raw, mix, SR, subtype='FLOAT')
    j = ff('-i', raw, '-af', 'loudnorm=I=-14:TP=-2.0:LRA=11:print_format=json', '-f', 'null', '-').stderr
    m = json.loads(j[j.rindex('{'):j.rindex('}') + 1])
    af = (f"loudnorm=I=-14:TP=-2.0:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    ff('-i', raw, '-af', af, '-ar', str(SR), out + '.wav'); os.remove(raw)
    ff('-i', out + '.wav', '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', out + '.m4a')
    r = {}
    for k, f in (('', out + '.wav'), ('aac_', out + '.m4a')):     # AAC adds inter-sample overs: master at -2.0 so the AAC stays <= -1.5
        q = ff('-i', f, '-af', 'ebur128=peak=true', '-f', 'null', '-').stderr
        r[k + 'lufs'] = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', q)[-1]); r[k + 'true_peak'] = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', q)[-1])
    return r


# ---------------------------------------------------------------- render
def render(script, out, series=None, recast=False, max_seconds=None, do_lips=True, jobs_ready=None, H_items=None):
    T0 = time.time(); H, items = H_items or parse(script); series = series or H['series'] or 'default'
    os.makedirs(out, exist_ok=True); C, notes = cast(H, items, series, recast)
    jobs = jobs_ready or plan(H, items, C); log = []
    if jobs_ready is None: synthesize(jobs, log)
    for L in jobs: post(L, C)
    # ASR round-trip; lines that read wrong get new takes (new seed), the best take wins (deterministic, cached)
    A = asr(jobs)
    for L, a in zip(jobs, A): L['asr'] = a['text']; L['words'] = a['words']; L['cer'] = cer(L['text'], a['text']); L['take'] = '1'
    for rnd in range(MAX_RETAKES):
        bad = [L for L in jobs if L['cer'] > RETAKE_CER]
        if not bad: break
        alts = []
        for L in bad:
            J = dict(L); J['take'] = str(rnd + 2); J['key'] = sha(CACHE_VERSION, ENGINE_VERSION[J['engine']], J['voice'], J['tts_text'],
                J['temperature'], J['instruct'] if J['engine'] == 'qwen3' else None, J['take'])
            J['raw'] = os.path.join(CACHE, J['engine'], J['key'][:2], J['key'] + '.wav'); alts.append(J)
        synthesize(alts, log)
        for J in alts: post(J, C)
        for L, J, a in zip(bad, alts, asr(alts)):
            c2 = cer(J['text'], a['text']); notes.append(f"retake line {L['n']} take {J['take']}: CER {L['cer']} -> {c2}")
            if c2 < L['cer']: L.update(take=J['take'], key=J['key'], raw=J['raw'], clip=J['clip'], cache=J['cache'], cer=c2, asr=a['text'], words=a['words'])
    lines, cues = timeline(items, jobs, C, max_seconds)
    dur = round(lines[-1]['t1'] + float(H['music'].get('tail', 2.0)), 3)
    N = int(dur * SR); dialog = np.zeros((N, 2), np.float32); stems = {}
    for L in lines:
        a, _ = sf.read(L['clip'], dtype='float32'); pan = C[L['who']]['pan']
        place(dialog, a, L['t0'], 0, pan); st = stems.setdefault(L['who'], np.zeros(N, np.float32))
        s = int(L['t0'] * SR); st[s:s + len(a)] += a[:N - s]
    os.makedirs(os.path.join(out, 'stems'), exist_ok=True)
    for who, st in stems.items(): sf.write(os.path.join(out, 'stems', f'{who}.wav'), st, SR)
    sf.write(os.path.join(out, 'stems', 'dialog.wav'), dialog, SR)
    mus = H['music']; music = np.zeros_like(dialog)
    if mus.get('file'):
        m = sfx_clip(mus['file'], os.path.dirname(os.path.abspath(script)), out)
        if m is not None: music[:min(N, len(m))] = np.tile(m, (int(np.ceil(N / len(m))), 1))[:N]
    elif mus.get('bed', 'auto') != 'none': music = music_bed(dur, seed=int(sha(H['title'])[:6], 16))
    music *= 10 ** (float(mus.get('gain', -16)) / 20) / max(1e-6, np.abs(music).max())
    fx = np.zeros_like(dialog); sfx_log = []
    for c in cues:
        a = sfx_clip(c['src'], os.path.dirname(os.path.abspath(script)), out)
        base = next((L for L in lines if L['n'] == c['after']), None)
        at = str(c.get('at', '+0'))     # "+0.3" = after the previous line ends (default), "-0.5" = before it ends, "12.4" = absolute
        t = (base['t1'] if base else 0) + float(at) if at[0] in '+-' else float(at)
        if a is None: sfx_log.append({'src': c['src'], 't': t, 'ok': False}); continue
        place(fx, a / max(1e-6, np.abs(a).max()) * .7, t, float(c.get('gain', -8))); sfx_log.append({'src': c['src'], 't': round(t, 2), 'ok': True})
    sf.write(os.path.join(out, 'stems', 'music.wav'), music, SR); sf.write(os.path.join(out, 'stems', 'sfx.wav'), fx, SR)
    name = os.path.join(out, 'mix'); loud = master(dialog, music, fx, name)
    subtitles(lines, os.path.join(out, 'subtitles'))
    T1 = time.time()
    lips_ok, lips_msg = lipsync(lines, [{'words': L['words']} for L in lines], out, dur) if do_lips else (None, 'skipped')
    ms = mouth_sync(out) if do_lips else {}
    T2 = time.time()
    # QA
    overl = [(a['n'], b['n']) for a, b in zip(lines, lines[1:]) if b['t0'] < a['t1'] - .05 and (b.get('pause') or 0) >= 0]
    rate = [round(len(L['text'].split()) / max(.1, L['dur']), 2) for L in lines]
    bad = [L['n'] for L in lines if L['cer'] > FAIL_CER]
    qa = {'pass': not bad and not overl and abs(loud['lufs'] + 14) <= 1 and loud['aac_true_peak'] <= -1.5 and lips_ok is not False
                  and all(v['corr'] >= .5 for v in ms.values()), 'mouth_sync': ms,
          'lines': len(lines), 'duration_s': dur, 'retakes': [n for n in notes if n.startswith('retake')], 'cer_mean': round(float(np.mean([L['cer'] for L in lines])), 3), 'cer_bad_lines': bad,
          'overlaps': overl, 'words_per_s_median': float(np.median(rate)), 'master': loud, 'lipsync': lips_msg,
          'cache': {'hit': sum(L['cache'] == 'hit' for L in lines), 'miss': sum(L['cache'] == 'miss' for L in lines)},
          'timing_s': {'synth_post_asr_mix': round(T1 - T0, 1), 'lipsync': round(T2 - T1, 1), 'total': round(T2 - T0, 1)},
          'engines': log, 'cast_notes': notes, 'sfx': sfx_log}
    tl = {'title': H['title'], 'series': series, 'sr': SR, 'duration': dur, 'cast': {w: C[w] for w in stems},
          'lines': [{k: L[k] for k in ('n', 'who', 'text', 'emotion', 'lang', 'engine', 'voice', 'temperature', 't0', 't1', 'dur',
                                        'take', 'key', 'cache', 'cer', 'asr', 'words')} for L in lines],
          'sfx': sfx_log, 'files': {'mix': 'mix.wav', 'mix_aac': 'mix.m4a', 'stems': 'stems/', 'srt': 'subtitles.srt',
                                    'vtt': 'subtitles.vtt', 'mouth': 'mouth.json'}}
    json.dump(tl, open(os.path.join(out, 'timeline.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump(qa, open(os.path.join(out, 'qa.json'), 'w'), ensure_ascii=False, indent=1)
    md = [f"# Voice QA — {H['title']}", '', f"**{'PASS' if qa['pass'] else 'FAIL'}** · {len(lines)} lines · {dur:.1f} s · "
          f"master {loud['lufs']} LUFS / {loud['true_peak']} dBTP · CER mean {qa['cer_mean']} · cache {qa['cache']}", '',
          '| # | who | voice | emotion | t0–t1 | CER | ASR heard |', '|---|---|---|---|---|---|---|']
    md += [f"| {L['n']} | {L['who']} | {L['voice']} | {L['emotion']} | {L['t0']:.2f}–{L['t1']:.2f} | {L['cer']} | {L['asr'][:60]} |" for L in lines]
    open(os.path.join(out, 'qa.md'), 'w').write('\n'.join(md) + '\n')
    print(json.dumps({k: qa[k] for k in ('pass', 'lines', 'duration_s', 'cer_mean', 'cer_bad_lines', 'master', 'cache', 'timing_s')}, ensure_ascii=False))
    return qa


def batch(scripts, out_root, series=None):
    """Plan every script first, synthesize all uncached lines with one engine load per engine, then assemble each."""
    parsed = [(s, parse(s)) for s in scripts]; all_jobs = []; per = []
    for s, (H, items) in parsed:
        C, _ = cast(H, items, series or H['series'] or 'default'); j = plan(H, items, C); per.append((s, (H, items), j)); all_jobs += j
    log = []; synthesize(all_jobs, log); print(json.dumps({'engines': log}))
    return [render(s, os.path.join(out_root, os.path.splitext(os.path.basename(s))[0]), series, jobs_ready=j, H_items=hi)
            for s, hi, j in per]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cmd', choices=['render', 'batch', 'cast']); ap.add_argument('scripts', nargs='+')
    ap.add_argument('--out'); ap.add_argument('--out-root'); ap.add_argument('--series'); ap.add_argument('--recast', action='store_true')
    ap.add_argument('--max-seconds', type=float); ap.add_argument('--no-lipsync', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'cast':
        H, items = parse(a.scripts[0]); C, notes = cast(H, items, a.series or H['series'] or 'default', a.recast)
        print('\n'.join(notes)); print(json.dumps(C, ensure_ascii=False, indent=1))
    elif a.cmd == 'render':
        q = render(a.scripts[0], a.out, a.series, a.recast, a.max_seconds, not a.no_lipsync); sys.exit(0 if q['pass'] else 1)
    else:
        qs = batch(a.scripts, a.out_root, a.series); sys.exit(0 if all(q['pass'] for q in qs) else 1)
