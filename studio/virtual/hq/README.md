# HQ "Hybrid Bake": người MakeHuman + Cycles CPU dựng lại đúng cảnh của engine

Engine Three.js (`render/stage.html`, `actors/*.js`) vẫn là nguồn sự thật cho chuyển động, máy quay, cửa, đèn và đạo cụ.
Nhánh HQ chỉ **đọc** kết quả engine đã giải rồi dựng lại bằng Blender Cycles CPU với người tả thực, vật liệu PBR, HDRI.
Hệ cũ (`render/render.mjs`) giữ nguyên và vẫn dùng cho xem trước nhanh (~1 s/khung).

```
shot.json ──node bake.mjs──> bake.json (camera, ánh sáng, cửa, đèn, khớp xương diễn viên, mặt/miệng/mắt mỗi khung)
                         └─> world.glb (hình học set, không đèn/trời/diễn viên)
cast_hq.json ──mh_actor.py──> $STUDIO_ASSETS/actors/<ID>.blend (MakeHuman CC0 + ARKit 52 + viseme Meta, áo bà ba, quần)
bake + actors ──hq_render.py──> hq_%06d.png (Cycles CPU, OIDN)
```

## Cài đặt (ngoài Git)
- `bpy` 5.3.1 trong venv `/opt/bpyenv` (`pip install bpy`), addon MPFB2 dạng extension `bl_ext.user_default.mpfb`.
- MakeHuman system assets (CC0) ở `/opt/mh/sysassets`, liên kết vào thư mục data mặc định của MPFB.
- Texture/HDRI/model Poly Haven (CC0): `python3 studio/virtual/hq/fetch_assets.py` → `/opt/studio_assets` (đặt `STUDIO_ASSETS` nếu khác).
  Thiếu HDRI thì `hq_render.py` cảnh báo và dùng nền màu phẳng; `--check` liệt kê texture thiếu rồi thoát.
- Không commit `.blend`, texture, HDRI, khung render. Chỉ commit script và manifest.

## Lệnh
```bash
node studio/virtual/hq/bake.mjs runs/<film>/gen/shots/A04.json --out /opt/hqwork/filmA/A04 --world
/opt/bpyenv/bin/python studio/virtual/hq/mh_actor.py MAI ME
/opt/bpyenv/bin/python studio/virtual/hq/actor_sheet.py MAI --out DIR [--only body_] [--samples 24]
/opt/bpyenv/bin/python studio/virtual/hq/hq_render.py --bake /opt/hqwork/filmA/A04 --out DIR \
    --res 1600x900 --samples 6 --film-dir runs/<film> --no-fog [--from F --to F | --frames 470,700] \
    [--lighting day_morning]   # so ngày/đêm cùng góc máy
```
Biến môi trường: `HQ_EXPOSURE_ADD` (cộng phơi sáng, vd. 2.2 cho nội thất ban ngày), `HQ_FILL_W` (đèn mắt, mặc định 8 W, giảm theo khoảng cách²),
`HQ_SSS=RANDOM_WALK` (SSS chậm hơn), `HQ_FAST_GI=1`, `HQ_HIDE=body,trousers` (chỉ `actor_sheet.py`, để soi riêng quần áo).

## Các khối
- `hq_rig.py`: chuyển trục three→Blender (`C4`), retarget khớp body.js → xương MakeHuman (delta quanh tư thế bind, căn A-pose → buông thẳng).
- `mh_actor.py`: dựng diễn viên từ `cast_hq.json`; tóc nhuộm, da (lỗ chân lông, SSS), quần áo sinh từ lưới thân:
  chọn vùng theo trọng số xương → đẩy theo pháp tuyến → làm mượt có đẩy khỏi thân "làm mượt" (BVH) →
  `drape_loose` (bao lồi theo lát ngang + rủ dọc từ điểm nhô nhất) cho áo bà ba buông, không in núm vú/rốn;
  quần dựng trước để áo phủ ngoài cạp; cúc gắn theo xương (cùng trọng số đỉnh vải gần nhất).
- `vi_visemes.py`: tiếng Việt → 15 viseme Meta có đồng cấu âm (`--selftest`).
- `hq_render.py`: nhập `world.glb`, thay 16 vật liệu bằng PBR Poly Haven, ánh sáng theo `lighting_presets` của set
  (mặt trời/trăng + HDRI nhân màu ambient, đèn dầu chập chờn, đèn mắt), diễn viên + biểu cảm ARKit + chớp mắt + khẩu hình, lấy nét tự động vào mắt gần nhất.

## Đo thật (4 vCPU, không GPU)
| Độ phân giải | Mẫu | s/khung |
|---|---|---|
| 960×540 | 6 | 7–10 |
| 1280×720 | 6 | 10,5 |
| 1600×900 | 6 | 20–30 (khi chạy song song việc khác) |
| 1920×1080 | 6 / 10 | ~30 / ~52 |
EEVEE trên lavapipe ~50 s/khung nên không dùng. Clip 30 s (720 khung) ở 900p ≈ 4,5 giờ CPU.

## Giới hạn đã biết
- Quần áo sinh từ thân, không mô phỏng vải: nếp gấp là bump, không có vạt bay khi đi.
- Áo nâu `#5a3a26` của engine dưới đèn dầu đọc như da trần → HQ đổi màu (ghi trong `cast_hq.json` `notes`).
- Sương thể tích tắt mặc định (`--no-fog`) vì chi phí; hậu kỳ thêm sương/grain.
