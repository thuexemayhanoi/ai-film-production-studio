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

# CHECKPOINT · CP08 · Preset thủy mặc "ink-wash@1" — rồng & linh thú (2026-12-14)
## Đã nghiệm thu
1. Nghiên cứu ở commit thật, chi tiết `studio/presets/ink-wash/RESEARCH.md`: Lemo-Opuscar 439b98af (MIT/CC BY-NC+phim), Shanshui b5357c0a (MIT; chạy thử s02/s03/s07 trên SwiftShader 2,1–5,6 s/khung), World Model 592be724 (MIT; thân rồng chuỗi lò xo), Hand-Drawn Storybook 15759be4 (KHÔNG có LICENSE → chỉ tham khảo), Mesh2Motion 342da149 (MIT + CC0; để dành cho tập 3D).
2. Preset dùng lại `studio/presets/ink-wash/`: engine + thư viện Shanshui chép nguyên (MIT, `vendor/shanshui/SOURCE.md`); runtime viết mới: bối cảnh `song_hong_de` (bờ sông Hồng, đê lùi phối cảnh, lũy tre, lau sậy, sương lớp, mặt nước), linh thú `longchain`/`giao_long` (mô phỏng tất định theo t → shard cho kết quả giống nhau; chỉ lộ bóng thân + dải vảy + vệt sóng chữ V), camera theo beat, màn sương nối cảnh, chữ đề + dấu son. Đổi bối cảnh/linh thú/lời dẫn/thời lượng qua manifest; hướng dẫn `README.md`.
3. API: 1 lượt gọi (kịch bản + storyboard + shot intent, Opus 5.5 effort medium) 3.005 vào / 3.399 ra token, **0,08 USD**; lưu `runs/CP08-ink-preset-giao-long/out/{intent,manifest,api_ledger}.json`, cache theo brief_hash → render lại 0 lượt gọi; `--recompile` biên dịch lại khi sửa preset. Tổng API CP07+CP08: 2 lượt, 0,1776 USD.
4. Clip `runs/CP08-ink-preset-giao-long/deliver/giao-long-song-hong_cp08_1080p24.mp4`: 38,0 s, 1920×1080, 24 fps, 912 khung, BT.709, AAC 48 kHz, −14,1 LUFS, TP −1,4 dBTP. QA 15/15 PASS gồm kiểm tra mới: cảnh tối (beat giao long luma TB 182, p5–p95 113–216), độ mượt thân rồng (spike ratio 1,25 < 4), lời dẫn rõ (SNR dải tiếng nói 29,2 dB trên track riêng; đã sửa mix: duck 14 dB, nền 0,32, nhạc 0,65).
5. Render thật trên container 2 vCPU: 912 khung / 1.064 s (2 worker), ghép + master + QA 49 s. Lời dẫn bản này là Piper vi_VN-vais1000 (edge-tts bị proxy container chặn).
6. Workflow `.github/workflows/ink-preset.yml` (plan → 8 shard → assemble → **Artifacts `ink-preset-<run_id>`** + nhánh `renders/<run_id>`) đã đẩy; run 49237881833 KHÔNG được khởi động: "recent account payments have failed or your spending limit needs to be increased". Chưa có Artifact.
## Phiên sau
Sửa billing GitHub → Re-run run 49237881833 hoặc workflow_dispatch `ink-preset.yml` (run_dir mặc định CP08) → tải Artifact. Tập mới: tạo `runs/<tap>/BRIEF.md`, chạy `director.py runs/<tap>` (1 lượt gọi), dispatch workflow với `run_dir`. Thêm bối cảnh: `runtime/settings/<id>.js` + `SETTINGS` trong `scripts/manifest.py`.

# CHECKPOINT · CP09 · Teaser 15 s "Giao long sông Hồng" trên GitHub Actions + tăng tốc render (2026-12-14)
## Đã nghiệm thu
1. Billing GitHub Actions đã hết lỗi sau khi repo chuyển Public. Nhánh https://github.com/thuexemayhanoi/ai-film-production-studio/tree/claude/pilot-ink-giao-long (tiếp từ c0d8258/6491397).
2. **0 lượt gọi API, 0 USD**: `scripts/derive.py` dựng manifest bản cắt từ `runs/CP08-ink-preset-giao-long/out/intent.json` (ý đồ API đã lưu) + `cut.json`; manifest mang `_meta.source="derived"` → `director.py` báo `cached`, không bao giờ gọi API. Tổng API CP07–CP09 vẫn 2 lượt, 0,1776 USD.
3. **Bàn giao** `runs/CP09b-ink-teaser15-fast/` — run https://github.com/thuexemayhanoi/ai-film-production-studio/actions/runs/49251438459 · Artifact `ink-preset-49251438459` https://github.com/thuexemayhanoi/ai-film-production-studio/actions/runs/49251438459/artifacts/16752055367 (bản sao trong `deliver/giao-long-song-hong_teaser15_1080p24.mp4`). 15,0 s, 1920×1080, 16:9, 24 fps, 360 khung, H.264 BT.709, AAC 48 kHz, −14,0 LUFS, TP −1,5 dBTP. QA **15/15 PASS**: cảnh rồng luma TB 186 (p5–p95 119–216), thân rồng mượt (spike 1,16 < 4), lời dẫn edge-tts `vi-VN-NamMinhNeural` SNR 18,6 dB. Mạch: bờ đê sương → vệt sóng ngược dòng → giao long lộ bóng thân + dải vảy → màn sương → tên phim + dấu son giữ ~1,3 s.
4. **Thời gian render thật (8 runner × 4 vCPU)**: tường 124 s, CPU 665 s, 1,85 s/khung; plan 72 s, audio 5 s, ghép + master + QA 7 s (run có job shard 6 chạy lại do apt mirror trả 403). Trước tối ưu (run 49244728024, cùng nội dung): tường 964 s, CPU 4.476 s, 12,43 s/khung → **×7,8**.
5. Tối ưu (đo + kiểm PSNR, chi tiết `studio/presets/ink-wash/RENDER_SCALING.md`): cache sương/màn sương nướng theo mốc 0,5 s trộn tuyến tính trên GPU (`runtime/cache.js`, PSNR 49–53 dB); lớp linh thú chỉ vẽ trong cửa sổ xuất hiện; thân rồng 2 lần blur thay ~52 (536→17 ms local, PSNR 60–77 dB); khối 24 khung xen kẽ giữa runner (`render.mjs --blocks`). `scripts/profile.mjs` đo chi phí từng lớp. Đường YUV trên GPU (`--yuv`) không nhanh hơn trên 2–4 vCPU → để thử nghiệm.
6. Sửa trong quá trình: assemble lỗi đường dẫn concat (run 49241616266) → đường dẫn tuyệt đối; lời dẫn edge-tts chỉ SNR 9,4 dB → chuẩn hoá RMS giọng + hiệu ứng nhường lời; CP09 v1 (run 49244728024, artifact `ink-preset-49244728024`, QA 15/15) viết tên phim chưa xong khi hết phim → v2 có `title_write_s`; concurrency theo run_dir (push CP09 đã huỷ run CP08 49240845116).
7. Bảo mật repo Public: quét cây + toàn bộ lịch sử mọi nhánh (sk-ant, ghp_/github_pat_, AKIA, xox, AIza, hf_, khoá riêng, .env/credentials, email/số điện thoại): **không có bí mật**. Key API chỉ qua GitHub Secret/biến môi trường. Lưu ý: 9 commit cũ có email cá nhân trong metadata tác giả (không phải trong tệp) — muốn ẩn thì bật "Keep my email addresses private" trên GitHub; xoá khỏi lịch sử cần viết lại lịch sử, chưa làm.
## Phiên sau
Bản cắt mới không tốn API: `cut.json` + `derive.py` → đổi `RUN_DIR` của `ink-preset.yml`. Phim 10–20 phút: theo `RENDER_SCALING.md` (dự toán đo được: ~7,4 / 14,8 giờ-runner, ~25 / 48 phút tường với 20 runner): chia theo cảnh, cache theo băm, bật `cache_atmos`, tăng SHARDS lên 16–20, thêm thử lại cho bước cài apt.

# CHECKPOINT · CP10 · Giao long sông Hồng 38 giây trên GitHub Actions (2026-12-14)

## Đã nghiệm thu

1. Bản CP08 38 giây đã có [run thành công #49291938072](https://github.com/thuexemayhanoi/ai-film-production-studio/actions/runs/49291938072), [Artifact 1080p và bản xem trước 720p](https://github.com/thuexemayhanoi/ai-film-production-studio/actions/runs/49291938072/artifacts/16754011493) và [MP4 trên nhánh bàn giao](https://github.com/thuexemayhanoi/ai-film-production-studio/blob/renders/49291938072/film.mp4). Đã tải và xác minh SHA-256 `6e2d6073ac694eb6f7a542b3648822bb54ceb0df4b0b56661b3f8fddcf0bf57d`, giải mã toàn bộ phim thành công.
2. **QA 15/15 PASS.** 38,0 giây, 1920×1080, 24 fps, 912 khung, H.264 BT.709, AAC 48 kHz, −14,2 LUFS, −1,5 dBTP. Cảnh giao long có luma trung bình 182,5 và tỷ lệ đột biến chuyển động 1,25. Bản Actions dùng `vi-VN-NamMinhNeural` với SNR 25,2 dB. Bản CP08 render nội bộ dùng Piper.
3. **0 lượt gọi API tạo nội dung, 0 USD.** Workflow chọn bản CP08 cho sự kiện push và lấy lại manifest API đã lưu với hash đề bài `afc3df5f55dc09f5`. Bản render bật cache sương đã thử ở CP09. Lời dẫn tổng hợp dài 7,69 giây. Kịch bản, nhịp cảnh và lời văn lấy nguyên từ manifest CP08.
4. **Render thực trên 8 runner × 4 vCPU.** Shard nhanh nhất 120 giây và shard chậm nhất 208 giây. Tổng thời gian render của các shard 1.355 giây, trung bình 1,49 giây/khung. Workflow từ lúc bắt đầu tới khi hoàn tất mất 7 phút 42 giây. Ghép, master và QA mất 15 giây.
5. Run [#49291502699](https://github.com/thuexemayhanoi/ai-film-production-studio/actions/runs/49291502699) dừng vì kho Microsoft APT trả HTTP 403 sau ba lần thử. Script `studio/presets/ink-wash/scripts/install-ci-deps.sh` tạm bỏ đúng nguồn đó trong lúc cài trên runner GitHub, khôi phục khi script thoát và giữ tối đa ba lần thử cho các lệnh cài đặt. Run kế tiếp qua bước cài trên cả 8 shard.
