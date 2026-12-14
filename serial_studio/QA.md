# QA Serial Studio · CP04

Kiểm trên Linux, AMD EPYC 9V74, giới hạn 4 vCPU và 16 GiB RAM, Python 3.12.14, FFmpeg 7.1.5 và Pillow 13.0.0. Tổng chi phí API ghi nhận 0 USD, 0 VND. Baseline `main` tại `6e3237f90f149142dfb448b3199de0f82f0b2093`.

## Pilot A Lamp for Low Water

| Lượt | Cảnh dùng cache | Wall time | RSS cộng gộp đo mẫu |
|---|---:|---:|---:|
| Smoke 60 s, 2 worker | 0/6 | 12,401 s | Không lấy mẫu tổng |
| Pilot 207 s, 1 worker | 0/20 | 77,756 s | 174,2 MiB |
| Pilot 207 s, 2 worker | 0/20 | 60,123 s | 261,7 MiB |
| Pilot 207 s, 2 worker, cache có sẵn | 20/20 | 38,459 s | 162,6 MiB |

Thời gian gồm tạo hoặc lấy cảnh, ghép tập và master, đo audio và giải mã kiểm tra. RSS là đỉnh tổng RSS của tiến trình và con cháu lấy mẫu mỗi 0,1 giây, có thể tính lặp trang dùng chung. Các lượt pilot có cùng kích thước, FPS và chất lượng mã hóa. Ba master có SHA-256 giống hệt `52cc05eef03084a6c8ff4a385398faaae5ad90e150751f7dab22495246d67fce`.

- **PASS kỹ thuật MP4.** Hai tập 102 và 105 giây. Master 207 giây, 2.484 khung, 768×432/12 fps, H.264 yuv420p BT.709, AAC stereo 48 kHz, −13,86 LUFS, −1,84 dBTP. FFmpeg giải mã trọn hai tập và master. Trích lại track mov_text khớp 25 cue trong SRT. Lượt smoke đầu phát hiện thiếu hai nhãn BT.709. Renderer đã được sửa để ghi đầy đủ primaries, transfer và matrix. Smoke và pilot sau sửa đều đạt.
- **PASS continuity được lấy mẫu.** So contact sheet 12 mốc với timeline. Khuôn mặt và phụ kiện của Iris và Rowan nhất quán; áo mưa vàng của Iris tiếp nối vào tập 2. Bốn bối cảnh lập lại theo thư viện. Planner xác minh trạng thái chìa khóa, thư, đèn và phà qua ranh giới tập.
- **PASS khôi phục.** Gửi SIGTERM cho cả nhóm tiến trình sau cảnh đầu. Lần chạy lại dùng cache 1/6, hoàn tất trong 18,084 giây và có master giống bản smoke chạy liền. Kiểm thử còn ghi nhận thay đổi giọng làm mất hiệu lực cache của cảnh sử dụng giọng đó, đổi nhân vật ngoài cảnh giữ cache, và MP4 cache thay đổi byte được dựng lại.
- **Chất lượng animatic.** Bộ lọc không phát hiện khoảng đen từ 0,12 giây trở lên. Có các đoạn gần tĩnh ở thẻ đầu/cuối và khoảng 46,83–49 giây ở cận cảnh chuông. Giọng Flite là tiếng Anh tổng hợp. Hoạt ảnh miệng bám biên độ theo cue; khẩu hình theo âm vị và chất lượng diễn xuất phát hành chưa được nghiệm thu.

## Các tuyến và hồi quy

| Hạng mục | Kết quả đã kiểm |
|---|---|
| Kiểm thử Python | **PASS**, 12 kiểm thử planner, continuity, quyền/hash clip, cache và ComfyUI mock |
| Clip 3D | **PASS kỹ thuật.** Blender 4.3.2 Cycles CPU tạo 16 khung hình gốc. Cảnh lặp thử nhập qua backend `clip` cho master 30 giây, 320×180/8 fps, 240 khung, H.264 BT.709, AAC stereo 48 kHz và giải mã đầy đủ. Cold 4,062 giây, warm 3,209 giây, cache 1/1 và MP4 trùng hash. Thử SHA-256 sai bị từ chối. |
| Production 30 phút | **PASS kỹ thuật.** Lặp cảnh Blender cục bộ thành một shot 1.800 giây. Master có 14.400 khung, 320×180/8 fps, BT.709 và AAC stereo 48 kHz, giải mã toàn bộ. Wall 154,264 giây, RSS tiến trình con cao nhất 95,7 MiB. Fixture lặp im tiếng để kiểm timeline 30 phút. |
| ComfyUI/GPU Local | Adapter qua 4 kiểm thử mô phỏng. **BLOCKED** render thật vì thiếu thiết bị GPU, ComfyUI đang chạy và checkpoint đã duyệt trên máy thử. |
| Người thật giả lập và khẩu hình 3D | Hỗ trợ nhập clip đã dựng, với kiểm quyền và chuẩn hóa. **BLOCKED** kiểm chất lượng hình người thật, consistency sinh hình và lip-sync theo âm vị. |
| GitHub Actions | **PASS tĩnh** cho YAML và lệnh chạy thử cục bộ. **BLOCKED** chạy job thật vì phiên này dùng Cloud Linux cục bộ, chưa xác minh runner tự quản có nhãn cần thiết. |
| Hệ thống cũ | **PASS** Voice Director `plan` (22 clip VI/EN/JA, lock không đổi), bridge manifest (24 cảnh, 480 s, 53 cue) và renderer 2D cũ (48 khung H.264, giải mã đủ). |

Lệnh tái lập pilot nằm trong [README](README.md). Bộ số đo và checksum có trong [benchmark JSON](evidence/benchmark.json) và [Master Matrix](../MASTER_MATRIX.xlsx).
