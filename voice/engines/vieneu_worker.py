"""VieNeu-TTS v3 Turbo worker (runs in the VieNeu venv). Reads a JSON list of jobs, writes one WAV per job.

job: {"out": "/abs/cache/x.wav", "text": "...", "voice": "Ngọc Linh", "temperature": 0.4, "seed": 123}
The engine is loaded once per call; jobs are grouped by voice. CPU, offline after the first model download.
"""
import json, os, sys, time
import numpy as np, soundfile as sf
from vieneu import Vieneu

jobs = json.load(open(sys.argv[1]))
t0 = time.time()
flags = open('/proc/cpuinfo').read() if os.path.exists('/proc/cpuinfo') else ''
prec = os.environ.get('VIENEU_PRECISION') or ('int8' if ('avx512_vnni' in flags or 'avx_vnni' in flags) else 'fp32')
tts = Vieneu(mode="v3turbo", backend="onnx", precision=prec)   # v3 Turbo, ONNX on CPU; int8 only with VNNI (else noisy)
sr = getattr(tts, 'sample_rate', 48000)
stats = []
for j in sorted(jobs, key=lambda j: j['voice']):
    np.random.seed(j.get('seed', 0) % (2 ** 32))
    t = time.time()
    voice = tts.get_preset_voice(j['voice'])
    wav = tts.infer(j['text'], voice=voice, temperature=j.get('temperature', 0.4), show_progress=False)
    sf.write(j['out'], np.asarray(wav, dtype=np.float32), sr)
    stats.append({'out': j['out'], 'synth_s': round(time.time() - t, 2), 'audio_s': round(len(wav) / sr, 2)})
json.dump({'engine': 'vieneu-v3-turbo', 'precision': prec, 'sr': sr, 'load_and_run_s': round(time.time() - t0, 1), 'jobs': stats}, sys.stdout)
