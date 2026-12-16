# VS02 · Tuyến đi trọn vẹn STUDIO-01

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| Clip tầm mắt cổng làng → đường gạch → giếng → cổng sân → sân → cửa → trong nhà (480 khung, 20 s) | PASS: 480/480 khung, 48 s trên 4 vCPU (3 jobs, 0,085 s/khung) | `evidence/contact_vs02.jpg`, `frames/render_log.json` (mp4 không đưa vào Git) |
| Q03 cửa đóng chặn người | PASS (y dừng 17,79 trước cửa 18,0) | `evidence/viewer_walk_test.json` |
| Q03 nhấc then + mở cửa | PASS (85°, latched=false) | như trên |
| Q03 đi qua ngưỡng | PASS (y 19,19, z = nền nhà 0,15) | `evidence/viewer_inside.jpg` |
| Q02 dừng ở tường/cánh cửa | PASS | như trên |
| Lưu cảnh → làm rối → mở lại khớp tuyệt đối | PASS | `evidence/scene_sample.json` |
| Tệp cảnh sai set / cửa cài then mà mở bị từ chối, trạng thái giữ nguyên | PASS | `viewer_walk_test.json` |
| Bản đồ va chạm có ID (39 khối, 21 vật) | PASS | `evidence/collision_map.{png,svg,json}` |

Chạy lại:
```bash
node studio/virtual/render/render.mjs shot studio/virtual/tests/shots/VS02_route_gate_to_house.json --out runs/VS02-route/frames --video ../VS02_route_gate_to_house.mp4 --jobs 3
node studio/virtual/tests/viewer_walk_test.mjs   # 7 kiểm tra, thoát mã 0 khi tất cả PASS
```
