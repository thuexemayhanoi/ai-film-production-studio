# CP04 · Trailer dọc 15 s chạy trên GitHub Actions CPU (không API)

Bài thử "Ông Lão và Con Cá Vàng": 720×1280, 30 fps, 15 s. Mọi bước chạy CLI cục bộ trên runner, không gọi API trả phí.

| Phần | Công cụ | Giấy phép | File |
|---|---|---|---|
| Intro/outro, chữ động | HyperFrames 0.10.30 + GSAP | Apache-2.0 | `hf_intro/`, `hf_outro/` |
| 3 cảnh 3D | Blender 4.2 (bpy) Cycles CPU, cảnh thủ tục | GPL (công cụ) | `scripts/blender_shot.py` |
| Thoại | Piper TTS `vi_VN-vais1000-medium` (dự phòng espeak-ng) | MIT / GPL | `scripts/audio.py` |
| Nhạc + SFX | numpy/scipy thủ tục | — | `scripts/audio.py` |
| Ghép, phụ đề, −14 LUFS, check, contact sheet | FFmpeg Skill 4.40.16 | MIT | `.claude/skills/ffmpeg-skill`, `scripts/assemble.sh` |
| QA | ffprobe/ebur128/blackdetect + so phụ đề với kịch bản | — | `scripts/qa.py` |

Kịch bản và thời gian: `shots.json` (5 shot có ID, 5 câu thoại, 6 SFX).
Workflow: `.github/workflows/trailer15.yml` — 3 runner Blender song song + 1 runner HyperFrames, rồi 1 runner ghép.
Kết quả: nhánh `renders/<run_id>` (trailer.mp4, trailer.srt, qa.json, check.json, contact.png, sub_*.png, timing_*.json).

Chạy cục bộ: render 5 clip vào `WORK/` (intro, wide, glow, storm, outro) rồi `bash scripts/assemble.sh WORK OUT [vi.onnx]`.
HyperFrames luôn chạy với `HYPERFRAMES_NO_TELEMETRY=1 HYPERFRAMES_SKIP_SKILLS=1 DO_NOT_TRACK=1`, cài `--ignore-scripts`, không cài toàn cục.
