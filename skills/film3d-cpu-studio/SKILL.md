---
name: film3d-cpu-studio
description: Làm phim 3D Blender ngắn và Shorts 9:16 trên CPU không GPU, nhân vật người MPFB2, khẩu hình tiếng Việt có cảm xúc, góc máy điện ảnh, ánh sáng, SFX earshot, mix −14 LUFS và QA nhịp/giữ chân. Dùng khi làm phim 3D, truyện cười dân gian, 60 Shorts, 211 truyện cười, nhân vật 3D diễn xuất, lip sync Việt, nâng cấp chất lượng phim 3D, kể cả khi người dùng chỉ nói "làm tập tiếp" hay "render phim 3D".
---

# film3d-cpu-studio · phim 3D trên CPU (Studio CP03)

Skill này gói lane 3D đã thử A/B ở CP03 (2026-12-12): cùng kịch bản 42 s, bản dùng skill thắng bản cũ ở góc máy, ánh sáng, mặt, diễn xuất, âm thanh và nhịp, render không chậm hơn (5,74 so với 6,08 s/khung). Kết quả đầy đủ: `references/ab-test-results.md`.

Mọi thứ chạy offline trên CPU, 0 đồng: Blender `bpy` 5.3.1 (Cycles CPU), MPFB2 (tài sản CC0), Poly Haven (CC0), earshot (MIT, đầu ra tự do), 7 skill MIT đã duyệt trong `vendor/skills/` (chép nguyên bản, có `PROVENANCE.json` + SHA-256). Giọng Việt lấy từ skill `vieneu-tts` (giọng v3turbo, dùng thương mại được).

## 0. Cài một lần

```bash
sh <skill>/scripts/install.sh          # ~2-3 phút + tải tài sản MakeHuman/Poly Haven
sh <skill>/scripts/install.sh check
sh <skill>/scripts/smoke_test.sh       # 3-5 phút; phải in SMOKE PASS
```
Hai môi trường: `~/.cine3d/blender-venv` (bpy, MPFB) cho mọi lệnh Blender, gọi là `$BPY`; `~/.film3d/venv` (earshot, OpenCV, SciPy) cho mọi lệnh còn lại, gọi là `$PY`.

## 1. Chỉ nạp đúng thứ cần

Không đọc cả `vendor/`. Mỗi bước mở tối đa 3 tệp:
```bash
python3 <skill>/scripts/skill_pick.py --list      # 13 lane: script-hook, camera, acting-body, face-lipsync, lighting, ...
python3 <skill>/scripts/skill_pick.py camera      # tệp cần mở + script cần chạy
```
Script thì chạy, không đọc. Tài liệu giấy phép và lý do loại 9 repo khác: `references/licensing-audit.md` (chỉ mở khi được hỏi về nguồn/giấy phép).

## 2. Một tập phim

Bắt đầu bằng cách chép `templates/tamdai/` thành thư mục phim mới. Đó là dự án mẫu "Tam đại con gà" chạy được từ đầu đến cuối; sửa nội dung, giữ cấu trúc.

| # | Bước | Lệnh / tệp |
|---|---|---|
| 1 | Kịch bản + beat, hook trong 0–2 s | `skill_pick.py script-hook`; viết `lines.json` (id, text, voice, speed) |
| 2 | Giọng | skill `vieneu-tts`: `vieneu_tts.py lines lines.json voices --seed 11` → `voices/<id>.wav` + `dur.json` |
| 3 | Nhân vật | `$BPY cine3d/build_character.py nv.json nv.blend` → `$BPY scripts/fix_character_cp03.py nv.blend nv_cp03.blend` |
| 4 | Blocking | `gen/beats.py`: `DUR`, `LINES` (id, giây bắt đầu), `P` (tư thế = delta xoay xương), `ACT` (giây, tư thế), `FACE` (giây, cảm xúc), `SHOTS` |
| 5 | Thời điểm tiếng | `$PY scripts/vi_syllable_words.py voices/t01.wav "<câu>" words/t01.json` cho từng câu của nhân vật trên hình |
| 6 | Mặt + khẩu hình | `face/manifest.json` (audio, text, lang vi, emotion, words) → `$PY vendor/skills/3d-animator/scripts/lipsync.py --manifest face/manifest.json --out-dir face` → `$PY scripts/make_face.py gen . face/film_face.json` |
| 7 | film.json | `python3 gen/make_before.py && python3 gen/make_after.py` → `film_after.json` (khóa `craft`, `camera`, `look`, `face_curves`) |
| 8 | Ảnh kiểm | `$BPY scripts/render_film_cp03.py film_after.json --q test --stills 1.2,7.5,22.4` rồi **nhìn ảnh** trước khi render cả phim |
| 9 | Âm thanh | `earshot make "<mô tả tiếng Anh>" -o sfx/x.wav` cho mỗi sự kiện hình; nhạc: `gen/gen_music.py`; trộn: `$PY scripts/mix_cp03.py mix.json mix.wav` |
| 10 | Render | `$BPY scripts/render_film_cp03.py film_after.json --q test --out frames` (chạy nền; bị ngắt thì `--from <giây>` từ khung cuối) |
| 11 | Ghép + QA | `sh scripts/finish_clip.sh frames mix.wav out <tên> 24 "<các điểm cắt>" <giây>`; điểm cắt lấy đúng từ `SHOTS` (giây bắt đầu shot 2 trở đi), sai một điểm là qa_video báo pops giả |
| 12 | Báo cáo | qa_video PASS hết, điểm retention, số đo s/khung, RAM; ghi checkpoint |

Chi tiết từng bước, số đo thời gian và ngân sách render: `references/production-notes.md`.

## 3. Quy tắc đã trả giá để học (đừng bỏ)

- **Ngân sách CPU.** 2 vCPU: 360×640, 6 mẫu ≈ 6 s/khung ⇒ phim 42 s ≈ 1 h 45. 540×960/24 mẫu ≈ 50 s/khung (không làm được). Chi phí cố định ~4 s/khung nên hạ mẫu dưới 4 không nhanh thêm. Không chạy 2 render song song. EEVEE không dùng được khi không có GPU.
- **Khung 9:16.** Khi `camera.fit` bật, tiêu cự tính bằng `lens_for_framing` theo cỡ chủ thể (mặt 0,45 m/65 %, ngực 0,9 m/70 %, toàn cảnh 2,4 m/70 %). Không chép tiêu cự từ bản 16:9 sang. Mặt nằm ở 1/3 trên. Góc anh hùng sát mặt bàn: `"fit": false`, 28 mm.
- **Insert chữ/đồ vật.** Đặt máy sau vai để chữ đọc xuôi, lấy nét vào vật chứ không vào đầu.
- **Ánh sáng cho điện thoại.** `look.exposure` +0,5 EV; bloom ngưỡng ≥ 3 (chỉ đèn, không chạm da); portal ở cửa sổ giảm nhiễu.
- **Catchlight gắn camera** có thể gây nhảy sáng 1 khung ở góc sát đồ vật: tắt bằng `"catch": false` cho shot đó và luôn đọc mục pops của qa_video.
- **Khẩu hình Việt.** Luôn tạo `words/*.json` bằng `vi_syllable_words.py`; thiếu nó miệng lệch tới 6 khung. Nhãn cảm xúc của `lipsync.py` là tiếng Anh/Nga (`puzzled`, `hushed`, `shout`, `firm`, `smirk`, `nervous`…), không phải tiếng Việt.
- **Nhân vật MPFB** luôn qua `fix_character_cp03.py` + `qa_check.py` (tóc chồng da đầu gây nhiễu khi render).
- **anim_lib** (animation-direction): dùng rig, `lens_for_framing`, bảng `OVERSHOOT`/`FOLLOW_DELAY_24`; không gọi `key()`/`ease_move()` vì chúng hỏng trên Blender 5.x (runner đã tự key).
- **Giữ chân.** retention-oracle muốn shot 1,2–2 s ở đoạn mở Shorts, chuyển động ở khung 0, âm thanh từ khung 0, không đoạn chết > 3 s. Khoảng lặng hài vẫn cần tiếng nền nghe được.
- **Giấy phép.** Chỉ mocap CMU / 100STYLE (ghi công) / Mesh2Motion; cấm LAFAN1, Bandai Namco, mọi skill không có LICENSE, mọi API trả phí khi chưa được duyệt. Gắn nhãn nội dung AI khi phát hành (Luật 134/2025/QH15).

## 4. Khi làm hàng loạt (60 Shorts, 211 truyện cười)

Làm 1 tập thí điểm, đưa chủ kênh duyệt, rồi chạy theo lô 5 tập; lô sau chỉ chạy khi lô trước qa_video PASS và retention không thấp hơn tập thí điểm. Kịch bản truyện dân gian phải là truyện công cộng, không bôi nhọ nhóm người. Không đăng/xuất bản: skill chỉ dựng và giao file để chủ kênh xem.

## 5. Còn yếu (việc tiếp theo, không phải lỗi của skill)

Bối cảnh mẫu là phòng hiện đại; phim dân gian cần bộ bối cảnh làng/lớp học và áo the, khăn xếp. Tư thế tay chạm đầu cần IK hoặc mocap. Truyện cười nhiều nhân vật làm render lâu hơn theo số nhân vật.
