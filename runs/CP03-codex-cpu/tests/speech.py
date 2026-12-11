"""Generate local speech and millisecond subtitle cues for the same scene in VI/EN."""
from functools import partial
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf

TEXT = {
    "vi": [
        "Hãy tưởng tượng ba vệ tinh đang chuyển động quanh một hành tinh xanh.",
        "Vòng tròn trên màn hình biểu diễn đường đi của từng vệ tinh.",
        "Trong mô hình này, chúng ta đã phóng to vệ tinh để dễ quan sát.",
        "Bạn có thể theo dõi vị trí của chúng bằng cách nhìn vào từng màu.",
    ],
    "en": [
        "Imagine three satellites moving around a blue planet.",
        "Each circle on the screen traces the path of one satellite.",
        "In this model, the satellites are enlarged so you can see them more easily.",
        "You can follow the position of each satellite by watching its color.",
    ],
}


def synthesize(language, models):
    if language == "vi":
        import vieneu._v3_turbo_engine.onnx_runtime_lite as onnx_module
        from vieneu import Vieneu

        onnx_module.OnnxV3LiteEngine = partial(onnx_module.OnnxV3LiteEngine, codec_dir=str(models / "moss"))
        model = Vieneu(
            mode="v3turbo", backbone_repo=str(models / "vieneu"),
            onnx_dir=str(models / "vieneu/onnx_int8"), device="cpu",
            backend="onnx", precision="int8", threads=2,
        )
        return 48000, lambda text: model.infer(text, voice="Phạm Tuyên")

    import torch
    from kokoro import KModel, KPipeline

    torch.set_num_threads(2)
    root = models / "kokoro"
    model = KModel(repo_id="hexgrad/Kokoro-82M", config=str(root / "config.json"),
                   model=str(root / "kokoro-v1_0.pth")).eval()
    pipe = KPipeline(lang_code="a", repo_id="hexgrad/Kokoro-82M", model=model, device="cpu")
    voice = str(root / "voices/am_michael.pt")
    return 24000, lambda text: np.concatenate([r.audio.numpy() for r in pipe(text, voice=voice, speed=1.0)])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("language", choices=TEXT)
    parser.add_argument("models", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rate, generate = synthesize(args.language, args.models.resolve())
    chunks = [np.zeros(rate)]
    position = rate
    cues = []
    for sentence in TEXT[args.language]:
        sound = np.asarray(generate(sentence), dtype=np.float32)
        if sound.ndim != 1 or not len(sound) or not np.isfinite(sound).all() or np.max(np.abs(sound)) < 0.001:
            raise ValueError("Synthesis returned invalid audio")
        cues.append([round(position * 1000 / rate), round((position + len(sound)) * 1000 / rate), sentence])
        chunks.extend((sound, np.zeros(rate // 2)))
        position += len(sound) + rate // 2
    if position > rate * 30:
        raise ValueError(f"Voice exceeds the 30-second scene ({position/rate:.2f} s)")
    args.output.mkdir(parents=True, exist_ok=True)
    sf.write(args.output / f"voice-{args.language}.wav", np.concatenate(chunks), rate)
    (args.output / f"cues-{args.language}.json").write_text(json.dumps(cues, indent=2, ensure_ascii=False) + "\n")
    print(f"voice_seconds={position/rate:.3f} cues={len(cues)}", flush=True)


if __name__ == "__main__":
    main()
