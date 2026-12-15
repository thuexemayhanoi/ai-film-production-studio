# YouTube Growth CP01
Module bổ sung, không thay renderer hoặc lịch sản xuất. Python ≥3.11, FFmpeg/ffprobe, openpyxl 3.1.5 (MIT; et-xmlfile là dependency, license MIT). Không cần GPU, API, OAuth hay tải model để chạy test.

```sh
python -m venv /tmp/studio-yt-env
/tmp/studio-yt-env/bin/pip install -r youtube_growth/requirements.txt
/tmp/studio-yt-env/bin/python -m unittest discover -s youtube_growth -v
/tmp/studio-yt-env/bin/python youtube_growth/growth.py dry-run --channel /absolute/channel.json --job /absolute/job.json --output /absolute/new-run
```

Trong Claude Code, mở đúng checkout nhánh có module, gọi `/studio-youtube-growth`. Skill ở scope dự án, chỉ gọi tay; không sửa ~/.claude. Dùng fixture trong `test_growth.py` làm cấu trúc JSON đầu vào. Tạo một profile, Matrix và thư mục riêng cho mỗi kênh/ngôn ngữ/chủ đề; OAuth alias chỉ là nhãn. Không để thông tin kênh riêng, token, báo cáo thật hoặc phim chưa công bố trong repo public.

### Kiến trúc
Research (bằng chứng ngoài pipeline, fixture ranking offline) → Matrix (template root và workbook từng run) → Script/Storyboard (Claude, một vai mỗi lần) → Production/Render (Studio sẵn có) → QA kỹ thuật (ffprobe, SRT, hashes) → Thumbnail + SEO (giao file và metadata) → dry-run Publishing → Analytics fixture → Growth.

- Renderer/TTS giữ nguyên: bàn giao MP4 và SRT từ Blender/Lemo, Remotion, Manim, HyperFrames hoặc voice_director theo SKILLS_REGISTRY.md. QA cuối phải nghe/xem, xét giấy phép từng tài sản, nội dung dành cho trẻ em và khai báo AI/tổng hợp theo chính sách.
- Không tạo playlist, clip mới hoặc video ID giả dạng thật; receipt có URL/ID trống và kế hoạch UTC. Đây không phải lịch Studio. Ý tưởng/retention/thumbnail không có endpoint live ở CP01.
- `research_cache_key` là mã nhận diện theo query/kênh-ngách/ngôn ngữ, chưa phải cache persist. Tái sử dụng file nguồn đã lưu có ngày, không gọi lại model cho QA kỹ thuật.

### Trước khi bật live
1. Sử dụng OAuth desktop với [PKCE và browser chính](https://developers.google.com/identity/protocols/oauth2/native-app). Token ở kho bí mật cục bộ riêng từng profile, không đưa vào file config public. Đối chiếu `channels.list(mine=true)` với ID đã lưu; đặt quyền đọc và upload riêng. Số liệu thường cần [youtube.readonly và yt-analytics.readonly](https://developers.google.com/youtube/analytics/reference/reports/query); chỉ xin quyền doanh thu khi được duyệt. Không có token trong fixture.
2. [Quota mặc định hiện hành](https://developers.google.com/youtube/data/determine_quota_cost): 100 search.list/ngày, 100 videos.insert/ngày (hai nhóm riêng), 10.000 đơn vị/ngày cho các endpoint còn lại. Xác minh quota dự án thật trong Cloud Console; lỗi request vẫn có thể tính quota. Không xoay project để né quota.
3. [videos.insert](https://developers.google.com/youtube/data/reference/rest/v3/videos/insert): không mặc định riêng tư; chỉ upload sau khi xác nhận đúng kênh, video, chế độ hiển thị, lịch và consent. Đặt private rõ ràng cho upload dự định là private; đọc lại video ID và lịch. [Developer Policies](https://developers.google.com/youtube/terms/developer-policies): không scrape/endpoint không công bố, không trộn dữ liệu riêng giữa chủ sở hữu, thực hiện refresh/xóa và thu hồi OAuth đúng quy định.
4. [Reach reports](https://developers.google.com/youtube/reporting/v1/reports/channel_reports#reach-reports) cho thumbnail impressions/CTR nếu có; đối chiếu kỳ và dùng loại video như nhau. CTR trống không bằng 0. [YPP](https://support.google.com/youtube/answer/72851) và [expanded YPP](https://support.google.com/youtube/answer/13429240): tra Studio > Earn trước quyết định, vượt ngưỡng số không tự động đủ điều kiện.

Cắt từ master cục bộ: `python youtube_growth/growth.py cut-short master.mp4 short.mp4 --start 12 --duration 48`. Xuất 720×1280 đệm viền (không tự theo dõi khuôn mặt), giữ âm thanh; biên tập phụ đề, crop nghệ thuật và xem lại nội dung trước khi giao.
