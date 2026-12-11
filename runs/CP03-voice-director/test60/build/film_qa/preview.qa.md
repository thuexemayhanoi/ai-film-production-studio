# QA preview: **WARN**

59.4 s · 1.9 MiB · 1280x720 @ 30.0 · -14.7 LUFS · TP -1.8 · LRA 4.0

| Check | Status | Detail |
|---|---|---|
| video stream | PASS | {'codec': 'h264', 'w': 1280, 'h': 720, 'fps': 30.0, 'pix_fmt': 'yuv420p'} |
| resolution | PASS | 1280x720 |
| fps | PASS | 30.0 |
| pix_fmt yuv420p | PASS | yuv420p |
| audio stream | PASS | {'codec': 'aac', 'rate': 48000, 'ch': 2} |
| loudness | PASS | -14.7 LUFS (target -14.0±1.5) |
| true peak | PASS | -1.8 dBTP (max -1.0) |
| no long silence | PASS | [] |
| no black gap >= 1.5 s inside film | PASS | [] |
| short dark frames (title cards/act breaks: eyeball) | PASS | [] |
| no frozen picture >= 6 s | WARN | [(21.4667, 28.6333)] |
