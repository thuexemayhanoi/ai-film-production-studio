# CHECKPOINT CP03 · Codex CPU · 2026-12-11

Nguồn CP02 là `main@9f0278780ce04f4895b9c9c47b2559db55eb59`. Codex dùng GitHub connector để lấy 60 blob và đối chiếu byte với SHA trong Git tree. Git HTTPS của máy này trả `Repository not found` cho kho riêng tư. Bản làm việc cục bộ là bản trích xuất, với runtime cách ly tại `/workspace/studio-runtime`.

- Xem [kết quả CP03](../runs/CP03-codex-cpu/RUNTIME_REPORT.md), sheet `CP03_*` trong [Master Matrix](../MASTER_MATRIX.xlsx) và [quy trình 8–30 phút](../runs/CP03-codex-cpu/PRODUCTION_WORKFLOW.md).
- Các phiên bản, dependency freeze, lockfile, hashes model, QA tự động và log gọn nằm trong `runs/CP03-codex-cpu/qa/`. Ảnh contact sheet và MP4 thử nằm trong workspace của phiên chạy.
- Khi chuyển máy, kiểm lại CPU quota, RAM cgroup, GPU, browser và FFmpeg trước. Dùng từng chức năng của installer CP02 sau khi đọc mã. Lệnh `all` trong script gốc không bao gồm ComfyUI, VieNeu, Kokoro, Lemo hay DirectorSKILL. Bản CP03 dùng GCC, Cairo/Pango trong sysroot Debian cục bộ và CMake trong workspace.
- Giữ nhánh bản thử 2D/comic ở chế độ đánh giá cho đến khi xác nhận đối tượng dùng đủ điều kiện Remotion. Dùng DejaVu và GSAP cục bộ trong HyperFrames. QA hình cần xử lý các đoạn hold của mẫu khoa học và whiteboard trước khi chọn mẫu để phát hành.
- Cấu hình hai-pass loudnorm có khoảng dự phòng cho AAC. Đo true peak sau mã hóa trong mọi bản giao. Giữ bản SRT kịch bản làm bản chính và dùng Whisper để đối chiếu.
- Runtime không thực hiện phát hành. Hãy kiểm từng tài sản, lắng nghe thoại và duyệt bản dài trước khi đưa lên kênh.
