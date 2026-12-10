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
