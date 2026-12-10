# Tối ưu token và quota · số đo đối chứng
## Lượng văn bản mở cho một việc đạo diễn
- Baseline giả định **đọc toàn bộ** bản tham khảo đã cài: 71 tệp, 1,252,947 byte UTF-8.
- Lane chọn lọc: CONTEXT.md + một SKILL.md là 2 tệp, 33,391 byte. Ít hơn **97.3% lượng văn bản** trong phép đo. Không phải số token, quota hay phí Claude thực; không có đồng hồ quota của Claude. Chi phí API mẫu: 0 đồng. GPU phần cứng không được xác minh, không suy đoán GPU RAM.
- Khi cần continuity/camera, chỉ mở đúng một mục tham chiếu; khi vào phiên khác dùng CHECKPOINT trước. Giữ tham chiếu khác cùng lane ở chế độ không tự nạp. Không gỡ skill ở HOME hay dự án cũ.

## Cùng pilot, chạy mới so với xác minh cache
- Pilot 480 s: 5,760 khung, renderer 2D + mã hóa hình 21.78 s, đỉnh Python 23.7 MiB, tiến trình FFmpeg 106.9 MiB. Tách khỏi âm thanh giọng Flite: khoảng 44,9 s tạo và trộn âm thanh (chạy riêng).
- Lượt lặp nguyên đầu vào: chạy `python bridge/cache_gate.py` đã đo **0.023 s**, 12.0 MiB Python, **0 khung render lại**, hash MP4 khớp. Không giả định kết quả này cho cảnh đổi thoại, màu, renderer hoặc model.
- Smoke hình 45 s: 540 khung, 2.57 s. Remotion sample riêng 30 s mất khoảng 74 s qua Player; cấu hình/kỹ thuật khác nhau, **không** xếp tỷ lệ tốc độ trực tiếp.
- Thử đổi ID/cỡ hoặc đổi nguồn thoại sẽ dẫn tới miss; chọn thư mục run mới, không ghi đè. Trước/sau chỉ so với cùng input/preset và đọc cùng thước đo CPU, RSS, thời gian, số khung, chất lượng.
