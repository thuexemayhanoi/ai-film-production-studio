---
name: horror-production
description: Sản xuất phim ngắn kinh dị/ma tiếng Việt 60–120 s chỉ bằng CPU và công cụ miễn phí — kịch bản Opus theo từ vựng cố định, người 3D tả thực MPFB2 + Blender Cycles, đèn dầu/trăng/chớp, lồng tiếng VieNeu v3, thư viện 180 âm thanh SuperCollider có nhạc dân gian Việt, tự chọn âm theo cảnh, QA kinh dị. Dùng cho phim ma, kinh dị, horror, creepy, truyện ma, kênh phim ma.
---

# Horror Production · CP06

Năm vai trò trong một pipeline. Mỗi vai có script, đầu vào/ra cố định và QA riêng. Không cần nạp hết: chọn vai đang làm.

```
horror_writer.py (Opus, 1 lần ~0,09 USD) ─► out/screenplay.json  (shot ID, thời lượng, mood, events, lines)
        │
        ├─► human/horror_shots.py   (Blender 4.2 + MPFB2)    ─► shot 12 fps 960x540  ── matrix Actions
        ├─► scripts/horror_voice.py (VieNeu v3 Turbo preset) ─► dialogue.wav, segments, lines, film.srt, scenes.json
        └─► sound/gen_library.py + post_library.py (SuperCollider NRT) ─► 180 cue, manifest + QA
                       └─► sound/horror_score.py ─► nhạc/ambience/SFX theo cảnh, duck thoại, im lặng trước cú hù ─► mix.wav
        ▼
scripts/assemble_horror.sh ─► nội suy 24 fps, 1080p, grain/vignette, phụ đề, −14 LUFS, BT.709 ─► qa.py (CP04) PASS
```

Chạy: sửa `runs/CP06-horror/RENDER.json` trên nhánh `claude/**` → workflow `.github/workflows/horror_film.yml`.
`mode: stills` (1 khung/shot, ~10 phút) để duyệt hình trước; `mode: film` để render cả phim; `reuse_run: <id>` để giữ shot cũ, chỉ làm lại âm thanh/ghép.

## 1. Horror Director (kịch bản + dàn cảnh)
- `scripts/horror_writer.py`: Opus viết theo **từ vựng hành động đóng** (chong: idle, walk_slow, turn_head_left/right, look_back, raise_lamp, kneel_altar, freeze; ma: absent, stand_still, head_tilt, appear, vanish, step_closer). Renderer chỉ hiểu các từ này → không lệch giữa kịch bản và hình.
- Cấu trúc nhịp: yên → bất an → sợ → **im lặng** → hù → cú lật (twist) → giải toả. Mỗi phim tối đa 2 cú hù; cú hù cần 0,7 s im lặng trước.
- Dàn cảnh trong `plan()` của `horror_shots.py`: vị trí nhân vật, hướng nhìn, camera (wide, close_face, insert_altar, over_shoulder, pov_dolly, low_angle, medium), ánh sáng. Thoại ưu tiên khi nhân vật quay lưng/ngoài khung (chưa có khẩu hình).
- Văn hoá: bàn thờ, nén hương, bát cơm úp trứng, khăn tang, 49 ngày. Không dùng tôn giáo/người thật để giật gân; không máu me quá mức (YouTube).

## 2. Immersive Voice
- VieNeu-TTS v3 Turbo, chỉ **preset** (Apache-2.0, thương mại được): chồng = Phạm Tuyên, vợ = Đoan Trang. Cấm giọng v2/0.3B (CC BY-NC) và clone giọng khi chưa có đồng ý bằng văn bản.
- Hậu kỳ theo `delivery`: `whisper` (lọc 260 Hz–7,5 kHz, khử nhiễu, nén mạnh, dội ngắn sát tai, pan trái), `shaky` (tremolo + vibrato, chậm 6 %), `normal`.
- Phụ đề lấy đúng chữ kịch bản (NFC), không lấy từ ASR.

## 3. Cinematic Lighting (Cycles CPU)
- Nguồn sáng có động cơ: đèn dầu cầm tay (point 2000 K, nhấp nháy 3 sóng sin), trăng (spot xanh lạnh qua song cửa), chớp (area, loé kép 0,08 s + 0,25 s), fill trần rất yếu để đen không bị bệt.
- Sương bằng **mist pass trong compositor** (không dùng volume → nhanh hơn hàng chục lần), Fog Glow quanh ngọn lửa, AgX High Contrast, exposure 0,75.
- Ảnh thờ: render chân dung chính nhân vật ngay trong job (8 s), đổi cường độ phát sáng để "loá không thấy mặt" (H02) rồi "lộ mặt" (H08).
- Profile nhanh: 12–16 mẫu + OIDN, 960x540, 12 fps rồi nội suy 24 fps; tránh volume, caustics, motion blur.

## 4. Horror Music & Sound Design
- `sound/gen_library.py`: 35 SynthDef → **180 cue gốc** (60 bed, 24 ambience, 36 stinger/riser/hit, 42 SFX, 18 dân gian: đàn bầu, đàn nhị, sáo, mõ, chuông, trống/chiêng; thang ngũ cung Oán/Bắc). Tất định (seed crc32), ~20 s render.
- `sound/post_library.py`: phòng/đình/ngoài trời bằng IR tổng hợp, loudness đích (bed −26, sfx −22, hit −18, amb −30 LUFS), `manifest.json` có sha256.
- `sound/horror_score.py`: chọn bed theo mood (không lặp 3 cue gần nhất), ambience theo địa điểm, riser trước cảnh terror; cú hù = swell ngược + **im lặng −24 dB từ t−0,75 s** + stinger kênh riêng; không gian: pan công suất đều, ITD ≤ 0,6 ms, "far" lọc thấp 2,5 kHz.
- **Nhạc không lấn thoại**: duck −12 dB theo đoạn thoại + duck thích nghi đến khi nền thấp hơn thoại ≥ 13 dB (tối đa thêm −18 dB).
- Mô hình AI nhạc (Stable Audio 3, ACE-Step 1.5) **không dùng** trong pipeline mặc định: xem `LICENSES_AUDIT.md`.

## 5. Horror QA (tự động, PASS mới giao)
| Kiểm | Ngưỡng | Script |
|---|---|---|
| Thoại rõ trên nền | min ≥ 8 dB, trung vị ≥ 12 dB | `horror_score.py` → `qa_score.json` |
| Im lặng trước cú hù | ≤ −40 dBFS | như trên |
| Độ tương phản cú hù | ≥ 20 dB | như trên |
| Không clip | đỉnh < 0 dBFS | như trên |
| Thư viện âm | 180/180 đạt loudness đích ±1 | `post_library.py` → `qa_library.json` |
| Hình, tiếng, −14 LUFS, TP ≤ −0,5, BT.709, khoảng đen > 0,5 s, phụ đề NFC khớp kịch bản, chữ phụ đề hiện | | `runs/CP04-trailer15/scripts/qa.py` |
| Duyệt hình | contact sheet + ảnh từng câu thoại | `look.py`, `sub_*.png` |

## Giới hạn đã biết (ghi thật)
- Chưa có khẩu hình và chớp mắt (MPFB chưa gắn face rig) → thoại đặt khi nhân vật quay lưng/ngoài khung hoặc thì thầm.
- Gối không gập khi đi (`KNEE_SIGN=0`): dấu trục gập gối chưa xác minh; đi chậm, đùi đung đưa 16°. Quỳ thay bằng cúi đầu.
- Ma ẩn/hiện bằng `hide_render` (cắt cứng, hợp kinh dị), chưa có mờ dần.
