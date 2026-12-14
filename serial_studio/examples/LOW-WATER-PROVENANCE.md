# A Lamp for Low Water

Pilot kinh dị siêu nhiên 2D gồm hai tập nối tiếp, tổng thời lượng kế hoạch 3 phút 27 giây. Hồ sơ nhân vật, chương truyện, storyboard, lời thoại và thiết kế hình ảnh nằm trong [hồ sơ dự án](a-lamp-for-low-water.json). Thoại tiếng Anh để dùng cùng hai giọng Flite đã có sẵn.

## Truyện ngắn gốc

By the time Iris came home to lock the lighthouse, the sea had left the first two steps uncovered. Her mother used to count them from the kitchen window. Rowan met her where the third step should have been, carrying a key he had kept through three winters. They heard a bell below the water. The town had cut that bell down the night her mother went missing.

In the watch room the radio woke and asked for a light. The night ferry had lost the buoys. Rowan gave Iris a note he had found in her mother's storm coat. The old channel lay west of the tower, around the rocks. At low water, her mother had written, set your lamp on the bottom stair. Wait for the turn. Iris pulled the coat off its hook. On the way down the tower Rowan handed her the lamp.

A third bell rang. At the bottom of the stair, Iris knelt to keep the wind off the light. There was time for one wave, Rowan said. Across the water the ferry's red running light seemed to hang in one place. Then it moved sideways. By dawn the two of them were back in front of the tower. Iris put the key in the coat pocket and asked Rowan to help fix the broken step.

## Nguồn và quyền sử dụng

| Tài nguyên | Nguồn, giấy phép và phạm vi dùng |
|---|---|
| Truyện, thoại, danh tính hư cấu, bảng màu và thiết kế bối cảnh | Tạo cho pilot này. Các quyền có thể từ bỏ đối với nội dung gốc này được từ bỏ theo CC0-1.0. [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Khuôn mặt và bối cảnh vector, chuông và âm nền tổng hợp | Dựng cục bộ từ tham số dự án và mã renderer. Hình ảnh và hiệu ứng âm thanh đều tạo từ các tham số trong dự án. |
| Giọng Iris và Rowan | Preset tổng hợp tích hợp CMU Flite `slt` và `rms`, gọi qua FFmpeg. Giấy phép BSD-like của Flite cho phép dùng thương mại. Thông báo có trong từng định nghĩa giọng. Pilot dùng preset có sẵn và chỉ xuất phần thoại đã tổng hợp. [Flite 2.2](https://github.com/festvox/flite/blob/v2.2/COPYING) · [slt](https://github.com/festvox/flite/blob/v2.2/lang/cmu_us_slt/cmu_us_slt.c) · [rms](https://github.com/festvox/flite/blob/v2.2/lang/cmu_us_rms/cmu_us_rms.c) |
| Phông chữ tiêu đề | DejaVu Sans có sẵn trên máy theo giấy phép Bitstream Vera, với phần thay đổi DejaVu thuộc phạm vi công cộng. Xuất chữ đã raster hóa vào video. [Giấy phép DejaVu](https://dejavu-fonts.github.io/License.html) |
| Công cụ mã hóa | Dùng FFmpeg/FFprobe có sẵn. Bản thử 7.1.5 được biên dịch với GPL. Gói bàn giao dùng binary FFmpeg và các tệp font có sẵn trên hệ thống. [Giấy phép FFmpeg](https://ffmpeg.org/legal.html) |

Mô tả phim có thể ghi công bằng câu “Synthetic dialogue generated offline using CMU Flite voice presets slt and rms.”
