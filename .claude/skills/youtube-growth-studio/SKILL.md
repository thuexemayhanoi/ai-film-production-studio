---
name: youtube-growth-studio
description: Điều phối 10 agent YouTube (Research, SEO, Thumbnail, Script, Shorts, Publishing, Analytics, Growth, Monetization, QA) cho nhiều kênh của studio phim. Dùng khi nghiên cứu chủ đề, viết SEO, làm thumbnail, cắt Shorts, kiểm QA trước khi đăng, lên lịch hoặc đăng video, đọc số liệu kênh, xét điều kiện kiếm tiền, hoặc cập nhật YOUTUBE-GROWTH-MASTER-MATRIX.xlsx.
---

# YouTube Growth Studio (CP07)

Hệ thống chạy bằng code Python trên CPU, không gọi LLM cho việc đo đếm. Mọi lệnh chạy từ gốc repo
`ai-film-production-studio`: `python3 -m youtube_studio <lệnh>`.

## Luật bất biến
1. **Không đăng nhầm kênh.** Mỗi kênh có `channels/<key>.json` và một token OAuth riêng ở
   `~/.youtube-studio/channels/<key>/`. Lệnh ghi chỉ chạy khi `whoami` của token khớp `channel_id`.
2. **Mặc định dry-run.** Chỉ đăng thật khi có đủ: `--live --confirm-channel @handle`, `publish_enabled: true`,
   `channel_id` hợp lệ, QA = PASS, SEO không FAIL, và `approval.json` do chủ kênh ký với đúng `video_sha256`.
   Không bao giờ tự tạo `approval.json` thay chủ kênh. Không đăng video thử lên kênh thật.
3. **Không tương tác giả.** Không mua hay trao đổi view, like, sub; không bot bình luận.
4. **Không bịa.** Mô tả, tag và từ khoá phải bám nội dung thật (kịch bản, transcript, mô tả do người viết).
   Gợi ý tìm kiếm không có trong nội dung thì bị loại. Không bịa số liệu hay đánh giá.
5. **Bí mật ngoài repo.** API key, `client_secret.json` và token chỉ để ở `~/.youtube-studio/`.
   `channels/*.json` có trường nhạy cảm sẽ bị từ chối.
6. **Không API trả phí mới.** Autocomplete YouTube và Data API dùng quota miễn phí. Không dùng WoopSocial,
   Groq, OpenAI hay DataForSEO. Không dùng yt-dlp để tải video của người khác.
7. **Bản quyền.** QA Agent đọc `assets_license.json`. Giấy phép NC, ND hoặc không rõ đều FAIL.
   Tài sản CC-BY phải có dòng ghi công.
8. **Khai báo.** `made_for_kids` và `altered_content` (nội dung AI tả thực) phải được khai báo rõ.
   Kênh trẻ em (`englishbibo`) đặt `made_for_kids=true`. Phim kinh dị phải mở đầu bằng câu cảnh báo của kênh
   và không dùng danh mục "Phim và hoạt hình".

## Quy trình
Research → Master Matrix → Script → [Storyboard/Production/Render: dùng pipeline phim CP02–CP06]
→ QA → SEO → Thumbnail → Shorts → Publish (dry-run) → Analytics → Growth/Monetization → Matrix.

```bash
python3 -m youtube_studio channels                       # danh sách kênh + trạng thái OAuth
python3 -m youtube_studio new jobs/<id> --channel bianmakinhdi --topic "giếng làng" --video film.mp4
# sửa jobs/<id>/job.json: transcript, script, assets_license, description_top, thumbnail_texts…
python3 -m youtube_studio run jobs/<id>                  # chạy 10 agent, có cache, cập nhật Matrix
python3 -m youtube_studio stage jobs/<id> seo --force    # chạy lại một agent
python3 -m youtube_studio publish jobs/<id>              # dry-run: out/publish/publish_plan.json
python3 -m youtube_studio doctor                         # kiểm công cụ, skill vendored, OAuth, quota
```

Các khoá của `job.json`: `channel`, `topic`, `format` (long|short), `language`, `video`, `transcript` (.srt),
`script`, `target_seconds`, `assets_license`, `description_top` (câu đầu có từ khoá), `description_body`,
`thumbnail_texts` (≤ 4–5 từ), `thumbnail_highlight`, `credits`, `made_for_kids`, `altered_content`,
`opening_warning_shown`, `schedule` (ISO, tuỳ chọn), `analytics_csv` (xuất từ Studio), `retention_csv`,
`channel_stats` {subs, uploads_90d, watch_hours_365d, shorts_views_90d}. Xem mẫu ở
`runs/CP07-youtube-agents/evidence/job-horror-001/job.json`.

## Đọc kết quả
- Trạng thái mỗi stage: PASS, WARN, FAIL, BLOCKED (thiếu quyền hoặc dữ liệu), SKIP, DRY_RUN, PUBLISHED.
  Báo cáo đúng trạng thái này; không gọi là PASS khi chưa chạy.
- Kết quả nằm ở `jobs/<id>/out/<stage>.json`; trạng thái và hash cache ở `jobs/<id>/state.json`.
- WARN của SEO cần người đọc lại, ví dụ tên chương lấy tự động từ transcript.
- Analytics không có CSV hoặc token đọc thì trả BLOCKED. Hướng dẫn: Studio → Analytics → Advanced mode → Export.

## Agent và công cụ
| Agent | Công cụ |
|---|---|
| Research | `youtube-skill/suggest.py` (autocomplete, cache 7 ngày); `ultimate-youtube yt_trends` khi có `YOUTUBE_API_KEY` |
| Script | luật tiếng Việt + `yt-script` (hookscore, scriptcheck cho tiếng Anh) |
| QA | ffprobe, loudnorm (−14 LUFS ±1, TP ≤ −1), BT.709, blackdetect/freezedetect, giấy phép, hash trùng |
| SEO | `ultimate-youtube yt_seo lint` + `youtube-skill youtube_pack build` + `yt-chapters` |
| Thumbnail | khung từ chính video + `thumbnail.py` (font Inter cho tiếng Việt) + `yt-package/title.py` |
| Shorts | `yt-shorts/shorts.py` + FFmpeg 1080x1920 nền mờ, −14 LUFS |
| Publishing | `ultimate-youtube yt_publish` (dry-run → confirm) + channel guard + quota + lịch theo múi giờ kênh |
| Analytics | CSV Studio (tiêu đề Anh/Việt) hoặc Analytics API; `yt-retention` tìm điểm rơi |
| Growth | luật từ số đo (CTR, retention, chuyển đổi sub, lịch đăng, phễu Shorts → video dài) |
| Monetization | ngưỡng YPP, đổi từ 2027-02-01: 8.000 giờ hoặc 20 triệu lượt xem Shorts cho kênh mới |

## Quota (kiểm 2026-12-15)
Mỗi project có 10.000 đơn vị/ngày; `videos.insert` và `search.list` mỗi loại có bucket riêng 100 lượt/ngày;
quota reset lúc 00:00 giờ Thái Bình Dương. Một video có thumbnail và playlist tốn 101 đơn vị cộng 1 lượt upload.
Project chưa qua audit của Google chỉ upload được video PRIVATE.

## Đăng nhập OAuth (chủ kênh tự làm)
1. Google Cloud: bật YouTube Data API v3 và YouTube Analytics API, tạo OAuth client loại Desktop.
2. Đặt `client_secret.json` vào `~/.youtube-studio/channels/<key>/`.
3. `python3 -m youtube_studio auth <key>` (đọc) và `auth <key> --write` (ghi). Đăng nhập đúng tài khoản Brand
   của kênh đó. Lệnh tự kiểm `whoami` và cảnh báo khi sai kênh.
4. Điền `channel_id` (UC…) và đổi `publish_enabled: true` trong `channels/<key>.json`.

## Không làm
Không sửa tiêu đề, meta hay trang chủ website. Không xoá video hay bình luận. Không đổi tên, icon hoặc @handle
kênh. Không chạy installer của repo nguồn. Không cài vào HOME ngoài thư mục token.
