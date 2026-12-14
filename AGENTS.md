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

## Bổ sung CP03 · Voice Director (thoại nhiều nhân vật)
| Việc | Công cụ | Quy tắc bắt buộc |
|---|---|---|
| Thoại nhiều nhân vật, nhiều ngôn ngữ | `voice_director/vd.py` (VieNeu cho tiếng Việt, Qwen3-TTS 1.7B cho Anh/đa ngữ) | Một `voice_bible.lock.json` cho mỗi bộ phim, dùng lại mọi tập; đổi giọng chỉ bằng `cast --recast` |
| Kiểm trước khi render | `vd.py plan` | Đọc chữ engine sẽ đọc; số, tên riêng sai thì sửa lexicon/kịch bản trước |
| Giao âm thanh | `master.wav`, `dialogue.srt`, `lipsync.json`, `timing.json` | Chỉ giao khi `qa.json` PASS hoặc đã nghe lại các câu bị gắn cờ |
| Giấy phép giọng | `voice_director/LICENSES.md` | Không giọng VieNeu v2; không clone giọng người thật khi chưa có văn bản đồng ý; mô tả video ghi công VieNeu/Qwen |
| Tài nguyên | Qwen ~5 GB RAM, RTF ~6 | Không chạy song song với render nặng; model ở cache HF, không vào Git |

## Bổ sung CP04 · Serial Studio
- Với truyện dài, dùng `serial_studio/skills/novel-to-series/SKILL.md` để chuẩn hóa chapter beats và Bible, rồi `serial_studio/skills/scene-production/SKILL.md` để duyệt góc máy, ánh sáng, nhịp, thoại và điểm cắt. Xem `serial_studio/README.md` để chạy CLI.
- Giữ ID nhân vật, bối cảnh và chuyển động xuyên tập. Dùng continuity facts và thay trang phục có lý do trong manifest. Nếu dùng Voice Director, giữ khóa giọng của toàn mùa trước khi ghép clip.
- Render smoke 30–60 giây rồi pilot 3–5 phút. Ghi backend, hash, tốc độ, RSS, chi phí API và mức QA. Duyệt hình và thoại pilot ở cấu hình đích trước khi render phim 30–60 phút.
- CPU tạo animatic 2D. ComfyUI cục bộ tạo backdrop có cache. Clip 3D, người thật giả lập hoặc có thoại ngoài tiếng Anh đi qua đường MP4 cục bộ đã kiểm quyền, giữ hồ sơ model và nguồn media.
