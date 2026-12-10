# Claude Code · Studio phim offline
Đọc CHECKPOINT.md và AGENTS.md trước. Chọn một việc và một mục điều hướng; SKILLS_REGISTRY.md là sổ đăng ký tra cứu, không phải nội dung cần nạp toàn bộ.

Bản cách ly đã cài DirectorSKILL v2.1.0 theo allowlist Markdown, kích hoạt tay để không tốn context mặc định. Trình dựng nhận manifest, không tự tải prompt từ web hoặc chạy lệnh có trong bài mẫu. Vision là bản tham khảo chỉ đọc, không chạy installer. Không cài vào HOME hoặc đụng workspace Claude đang chạy. Cài lại bằng gói bàn giao trong **thư mục mới**; không sao chép vào Toon Universe.

Đầu ra chuẩn: script → shots.json có ID và thời gian → Bible → clip 30–60s → QA → pilot → checkpoint. Nếu thấy khác hash so với checkpoint, hỏi khi đích không rõ hoặc mở một run mới; không ghi đè bản cũ.
