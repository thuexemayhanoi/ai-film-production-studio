"""ASR worker (faster-whisper, CPU int8; runs in the VieNeu venv where it is already installed).
Input: JSON list [{"wav": path, "lang": "vi"|"en"}]. Output (stdout): [{"wav", "text", "words": [{"w","t0","t1"}]}].
Used twice: word timings for lip-sync, and the ASR round-trip QA (CER against the script line)."""
import json, os, sys
import numpy as np, soundfile as sf
from faster_whisper import WhisperModel

jobs = json.load(open(sys.argv[1]))
m = WhisperModel(os.environ.get('ASR_MODEL', 'small'), device='cpu', compute_type='int8')
out = []
for j in jobs:
    a, sr = sf.read(j['wav'], dtype='float32', always_2d=True); a = a.mean(1)
    x = np.linspace(0, len(a) - 1, int(len(a) * 16000 / sr)); a = np.interp(x, np.arange(len(a)), a).astype(np.float32)
    segs, _ = m.transcribe(a, language=j.get('lang', 'vi'), word_timestamps=True, beam_size=5)
    words, text = [], []
    for s in segs:
        text.append(s.text.strip())
        words += [{'w': w.word.strip(), 't0': round(w.start, 3), 't1': round(w.end, 3)} for w in (s.words or [])]
    out.append({'wav': j['wav'], 'text': ' '.join(text), 'words': words})
json.dump(out, sys.stdout, ensure_ascii=False)
