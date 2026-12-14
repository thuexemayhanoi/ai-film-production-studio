# CP09b · Teaser 15 s "Giao long sông Hồng" — bản cắt v2 + đường render nhanh

Dẫn xuất từ ý đồ API đã lưu của CP08 (`derive.py`, **0 lượt gọi API**), như CP09, với hai thay đổi:

1. **Coda 3,0 s, tên phim viết trong 1,2 s** (`title_write_s`), dấu son ở 1,6 s → tên + dấu giữ trọn ~1,3 s.
   CP09 (v1) để coda 2,5 s và tốc độ viết mặc định 1,8 s nên tên chỉ đủ ở khung cuối.
2. **`render.cache_atmos`** (runtime/cache.js): sương, sương mặt nước và màn sương nối cảnh được nướng ở mốc
   0,5 s (½ độ phân giải) rồi trộn tuyến tính chính xác trên GPU; lớp linh thú chỉ vẽ trong cửa sổ xuất hiện.
   Đo local so với đường chính xác: PSNR 49–53 dB (không phân biệt bằng mắt), nhanh ×2,6–3,2 mỗi khung.

Tạo lại: `python3 studio/presets/ink-wash/scripts/derive.py runs/CP08-ink-preset-giao-long runs/CP09b-ink-teaser15-fast runs/CP09b-ink-teaser15-fast/cut.json`
