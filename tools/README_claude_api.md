# tools/claude_api.py · Claude API làm trợ lý viết code

Chỉ dùng khi chủ dự án cho phép. Runtime phim trường vẫn chạy CPU, 0 USD; API chỉ để soạn code.

## Bảo mật
- Khóa chỉ đọc từ biến môi trường `CLAUDE_API_KEY`; không có tham số nhận khóa (tránh lọt vào lịch sử shell).
- Trước khi gửi, quét prompt, stdin và file đính kèm: khóa Anthropic/OpenAI/AWS/GitHub/Google/Slack, private key và chính giá trị `CLAUDE_API_KEY`. Có là dừng (mã 4), không gửi. File tên `.env`, `*.pem`, `*.key`, `id_rsa`, `credentials*`, `secrets*` bị từ chối.
- Đầu ra được che lại các mẫu khóa trước khi in, ghi file hay vào cache.
- Sổ cái chỉ ghi thời gian, mã băm yêu cầu, model, token, chi phí — không ghi nội dung prompt.
- Trạng thái nằm ở `.claude_api/` (quyền 0700/0600, đã gitignore) hoặc `CLAUDE_API_STATE`.

## Ngân sách
Mặc định trong `.claude_api/config.json` (hoặc biến `CLAUDE_API_BUDGET_TOTAL/DAILY/CALL`):
`total_usd 40`, `daily_usd 15`, `per_call_usd 3`, `timeout_s 1800`, `max_continues 3`.
Trước mỗi lượt, công cụ đếm token đầu vào rồi **kẹp `max_tokens`** sao cho kể cả khi bị chuyển sang model đắt nhất
(refusal fallback) lượt đó cũng không vượt phần ngân sách còn lại. Không đủ chỗ thì từ chối (mã 2).
Lượt bị ngắt ghi chi phí **ước tính bảo thủ** (`"estimated": true`).

## Thống kê, cache, chạy tiếp
| Lệnh | Tác dụng |
|---|---|
| `python3 tools/claude_api.py --stats` | token vào/ra/cache, chi phí theo ngày và model, ngân sách còn |
| `--dry-run` | chỉ đếm token, in chi phí tối đa, không gọi sinh |
| `--no-cache` | bỏ qua cache câu trả lời (khóa cache = băm model+effort+system+nội dung+max_tokens) |
| `--timeout N` | giới hạn thời gian thực; quá hạn thì lưu phần đã nhận, thoát mã 3 |
| chạy lại đúng lệnh | tiếp tục từ chỗ ngắt (Ctrl-C, mất mạng, quá giờ), ghép thành một file liền |
| `--max-continues N` | tự viết tiếp khi chạm `max_tokens` |
| `--import-log FILE` | nhập sổ chi phí cũ |

Kiểm thử không cần mạng: `python3 tools/test_claude_api.py` (14 test, client giả).
Đã thử thật 2026-12-16: gọi ngắn $0,0007; gọi lại lấy cache $0; ngắt ở giây 8 rồi chạy tiếp, file ghép qua doctest.
