# CP09 · Teaser 15 s "Giao long sông Hồng" (preset ink-wash@1)

Bản cắt 15 s dựng lại từ **ý đồ API đã lưu của CP08** (`runs/CP08-ink-preset-giao-long/out/intent.json`) — **0 lượt gọi API**.

- `cut.json`: thời lượng từng beat (sương 3,75 s · sóng ngược 3,0 s · giao long 5,75 s · coda 2,5 s), linh thú đi 62 % làn
  (giữ tốc độ ~ bản 38 s để chuyển động tự nhiên), lời dẫn vào sớm 0,7 s, tên phim + dấu son trong coda ngắn.
- Tạo lại manifest: `python3 studio/presets/ink-wash/scripts/derive.py runs/CP08-ink-preset-giao-long runs/CP09-ink-teaser15-giao-long runs/CP09-ink-teaser15-giao-long/cut.json`
- `out/manifest.json` mang `_meta.source = "derived"` → `director.py` báo `cached`, không bao giờ gọi API.
- Render: workflow `ink-preset.yml` (8 runner song song). Kết quả + QA trong `deliver/` và Artifacts.
