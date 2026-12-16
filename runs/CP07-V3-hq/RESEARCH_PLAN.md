> Bản ghi nghiên cứu do Claude Opus 5.5 (API, effort high, ~0,30 USD) soạn ngày 2026-12-16 theo đề bài trong `research_prompt.txt`. Chưa kiểm chứng từng giấy phép/tên repo: phải đối chiếu nguồn gốc trước khi dùng.

# Kế hoạch nâng cấp VFX kinh dị trên máy CPU-only (4 vCPU, 15 GB RAM)

**Giả định:** 24 fps, nên 30 s = 720 khung; 1 ngày công = 8 giờ. Các mục xếp theo **điểm tăng / (giờ công + giờ CPU)** giảm dần.

## 1. Bảng ưu tiên

| # | Hạng mục | (a) Thay đổi | (b) Công cụ/tài sản – giấy phép | (c) CPU thêm | Công | (d) Điểm kỳ vọng | (e) Cần GPU/farm khi |
|---|---|---|---|---|---|---|---|
| 1 | Sương | Mist pass + composite, fog card, volume cục bộ (xem §2.4) | Blender (GPL, output thuộc bạn) | ~0; volume cục bộ +40–100% chỉ ở shot hero | 0.5–1 ngày | Ánh sáng +1, kinh dị +1 | Sương thể tích toàn cảnh có tia sáng xuyên |
| 2 | Ánh sáng | Key trăng lạnh, đèn dầu ấm nhấp nháy bằng driver, light linking tách mặt, rim mỗi shot, AgX + LUT chung | Built-in; HDRI đêm Poly Haven (CC0) | 0–10% | 1 ngày | 7–7.5 | — |
| 3 | Hiệu ứng ma | Compositor (xem §2.5) | Blender; ffmpeg (LGPL/GPL tùy build) | +1–3 s/khung | 1.5–2 ngày | 6.5–7 | Ma dạng khói/hạt mô phỏng |
| 4 | Âm thanh | Ambience đêm (côn trùng, gió, mái tôn), foley, drone trầm, khoảng lặng trước jump scare, lồng tiếng người thật | Freesound (chỉ lọc CC0/CC-BY, tránh NC); Sonniss GDC bundle (royalty-free); Audacity/Ardour (GPL) | ~0 | 2–3 ngày | 7–8 | — |
| 5 | Góc máy + liên tục | Shot list JSON (ống kính 24/35/50, quy tắc 180°, handheld noise nhỏ, DOF nhẹ); manifest khóa tài sản/seed/LUT; script kiểm props giữa các shot | Three.js + bpy tự viết | DOF +5–15% nhiễu | 1.5 ngày | 7 / 7 | — |
| 6 | Biểu cảm + khẩu hình Việt | Quay diễn viên bằng webcam → MediaPipe Face Landmarker xuất trực tiếp 52 blendshape ARKit → map vào shape key; G2P điều khiển môi/hàm, MediaPipe điều khiển mắt/mày/má; lọc One-Euro | MediaPipe (Apache-2.0) | ~real-time trên CPU | 2–3 ngày | 7 / 7 | — |
| 7 | Chuyển động | Mocap + retarget (xem §2.1) | CMU, Mixamo, FreeMoCap | Vài phút/clip | 4–5 ngày | 7 | Mocap ML từ video chất lượng cao (thường kèm vấn đề giấy phép SMPL) |
| 8 | Cây | Sapling + geometry nodes (xem §2.6) | Sapling (GPL), Poly Haven/ambientCG (CC0) | +10–30% | 2–3 ngày | 7 | Rừng dày hàng triệu instance ở 4K |
| 9 | Trang phục | Cloth bake trên CPU (xem §2.2) | Built-in | Bake 6–25 phút/shot 30 s | 2–3 ngày | 7 | Vải nhiều lớp có self-collision độ phân giải cao |
| 10 | Tóc | Curves hair + lò xo (xem §2.3) | Built-in | +15–30% | 2–3 ngày | 6.5–7 | Sim strand hàng chục nghìn sợi |
| 11 | Khuôn mặt | SSS random walk, roughness/normal chi tiết, cornea riêng, lông mi; micro-displacement chỉ ở cận cảnh | MPFB2/MakeHuman system assets (CC0); skin cộng đồng phải kiểm từng tài sản (có cái CC-BY) | +10–20% | 2 ngày | 6.5–7 | Digital human photoreal (cần scan) |
| 12 | Kiến trúc + nội thất | Dựng lại nhà ba gian: bevel, khung gỗ, ngói âm dương, gạch tàu; decal ố/mốc; bàn thờ, chõng tre, lu nước, đèn dầu | Poly Haven, ambientCG (CC0); BlenderKit/Sketchfab chỉ lấy tài sản CC0/CC-BY và ghi công | +5–15% | 5–8 ngày | 7 / 7 | — |

**Rủi ro thật:** khuôn mặt và tóc có thể chỉ đạt 6.5. Cách bù: ánh sáng tối, cận mặt ngắn, để tóc che mặt (vốn là motif kinh dị).

## 2. Chi tiết các hạng mục đặc biệt

### 2.1 Chuyển động – nguồn mocap thương mại
- **CMU Graphics Lab Mocap:** được đưa vào sản phẩm bán thương mại, cấm bán lại dữ liệu. Có bản BVH do cộng đồng chuyển đổi.
- **Mixamo (Adobe):** royalty-free cho dự án thương mại, cấm phân phối lại file thô. Rủi ro: điều khoản có thể đổi, cần tài khoản Adobe.
- **Quaternius "Universal Animation Library":** tôi tin là CC0 nhưng chưa chắc tên/gói chính xác, cần kiểm tra. Phong cách hơi game.
- **Tự quay bằng FreeMoCap:** AGPL-3.0, chỉ dùng làm công cụ nên dữ liệu xuất ra thuộc bạn. Cần 2–3 webcam, xử lý offline trên CPU, chậm hơn real-time. Hợp với động tác đặc thù (lạy, bò, giật người).
- **TRÁNH:** AMASS, Bandai Namco Research Motion Dataset (CC BY-NC-ND), mọi model dựa trên SMPL/SMPL-X (phi thương mại).

**Retarget sang rig MPFB2:** tự viết script bpy khoảng 150 dòng.
- Bảng map khoảng 22 xương (`mixamorig:Hips`… sang rig MPFB2).
- Bù lệch rest pose một lần bằng quaternion offset (Mixamo T-pose khác MakeHuman A-pose).
- Copy Rotation (world space); Copy Location cho hông, scale theo tỉ lệ chiều cao.
- Bake action rồi xóa constraint.
- Thêm IK chân + foot lock khi vận tốc gót dưới ngưỡng, để hết trượt chân.
- Expy Kit hoặc addon Rokoko có thể làm thay, nhưng tôi không chắc chúng tương thích Blender 5.x.

**Trong Three.js:** engine chỉ giữ quỹ đạo root và look-at đầu/mắt (additive). Clip mocap chạy qua `AnimationMixer`, crossfade 0.2–0.4 s, rồi bake như hiện tại.

### 2.2 Vải – bake cloth trên CPU: **khả thi**
- Áo bà ba 4–6k đỉnh, quality steps 6–10.
- Va chạm với proxy thân low-poly (~2k mặt, đã skin). Pin cổ/vai bằng vertex group. Tắt self-collision.
- Ước 0.5–2 s/khung, tức 720 khung mất ~6–25 phút. Bake chủ yếu đơn luồng, nên chạy 3 shot song song; RAM đủ.
- Pre-roll 24–48 khung từ pose nghỉ.
- Mocap nhanh dễ gây xuyên vải: tăng collision distance lên 5–8 mm, thêm Corrective Smooth sau cloth. Quần ống rộng làm tương tự.

### 2.3 Tóc
- **Nhân vật hero (tóc dài xõa):** Blender Curves + node group hair có sẵn trong Essentials. Nội suy 20–40k sợi từ 300–500 guide, dùng Principled Hair BSDF.
- **Động lực:** chuỗi 5–8 đốt xương, lò xo giảm chấn (verlet) tự viết trong engine Three.js, rồi bake. Cách này không phụ thuộc addon. Addon "Wiggle 2" (GPL) làm được việc tương tự nhưng chưa chắc chạy trên 5.x.
- **Nhân vật phụ:** giữ mesh ponytail01, thêm alpha card.

### 2.4 Sương rẻ
- Bật Mist pass: start 2 m, depth 15–30 m, falloff quadratic.
- Composite: Mix màu xanh xám, factor = mist × hệ số.
- Nhân thêm một plate noise 2D chuyển động (render 1 lần, 128 khung lặp) để sương loang không đều.
- Glare *Fog Glow* nhẹ quanh đèn dầu để giả tán xạ, vì mist không tạo tán xạ thật.
- Volume chỉ dùng trong một khối hộp nhỏ ở shot hero, step rate 2–4.

### 2.5 Ma trong compositor
- Ma nằm ở view layer riêng (holdout với cảnh) + Cryptomatte.
- Chuỗi node: Displace (noise động) → Lens Distortion (dispersion để tách màu viền) → Directional Blur → Mix Screen 30–60%.
- Flicker bằng driver ngẫu nhiên; thỉnh thoảng giữ khung 2–3 frame cho cảm giác "giật hình".
- Vệt bóng ma: ffmpeg `tmix`/`lagfun` trên chuỗi PNG của lớp ma.
- Mắt phát sáng: emission + Glare.
- Jump scare: 2–4 khung negative/cháy sáng, đồng bộ với hit âm thanh.

### 2.6 Cây
- **Cây đa, cây gáo:** Sapling Tree Gen (extension chính thức, GPL; output thuộc bạn).
- **Tre:** geometry nodes, instance đốt trụ dọc theo curve.
- **Chuối:** geometry nodes, lá mesh có vết rách.
- **Lá:** dùng mesh thật thay vì alpha, vì Cycles render nhanh hơn. Texture tự chụp hoặc từ ambientCG/Poly Haven (CC0).
- Poly Haven có ít model cây; chỉ dùng cho gốc cây, đá, cỏ.
- **Gió:** noise trong geometry nodes, dịch đỉnh theo khoảng cách từ gốc.
- Ban đêm có sương, nên ưu tiên silhouette đẹp hơn chi tiết.

## 3. Ngân sách render
- Sau nâng cấp ước **22–35 s/khung**, tức 30 s phim mất **4.5–7 giờ** (chạy qua đêm).
- Cách giảm thời gian:
  - Adaptive sampling, threshold 0.05.
  - Bounce: diffuse 2, glossy 2, transmission 4.
  - Bật Persistent Data.
  - OIDN dùng albedo + normal.
  - Khi gấp: render 1280×720 rồi upscale.

## 4. CPU-only KHÔNG làm được
- Volumetric toàn cảnh đúng vật lý.
- Sim tóc dạng strand.
- Mocap ML từ video chất lượng cao.
- Render 4K hoặc từ 16 spp trở lên đúng hạn.
- Digital human photoreal.
- Mưa/nước FLIP lớn.

**Giải pháp:** thuê render farm theo giờ cho 2–3 shot hero. Cần kiểm tra trước farm có hỗ trợ Blender 5.3 không.

## 5. Lưu ý giấy phép
- **Blender:** GPL không ràng buộc file render. Script bpy chỉ chịu GPL nếu bạn phân phối nó.
- **MPFB2:** code GPL; system assets CC0. Asset cộng đồng phải kiểm từng cái.
- **TTS tiếng Việt:** nhiều voice Piper có giấy phép dữ liệu không rõ, chỉ dùng làm temp. Coqui XTTS phi thương mại, tránh dùng.
- Giữ file `LICENSES.csv` liệt kê nguồn, giấy phép và yêu cầu ghi công cho mọi tài sản.
