# Quy trình 3D CP03 · Shorts 9:16 và phim hài dân gian (CPU 2 vCPU, không GPU)

Bổ sung cho `WORKFLOW-8-30.md` và `runs/CP02-runtime-cpu/PRODUCTION_WORKFLOW.md`. Các bước kịch bản → shots.json → Bible → mẫu 30–60 s → QA → checkpoint giữ nguyên. Lane này thay phần "3D: Blender/Lemo" bằng các bước dưới. Mọi số đo lấy từ clip A/B 42 s "Tam đại con gà" (2026-12-12).

## Các bước một tập

| # | Bước | Công cụ | Thời gian đo được |
|---|---|---|---|
| 1 | Kịch bản, beat, hook 0–2 s | DirectorSKILL + `tools/skill_pick.py script-hook` | — |
| 2 | Giọng Việt | skill `vieneu-tts` lệnh `lines` (giọng v3turbo, mỗi vai một giọng) | 9 câu / 22,8 s thoại: 17,8 s, 843 MiB |
| 3 | Nhân vật | `build_character.py` (cine3d, MPFB2 CC0) → `fix_character_cp03.py` → `qa_check.py` profile render | 11 s + 5 s QA |
| 4 | Thời điểm từng tiếng | `vi_syllable_words.py` (không cần ASR) | < 1 s/câu |
| 5 | Mặt + khẩu hình | `lipsync.py --manifest … --words` (cảm xúc theo câu) → `make_face.py` | 4 câu: 2,1 s |
| 6 | Blocking thân | `beats.py`: tư thế + thời điểm (viết tay, ngắn) | — |
| 7 | film.json | `make_after.py`: `craft`, `camera.fit`, `look`, `face_curves` | — |
| 8 | Ảnh kiểm 4–6 khung | `render_film_cp03.py --stills …` | 6–10 s/khung ở 360×640 |
| 9 | Âm thanh | `earshot make` (SFX theo khóa diễn xuất) + nhạc pluck dùng chung + `mix_cp03.py` | 14 SFX ≈ 35 s; mix 5,3 s |
| 10 | Render | `render_film_cp03.py --q test` (360×640, 6 mẫu) hoặc `--q final` | xem bảng dưới |
| 11 | Ghép + QA | `tests/finish_clip.sh` (H.264, BT.709, −14 LUFS, probe, qa_video, retention, rhythm) | ≈ 1 phút |
| 12 | Checkpoint | bench.jsonl, qa/, sheet.jpg, hash MP4 | — |

## Ngân sách render (Cycles CPU, cảnh nội thất + 1 nhân vật MPFB)

| Thiết lập | s/khung | 42 s @24 fps | Dùng khi |
|---|---|---|---|
| 360×640, 6 mẫu, bounces 3/1/1 (`--q test`) | 6,1 (trước) / xem BENCH (sau) | ≈ 1 h 45 | A/B, duyệt nội bộ, Shorts nháp |
| 540×960, 24 mẫu | ≈ 50 | ≈ 14 h | Không dùng trên 2 vCPU |
| Chi phí cố định mỗi khung | ≈ 4 | — | đồng bộ cảnh + subdivision nhân vật: giảm mẫu dưới 4 không nhanh hơn |

Bản phát hành 1080×1920 cần máy nhiều lõi hơn, hoặc render qua đêm theo từng cảnh (shard theo shot, mỗi shot một tiến trình nối tiếp). Không chạy song song 2 render trên 2 vCPU: tổng thời gian không giảm.

## Quy tắc đã học trong CP03
- Đặt `sensor_width` rõ ràng thì phải tính lại tiêu cự theo khung 9:16: dùng `lens_for_framing` (mặt 0,45 m / 65 %, ngực 0,9 m / 70 %, toàn cảnh 2,4 m / 70 %). Giữ ống rộng có chủ ý cho góc anh hùng sát mặt bàn.
- Bloom chỉ cho đèn (ngưỡng ≥ 3); da người không được chạm ngưỡng.
- Cảnh insert đặt máy sau vai để chữ đọc xuôi.
- Ánh sáng cho điện thoại: thêm +0,5 EV so với "moody" trên màn hình lớn.
- Khẩu hình Việt: không có thời điểm từ thì `lipsync.py` lệch tới 6 khung; với `vi_syllable_words.py` lệch 0 khung.
- Diễn xuất: blocking ít khóa + lớp craft (anticipation 6 khung trước, overshoot 105 %, đầu trễ 3, tay trễ 4, ±1 khung ngẫu nhiên) đỡ tốn công hơn key tay từng khớp.

## Còn yếu (cả trước và sau)
- Bối cảnh và trang phục hiện đại (bàn đèn kim loại, áo sơ mi): cần bộ bối cảnh làng/lớp học và áo the, khăn xếp cho phim dân gian.
- Tư thế "gãi đầu" đọc như giơ tay: cần IK tay hoặc pose thư viện (Mesh2Motion/CMU) trước khi làm hàng loạt.
- Chỉ một nhân vật trên hình; truyện cười cần 2–3 nhân vật: thời gian render tăng theo số nhân vật.
- `retention-oracle`: Shorts nên cắt 1,2–2 s/shot ở đoạn mở; clip A/B giữ cắt cố định (4,7 s/shot) để so sánh công bằng.
