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

# CHECKPOINT · CP03 · Nâng cấp skill phim 3D (2026-12-12)
## Đã nghiệm thu
1. Rà 16 repo skill + 3 công cụ (ghim commit, đọc README/SKILL.md/LICENSE, quét tĩnh, đọc tay mọi cờ). 7 PASS-INSTALL (chép 139 tệp, 1,87 MB, nguyên bản + SHA-256 trong `vendor/skills/*/PROVENANCE.json`), 8 PASS-REF, 1 BLOCKED (`blender-character`: không có LICENSE). MPFB2/Poly Haven/Rhubarb đã có trong `video-youtube/cine3d/blender` cùng commit: không cài trùng. Chi tiết: `runs/CP03-skills-3d/AUDIT_16_REPOS.md`.
2. Danh mục nạp theo việc: `SKILL_CATALOG.md`, `vendor/catalog.json`, `tools/skill_pick.py`. Một việc mở 3,3–47,8 KB thay vì 1,09 MB (byte, không phải token).
3. Lane 3D opt-in `runs/CP03-skills-3d/pipeline/`: `render_film_cp03.py` (craft diễn xuất, rig camera + lens_for_framing, mặt ARKit, look-dev), `vi_syllable_words.py`, `make_face.py`, `fix_character_cp03.py`, `mix_cp03.py`, `qa_lipsync_metric.py`. `cine3d/blender/render_film.py` không bị sửa.
4. Clip A/B 42 s "Tam đại con gà" (cùng kịch bản, giọng, nhân vật, bối cảnh, điểm cắt, 360×640 / 6 mẫu → xuất 720×1280). Kết quả: `runs/CP03-skills-3d/AB_REPORT.md`, sheet `CP03_AB_QA`. qa_video 13/13 cả hai; retention 62 → 68; đoạn chết 9,9 → 3,4 s; chuyển động đầu 1,7 → 0,0 s; khẩu hình r 0,448 → 0,478, lệch 1–5 → 0 khung; lỗi asset 6 → 4; SFX 9 → 14 (có gà gáy); render 6,08 → 5,74 s/khung, RAM +9 %.
5. Lỗi tìm được và đã xử lý: `anim_lib.key()` hỏng trên Blender 5.x; tiêu cự sai khi đặt sensor cho 9:16 (sửa bằng lens_for_framing); bloom ăn vào da; z-fighting tóc–da 218 cặp; catchlight theo camera gây nhảy sáng 1 khung ở góc sát mặt bàn (bỏ catchlight cho góc đó, cần QA pops sau mọi đèn gắn camera).
6. Môi trường bị khởi động lại 1 lần giữa render: tiếp tục từ khung 369 bằng `--from`, không mất khung.
## Phiên sau
Chủ kênh duyệt clip trước/sau (Drive). Nếu đồng ý: 3 tập thí điểm với bối cảnh làng/lớp học, áo the khăn xếp, 2 nhân vật, cắt 1,2–2 s ở đoạn mở theo `retention-oracle`; rồi mới tới 60 Shorts và 211 truyện cười theo lô 5 tập, mỗi lô QA PASS mới chạy tiếp. Không render hàng loạt khi chưa duyệt.

## CP03-skill · 2026-12-13
- Đóng gói lane 3D CP03 thành skill `film3d-cpu-studio` (nguồn: `skills/film3d-cpu-studio/`, gói `.skill` gửi chủ kênh trong chat).
- Kiểm: cài mới vào thư mục riêng `FILM3D_HOME` (55 s) → `install.sh check` OK hết; `smoke_test.sh` SMOKE PASS (2 lần); `finish_clip.sh` trên clip thử 42 s → qa_video 13/13 PASS, retention 68 (khớp A/B CP03).
- SKILL.md con của 7 skill vendor đổi tên thành `SKILL_UPSTREAM.md` (nội dung nguyên, SHA-256 khớp 0 lệch) để gói chỉ có 1 SKILL.md.
- Chưa áp dụng cho 60 Shorts / 211 truyện cười: chờ duyệt.
