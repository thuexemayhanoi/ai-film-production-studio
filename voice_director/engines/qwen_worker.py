#!/usr/bin/env python3
"""Qwen3-TTS CustomVoice batch worker (CPU). Runs inside the Qwen venv, never in the director's Python.

Input: a JSON file {"model_dir": ..., "dtype": "bf16"|"fp32", "threads": N,
                    "jobs": [{"out", "text", "lang", "speaker", "instruct", "seed"}]}
Loads the model once, renders every job, writes 24 kHz float WAVs and prints one JSON line per job.
Offline only: model_dir must be a local snapshot (HF cache), no network access is attempted.
"""
import json, os, resource, sys, time

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

LANG = {"en": "English", "zh": "Chinese", "ja": "Japanese", "ko": "Korean", "de": "German",
        "fr": "French", "ru": "Russian", "pt": "Portuguese", "es": "Spanish", "it": "Italian"}


def main(spec_path):
    spec = json.load(open(spec_path, encoding="utf-8"))
    import torch, soundfile as sf
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(int(spec.get("threads", 2)))
    dtype = {"bf16": torch.bfloat16, "fp32": torch.float32}[spec.get("dtype", "bf16")]
    t0 = time.time()
    model = Qwen3TTSModel.from_pretrained(spec["model_dir"], device_map="cpu", dtype=dtype,
                                          attn_implementation="sdpa")
    print(json.dumps({"event": "loaded", "s": round(time.time() - t0, 2)}), flush=True)
    for job in spec["jobs"]:
        torch.manual_seed(int(job.get("seed", 0)))
        kw = dict(text=job["text"], language=LANG.get(job["lang"], "Auto"), speaker=job["speaker"])
        if job.get("instruct"):
            kw["instruct"] = job["instruct"]
        # Guard against run-away sampling (model default max_new_tokens=8192 ≈ 11 min of audio at 12 Hz):
        # budget = 3× a generous speaking-time estimate, never under 6 s.
        cps = 7.0 if job["lang"] in ("zh", "ja", "ko") else 14.0
        kw["max_new_tokens"] = int(12.5 * max(6.0, 3.0 * len(job["text"]) / cps))
        t = time.time()
        wavs, sr = model.generate_custom_voice(**kw)
        sf.write(job["out"], wavs[0], sr, subtype="FLOAT")
        dur = len(wavs[0]) / sr
        print(json.dumps({"event": "done", "out": job["out"], "dur": round(dur, 3),
                          "wall": round(time.time() - t, 2), "rtf": round((time.time() - t) / max(dur, 1e-3), 2)}),
              flush=True)
    print(json.dumps({"event": "exit", "max_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}),
          flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
