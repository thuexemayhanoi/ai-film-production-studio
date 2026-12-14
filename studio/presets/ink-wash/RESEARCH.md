# Nghiên cứu nguồn · CP08 (2026-12-14)

Tôi kiểm tra từng repo ở commit thực tế (bản clone nông, đọc mã và chạy thử trên container 2 vCPU, không GPU).

## Lemo-Opuscar #21 Chinese Ink Wash (439b98af)
Đã tích hợp ở CP07. Những gì đáng lấy:
- **Bố cục:** giấy trống chiếm 60–80% khung.
- **Giấy:** nền dó ấm tạo bằng thủ tục, không dùng ảnh.
- **Mực:** năm sắc độ, gồm tiêu .96, nồng .82, trọng .60, đạm .34, thanh .16.
- **Sương:** sương là giấy trống. Chuyển cảnh bằng loang mực hoặc sương, không dùng hoà tan.
- **Chuyển động camera:** chậm, kiểu kéo cuộn tranh. Nhân vật bước theo nhịp 12 fps, camera chạy 24 fps.
- **Chữ đề:** viết ngay trên tranh, không đóng khung, kèm dấu son.

## Shanshui (b5357c0a, MIT)
- **Kiến trúc:** engine WebGL2 xếp các lớp tranh ("card") theo độ sâu z, camera 2.5D có `x, y, dolly, zoom`. Nét bút vẽ bằng Canvas2D, nướng một lần ("bake") rồi qua `inkify` để có viền ướt, hạt màu và vết loang.
  - Núi: `peaks`, `rock`.
  - Sương: `makeMist`, `makeWaterFog` là shader nhiều lớp, có lỗ, trôi theo t.
  - Nước: `makeLake` dựng mặt nước phối cảnh; `reflect` tạo bóng phản chiếu gợn sóng.
  - Hậu kỳ: grade, cộng vân giấy và dither.
- **Xuất MP4:** tác giả dùng `tools/render.mjs` với puppeteer, Chrome GPU (`--use-angle=d3d11`), đọc YUV420 thẳng trên GPU rồi stream vào ffmpeg.
  - Studio không dùng nguyên cách này, vì runner không có GPU và cờ d3d11 chỉ chạy trên Windows.
  - Thay vào đó, preset chạy chính engine đó dưới Chromium SwiftShader và chụp JPEG theo khung, giống CP05.
- **Chạy thử ba cảnh của tác giả trên CPU (SwiftShader):**

  | Cảnh | Dựng | Render |
  |---|---|---|
  | s03 | 10,6 s | 4,4 s/khung |
  | s07 | 1,5 s | 5,6 s/khung |
  | s02 | 2,9 s | 2,1 s/khung |

  Chất lượng tranh vượt xa engine CP07. Cảnh sông Hồng của preset nhẹ hơn, khoảng 2,5–3 s/khung, nên khi chia 8 shard thì một clip 38 s mất khoảng 6–8 phút cho mỗi shard.
- **Kết luận:** chép nguyên `src/engine` và `src/lib` (MIT); cảnh sông Hồng, đê, giao long và timeline viết mới.

## World Model (592be724, MIT)
- **Cách mô phỏng rồng:** đầu rồng đi theo đường Lissajous. Thân gồm 48 đốt, mỗi đốt giữ khoảng cách 17 px với đốt trước (ràng buộc khoảng cách kiểu follow-the-leader). Thân vẽ từ đuôi lên đầu với bán kính tăng dần, có vây lưng và râu. Toàn bộ là Canvas2D, có trạng thái giữa các khung.
- **Áp dụng cho giao long:**
  - Bài toán: render chia shard cần mỗi khung tính được độc lập theo t.
  - Cách làm: mỗi khung mô phỏng lại từ t₀ − 2,5 s với bước cố định 1/96 s. Giá trị nhỏ nhất là 56 đốt × ~1.000 bước, khoảng vài ms.
  - Kết quả: thân uốn lượn tự nhiên vì nó đi theo vết của đầu, và các shard cho kết quả giống hệt nhau.
- **Thiết kế riêng:**
  - Không lộ đầu hay toàn thân. Thân chỉ là bóng mực loãng, mờ dần theo độ sâu.
  - Một dải vảy hình lưỡi liềm nổi lên ở đoạn 18–48% thân, độ nổi lượn theo thời gian.
  - Có vệt sóng chữ V và vòng gợn trên lưng.
  - Thân nhỏ dần theo phối cảnh khi bơi về phía chân trời.

## Hand-Drawn Storybook Animation Skill (15759be4)
- Repo **không có tệp LICENSE**, nên chỉ đọc SKILL.md và xem demo (Nữ Oa vá trời) để tham khảo, không chép gì.
- Bài học áp dụng:
  - Kể theo các trang tranh nối nhau bằng màn sương hoặc loang mực.
  - Chữ kể nằm ở vùng giấy trống.
  - Mỗi cảnh chỉ một hành động.
- Preset hiện thực hoá bằng màn sương `veil`, dày lên quanh ranh giới beat, và lời dẫn đặt ở vùng trời trống.

## Mesh2Motion (342da149, MIT + CC0)
- **Ứng dụng:** web (Three.js), nhận mesh 3D, gắn rig mẫu (người, thú bốn chân, chim, rắn…), cân trọng số da rồi xuất GLB có animation. Rig và animation dùng CC0; mã dùng MIT.
- **Đánh giá:**
  - Phù hợp cho các tập linh thú 3D sau này, ví dụ dựng mô hình rồng hoặc rùa thần rồi gắn rig có sẵn.
  - Cần thêm bước render 3D (Blender Cycles CPU như CP06, hoặc Three.js trong cùng harness Chromium) rồi đổ qua shader inkify để giữ chất thủy mặc.
  - Pilot 2D hiện tại chưa cần, nên chưa tích hợp.
