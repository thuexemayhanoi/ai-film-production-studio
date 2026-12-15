# youtube_studio · YouTube Agent System (CP07)

Hệ thống 10 agent quản lý nhiều kênh YouTube, nối tiếp pipeline sản xuất phim CP01–CP06. Toàn bộ chạy trên CPU bằng Python và FFmpeg, không có API trả phí. Hướng dẫn cho Claude Code nằm ở `.claude/skills/youtube-growth-studio/SKILL.md`.

## Cài đặt
```bash
python3 -m pip install -r youtube_studio/requirements.txt      # Pillow, openpyxl, opencv-headless, google-api-python-client…
ffmpeg -version                                                 # cần FFmpeg ≥ 6.1 kèm ffprobe
python3 youtube_studio/vendor/vendor_skills.py --verify         # kiểm 100 tệp skill vendored
python3 -m youtube_studio doctor
python3 -m pytest -q youtube_studio/tests                       # 18 test, ~4 phút trên 2 vCPU
```
Cài lại skill từ nguồn với SHA ghim: `python3 youtube_studio/vendor/vendor_skills.py --src /tmp/yt-src`. Thư mục clone phải nằm ngoài repo.

## Kiến trúc
```mermaid
flowchart LR
  subgraph Film["Pipeline phim CP01–CP06"]
    S[Script/shots.json] --> R[Render · TTS · nhạc · FFmpeg master]
  end
  RA[Research] --> MX[(YOUTUBE-GROWTH-MASTER-MATRIX.xlsx)]
  RA --> SC[Script]
  SC --> S
  R --> QA[QA]
  QA --> SEO[SEO]
  SEO --> TH[Thumbnail]
  QA --> SH[Shorts]
  TH --> PB[Publishing · dry-run]
  SEO --> PB
  PB -->|channel guard + approval| YT[(YouTube API · token riêng mỗi kênh)]
  YT --> AN[Analytics]
  AN --> GR[Growth]
  AN --> MO[Monetization]
  GR --> MX
  QA --> MX
  PB --> MX
```

| Thành phần | Tệp |
|---|---|
| CLI | `youtube_studio/__main__.py` |
| Điều phối, cache theo hash | `pipeline.py`, `job.py` |
| Kênh và channel guard | `channels.py`, `channels/*.json` |
| 10 agent | `agents/{research,seo,thumbnail,script,shorts,publishing,analytics,growth,monetization,qa}.py` |
| Master Matrix | `matrix.py` → `YOUTUBE-GROWTH-MASTER-MATRIX.xlsx` |
| Chính sách, quota, YPP | `common.py` (`POLICY_FACTS`, kiểm 2026-12-15) |
| Skill vendored | `.claude/skills/{ultimate-youtube,youtube-skill,yt-*}`, `vendor/VENDOR_MANIFEST.json` |

## Dữ liệu và bí mật
- `channels/*.json`: cấu hình công khai, gồm tên, handle, `channel_id`, ngôn ngữ, khung giờ đăng, danh mục và khai báo mặc định. Tệp chứa trường `token`, `secret` hoặc `api_key` sẽ bị từ chối.
- `~/.youtube-studio/channels/<key>/`: `client_secret.json`, `token_read.json` và `token_write.json` của từng kênh. Thư mục này nằm ngoài repo và không bao giờ được commit.
- `jobs/` hoặc `.runtime/`: đầu ra từng video. `.gitignore` chặn `.runtime/`, `jobs/`, `*.mp4`, `token_*.json` và `client_secret*.json`.

## Trạng thái
PASS · WARN · FAIL · BLOCKED (thiếu quyền, dữ liệu hoặc token) · SKIP · DRY_RUN · PUBLISHED. Kết quả kiểm thử và giới hạn đã biết ghi ở `runs/CP07-youtube-agents/REPORT.md`.
