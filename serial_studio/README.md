# Serial Studio

Serial Studio chuyển storyboard theo chương thành các cảnh có thể render và ghép thành MP4 theo tập. Dùng hai skill cục bộ [novel-to-series](skills/novel-to-series/SKILL.md) và [scene-production](skills/scene-production/SKILL.md) để chuyển truyện hoặc tiểu thuyết thành chapter beats, thiết kế nhịp nhiều tập và duyệt dàn cảnh. Lệnh `plan` kiểm và biên dịch JSON đã biên tập, không tự suy diễn truyện từ văn bản thô. Chỉ chuyển thể tác phẩm có quyền chuyển thể.

## Chạy mẫu đã kèm

Cần Linux, Python 3.11+, Pillow 10.1+, FFmpeg và FFprobe. Bản FFmpeg cho CPU cần `libx264`, AAC và filter `flite`. Cài các phụ thuộc từ bộ công cụ nội bộ đã duyệt. Pipeline dùng các gói đã có và không tải model.

```sh
project=serial_studio/examples/a-lamp-for-low-water.json
python3 -m serial_studio plan "$project" --purpose pilot --output renders/low-water-plan.json
python3 -m serial_studio render "$project" --purpose smoke --output-dir renders/low-water-smoke --jobs 2
python3 -m serial_studio render "$project" --purpose pilot --output-dir renders/low-water --jobs 2
```

Bản smoke chọn prefix nguyên cảnh trong 30–60 giây. Pilot dài 180–300 giây cộng dồn. Chế độ mặc định `production` yêu cầu 600–3.600 giây **mỗi tập**. `episodes/<id>/master.mp4` là bản từng tập. Khi có nhiều tập, `master.mp4` ở thư mục xuất là bản liền mạch. Mỗi bản có SRT và track phụ đề trong MP4 khi có thoại. `plan.json`, `checkpoint.json` và `qa.json` ghi timeline, trạng thái từng cảnh và bằng chứng codec, decode, âm lượng và tài nguyên.

## Lược đồ và continuity

- `schema_version: 1`, `id`, `title`, `language`, `genre` (`horror`, `romance`, `period`, `drama`) và `visual_style` (`2d`, `3d`, `live-action`). Các nhãn thể loại lưu trong plan để đạo diễn áp dụng vào hành động, nhịp và lựa chọn hình ảnh.
- `library` là object hoặc đường dẫn JSON tương đối trong thư mục dự án. Ba nhóm `characters`, `locations`, `motions` có ID ổn định. Nhân vật có mô tả khuôn mặt, giọng, tủ đồ và trang phục mặc định. Trường tạo hình CPU và bảng màu có ví dụ trong pilot.
- `initial_state` ghi những sự kiện cần theo dõi. Mỗi tập có danh sách `chapters`, mỗi chương có `beats`. Mỗi beat có ID duy nhất toàn mùa, thời lượng nguyên giây, `location`, `cast`, `motion`, `camera`, `lighting`, `action`, và `dialogue` gồm người nói, mốc bắt đầu tương đối và câu thoại. `continuity_requires` kiểm trạng thái trước cảnh, `continuity_updates` cập nhật trạng thái sau cảnh. Đổi trang phục phải có ID và lý do. Trạng thái cuối tập được truyền vào tập tiếp theo.
- Cùng một thư viện nên dùng chung cho toàn mùa. Chạy một manifest chứa các tập theo thứ tự để kiểm tra continuity qua ranh giới tập. Với tuyến thoại có model, giữ `voice_bible.lock.json` theo [Voice Director](../voice_director/README.md). Lưu đường dẫn nguồn, giấy phép và hash của tài sản đã duyệt.

## Backend

| Backend | Đầu vào và kết quả | Điều kiện |
|---|---|---|
| `cpu` | Animatic 2D, nhận dạng và tủ đồ theo ID, chuyển động procedural, framing, bảng sáng, biểu cảm và miệng dựa trên biên độ thoại; Flite tiếng Anh | Dùng toàn bộ dữ liệu offline. QA chất lượng giọng và hình thủ công trước khi phát hành |
| `comfy` | Sinh ảnh **bối cảnh** qua ComfyUI trên loopback, tái sử dụng theo set. Các nhân vật, trang phục, giọng và chuyển động vẫn thuộc renderer CPU | Cần ComfyUI nội bộ và một checkpoint đã kiểm; benchmark chất lượng sinh hình thực hiện trên máy có model |
| `clip` | Ghép clip MP4 do Blender hoặc pipeline GPU cục bộ xuất, áp timeline, chuẩn hóa kích cỡ, FPS, âm thanh và MP4 | Mỗi beat cần clip có quyền và đúng thời lượng. Khuôn mặt, chuyển động 3D/người thật giả lập và khẩu hình nằm trong clip nguồn |

Beat dùng clip cục bộ khai báo `external_clip: {"path":"clips/shot-01.mp4","sha256":"<64 hex>","license":"<giấy phép>","source":"<bằng chứng quyền>","commercial_use":true}`. Clip có thoại cần có luồng âm thanh. Chốt `dialogue[].duration_s` khi đưa thoại đã thu vào storyboard để SRT bám cue nguồn; nếu bỏ trống backend clip ước tính thời lượng. Cho thoại tiếng Việt hoặc đa ngữ, dùng đầu ra Voice Director để ghép vào clip, đồng bộ theo `timing.json` và `lipsync.json`. Continuity của clip nhập được duyệt bằng reference và người xem. Trường quyền trong manifest ghi lại quyết định đã kiểm và không tự cấp quyền.

Để dùng ComfyUI, khai báo `checkpoint_path`, `checkpoint_sha256`, `model_license`, `model_source`, `commercial_use: true` và `deployment` trong tệp cấu hình JSON. Có thể đặt thêm `port` (8188), `width`, `height`, `steps`, `cfg`, `timeout_s` và `seed`. Dùng đường dẫn checkpoint đã kiểm, cùng file mà ComfyUI nạp. Chạy máy chủ loopback, tắt partner/custom nodes và chặn egress. Dùng `--backend comfy --comfy-config CONFIG.json`. Đổi `deployment` khi nâng cấp server/runtime để cache biết phiên bản mới. Không ghi tên model giả định vào cấu hình mẫu.

## Cache, khôi phục và Actions

`--jobs` giới hạn số cảnh chạy song song. Bắt đầu với một tác vụ cho GPU hoặc máy hạn chế RAM. `--cache-dir` cho phép nhiều lần chạy tái sử dụng cảnh và backdrop. Mã renderer, dữ liệu cảnh, thư viện, kích cỡ, FPS, công cụ và hash asset tham gia khóa cache. Mỗi cảnh ghi tệp tạm, kiểm định rồi công bố atomically. Khi gián đoạn, chạy lại cùng lệnh. Cảnh đã công bố và khớp hash được dùng lại, cảnh chưa hoàn tất được render lại. Dùng thư mục xuất riêng cho mỗi cấu hình để kết quả chạy trước dễ đối chiếu.

Workflow [Serial Studio offline QA](../.github/workflows/serial-studio.yml) chạy thủ công trên runner Linux tự quản có nhãn `serial-studio-offline`. Chọn project đã có trong repo, backend CPU hoặc clip, và smoke, pilot hoặc production. Runner cần Python, Pillow, FFmpeg và FFprobe đã cài. QA in vào log, MP4 lưu trên runner. Workflow không có trigger push/PR hoặc bước upload artifact.

Xem [kiểm kê quyền](LICENSES.md), [nguồn gốc phim mẫu](examples/LOW-WATER-PROVENANCE.md) và [báo cáo QA](QA.md).
