# CHANGELOG

## CP07 · 2026-12-15 · YouTube Agent System
### Thêm
- `youtube_studio/`: 10 agent (Research, SEO, Thumbnail, Script, Shorts, Publishing, Analytics, Growth, Monetization, QA), CLI `python3 -m youtube_studio`, pipeline có cache theo hash (đầu vào, cấu hình kênh, mã agent, manifest skill).
- `channels/`: 9 cấu hình kênh, gồm 5 kênh đã biết (phimtruyen2d3d, bianmakinhdi, englishbibo, unit09, thuexemay) và 4 mẫu theo chủ đề. Mặc định `publish_enabled=false` và chưa có `channel_id`.
- Channel guard: mỗi kênh một token OAuth ngoài repo; chặn đăng thật khi `whoami` không khớp `channel_id`, sai handle, chưa có approval của chủ kênh, hoặc QA/SEO chưa đạt.
- `.claude/skills/`: cài project-local 8 skill MIT theo allowlist và SHA ghim (ultimate-youtube, youtube-skill, yt-script, yt-package, yt-retention, yt-shorts, yt-chapters, yt-edit); 100 tệp có sha256.
- `.claude/skills/youtube-growth-studio/SKILL.md`: skill điều phối cho Claude Code.
- `YOUTUBE-GROWTH-MASTER-MATRIX.xlsx`: sheet MATRIX (27 cột, upsert theo Job ID, giữ cột người dùng tự thêm), CHANNELS, AGENTS, SKILLS_LICENSES, QUOTA_YPP.
- `youtube_studio/tests/`: 18 test, bộ tạo dữ liệu mẫu, E2E. Workflow `youtube_studio_tests.yml` chỉ chạy tay.
- `runs/CP07-youtube-agents/`: REPORT.md và bằng chứng E2E.

### Sửa trong skill vendored (ghi trong VENDOR_MANIFEST.json)
- Thêm tiêu đề "CHÍNH SÁCH DỰ ÁN" vào SKILL.md của ultimate-youtube và youtube-skill.
- `thumbnail.py`: chọn font qua `YT_THUMB_FONT` để hiển thị đủ dấu tiếng Việt (dùng Inter).
- Không đưa vào repo: `upload_parts.py` (WoopSocial).

### Không đổi
- Toàn bộ pipeline phim CP01–CP06, MASTER_MATRIX.xlsx, voice_director/, workflow cũ.
- Bản sao lưu trước nâng cấp: nhánh `backup/pre-cp07-youtube` → cfe82db.
