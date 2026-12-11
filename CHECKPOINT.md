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

# CHECKPOINT · CP03 · Đạo diễn giọng nói AI (2026-12-12)
## Đã nghiệm thu
1. Kiểm giấy phép 4 nguồn: VieNeu-TTS (code + model v3 Turbo) và Qwen3-TTS (code + model 0.6B CustomVoice) Apache-2.0, dùng thương mại; agent-real-talk không có giấy phép → chỉ tham khảo kiến trúc, mã `voice/` viết mới.
2. `voice/director.py`: phân vai tự động + sổ vai khoá giọng theo series, cảm xúc/tốc độ/nghỉ/tiếng cười, cache SHA-256 (TTS + hậu kỳ + ASR), tự retake câu đọc sai, timeline, SRT/VTT, mouth.json 60 fps, nhạc nền thủ tục + SFX có ducking, master −14 LUFS, QA tự động; `batch` cho sản xuất hàng loạt; `preview.py` animatic kiểm đồng bộ.
3. Bài thử 60 s, 5 nhân vật (4 Việt + 1 Anh), 14 câu: **QA PASS**. Lạnh 228 s / RSS đỉnh 5,0 GB; ấm (cache) 25 s / 0,55 GB; sửa 1 câu tiếng Anh 68 s (1 câu tạo lại). Tập 2 cùng series giữ nguyên 4/4 giọng.
4. Model 2,4 GB và mọi âm thanh/video nằm ngoài Git (`/root/afps`, Drive). Chỉ commit mã, tài liệu, JSON bằng chứng.
## Phiên sau
Đọc `voice/README.md`. Thoại trước, hình theo `timeline.json` + `mouth.json`. Tiếng Anh nhiều: ước 6× thời lượng cho Qwen trên CPU, chạy 30 s mẫu trước. Nhân vật nữ nói tiếng Anh: chưa có giọng bản ngữ nữ (xem giới hạn).
