# CHECKPOINT · STUDIO PHIM OFFLINE · CP01
## Đã nghiệm thu
1. Rà 19 repo trong MASTER_MATRIX.xlsx, cộng Vision của yêu cầu trước. Cài DirectorSKILL 2.1.0 bằng whitelist 45 tệp, chỉ bật tay trong project cách ly. Vision 1.3.1 bản pin được kiểm 29 tệp ở chế độ tham khảo chỉ đọc. Không chạy installer hàng loạt.
2. Lemo-Opuscar 2.0.0 và Blender 4.3.2 đã chạy ở lab riêng; xuất manifest/handoff Lemo/Blender. Không truy cập hay sửa runtime Lemon Video hoặc Claude/Toon Universe đang chạy. Không tuyên bố đã cài vào hệ thống đó.
3. THE LISTENING WINDOW: 8:00, 24 cảnh, 5.760 khung 768x432/12 FPS, 53 cue, 3 giọng Anh Flite, 71 SFX, nhạc gốc và phụ đề. FFmpeg giải mã cả master không lỗi. Smoke hình 45s và FFmpeg codec 30s đã chạy. Motion Remotion riêng 30s/720 khung qua Player + Chromium + FFmpeg; nhánh native renderMedia bị giới hạn interface máy.
4. Kiểm ID AX/Mara/Iri/Trạm, 24 mẫu hình không trùng, cue không đè, audio 48 kHz stereo. Đây là animatic 2D, không có lip-sync đầy đủ, không phải phim đã duyệt phát hành.
5. Tối ưu context xem OPTIMIZATION.md. Không thấy đồng hồ token/quota Claude. Đo lượng văn bản đọc, thời gian, RAM, cache; không gọi đó là quota. 0 đồng API.
## Phiên sau
Mở CONTEXT.md, xem MASTER_MATRIX đúng lane. Không chạy autopilot render batch hoặc publish. Khi đổi preset, thử 30–60 giây với đúng asset, giấy phép và chất lượng đích rồi mới làm dài. Chỉ thêm module hình/TTS/ASR nếu giải quyết nhu cầu cụ thể và kiểm CPU thực. Không ghi đè dự án cũ.

# CHECKPOINT · CP02 · Runtime CPU (2026-12-10)
## Đã nghiệm thu
1. Máy thử: 2 vCPU, RAM cgroup 6 GB, không GPU. Clone lại 19 repo ở commit giống CP01, quét tĩnh và đọc tay các cảnh báo nặng. Không repo nào chứa mã độc.
2. Cài và render thật: Manim, Remotion (CLI native), HyperFrames, whisper.cpp, VieNeu-TTS, Kokoro (ONNX và SDK), FFmpeg, ComfyUI (229 s/ảnh, chỉ chạy một mình), stable-diffusion.cpp (643 s/ảnh, RAM 1,9 GB). ACE-Step: BLOCKED vì phần cứng.
3. Bảy video mẫu 30–40 s, gồm hai bản ghép đủ hình + thoại + nhạc + phụ đề: T10 (khoa học, tiếng Việt) và T11 (whiteboard, tiếng Anh).
4. QA tự động bằng script của hai skill đã duyệt. Đã sửa: tag màu BT.709, chớp đen giữa panel, loudness −14 LUFS. Chưa sửa: đoạn đứng hình > 1 s trong T10, T11 (nhịp dừng của bản thử).
5. MASTER_MATRIX.xlsx: thêm sheet CP02_RUNTIME, CP02_BENCHMARK, CP02_PIPELINE, CP02_SECURITY, CP02_ENV. Sheet CP01 không đổi (script tự kiểm).
## Phiên sau
Đọc `runs/CP02-runtime-cpu/PRODUCTION_WORKFLOW.md` để chọn lane và ước tính thời gian render. Cài lại bằng `runs/CP02-runtime-cpu/setup/install_cpu_toolchain.sh` vào thư mục mới. Pilot dài nên dùng lane đã PASS: Manim (khoa học), HyperFrames (whiteboard), Remotion (2D/comic). Thoại làm trước, hình theo thoại.

# CHECKPOINT · CP03 · Voice Director (2026-12-11)
## Đã nghiệm thu
1. Kiểm giấy phép: VieNeu-TTS 3.8.7 + v3 Turbo, Qwen3-TTS (code 022e286, model 1.7B/0.6B CustomVoice) đều Apache-2.0, không gated. Giọng VieNeu v2 (CC BY-NC) bị loại. agent-real-talk không có LICENSE → chỉ tham khảo kiến trúc, không chép mã, không dùng 2 giọng mẫu không rõ nguồn. Chi tiết: `voice_director/LICENSES.md`.
2. Cài Qwen3-TTS CPU trong venv riêng `/root/.cine3d/qwen-tts-venv` (torch CPU, `--no-deps`, không gradio). Model trong cache HF (1.7B 4,3 GB; 0.6B 2,4 GB), không vào Git. VieNeu dùng lại skill `vieneu-tts`, không cài thêm.
3. Mã mới `voice_director/vd.py`: tự phân vai theo hồ sơ nhân vật, voice bible khóa giọng qua nhiều tập, cảm xúc/nhịp/cười/nghỉ/chen ngang, cache theo hash (clip thô, hậu kỳ, khẩu hình, ASR), tự thu lại khi CER cao, SRT theo chữ kịch bản, khẩu hình Rhubarb, nhạc sidechain duck + SFX, master −14 LUFS/−1,5 dBTP, QA và manifest (`api_usd: 0`).
4. Bài thử 60 s "Gánh trà sáng" (5 nhân vật, Việt/Anh/Nhật): run3 QA PASS (60,22 s, −14,0 LUFS, CER 0,077), video thử BT.709 `film_qa.py` PASS. Chạy lại không đổi: 0 tổng hợp, 13,3 s, master giống từng byte.
5. Giới hạn đo thật: Qwen CPU RTF ~6, RSS ~5 GB; Qwen có thể sinh lan man (đã thêm giới hạn token); Whisper-small nghe sai câu Việt rất ngắn. Chi tiết `runs/CP03-voice-director/REPORT.md`.
## Phiên sau
Thoại nhiều nhân vật: `python3 voice_director/vd.py render …` theo `voice_director/README.md`. Giữ `voice_bible.lock.json` của từng bộ phim trong thư mục bộ phim đó và dùng lại cho mọi tập. Không chạy Qwen song song với render nặng trên máy ≤ 6 GB.

## CP04 · Horror Studio — EXPERIMENTAL (2026-12-14)
- Base: 6e3237f90f149142dfb448b3199de0f82f0b2093. New isolated module at horror-studio/. Existing runtime unchanged.
- Local CPU audio benchmark: 75s, 180 recipe IDs, 14 cues, -14.04 LUFS, -1.69 dBTP, ducking ratio 0.2229 measured on detector tone, 9.168s wall, API USD 0. Evidence: horror-studio/evidence/local-audio-qa.json. No subjective listening claim.
- 180 recipes defined, NOT 180 rendered assets. Batch blocked until GitHub Actions benchmark evidence and operator approval. New TTS/MPFB2/audio engines: research only, NOT_RUN. Full horror film / real speech / human motion: NOT_RUN. Main merge blocked.
- Next: verify committed files, verify the outcome of the single branch-restricted, five-minute-limit GitHub Actions smoke benchmark (runner billing not verified), pin individual code/models/assets and test CPU adapters. Then run 30s speech/visual test and full 60–120s pilot; only after all QA consider merge.

### GitHub Actions CP04 gate — BLOCKED
- Run 49151332447, job 151198671577, head fd02c62c2338b54a7bec1d2eb72f0404a78614ad: completed/failure after approximately 4 seconds; runner_id=0, runner_name empty, steps=[]; no artifact; log fetch returned 404 BlobNotFound. Cause not established. This is a CI orchestration failure, not a measured CPU benchmark failure.
- No retry without diagnosing GitHub runner availability, Actions policy or billing; runner charges not verified. No bulk synthesis, no main merge, no API charges incurred by local benchmark.
- Local code Git blob SHA 5d99a2992d83e43ad3efd4d6888986fa158246a5 matches committed code. Local QA only. Resume on this branch; require a real CI PASS plus full-film and individual commercial-rights/runtime gates.

## CP05 · Character Studio — EXPERIMENTAL (2026-12-14)
- Continue same feat/horror-studio-cp04 branch from aa8c58ba6f1f049708f41616d9bcf4addd307913. 16 new first-party skill files, 8 selected upstream files (MIT, original licenses), vendor README. Keyframe Coach complete project-local skill and RobLe3 standalone contact sheet script; no global installation or Blender runtime claim.
- Local technical proxy: 30 s, 640x360, 24 fps, 720 frames, 52 named facial slots including neutral, 16 active; max arm/leg length errors below 1e-6m, planted-joint slide 0, eSpeak Vietnamese temporary speech with envelope jaw (not phonemes), CP04 original sound lane, delivery -14.58 LUFS / -2.45 dBTP, wall 7.534 s, RSS 228040 KiB, API USD 0. Evidence character-studio/evidence/qa.json. First audio test failed peak; fixed by precompression and headroom. No real skin, hair, 3D lighting, natural human acting or MPFB2/mocap tested.
- Blender/bpy and production vtts missing locally, PyPI DNS failed. Bridge syntax and mapping contract PASS on 720 frames; missing channel and duplicate IK target rejected. Real bpy NOT_RUN. CP04 CI run 49151332447 had no runner; no CP05 CI retry. No paid API, commercial server, or model installation. Main merge BLOCKED.
- Master Matrix companion CSV: character-studio/assets/MASTER_MATRIX_CP05.csv (12 entries) and append-to-copy script tested on workbook fixture. Root MASTER_MATRIX.xlsx unchanged, not claimed updated. Resume: verify Blender and individual asset/model rights, get actual MPFB2 skinned rig, calibrate all shape keys and IK, run 3-5 s visual preview, then 30-60 s actual character benchmark, CP04 full 60-120 s film and CI before merge.
- Follow-up source verification: MPFB2 LICENSE.md confirms GPLv3+ source and bundled CC0 assets. Blender MCP Pro's public README on master pin 4144594ce992560f7681329a62756781ff95846c links the separate MIT bpy-recipes repository at 8ad0f4342d17176e11df5c3ad5e325a2dad69a83. No proprietary server or additional untested runtime installed. This supersedes the earlier CP05 BLOCKED_SOURCE row; runtime remains blocked.
