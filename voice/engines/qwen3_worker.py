"""Qwen3-TTS CustomVoice worker (runs in the Qwen3 venv, torch CPU). Reads a JSON list of jobs, writes one WAV per job.

job: {"out": "/abs/cache/x.wav", "text": "...", "voice": "Ryan", "language": "English", "instruct": "amused, curious",
      "seed": 123}
Model: Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice (Apache-2.0), env QWEN_TTS_MODEL to change. ~RTF 6 on 2 vCPU: keep lines short.
"""
import json, os, sys, time
import torch, soundfile as sf
from qwen_tts import Qwen3TTSModel

jobs = json.load(open(sys.argv[1]))
torch.set_num_threads(int(os.environ.get('QWEN_THREADS', os.cpu_count() or 2)))
t0 = time.time()
model_id = os.environ.get('QWEN_TTS_MODEL', 'Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice')
m = Qwen3TTSModel.from_pretrained(model_id, device_map='cpu', dtype=torch.float32)
stats = []
for j in jobs:
    torch.manual_seed(j.get('seed', 0) % (2 ** 31))
    t = time.time()
    wavs, sr = m.generate_custom_voice(text=j['text'], language=j.get('language', 'English'), speaker=j['voice'],
                                       instruct=j.get('instruct') or None)
    sf.write(j['out'], wavs[0], sr)
    stats.append({'out': j['out'], 'synth_s': round(time.time() - t, 2), 'audio_s': round(len(wavs[0]) / sr, 2)})
json.dump({'engine': 'qwen3-tts', 'model': model_id, 'load_and_run_s': round(time.time() - t0, 1), 'jobs': stats}, sys.stdout)
