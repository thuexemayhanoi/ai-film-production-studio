# Pipeline phim 8–30 phút
1. Khóa logline, nhịp, kết và thời lượng. Chia chương 30–90s, ghi hành động làm thay đổi tình thế.
2. Bible: ID nhân vật/bối cảnh/giọng, tỷ lệ, áo, bảng màu, hướng nhìn/di chuyển, nguồn và giấy phép. Đổi asset thì tăng bản và tách cache.
3. DirectorSKILL bật tay xuất shotlist; Vision docs chỉ tham khảo QA. Một manifest ghi camera, in/out, chuyển cảnh và âm thanh. Dùng script kiểm trùng cue và thiếu shot.
3b. Thoại trước hình (CP03): kịch bản hội thoại → `voice/director.py render|batch` (VieNeu tiếng Việt, Qwen3-TTS tiếng Anh/đa ngữ, sổ vai `voice/cast/<series>.json` khoá giọng cả series) → `timeline.json`, `mouth.json`, `subtitles.srt`, stems, `mix.wav`. Hình, khẩu hình và cắt cảnh bám theo các file này; sửa câu nào chỉ tạo lại câu đó (cache).
4. Xuất mẫu 30–60s cảnh khó; so nhân vật/góc/cắt, tiếng, phụ đề và quyền sử dụng. Chỉ làm dài sau QA; checkpoint từng cảnh. Không tự đăng.

| Lane | Khi chọn |
|---|---|
| 2D | Vector/PIL hoặc Remotion; sprite thống nhất, parallax, overlay theo cue. Pilot 8m đã thử. |
| 3D | Blender/Lemo, reuse rig/camera/material; render shard; không suy ra tốc độ 3D từ pilot 2D. |
| Manga | Panel gốc đã duyệt; camera, chữ, nhịp theo manifest; không dịch vụ hình tự động. |
| Comic History | Panel từng cảnh, kiểm niên đại, ghi phân biệt sự kiện và tưởng tượng. |
| Whiteboard | Vector stroke trước; Manim riêng nếu cần toán, chưa duyệt runtime. |
| Khoa học | Kiểm nguồn, ghi rõ mô hình minh họa; dùng diagram/3D theo case. |
| Lịch sử | Tách tư liệu và tái dựng, kiểm nhân vật/địa danh, asset có quyền. |
| Nhiều tập | Bible và ID dùng chung, checkpoint và output riêng từng tập, smoke công cụ trước khi đổi preset. |
