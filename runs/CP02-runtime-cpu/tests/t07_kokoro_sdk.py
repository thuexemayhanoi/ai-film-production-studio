"""T07 - hexgrad/kokoro 0.9.4 SDK (PyTorch, CPU) with LOCAL pinned weights (no auto-fetch of model/voice).
Usage: python t07_kokoro_sdk.py <model_dir> <script.txt 'key | text' lines> <out.wav>"""
import sys, time
import numpy as np
import soundfile as sf
from kokoro import KModel, KPipeline

model_dir, script, out = sys.argv[1:4]
t0 = time.time()
model = KModel(repo_id="hexgrad/Kokoro-82M", config=f"{model_dir}/config.json", model=f"{model_dir}/kokoro-v1_0.pth").eval()
pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", model=model)
voice = f"{model_dir}/voices/am_michael.pt"
t_load = time.time() - t0
chunks = []
for line in open(script, encoding="utf-8"):
    text = line.split("|", 1)[-1].strip()
    for r in pipe(text, voice=voice, speed=1.0):
        chunks.append(r.audio.numpy())
        chunks.append(np.zeros(int(24000 * 0.6), dtype=np.float32))
audio = np.concatenate(chunks)
sf.write(out, audio, 24000)
dur = len(audio) / 24000
gen = time.time() - t0 - t_load
print(f'{{"load_s": {t_load:.1f}, "gen_s": {gen:.1f}, "audio_s": {dur:.1f}, "rtf": {gen / dur:.2f}}}')
