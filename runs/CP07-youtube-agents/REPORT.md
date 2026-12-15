# CP07 · YouTube Agent System · Báo cáo kiểm thử (2026-12-15)

Máy thử: 2 vCPU, không GPU, Python 3.13, FFmpeg 6.1.1. Chi phí API: 0 USD. Không đăng video nào lên kênh thật.

## 1. Kiểm 7 repo GitHub

Mỗi repo đều được clone ở SHA ghim, sau đó đọc README, LICENSE, phụ thuộc và mã, rồi quét tĩnh các mẫu `eval/exec/shell=True/curl|sh/telemetry/rm -rf` và host gọi ra ngoài. Không repo nào chứa mã độc. Cả 7 repo đều theo giấy phép MIT, nên dùng thương mại được.

| Repo @ SHA | Test gốc | Kết luận | Lý do |
|---|---|---|---|
| ksriramreddy/ultimate-youtube-skill @ e5f1bf8 | 20/20 PASS | **Cài** → `.claude/skills/ultimate-youtube` | Lõi Data API/Analytics/Reporting: upload chạy dry-run rồi mới `--confirm`, sao lưu và hoàn tác metadata, tracker quota, token đọc và token ghi tách riêng |
| social-media-skills/youtube-skill @ 0ea92bf | check_setup OK | **Cài** → `.claude/skills/youtube-skill` (bỏ `upload_parts.py`) | Kiểm gói upload, render thumbnail từ khung video. Font OFL-1.1, model YuNet MIT. Đường upload qua WoopSocial (dịch vụ bên thứ ba) bị chặn bằng tiêu đề chính sách |
| utillayer/youtube-agent-skill @ e0ac1e7 | 42/42 PASS | **Cài 6 skill đo**: yt-script, yt-package, yt-retention, yt-shorts, yt-chapters, yt-edit | Chỉ dùng thư viện chuẩn và chấm điểm bằng số đo. Không cài yt-seo, yt-audit, yt-plan, yt-comment, yt-research, yt-viral vì trùng workflows của ultimate |
| AgriciDaniel/claude-youtube @ 6b4b9d9 | (chỉ Markdown) | Tham khảo, không cài | NOTICE của ultimate ghi đã hợp nhất ý tưởng từ repo này; installer dạng curl\|bash ghi vào HOME |
| AgriciDaniel/youtube-scout @ 8edb2b6 | 62/62 PASS | Tham khảo, không cài | Trùng yt_competitors/yt_trends; replay hotspot cần yt-dlp, rủi ro với Điều khoản YouTube |
| adityaarsharma/youtube-marketing-skills @ ccf3985 | không có test | Tham khảo, không cài | Trùng analytics và ghi SEO; chạy server Express cổng 3000; `tokens.json` nằm cạnh mã nguồn nên dễ bị commit lộ |
| mateogasme/youtube-studio-mcp @ e464ef5 | chưa build | Tham khảo, không cài | Trùng chức năng ultimate (32 tool, có xoá video và bình luận); cần npm build và OAuth. Để dành nếu sau này cần MCP cho Claude Desktop |

Cài lại theo cách tái lập được: `python3 youtube_studio/vendor/vendor_skills.py --src <thư mục ngoài repo>`. Lệnh này chỉ chép allowlist, vá chính sách và ghi sha256 của 100 tệp vào `youtube_studio/vendor/VENDOR_MANIFEST.json`. Lệnh `--verify` kiểm lại toàn bộ hash.

Có 2 bản vá ghi trong manifest:
- `SKILL.md` của ultimate-youtube và youtube-skill: thêm khối "CHÍNH SÁCH DỰ ÁN" (channel guard, dry-run, không dùng dịch vụ trả phí, không tương tác giả).
- `youtube-skill/scripts/thumbnail.py`: chọn font qua biến `YT_THUMB_FONT`. Poppins thiếu 31 ký tự tiếng Việt (Ắ, Ơ, Ư, Ế, ộ…); Inter (OFL) có đủ. Đã kiểm bằng ảnh: "BẢY TIẾNG GÕ" hiển thị đủ dấu.

## 2. Kiểm thử

`python3 -m pytest -q youtube_studio/tests`: **18/18 PASS** trong 249 giây. Phạm vi kiểm:
- Cấu hình 9 kênh hợp lệ, `publish_enabled=false` mặc định; từ chối tệp kênh có trường bí mật.
- Channel guard chặn đăng thật trong các trường hợp: chưa bật publish, sai handle, token điều khiển kênh khác. Chỉ cho qua khi mọi điều kiện khớp.
- QA PASS trên video sạch (BT.709, −14 LUFS ±1, TP ≤ −1). FAIL với giấy phép NC/không rõ, kênh kinh dị khai made_for_kids, thiếu cảnh báo đầu phim, Short ngang, video trùng hash trong Matrix.
- Script: lời chào mở đầu → FAIL. Từ khoá phải bám nội dung, nên "giếng làng karaoke" bị loại.
- SEO: tiêu đề ≤ 100 ký tự, mô tả ≤ 5000 byte, tag ≤ 500 ký tự, danh mục 24 (không phải 1), từ khoá đứng trước câu cảnh báo, có dòng khai báo AI.
- Publish: dry-run tạo kế hoạch PRIVATE với quota 1 lượt upload; chạy `--live` không có token → BLOCKED.
- Lịch đăng theo múi giờ kênh (20:00/21:30 giờ Việt Nam).
- CSV Studio có tiêu đề tiếng Việt; ngưỡng YPP đổi đúng ngày 2027-02-01; Matrix upsert giữ cột người dùng tự thêm; hash vendored khớp.
- End-to-end trên dữ liệu mẫu, chạy lại thì lấy cache.

E2E `job-horror-001` (kênh bianmakinhdi, video mẫu 150 s 1280x720, tạo bằng `youtube_studio/tests/make_sample.py`):

| Lần | Thời gian | Kết quả |
|---|---|---|
| 1 | 107,6 s, RSS ≤ 592 MB | research PASS (autocomplete live), script PASS, qa PASS, seo WARN (tên chương cần biên tập), thumbnail PASS (3 phương án 1280x720 ≤ 147 KB), shorts PASS (3 Short 1080x1920), publish DRY_RUN, analytics PASS, growth PASS, monetization PASS |
| 2 (không đổi đầu vào) | 0,6 s | 9/9 stage lấy cache; publish luôn chạy lại theo thiết kế |

Bằng chứng nằm ở `evidence/`: e2e_run*.json, `job-horror-001/` (đầu ra từng agent, thumbnail, preview, publish_plan), E2E-SAMPLE-MATRIX.xlsx, doctor.json. Video mẫu không đưa vào Git; tạo lại bằng make_sample.py.

### Lỗi tìm ra khi chạy thật và đã sửa
1. Tag lấy cả gợi ý lạc đề ("giếng làng karaoke", tên phim truyền hình). Đã sửa: chỉ giữ cụm xuất hiện trong nội dung thật.
2. Câu cảnh báo kinh dị đứng đầu mô tả nên từ khoá rơi khỏi 150 ký tự đầu. Đã sửa: câu có từ khoá lên trước, cảnh báo đứng ngay sau.
3. Cache không mất hiệu lực khi đổi code. Đã sửa: khoá cache gồm hash mã agent và VENDOR_MANIFEST.
4. Shorts đọc sai khoá JSON (`spans`). Đã sửa.
5. Analytics coi cả kênh là kênh Shorts nên bỏ sót retention 19%. Đã sửa: xét theo thời lượng từng video.
6. Script ước lượng thời lượng theo tốc độ đọc trong khi đã có transcript. Đã sửa: dùng thời lượng nói đo được.

## 3. OAuth và quota (kiểm thật)
- OAuth: **BLOCKED** cho cả 9 kênh. Máy chưa có `client_secret.json` hay token nào (`doctor.json`), và 9 tệp kênh chưa có `channel_id`. Chủ kênh cần tự đăng nhập; Senior SEO Developer không tạo hoặc giữ bí mật thay chủ kênh.
- Quota theo trang chính thức (cập nhật 2026-12-03): 10.000 đơn vị/ngày; `videos.insert` và `search.list` mỗi loại có bucket riêng 100 lượt/ngày; quota reset lúc 00:00 giờ Thái Bình Dương. Project chưa audit chỉ upload được video PRIVATE. Chưa đo được quota thực tế của project vì chưa có project/token.
- YPP: hiện tại 500 sub + 3 video/90 ngày + 3.000 giờ hoặc 3 triệu lượt xem Shorts (quỹ fan); 1.000 sub + 4.000 giờ hoặc 10 triệu lượt xem Shorts (quảng cáo). Từ 2027-02-01, kênh mới cần 8.000 giờ hoặc 20 triệu lượt xem Shorts.

## 4. Giới hạn đã biết
- hookscore và điểm hook của shorts.py dùng từ điển tiếng Anh. Với tiếng Việt, chỉ tin phần OPEN/CLOSE và luật riêng của Script Agent.
- Research không có `YOUTUBE_API_KEY` thì không có danh sách đối thủ và top video (BLOCKED, ghi rõ trong research.json).
- Agent không viết sáng tạo tiêu đề hay mô tả; đó là việc của người viết hoặc Claude. Agent chỉ ghép mẫu, neo từ khoá và kiểm luật.
- GitHub Actions của tài khoản đang hết hạn mức (CP06), nên workflow test chỉ đặt `workflow_dispatch` và chưa chạy.
