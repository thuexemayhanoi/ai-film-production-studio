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

# CHECKPOINT · CP07 · Pilot thủy mặc "Giao long sông Hồng" (2026-12-14)
## Đã nghiệm thu
1. Nhánh `claude/pilot-ink-giao-long` (tách từ `claude/film-ca-vang-1797151833`), thư mục `runs/CP07-ink-giao-long/`. Tích hợp style #21 Chinese Ink Wash (`ink-wash`) của Lemo-Opuscar 439b98af: chép nguyên mã MIT ink.js/comp.js/land.js/seal.js/core/lib.js + pluck.py, cảnh viết mới trong `engine/film.js` (bờ đê mù sương + lũy tre, sóng song song chảy ngược, bóng giao long qua chân đê, coda đề chữ + dấu son). Ghi công tại `README.md`, `LEMO-LICENSE.txt`, `LEMO-MIT.txt`.
2. Bước mô hình gom 1 lượt gọi Anthropic API (kịch bản + storyboard + shot manifest, JSON schema, Opus 5.5 effort medium): 3.371 token vào / 4.206 token ra, 0,0976 USD, 41,8 s. Manifest lưu `out/manifest.json` + `out/api_ledger.json`; chạy lại cache theo `brief_hash` → 0 lượt gọi. Không có key → manifest mẫu, trạng thái `missing_key` (đã thử PASS).
3. Clip 38,0 s, 1920×1080, 16:9, 24 fps, 912 khung, H.264 yuv420p BT.709, AAC 48 kHz stereo, −14,1 LUFS, TP −1,4 dBTP; `scripts/qa.py` PASS 12/12 (không lỗi giải mã, không khung đen, không đứng hình). Âm thanh tổng hợp offline: nước, gió lau, đàn bầu/cổ cầm mô phỏng, trống trầm, chiêng; S3 im lặng thật; lời dẫn tiếng Việt Piper vi_VN-vais1000 (edge-tts bị chặn chứng chỉ proxy ở container).
4. Render CPU thật: 912 khung / 339 s trên 2 vCPU (0,68 s/khung/worker), ghép + master + QA 46 s. File: `runs/CP07-ink-giao-long/deliver/`.
5. GitHub Actions `cp07-ink.yml` (plan → 4 shard → assemble → `renders/<run_id>`) đã đẩy và kích hoạt (run 49234468934) nhưng GitHub KHÔNG khởi động job: "recent account payments have failed or your spending limit needs to be increased". Các run CP06/horror từ 13/12 tối cũng lỗi tương tự. Video giao lần này render tại container bằng đúng các script đó, chưa phải từ runner.
## Phiên sau
Sửa billing/spending limit của tài khoản GitHub rồi chạy lại run 49234468934 (hoặc workflow_dispatch `cp07-ink.yml`) để có bản render trên runner; kỳ vọng 0 lượt gọi API (cache). Muốn kịch bản khác: sửa `BRIEF.md` hoặc `director.py --force` (tốn 1 lượt). Lời dẫn edge-tts chỉ thử được trên runner.
