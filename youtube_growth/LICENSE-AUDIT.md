# Audit nguồn · CP01
Đọc README và commit, LICENSE, dependency manifests và mã liên quan đến cài đặt, OAuth, network, publish. 7/7 MIT ở root tại các commit dưới đây; không suy ra quyền tái sử dụng hình, transcript hay dịch vụ thứ ba. Không chạy installer upstream.

| Repo/pin | Quyết định |
|---|---|
| [ultimate-youtube-skill](https://github.com/ksriramreddy/ultimate-youtube-skill/tree/e5f1bf87209c28a5cc1710a21adc91c772f28dc2) | Tham khảo dry-run; installer ghi đè skill, pip --user; publish có delete. Không cài. |
| [claude-youtube](https://github.com/AgriciDaniel/claude-youtube/tree/6b4b9d94c3b2c0f07058610a7d241fb2cea53c1e) | Trùng SEO; hỗ trợ DataForSEO/Gemini, OAuth và yt-dlp. Không cài. |
| [youtube-agent-skill](https://github.com/utillayer/youtube-agent-skill/tree/e0ac1e7476e71bed780a6e2ae19a929e40146c87) | Tích hợp chính xác hookscore.py + hooks.json + LICENSE, v1.2.0, stdlib, tiếng Anh. Không chép cả pack. |
| [youtube-scout](https://github.com/AgriciDaniel/youtube-scout/tree/8edb2b66cb2da969d54ece257d0a81047f5f8c8e) | Sơ đồ nghiên cứu tham khảo; cần YouTube API key và có tải transcript. Không chạy. |
| [social-media-skills/youtube-skill](https://github.com/social-media-skills/youtube-skill/tree/0ea92bf1ecd0096ac1bcfcb8afad5a0d25aa7748) | Dùng FFmpeg/SRT hiện có; script gửi audio Groq/OpenAI và có nhánh truyền bearer qua argv. Không cài. |
| [youtube-marketing-skills](https://github.com/adityaarsharma/youtube-marketing-skills/tree/ccf3985b05f5a5b48c1c593658501bce88ed4aa4) | MCP scope rộng, tên skill trùng, trình cài curl/bash. Không đăng ký. |
| [youtube-studio-mcp](https://github.com/mateogasme/youtube-studio-mcp/tree/e464ef58ea8b721dacf2ad0d719ab3b2e2065994) | Full YouTube, force-ssl, upload, Analytics dù nhiều việc chỉ cần đọc; có thao tác xóa. Không đăng ký. |
