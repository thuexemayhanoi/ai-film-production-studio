# CP07 · Pilot thủy mặc "Giao long sông Hồng" (30–45 s)

Đề bài gửi cho mô hình đúng như dưới đây. Đổi bất kỳ chữ nào trong tệp này sẽ làm `director.py` gọi API lại (cache theo hash).

## Đề bài
Phim ngắn 30–45 giây, phong cách thủy mặc (tranh mực nước) Việt Nam, dựng hoàn toàn bằng code: mực đen năm sắc độ trên giấy dó, nhiều khoảng giấy trống, chỉ một màu son (con dấu).
Câu chuyện nguyên bản, không chép truyện, phim hay tranh có sẵn: người ven sông Hồng kể rằng khi nước chảy ngược là giao long đi qua.

Nhịp kể: bí ẩn, chậm, màu trầm. Ba nhịp hình bắt buộc theo thứ tự:
1. Bờ sông Hồng mù sương: đê đất, lũy tre, bãi lau, dãy núi xa tan vào sương.
2. Mặt nước gợn ngược dòng: sóng song song và vòng gợn trôi ngược chiều nước, một chiếc lá bèo trôi ngược.
3. Bóng giao long lướt qua chân đê: một bóng mực nhạt dài, uốn lượn dưới nước, chỉ thấy lưng và vệt nước, không thấy rõ đầu.
Kết: trở lại khung bờ sông, mặt nước lặng, con dấu son.

Âm thanh: tiếng nước vỗ, nước nhỏ giọt, gió lau; đàn kiểu đàn bầu/cổ cầm thưa nốt, ngũ cung; một tiếng trống trầm khi bóng rồng qua; im lặng gần như tuyệt đối trước khoảnh khắc đó.
Lời dẫn: đúng MỘT câu tiếng Việt, giọng trầm, 14–26 chữ, như lời kể dân gian, không giải thích hình.

Kỹ thuật: 1920×1080, 16:9, 24 fps. Phụ đề là dòng chữ đề trên giấy (题跋), nghiêng, màu mực, ô son nhỏ ở đầu dòng.

## Vốn hình engine có sẵn (shot.kind)
- `mist_bank`: bờ sông mù sương (núi xa, đê, tre, lau, mặt nước trống).
- `upstream_ripples`: cận mặt nước, sóng song song + vòng gợn + lá bèo trôi ngược.
- `dragon_dyke`: chân đê thấp, bóng giao long lướt dưới nước với vệt sóng chữ V.
- `coda`: khung bờ sông lặp lại, nước lặng, tên phim viết lên giấy và con dấu son.
