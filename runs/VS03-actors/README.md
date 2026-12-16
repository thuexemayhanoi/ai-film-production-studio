# VS03 · Diễn viên MAI trong STUDIO-01 (cảnh A04)

MAI bước tới cửa, nhấc then bằng tay trái, đẩy cửa mở 85°, xách đèn dầu tay phải qua ngưỡng, đặt đèn lên bàn rồi quay đầu nhìn ghế. Cả cảnh là một cú máy liền 15 s (360 khung, CAM_FOLLOW).

| Kiểm tra (`tests/actor_qa.mjs`) | Kết quả | Ngưỡng |
|---|---|---|
| Q09 trượt chân (bàn chân trụ, đo bằng FK thật) | PASS 0,00 cm | ≤ 2 cm |
| Tay chạm then / cửa / quai đèn (FK so với đích) | PASS tối đa 0,70 cm | ≤ 1 cm |
| Đặt đèn đúng anchor `TABLE_01.top_lamp` | PASS 0,00 cm | ≤ 1 cm |
| Đèn đổi chủ (tay → bàn) không giật | PASS 0,00 cm | ≤ 1 cm |
| Thân không xuyên vật (bán kính 0,16 m) | PASS khoảng hở tối thiểu 0,199 m (bàn) | ≥ 0 |
| Cửa trạng thái cuối | PASS 85°, đã nhấc then | khớp lần diễn |
| Về đúng mốc `TABLE_01.stand` | PASS 0,00 m | ≤ 5 cm |
| Lỗi trang / gọi mạng ngoài | PASS 0 | 0 |

Render: 360/360 khung 960×540 trong 40,4 s (3 job, 0,099 s/khung wall, RSS node 164 MB), 84.230 tam giác. Bằng chứng: `evidence/contact_vs03.jpg` (8 khung), `evidence/closeups_vs03.jpg` (tay nhấc then, tay đặt đèn, mặt), `evidence/actor_qa.json`, `evidence/render_log.json`. Video mp4 nằm ngoài Git (sha256 ở `evidence/SHA256SUMS`).

## Lỗi QA bắt được và đã sửa
1. Tay không với tới then: lệch 28,7 cm. Nguyên nhân: điểm đứng `DOOR_01.outside` cách cửa 0,75 m. Đã thêm anchor `DOOR_01.reach` và thêm bước tới cửa vào A04.
2. Thân xuyên cột 1,3 cm. Nguyên nhân: `TABLE_01.stand` cũ nằm cách cột `HOUSE_01/col_1.35_19.6` chỉ 0,12 m. Đã dời mốc này và tăng set lên 1.0.1 (`changelog` trong set.json).
3. `world.anchor()` trả Vector3 three nhưng hợp đồng ghi là mảng dữ liệu. Đã chuyển đổi trong actors.js và QA.
4. Camera đi xuyên cột hiên. Đã dựng lại quỹ đạo, cột lệch ≥ 65° khỏi trục nhìn.
5. Mặt: bản nháp ghép nhiều khối cầu lồi trông thô. Đã viết lại thành một bề mặt liền (cầu biến dạng theo hàm hình dạng). Tóc và khăn là vỏ chìm dưới chân tóc nên mép trơn. Đã lật lông mày cho nét hiền, khép môi khi nghỉ.

## Giới hạn thật
- Nhân vật được dựng thủ tục và cách điệu, không phải người tả thực. Hợp cận và trung cảnh trong ánh đèn dầu, chưa đạt cận cảnh kiểu điện ảnh.
- Chưa có khẩu hình thật từ Voice Director: `say` đang dùng âm tiết giả lập. Cần `lipsync.json` ở VS04.
- Mẹ (khăn, đòn gánh) đã có hồ sơ và mã dựng nhưng chưa có lần diễn kiểm QA.

## Chạy lại
```bash
python3 studio/virtual/director/performance.py compile films/BAIDAU_A60/performances/A04.json -o films/BAIDAU_A60/performances/A04.compiled.json
node studio/virtual/tests/actor_qa.mjs studio/virtual/tests/shots/VS03_A04_threshold.json
node studio/virtual/render/render.mjs shot studio/virtual/tests/shots/VS03_A04_threshold.json --out runs/VS03-actors/frames --video ../VS03_A04_threshold.mp4 --jobs 3
node studio/virtual/render/render.mjs still studio/virtual/tests/shots/VS03_closeups.json --frames 50,285,345 --out runs/VS03-actors/closeups --width 1280 --height 720
```
