# Phim trường 3D số · Kiến trúc (STUDIO-01 trở đi)

Một engine Three.js r170 dùng chung cho **trình xem tương tác** và **render phim tất định trên CPU** (Chromium headless + SwiftShader WebGL2). Không GPU, không API trả phí khi chạy. Lý do: Blender Cycles CPU ở CP06 tốn 24–48 s/khung; engine này ~0,25 s/khung ở 960×540.

## Luồng dữ liệu
```
sets/<SET_ID>/set.json  ──►  world/build.js (core + village + house)  ──►  scene Three.js
       │                              ▲                                         │
       │                     actors/actors.js (VS03)                            ├─► viewer/ (đi, khảo sát, lưu/mở cảnh)
films/<FILM>/shots/*.json ─► camera/timeline.js evalShot(frame) ─────────────────┴─► render/stage.html + render.mjs → PNG → H.264 BT.709
director/performance.py: kiểm & biên dịch lần diễn (studio.performance/1) trước khi render

Hậu kỳ (VS04a):
thoại VieNeu (.wav) ─► post/sound.py lipsync ─► films/<FILM>/audio/<SC>_lipsync.json ─► actors (khẩu hình)
stage.html probeFrame ─► post/export_cues.mjs ─► cues.json (bước chân, then, bản lề, đèn — theo khung)
edit/<SC>.edl.json + hd_<CAM>_<start>/ ─► post/assemble.py (mix sound.py → master −14 LUFS → SRT → H.264+AAC) ─► post/film_qa.py
```

## Hợp đồng bất biến
| Hợp đồng | Quy định |
|---|---|
| Tọa độ dữ liệu | Z hướng lên, x đông, y bắc, mét. Three.js là Y lên: `toThree([x,y,z]) = (x, z, -y)` **chỉ** qua `world/core.js` |
| heading | độ; 0 = bắc (+y dữ liệu), ngược chiều kim đồng hồ dương; `rotation.y = rad(heading)` |
| Va chạm | 2D trên mặt XY dữ liệu: `{id, kind:'box', cx, cy, hw, hh, rot}` (rot **radian**) hoặc `{id, kind:'circle', cx, cy, r}`; `id` = ID vật trong set (`HOUSE_01/wall_front_w`) |
| Anchor | `world.anchor('DOOR_01.inside')`, `'TABLE_01.top_lamp'`; thiếu anchor thì ném lỗi, không đoán |
| Thời gian | khung 24 fps; khoảng `[đầu, cuối)`; không `Math.random`/`Date` (rng mulberry32 theo FNV(id)+seed) |
| Shot | `studio.shot/1`: `frames`, `lighting`, `camera.keys` (Hermite, Catmull-Rom ở giữa, tiếp tuyến 0 ở hai đầu, `hold`), `door`, `lamp`, `actors` (VS03) |
| Cảnh lưu | `studio.scene/1`: vị trí/hướng người xem, cửa, ánh sáng; thế giới luôn dựng lại từ set.json |
| EDL | `studio.edl/1`: các đoạn `[đầu, cuối)` liền nhau theo khung toàn cảnh; mỗi đoạn một máy; render đúng dải đó vào `hd_<CAM>_<đầu>` |
| Âm thanh | 48 kHz; cue lấy từ bộ giải, không gõ tay; giao khi lệch ≤ 2 khung, −14 ± 0,5 LUFS, ≤ −1,5 dBTP |
| Phiên bản | đổi set.json sau khi khóa phim ⇒ tăng `set_version`; render_log ghi sha256 set + shot |

## Thư mục
| Đường dẫn | Vai trò |
|---|---|
| `world/core.js` | chuyển trục, vật liệu canvas tất định, hình khối, rng |
| `world/village.js`, `world/house.js` | dựng vật ngoài trời / nhà, cửa (bản lề tây, mở vào, then nhấc), đèn dầu |
| `world/build.js` | `buildWorld(set)` → scene, anchor, colliders, `setDoor`, `applyLighting`, `update(frame)` |
| `camera/timeline.js` | `evalShot(shot, frame, world)` → trạng thái camera/cửa/đèn cho khung |
| `render/render.mjs` | CLI `shot`/`still`, nhiều job, `--resume`, ghi PNG nguyên tử, `render_log.json`, ffmpeg H.264 BT.709 |
| `viewer/` | giao diện tiếng Việt: Đi trong làng / Khảo sát / Làm phim; URL `?mode=walk&light=night&q=low&at=DOOR_01` |
| `director/performance.py` | kiểm lần diễn: đèn còn trong tay, đi qua cửa cài then, anchor camera thiếu, hành động lạ |
| `post/sound.py` | `lipsync` (RMS → độ mở miệng theo khung) và `mix --spec` (foley tổng hợp: bước chân theo vật liệu, then, bản lề, đèn, nền đêm, phòng vang) |
| `post/export_cues.mjs` | dò từng khung qua bộ giải, xuất `studio.cues/1` |
| `post/assemble.py` | `studio.edl/1` → ghép khung, mix, master (gain đo ebur128 + limiter 192 kHz), SRT NFC, H.264 CRF18 BT.709 + AAC 48 kHz |
| `post/film_qa.py` | kiểm file giao: codec, khung, màu, độ to, true peak, khung đen, đồng bộ foley/phụ đề bằng onset |
| `tests/` | `smoke_stage.mjs`, `viewer_walk_test.mjs` (7 kiểm tra), `shots/` |

## Mở rộng nhiều năm
- Set mới = thư mục `sets/<ID>/set.json` mới, dùng lại cùng kiểu vật (`type`). Kiểu vật mới thêm vào module builder theo nhóm, không sửa hợp đồng.
- Diễn viên, đạo diễn, âm thanh là tầng riêng đọc cùng shot JSON; engine không biết phim.
- Chất lượng `low/high` chỉ đổi bóng/mật độ, không đổi bố cục; QA so khung bằng anchor, không bằng pixel.

## Chạy nhanh
```bash
cd studio/virtual && npm ci                     # three@0.170.0, node_modules không vào Git
node render/render.mjs still tests/shots/VS01_yard_to_house.json --frames 0,120,165,239 --out /tmp/st
node render/render.mjs shot tests/shots/VS02_route_gate_to_house.json --out ../../runs/VS02-route/frames --video ../VS02_route_gate_to_house.mp4 --jobs 3
node tests/viewer_walk_test.mjs
python3 director/performance.py check director/fixtures/A04_valid.json
```
Playwright cài toàn cục: nạp bằng `createRequire(import.meta.url)('playwright')`. Chromium cần `--use-gl=angle --use-angle=swiftshader --enable-unsafe-swiftshader --ignore-gpu-blocklist`.

## Nhánh HQ (V3): người tả thực + Cycles CPU
`studio/virtual/hq/README.md`. Engine giải chuyển động/máy quay như cũ; `hq/bake.mjs` xuất dữ liệu từng khung + `world.glb`,
`hq/hq_render.py` dựng lại bằng Blender Cycles với diễn viên MakeHuman (CC0). `stage.html` chỉ thêm `exportGLB()`/`bakeFrame()`,
`actors.js` thêm `posesAt()`; đường render cũ không đổi.
