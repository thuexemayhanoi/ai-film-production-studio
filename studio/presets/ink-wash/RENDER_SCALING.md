# ink-wash@1 · Tăng tốc render cho phim dài 10–20 phút (CP09)

Đo thật, không ước đoán: `scripts/profile.mjs` (chi phí từng lớp, chụp khung, đọc YUV) trên container 4 vCPU
(SwiftShader, Chromium của Playwright 1.63) và timing từng shard trên GitHub Actions `ubuntu-latest` (4 vCPU).

## 1. Chi phí đường chính xác (CP09, đo local, ms/khung)

| t (giây) | cảnh | render | trong đó lớn nhất |
|---|---|---|---|
| 2 | sương bờ đê | 1.522 | mist 497 + 323, water-fog 341, lake 268 |
| 9 | giao long | 2.283 | **creature (Canvas2D) 596**, mist 562 + 479, water-fog 441 |
| 13 | màn sương kết | 2.845 | **veil 875**, creature 597, mist 507 + 375 |

Chụp màn hình JPEG thêm 600–900 ms/khung. Chữ (overlay) 0,3 ms. Đọc yuv420p trên GPU 30 ms.
→ Phần lớn thời gian là **shader thủ tục tính lại cho mọi pixel ở mọi khung** (sương, sương mặt nước, màn sương)
và **Canvas2D làm mờ thân rồng**. Các lớp ảnh tĩnh (trời, bờ xa, đê, tre) chỉ 80–120 ms mỗi lớp.

## 2. Đã làm và đo

| Kỹ thuật | Tệp | Kết quả đo | Sai khác hình |
|---|---|---|---|
| **Cache lớp khí quyển**: nướng sương/sương nước/màn sương ở mốc tuyệt đối k·0,5 s, ½ độ phân giải; trộn tuyến tính hai mốc trên GPU ((1−w)A + wB, premultiplied) rồi vẽ một thẻ | `runtime/cache.js`, bật bằng `film.render.cache_atmos` | 1.522→482, 2.283→1.040, 2.845→1.093 ms (**×2,6–3,2**) | PSNR **49–53 dB** so với đường chính xác ở mọi t (kể cả giữa hai mốc) |
| ~~Trộn chéo bằng hai thẻ chồng "over"~~ | (bỏ) | — | PSNR 29 dB ở màn sương: sương đặc mỏng ~25 % giữa hai mốc → **loại** |
| **Tách lớp chuyển động**: lớp linh thú chỉ vẽ trong cửa sổ xuất hiện (t0−1,2 … t1+1,2), ngoài đó canvas rỗng nên bỏ hẳn | `runtime/main.js` | −80 ms/khung ở mọi khung không có linh thú (đa số khung của phim dài) | 0 (chính xác) |
| **Thân rồng 2 lần blur** thay ~52 lần (thân + từng nét sống lưng mỗi nét một `ctx.filter blur`), vẽ trên canvas phụ ½ độ phân giải giới hạn theo bbox | `runtime/creatures/longchain.js` | lớp linh thú 536 → **17 ms** (local); trên runner GitHub lớp này ~10 s/khung là nút cổ chai chính (CP09b: khung có rồng 11–16,5 s) | PSNR **60–77 dB** |
| **Chia khối xen kẽ** 24 khung giữa các runner thay cho dải liền | `render.mjs --blocks`, `ink-preset.yml` | CP09 (dải liền): shard nhanh 212 s, chậm 964 s → tường = shard chậm nhất | 0 |
| Đọc YUV trên GPU + đẩy khung thô vào FFmpeg (bỏ JPEG) | `render.mjs --yuv` (thử nghiệm, mặc định tắt) | Trong trang tiết kiệm ~0,7 s/khung, nhưng đầu-cuối **không nhanh hơn** trên 2–4 vCPU vì libx264 chạy song song tranh CPU với SwiftShader | — |

### Đo trên GitHub Actions (cùng teaser 360 khung, 8 runner × 4 vCPU)

| Run | Đường render | Tường render | CPU tổng | s/khung | Shard nhanh / chậm |
|---|---|---|---|---|---|
| 49244728024 (CP09) | chính xác, dải liền | 964 s | 4.476 s | 12,43 | 212 / 964 s |
| 49248151919 (CP09b) | + cache khí quyển + cửa sổ linh thú | 743 s | 3.024 s | 8,40 | 60 / 743 s (khung có rồng 11–16,5 s) |
| **49251438459** | + blur thân rồng gộp + khối 24 khung xen kẽ | **124 s** | **665 s** | **1,85** | 46 / 124 s |

→ **×7,8 tường, ×6,7 CPU**; video cuối so với CP09b PSNR 48,2 dB, QA 15/15.

## 3. Dự toán phim dài (24 fps)

| | 10 phút (14.400 khung) | 20 phút (28.800 khung) |
|---|---|---|
| Đường chính xác, CI 12,4 s/khung | 49,6 giờ-runner | 99 giờ-runner |
| Đường tối ưu CP09, CI **1,85 s/khung** (đo) | **7,4 giờ-runner** | **14,8 giờ-runner** |
| Tường với 20 runner (giới hạn job đồng thời gói Free), khối cân tải, + ~3 phút cài đặt/ghép | **~25 phút** | **~48 phút** |

Giới hạn GitHub Actions cần tôn trọng: job ≤ 6 giờ, matrix ≤ 256 job, ~20 job đồng thời (Free); repo public không tính phút.
Với 20 runner, mỗi runner 720–1.440 khung × 1,85 s ≈ 22–44 phút, rất xa giới hạn 6 giờ/job. Lưu ý mạng: một job từng lỗi vì apt mirror trả 403 → workflow nên tự thử lại bước cài đặt.

## 4. Kế hoạch sản xuất phim dài (theo thứ tự lợi ích/rủi ro)

1. **Chia phim theo cảnh** (mỗi cảnh một manifest ~30–90 s, cùng bối cảnh/linh thú), render độc lập, nối bằng concat `-c copy`
   (đã dùng cho part) + một premix âm thanh cho cả phim. Lỗi một cảnh chỉ render lại cảnh đó.
2. **Cache theo băm**: băm (manifest cảnh + commit preset) → bỏ qua cảnh/khối đã có trên nhánh `renders/`; chỉnh một cảnh không render lại cả phim.
3. **Bật `cache_atmos` mặc định** cho phim dài sau khi QA PSNR ≥ 45 dB tự động trên vài khung mẫu mỗi cảnh (đường chính xác vs cache).
4. **Lớp linh thú**: đã gộp blur (mục 2). Tiếp theo: vảy/sóng sắc nét vẽ trong bbox thay vì cả canvas 3150×390, tải texture một phần.
5. **Lake/wake**: gợn nước đổi nhanh hơn sương nên chưa cache; có thể nướng ở ½ độ phân giải mỗi khung (không trộn mốc) nếu QA cho phép.
6. Số runner: 16–20 cho 10–20 phút; khối 24–48 khung; giữ assemble một job (ghép copy + loudnorm 2 lượt chỉ vài phút).
7. Không dùng GPU/cloud trả phí; mọi bước vẫn offline/CPU như CP02.
