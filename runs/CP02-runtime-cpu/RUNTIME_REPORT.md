# CP02 · Kiểm thử runtime CPU cho 19 repo (2026-12-10)

Run này bổ sung CP01, không sửa kết luận cũ. CP01 chạy trên Dot Cloud (9 CPU, FFmpeg 7.1.6, Blender). CP02 chạy trên máy yếu hơn để đo đúng giới hạn "chỉ CPU":

| Mục | Giá trị |
|---|---|
| CPU | 2 vCPU Intel Xeon 2.1 GHz, có AVX2, AVX-512 VNNI |
| RAM | Host 8 GB; cgroup giới hạn 6 GB (ComfyUI báo `RAM limited by cgroup to 6144 MB`) |
| GPU | Không có |
| Hệ thống | Ubuntu 24.04.5, Python 3.13, Node 22.23, FFmpeg 6.1.1 (bản GPL), Chrome for Testing 158 |
| Chi phí API | 0 đồng. Không gọi dịch vụ trả phí, không đăng nhập, không upload |

Mọi phép đo dùng `tests/bench.sh` (`/usr/bin/time -v`): thời gian thực và RSS tối đa. Số liệu thô: `benchmarks.jsonl`. Một số phép đo chạy song song với lúc build stable-diffusion.cpp và được ghi rõ trong nhãn.

## 1. Kết quả theo repo

PASS = đã cài và render/chạy thật, có file đầu ra và QA. PASS-REF = dùng làm tài liệu tham chiếu, không chạy code. BLOCKED = thiếu giấy phép, phần cứng hoặc không nên cài.

| # | Repo | CP01 | CP02 | Bằng chứng CP02 |
|---|---|---|---|---|
| 1 | DirectorSKILL | PASS (cài 45 tệp) | Giữ PASS | Chỉ Markdown, không có code chạy. Không cài lại |
| 2 | ai-film-director | PASS tham chiếu | PASS-REF | Chỉ Markdown. 7/8 hướng dẫn model là dịch vụ trả phí (Veo, Seedance, Kling, Runway, Hailuo, Luma, Muse); chỉ `wan.md` là model mở. Dùng lớp kịch bản/shot list |
| 3 | media-production-skills | PASS tham chiếu | **PASS** (lane QA) | Chạy `video-director/scripts/qa_video.py` trên 4 video (T03, T10, T11, T12). Tìm ra lỗi thật: thiếu tag màu BT.709, chớp đen 1 khung, khoảng đứng hình. Loại `image-generation` (OpenAI mặc định) và `voice-direction` (ElevenLabs) |
| 4 | agents-video-editing-skills | PASS tham chiếu | **PASS** (lane QA) | Chạy `video-qa/scripts/probe.py` trên 5 video: đúng 1920×1080, 30 fps, yuv420p |
| 5 | animation-skills | PASS tham chiếu | PASS-REF | Quy trình gắn với mặt/giọng của tác giả, ElevenLabs và HeyGen. Chỉ tham khảo phong cách (case-file, dossier, paper-lab) |
| 6 | motion-video-director | BLOCKED | BLOCKED (giấy phép) | Không có file LICENSE: mặc định không được sao chép |
| 7 | video-creator-skills | PASS tham chiếu | PASS-REF | Kokoro là giọng mặc định; có đường tạo ảnh Codex trả phí. Không chạy installer |
| 8 | vercel-labs/skills | BLOCKED | BLOCKED (không cần) | Trùng skill `find-skills-ultra` đã có. CLI bật telemetry mặc định (`DISABLE_TELEMETRY=1` để tắt) |
| 9 | hyperframes | BLOCKED (chưa chạy) | **PASS** (kèm điều kiện) | npm 0.10.30, `--ignore-scripts`. Render 30 s whiteboard 1080p30 mất 49 s, RSS 419 MB. Bản có thoại Kokoro + nhạc 31 s mất 77 s (khi build chạy song song) |
| 10 | remotion-dev/skills | BLOCKED (không có LICENSE) | Skill: BLOCKED đóng gói. **Engine Remotion: PASS** | Remotion 4.0.549, CLI native `remotion render` chạy được ở đây: 40 s comic 1080p30 mất 2:03, RSS 1,3 GB. Lỗi renderMedia của CP01 là do môi trường |
| 11 | code-motion-skill | BLOCKED | Giữ BLOCKED | Giọng mặc định Edge TTS (dịch vụ online, không có giấy phép thương mại); dự phòng ElevenLabs trả phí |
| 12 | manim | BLOCKED (chưa chạy) | **PASS** | pip 0.22.1 trong venv (29 s). Phim khoa học 35 s 1080p30 render 28 s, RSS 730 MB. Chữ tiếng Việt đúng dấu với font DejaVu Sans |
| 13 | FFmpeg | PASS | **PASS** | Bản hệ thống 6.1.1 GPL: dựng 30 s + phụ đề + loudnorm mất 14,6 s, đạt −13,8 LUFS. Lemo-Opuscar cần FFmpeg ≥ 7 và tự dùng bản imageio-ffmpeg riêng |
| 14 | ComfyUI | BLOCKED (chưa chạy) | **PASS** (chỉ chạy một mình) | Commit `9088485`, PyTorch 2.15.0+cpu, bind 127.0.0.1, `--disable-partner-nodes`. SD 1.5 512×512, 20 bước: 229 s/ảnh (10,5 s/bước). RAM đỉnh của server 5,95 GB, sát giới hạn 6 GB. Lần đầu chạy song song với build: kernel dừng tiến trình vì hết RAM |
| 15 | stable-diffusion.cpp | BLOCKED (chưa chạy) | **PASS** (chậm) | Commit `50caf6d`, chỉ build `sd-cli`: khoảng 45 phút trên 2 vCPU. SD 1.5 Q8_0 GGUF 512×512, 20 bước: 643 s/ảnh (lấy mẫu 591 s, VAE 51 s). RAM 1,9 GB: chậm hơn ComfyUI 2,8 lần nhưng tốn RAM bằng một phần ba |
| 16 | VieNeu-TTS | BLOCKED (chưa thử) | **PASS** | Qua skill `vieneu-tts` có sẵn (v3 Turbo, Apache-2.0, giọng preset). 23,2 s giọng Việt sinh trong 17,9 s (RTF 0,62), −16 LUFS, 0 đoạn lỗi |
| 17 | kokoro | BLOCKED (chưa chạy SDK) | **PASS** (2 runtime) | SDK hexgrad 0.9.4 ghim: weights `Kokoro-82M@f3ff357` và model spaCy `en_core_web_sm-3.8.0` tải trước, có hash. 32,9 s audio, RTF 1,02 khi build chạy song song. Bản ONNX qua skill có sẵn: 28,3 s trong 20,6 s. Whisper nghe lại đúng 100 % |
| 18 | ACE-Step | BLOCKED (CPU) | BLOCKED (phần cứng) | Weights v1 là 8,28 GB, vượt RAM 6 GB. README yêu cầu GPU ≥ 8 GB VRAM. Làm nhạc trên máy GPU bằng ACE-Step v1.5 (MIT) rồi mang WAV về |
| 19 | whisper.cpp | BLOCKED (chưa chạy) | **PASS** | Build commit `1cffd26` mất 1:28. Tiếng Việt: base WER 34,8 %; large-v3-turbo-q5 WER 4,5 % (RTF 2,0). Tiếng Anh: base WER 0 % (RTF 0,15) |

## 2. Video mẫu 30–60 giây

| Mã | Nội dung | Công cụ | Thời lượng | QA |
|---|---|---|---|---|
| T01 | Testsrc + phụ đề + loudnorm | FFmpeg | 30 s | −13,8 LUFS |
| T02 | "Vì sao bầu trời màu xanh?" | Manim | 35 s | Đúng 1080p30 (probe.py) |
| T03 | Comic History "Bạch Đằng 938" | Remotion | 40 s | PASS 10/11 sau khi sửa (cảnh cắt khai báo bằng `--cuts`) |
| T04 | Whiteboard "Chu trình nước" | HyperFrames | 30 s | Lint 0 lỗi |
| T10 | T02 + giọng VieNeu + nhạc tự tạo + phụ đề mềm | Manim, VieNeu, FFmpeg | 35 s | 12/13 đạt: −14,1 LUFS, tag BT.709, phụ đề tiếng Việt. Còn 1 lỗi: đoạn đứng hình > 1 s (xem mục 3) |
| T11 | Whiteboard tiếng Anh, thoại Kokoro + nhạc | HyperFrames, Kokoro, FFmpeg | 31 s | 11/13 đạt: −14,9 LUFS sau master. Còn 1 lỗi đứng hình > 1 s, 1 cảnh báo âm thanh dài hơn hình 0,1 s |
| T12 | Ken Burns 30 s từ 2 ảnh AI (ComfyUI + sd.cpp) | FFmpeg zoompan + xfade | 30 s | PASS 10/11 (chỉ cảnh báo không có âm thanh) |

Nhạc nền trong T10/T11 do `sox` tổng hợp (4 hợp âm sine + reverb). Không lấy từ thư viện nào, không cần ghi công.

## 3. Lỗi QA tìm được và cách sửa

1. **Thiếu tag màu BT.709.** Remotion và FFmpeg mặc định để trống. Sửa: Remotion `--color-space=bt709`; FFmpeg không mã hóa lại: `-bsf:v h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1:video_full_range_flag=0`.
2. **Chớp đen 1 khung giữa hai panel** (Remotion, giây 10 và 20). Nguyên nhân: panel cũ mờ về 0 và panel mới bắt đầu từ 0. Sửa: cắt thẳng, rồi khai báo các điểm cắt cho QA bằng `--cuts 10,20,30`.
3. **Đứng hình > 1 giây** ở Manim và whiteboard (T10, T11 vẫn còn). Đây là các nhịp dừng viết trong kịch bản thử, chưa sửa. Trước khi làm phim dài: thêm chuyển động nhẹ trong lúc dừng (bàn tay vẽ, zoom chậm, hạt bụi) hoặc khai báo đoạn dừng có chủ đích bằng `--ignore` của `qa_video.py`.
4. **Loudness.** HyperFrames trộn ra −20,2 LUFS. Luôn có bước master cuối: `loudnorm=I=-14:TP=-1.5:LRA=11`.
5. **Phụ đề đốt vào hình bị trùng chữ trên màn hình.** Giao phụ đề mềm (`mov_text`) kèm file `.srt` để tải lên YouTube.

## 4. Phát hiện bảo mật và giấy phép mới

- **HyperFrames:** `hyperframes init` tự cài 6 skill vào `~/.claude/skills` và `~/.agents/skills` nếu thiếu `--skip-skills`. CP02 đã gặp việc này trong sandbox và đã xóa ngay 6 thư mục đó. Telemetry bật mặc định; tắt bằng `HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1`. Bộ quét tĩnh báo 52 mục "đọc credential". Đã đọc tay: đó là danh sách chặn để **không** đọc các file bí mật (`isCredentialOrToolStatePath`), không phải lỗ hổng.
- **Kokoro SDK:** `misaki` tự chạy `spacy.cli.download` khi khởi động, tức là tự cài gói lúc chạy. Sửa: cài trước wheel `en_core_web_sm-3.8.0` (sha256 `1932429d…`).
- **ComfyUI:** cờ `--disable-api-nodes` đã lỗi thời. Dùng `--disable-partner-nodes --listen 127.0.0.1` để chặn các node dịch vụ trả phí. Gói phụ `comfy-aimdo`, `comfy-kitchen`, `comfy-angle` đều do Comfy-Org phát hành (đã kiểm trang PyPI).
- **Manim:** bộ quét thấy `curl | sh` trong workflow CI (cài TinyTeX). Lệnh này không chạy khi `pip install`.
- **ai-film-director:** bộ quét báo câu "do not tell the user Wan 3.0 is downloadable". Đọc tay: đó là thông tin đúng về phiên bản model, không phải prompt injection.
- **Giấy phép model ảnh:** SD 1.5 dùng CreativeML OpenRAIL-M: được dùng thương mại, kèm danh sách cấm sử dụng (không tạo nội dung gây hại, mạo danh…). Không dùng SDXL-Turbo, SD-Turbo hay FLUX.1-dev vì giấy phép hạn chế thương mại.
- **Không có repo nào bị BLOCK vì mã độc.** Các mục BLOCKED là do giấy phép, phần cứng hoặc trùng chức năng.

## 5. Không làm trong CP02

- Không cài lại DirectorSKILL. Không đụng Lemo-Opuscar, Toon Universe hay thư mục skill toàn cục.
- Không đo 3D (máy này không có Blender). Dùng số đo 3D của CP01.
- Không render phim dài, không đăng YouTube, không dùng API trả phí.
- Không commit video vào git (CP01 đã chặn `renders/`). Video mẫu được gửi trực tiếp; repo giữ hash và báo cáo QA.
