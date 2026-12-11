# AI FILM PRODUCTION STUDIO · quy tắc phiên làm việc
1. Đọc CHECKPOINT.md và nhóm công việc trong SKILLS_REGISTRY.md trước; không nạp cả kho skill. Chỉ bật tay một skill đúng việc. Trùng vai trò: làm bằng công cụ chuẩn ở bảng dưới, không xóa hoặc sửa skill bên ngoài dự án.
2. Không ghi vào Lemon Video, Toon Universe, thư mục skill toàn cục hay dự án đang chạy. Không dùng API trả phí, không yêu cầu/ghi bí mật và không upload tài sản ra dịch vụ dựng phim. Kiểm quyền đối với từng model, giọng, font, nhạc và hình.
3. Dùng manifest phiên bản hóa và các script xác thực, render, đo codec, ghép phụ đề. Không dùng LLM lại chỉ để đếm khung, đo thời lượng, chuẩn hóa metadata hoặc dò cue trùng. Dùng lại hình nhân vật/bối cảnh/âm thanh theo ID và hash.
4. Mặc định một tác nhân. Chỉ chia khi có việc độc lập thực sự; ví dụ: kiểm license một repo riêng trong lúc người khác dựng âm thanh. Mỗi tác nhân có thư mục đầu ra riêng, không cùng ghi Matrix.
5. Chạy 30–60 giây trước khi giao render dài, chốt bảng nhân vật/camera/audio, rồi ghi QA và checkpoint. PASS cần bằng chứng. BLOCKED khi thiếu quyền, giấy phép, phần cứng hoặc chưa chạy. FAIL nếu thực sự thử và hỏng.
6. Ghi phiên bản nguồn, hash cảnh, log render, thời lượng, RSS, backend, số USD/VND API thực. Không gọi số đo ký tự là quota hay token tiêu thụ. Thay tham số/giọng/asset phải làm mất hiệu lực cache.
7. Chỉ đánh giá trước/sau trong điều kiện đối chiếu được; nêu rõ khác cấu hình. Ưu tiên kết quả hình/thoại trước giảm thời lượng; không dùng lời hứa thứ hạng/quota thay cho số đo.

## Chọn đúng đường làm
| Việc | Đường mặc định | Chỉ mở thêm khi cần |
|---|---|---|
| Kịch bản, storyboard, continuity | DirectorSKILL (bật tay) và Bible | Vision role docs là dữ liệu tham khảo |
| 2D, Manga, Comic History | Shot manifest + asset chuẩn; pipeline 2D offline | Remotion cho lớp đồ họa; bí danh cùng nhân vật |
| 3D | Blender/Lemo riêng + pose/keyframe | Three.js/Remotion nếu cảnh đòi hỏi |
| Whiteboard, khoa học, lịch sử | Renderer vector hiện có, QR/nguồn và QA | Manim chỉ khi toán/đồ thị thật sự cần |
| Thoại, nhạc, ghép, phụ đề | Nguồn gốc đã duyệt + FFmpeg, cue sheet | ASR CPU là lane QA thứ hai; không cài trùng TTS |

## Bổ sung CP02 · đã chạy thật trên 2 vCPU / 6 GB
| Việc | Công cụ đã PASS | Quy tắc bắt buộc |
|---|---|---|
| Khoa học, công thức, đồ thị | Manim 0.22.1 (0,8× thời lượng) | Font có dấu tiếng Việt; dùng `Text`, không cần LaTeX |
| Whiteboard, chữ động | HyperFrames 0.10.30 (1,6×) | `init --skip-skills`; `HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1`; GSAP và font để trong `assets/` |
| 2D, Comic, Manga | Remotion 4.0.549 CLI (3,1×) | `--color-space=bt709`; cắt thẳng giữa panel, không mờ qua màu đen |
| Thoại Việt / Anh | Skill `vieneu-tts` / `kokoro-english-voice` | Thoại làm trước; hình chỉnh theo `timeline.json` / `manifest.json` |
| Kiểm tra phụ đề | whisper.cpp (turbo-q5 cho tiếng Việt) | Chỉ để QA; phụ đề giao khách dùng chữ kịch bản |
| Master và QA | FFmpeg; `probe.py`; `qa_video.py --cuts` | −14 LUFS, −1,5 dBTP, tag BT.709, `+faststart`; PASS QA mới giao |
| Ảnh AI, nhạc AI | Xem `runs/CP02-runtime-cpu/RUNTIME_REPORT.md` | Không chạy ComfyUI song song với việc nặng khác (đã bị hết RAM). ACE-Step chỉ chạy trên máy GPU |

## Bổ sung CP03 · đạo diễn giọng nói (đã chạy thật)
| Việc | Công cụ | Quy tắc |
|---|---|---|
| Thoại nhiều nhân vật Việt/Anh | `voice/director.py` (VieNeu cho tiếng Việt, Qwen3-TTS cho Anh/đa ngữ) | Thoại làm trước; một series một sổ vai `voice/cast/<series>.json` (khoá giọng); chỉ giọng có trên model card; clone chỉ khi có đồng ý bằng văn bản |
| Hàng loạt | `director.py batch tap*.md` | Mỗi engine nạp 1 lần; cache theo nội dung; sửa một câu chỉ tạo lại câu đó |
| Đồng bộ hình | `timeline.json`, `mouth.json`, `subtitles.srt`, stems | Renderer đọc file, không gọi lại TTS; `voice/preview.py` để kiểm đồng bộ |
| QA thoại | `qa.json` của director | PASS: CER ≤ 0,25 mọi câu (tự retake > 0,15), −14 LUFS, AAC ≤ −1,5 dBTP, tương quan miệng ≥ 0,5 |
