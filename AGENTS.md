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

## Bổ sung CP03 · lane 3D nâng cấp (2026-12-12)
8. Skill bên ngoài nằm trong `vendor/skills/` (chép nguyên bản, có `PROVENANCE.json` + SHA-256). Chọn bằng `python3 tools/skill_pick.py <lane>`; mở tối đa 3 tệp. Không sửa tệp trong `vendor/`: vá ở runner của mình và ghi lý do.
9. Lane 3D mới là **opt-in**: `runs/CP03-skills-3d/pipeline/render_film_cp03.py` đọc cùng `film.json` của `cine3d/blender/render_film.py` và thêm các khóa `face_curves`, `craft`, `camera`, `look`. Không sửa `render_film.py` của cine3d.
10. Chỉ dùng tài sản/dữ liệu thương mại được: MPFB CC0, Poly Haven CC0, earshot (đầu ra tự do), mocap CMU/100STYLE/Mesh2Motion. Cấm LAFAN1, Bandai Namco (phi thương mại), skill không có LICENSE (`blender-character`).

| Việc | Đường CP03 | Quy tắc |
|---|---|---|
| Nhân vật | `build_character.py` (cine3d) → `fix_character_cp03.py` → `qa_check.py` (profile render) | Không giao nhân vật còn lỗi z-fighting tóc/da. Lỗi còn lại phải ghi lý do |
| Khẩu hình Việt | `vi_syllable_words.py` → `lipsync.py --words --emotion` → `make_face.py` | Đo bằng `qa_lipsync_metric.py`: lệch 0–2 khung (60 fps), không để miệng trễ hơn tiếng |
| Diễn xuất | `craft`: anticipation, overshoot, follow-through (độ trễ đầu 3, tay 4 khung, xê dịch ±1) | Blocking vẫn viết tay; craft chỉ là lớp trên |
| Góc máy 9:16 | `camera`: rig 3 đối tượng (vị trí / nhắm / lấy nét), mặt ở 1/3 trên, push-in chậm, chuyển động xong trước điểm cắt 8 khung | Đặt `sensor_width` rõ ràng; khẩu độ không mở hết |
| Ánh sáng nội cảnh | `look`: portal cửa sổ, rim lạnh link riêng nhân vật, catchlight theo camera, fill âm | Bloom chỉ cho đèn (ngưỡng ≥ 3) |
| Âm thanh | earshot SFX theo khóa diễn xuất + `mix_cp03.py` (duck theo đường bao giọng, ngắt nhạc trước câu chốt) | −14 LUFS, −1,5 dBTP như CP02 |
| QA nhịp | `retention.py`, `rhythm.py` + CP02 `qa_video.py --cuts`, `probe.py` | Hook ≤ 2 s; không đoạn chết > 3 s |
| Render CPU | Cycles; 360×640 / 6 mẫu ≈ 6–7 s/khung trên 2 vCPU (thử A/B) | EEVEE BLOCKED trên máy không GPU |
