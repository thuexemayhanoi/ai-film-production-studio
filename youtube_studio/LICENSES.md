# Giấy phép · CP07 YouTube Agent System

Mã mới trong `youtube_studio/`, `channels/` và `.claude/skills/youtube-growth-studio/` thuộc repo riêng tư này.

## Thành phần bên thứ ba (đã cài, project-local)
| Thành phần | Nguồn @ SHA | Giấy phép | Tệp giữ kèm | Dùng thương mại |
|---|---|---|---|---|
| ultimate-youtube | ksriramreddy/ultimate-youtube-skill @ e5f1bf87 | MIT; NOTICE ghi các dự án tham khảo (MIT, Apache-2.0) | `UPSTREAM_LICENSE`, `UPSTREAM_NOTICE.md` | Có |
| youtube-skill | social-media-skills/youtube-skill @ 0ea92bf1 | MIT | `UPSTREAM_LICENSE` | Có |
| └ Inter, Poppins | rsms/inter, itfoundry/Poppins | SIL OFL 1.1 | `fonts/OFL-*.txt` | Có (không bán font riêng lẻ) |
| └ YuNet face detection (ONNX) | OpenCV Zoo, Shiqi Yu | MIT | `models/LICENSE-YuNet.txt` | Có |
| yt-script, yt-package, yt-retention, yt-shorts, yt-chapters, yt-edit | utillayer/youtube-agent-skill @ e0ac1e74 | MIT | `UPSTREAM_LICENSE` | Có |

## Thư viện Python (cài qua pip, không vào Git)
Pillow (MIT-CMU), openpyxl (MIT), opencv-python-headless (Apache-2.0), google-api-python-client (Apache-2.0), google-auth và google-auth-oauthlib (Apache-2.0), requests (Apache-2.0), pytest (MIT). FFmpeg dùng bản cài sẵn của hệ thống (LGPL/GPL tuỳ bản build) và không đóng gói kèm repo.

## Đã kiểm, không cài
AgriciDaniel/claude-youtube (MIT), AgriciDaniel/youtube-scout (MIT), adityaarsharma/youtube-marketing-skills (MIT), mateogasme/youtube-studio-mcp (MIT). Lý do không cài ghi ở `runs/CP07-youtube-agents/REPORT.md` và `vendor/VENDOR_MANIFEST.json`.

## Nội dung xuất bản
- Giọng đọc, nhạc và hình trong video phải có giấy phép trong `assets_license.json`. QA Agent FAIL khi giấy phép là NC, ND hoặc không rõ.
- Thumbnail chỉ dùng khung từ chính video và font OFL, không dùng ảnh ngoài.
- Dữ liệu autocomplete và Data API của YouTube tuân theo Điều khoản Dịch vụ YouTube API. Không phân phối lại dữ liệu bình luận hay transcript của người khác.
