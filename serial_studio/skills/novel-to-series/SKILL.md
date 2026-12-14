---
name: novel-to-series
description: Chuyển truyện, tiểu thuyết hoặc đề cương đã có quyền sử dụng thành kế hoạch phim dài tập, khóa lựa chọn nhân vật và giọng, lên storyboard theo nhịp, kiểm chất lượng hình tiếng, rồi giao MP4 bằng Serial Studio cục bộ.
license: MIT
metadata:
  upstream: xixihhhh/ai-short-drama-skill
  upstream-revision: 9fb1c7c54aed3a2c4b681fe91b921e00140e6966
---

# Chuyển truyện thành phim dài tập

Trong repo này, bật thủ công skill cho từng dự án cần chuyển thể. Dùng lược đồ và lệnh trong [tài liệu Serial Studio](../../README.md). Dùng skill [sản xuất cảnh](../scene-production/SKILL.md) khi cần thiết kế ánh sáng, chỉ đạo diễn xuất hoặc kiểm điểm cắt.

## Chuyển thể và giữ mạch nhiều tập

1. Xác minh quyền chuyển thể của bản truyện và ghi bản nguồn, phạm vi chương cùng mục tiêu phát hành. Chốt câu hỏi xuyên mùa, nhân vật trung tâm và thay đổi cuối mùa. Mỗi tập có mục tiêu riêng và một kết quả có thể nhìn hoặc nghe thấy.
2. Đọc theo chương hoặc khoảng cảnh. Sau mỗi khoảng, ghi các sự kiện bất biến, sự kiện có thời hạn, nhân vật đang biết gì, điểm tiết lộ, mâu thuẫn còn mở và vị trí đọc tiếp. Khi sang tập mới, dùng bản tóm tắt trạng thái đã duyệt của tập trước và trích đoạn liên quan.
3. Chuyển mỗi tình tiết thành hành vi quay được. Mở tập bằng hành động tạo câu hỏi, rồi cho khán giả thấy mục tiêu, trở ngại, quyết định của nhân vật và hậu quả. Gieo dấu hiệu trước bước ngoặt. Dành chỗ cho nhịp lắng, chuyển cảm xúc và kết quả ngay cả khi tập kết thúc bỏ ngỏ.
4. Kiểm bằng người xem chưa đọc bản gốc. Yêu cầu họ kể lại mục tiêu, trở ngại, quyết định và kết quả bằng chứng cứ có thật trong kịch bản. Sửa cảnh thiếu nguyên nhân hoặc bước ngoặt thiếu dấu hiệu trước khi khóa kế hoạch.

## Khóa nhân vật, đạo cụ, giọng và bối cảnh

- Gắn ID ổn định cho nhân vật, trang phục, đạo cụ, bối cảnh và chuyển động tái sử dụng. Lưu nguồn, quyền thương mại, phiên bản và SHA-256 cho tài nguyên nhập. Với chất liệu tự sản xuất, ghi tác giả và nguồn gốc.
- Với mỗi nhân vật, khóa đặc điểm nhìn thấy được và giọng đã được cấp quyền. Ghi tỷ lệ, dấu hiệu nhận diện, trang phục được phép, cách thể hiện cảm xúc và mốc đổi trạng thái có nguyên nhân. Nếu chọn Voice Director, dùng lại `voice_bible.lock.json` đã duyệt của loạt phim theo [hướng dẫn của Voice Director](../../../voice_director/README.md).
- Mỗi chiều kiểm soát dùng một tham chiếu chính đã duyệt. Ví dụ, ảnh quay vòng điều khiển diện mạo, sơ đồ sàn điều khiển vị trí, đường chuyển động điều khiển động tác, và bản thu đã duyệt điều khiển giọng. Ghi các thuộc tính cần tránh mang sang cảnh như ánh sáng hoặc trang phục ngoài bối cảnh.
- Ghi trạng thái đầu và cuối mỗi cảnh cho trang phục, vị trí, đạo cụ, thời điểm, quan hệ và thông tin nhân vật đang nắm. Duyệt sai khác ở ranh giới cảnh và giữa hai tập. Mọi thay đổi có chủ ý cần một sự kiện giải thích trong truyện.

## Storyboard và kế hoạch đã duyệt

1. Chốt địa hình, cửa ra vào, các điểm mốc, hướng nhìn, trục hành động và đường đi trước khi đặt máy. Dùng thử khung đầu, khung cuối và khung tiếp xúc cho cảnh có động tác khó.
2. Tách khối hành động được dựng liên tục và các nhịp dựng nằm trong khối. Mỗi cú máy ghi lý do kể chuyện, vị trí đầu/cuối của chủ thể, máy và chuyển động chính. Giữ một hướng chuyển, mốc tiếp nối và khoảng đệm nếu điểm cắt còn cần chỉnh.
3. Thể hiện cảm xúc qua ánh nhìn, cử chỉ, nhịp dừng và sự thay đổi phản ứng. Ghi người đang nói, nhân vật thấy được miệng, phản ứng của người nghe, khoảng ngắt và nguồn âm. Kiểm khi tắt tiếng để phát hiện hành động hoặc bố cục khó đọc.
4. Lập manifest dự án từ các cảnh đã duyệt. Đưa nhân vật, trang phục, bối cảnh và chuyển động vào `library`. Chuyển các chương thành `episodes[].chapters[]` với tóm tắt và các `beats` theo thứ tự. Với mỗi beat, khai báo ID diễn viên, bối cảnh, chuyển động, camera, ánh sáng, thời lượng và cue lời thoại có người nói.
5. Đưa trạng thái canon ban đầu vào `initial_state`. Với mỗi thay đổi cần theo dõi, dùng `continuity_requires` và `continuity_updates` để thể hiện điều kiện và kết quả. Ghi ID trang phục mới cùng lý do vào `wardrobe_changes`.
6. Chạy từ thư mục gốc repo. Chọn `smoke` cho phép thử ngắn và `pilot` cho mẫu 3–5 phút. Sau khi nghiệm thu mẫu, dùng `production` cho kế hoạch gồm các tập 10–60 phút.

```bash
python3 -m serial_studio plan PROJECT.json --purpose pilot --output PLAN.json
python3 -m serial_studio render PROJECT.json --purpose pilot --output-dir DIR --jobs 2
```

## Nghiệm thu hình, tiếng và file giao

| Hạng mục | Kiểm bằng bằng chứng trực tiếp |
|---|---|
| Câu chuyện | Người chưa đọc truyện hiểu mục tiêu, lựa chọn và kết quả. Cắt thử những cảnh khiến khán giả mất trục thời gian hoặc không hiểu quyết định. |
| Nhận diện và phong cách | So khung đầu, giữa, cuối với bản khóa của nhân vật, tóc, trang phục, đạo cụ, bối cảnh và bảng phong cách. Xác nhận có đủ diễn viên và vật thể cần thiết. |
| Chuyển động và liền mạch | Xem phát chậm ở mốc tiếp xúc. Kiểm thứ tự tiếp cận, chạm, tác lực, phản ứng và ổn định. So hướng nhìn, hướng di chuyển, tầm với và vị trí vật thể qua điểm nối. |
| Audio và khẩu hình | Nghe trọn lời thoại. Kiểm giọng đúng người, âm lượng dễ nghe, môi người nói khớp cue và người nghe phản ứng phù hợp. Với bản dựng từ ảnh tĩnh, ghi khẩu hình là chưa đánh giá được trên hình. |
| File giao | Phát và giải mã MP4, dùng ffprobe kiểm thời lượng, luồng hình tiếng, kích thước, tốc độ khung và codec. Kiểm SRT UTF-8, thời gian cue trong giới hạn phim và tên tệp khớp tập. |

Với lỗi nghiêm trọng, khóa duyệt cảnh và các cảnh dẫn xuất dùng trạng thái của nó. So các take đạt yêu cầu cốt lõi trước khi chọn, ưu tiên sửa đơn vị nhỏ nhất có lỗi. Ghi ID cảnh, vị trí thời gian, hình hoặc âm chứng minh, bản tham chiếu và kết quả kiểm lại. Khi giao, kèm MP4, phụ đề, kết quả kiểm và hash. Đánh dấu phần chất lượng cần có người xem hoặc cần runtime khác trong hồ sơ nghiệm thu.

## Nguồn chuyển thể

Tóm lược và điều chỉnh từ các skill `dramake-novel-adapt`, `dramake-character-bible`, `dramake-storyboard`, `dramake-anti-slop-review` và `dramake-delivery-qa` ở bản Dramake v1.0.0 đã ghim. Giấy phép MIT của phần được chuyển thể đi kèm. [Mã nguồn Dramake](https://github.com/xixihhhh/ai-short-drama-skill/tree/9fb1c7c54aed3a2c4b681fe91b921e00140e6966/skills) · [LICENSE](LICENSE)
