# CP03 · Báo cáo A/B: "Tam đại con gà" 42 s (2026-12-12)

Cùng kịch bản (truyện cười dân gian, phạm vi công cộng), cùng 9 câu giọng VieNeu (người dẫn: Thiện Minh; anh đồ: Adam bựa), cùng nhân vật MPFB, cùng bối cảnh Poly Haven, cùng 24 khóa blocking, cùng 9 điểm cắt, cùng nhạc nền (pipa/guqin pluck tự tổng hợp), cùng thiết lập render (Cycles CPU 360×640, 6 mẫu, xuất 720×1280 H.264 BT.709, −14 LUFS).
**Trước** = `video-youtube/cine3d/blender/render_film.py` + `cine3d/tools/audio.py` nguyên trạng. **Sau** = lane CP03 (`runs/CP03-skills-3d/pipeline/`).

| Hạng mục | Phép đo | Trước | Sau | Kết luận |
|---|---|---|---|---|
| Kỹ thuật giao | qa_video (codec, BT.709, thời lượng, chớp, đứng hình, khung đen) | 13 pass, 0 warn, 0 fail | 13 pass, 0 warn, 0 fail | **SAME** |
| Giữ chân (retention-oracle) | Điểm /100 | 62 | 68 | **BETTER** |
| Giữ chân | Chuyển động đầu tiên (s) | 1.7 | 0.0 | **BETTER** |
| Giữ chân | Tổng đoạn chết (s, không chuyển động/không cắt) | 9.9 | 3.4 | **BETTER** |
| Nhịp | Shot TB (s) / số shot (cùng điểm cắt) | 4.67 / 9 | 4.2 / 10 | **SAME** |
| Nhịp | Vùng phẳng ≥ 6 s (chuyển động thấp + tiếng đều) | 0 | 0 | **SAME** |
| Khẩu hình | Tương quan miệng–giọng TB (4 câu) | 0.448 | 0.478 | **BETTER** |
| Khẩu hình | Lệch đồng bộ (khung 60 fps, âm = miệng sớm) | [-1, -3, -5, -2] | [0, 0, 0, 0] | **BETTER** |
| Mặt | Lớp cảm xúc / chớp mắt / liếc mắt / đầu | 7 trạng thái giữ cố định; chớp ngẫu nhiên; không liếc; đầu không theo thoại | 4 cảm xúc theo câu + 7 giữa câu; 13 chớp nghỉ + chớp trong câu; liếc mắt dẫn đầu quay; gật/nghiêng theo giọng | **BETTER** |
| Diễn xuất thân | Lớp craft trên cùng blocking 24 khóa | Mọi khớp đổi cùng lúc | 6 anticipation, 6 overshoot-settle, follow-through đầu 3 / tay 4 khung ±1 | **BETTER** |
| Góc máy | Khung 9:16, chuyển động máy | Nhắm tâm đầu (40 % trên trống); 2 máy di chuyển tuyến tính | Mặt 1/3 trên; tiêu cự theo lens_for_framing; 4 push-in + 2 dolly, xong trước cắt 8 khung; insert POV đọc xuôi | **BETTER** |
| Ánh sáng | Công thức lighting-lookdev | Đèn bàn + cửa sổ + fill | + portal cửa sổ, rim lạnh link nhân vật, catchlight theo máy, fill âm, bloom đèn, vignette, +0,5 EV | **BETTER** |
| Nhân vật | Lỗi asset-QA (profile render) | 6 lỗi (z-fighting tóc–da 218 cặp) | 4 lỗi (tóc–da 0 cặp; còn mắt 2 lớp, giày, răng) | **BETTER** |
| Âm thanh | SFX / nguồn | 9 SFX thủ tục (Lemo), không có tiếng gà | 14 SFX earshot (gà gáy, đồng xu, cửa, bước chạy, giấy, vải) đồng bộ khóa diễn | **BETTER** |
| Âm thanh | Nhạc dưới thoại | Hạ 8 dB theo hộp câu | Hạ 9 dB theo đường bao giọng + 3 lần ngắt nhạc trước câu chốt | **BETTER** |
| Âm thanh | Loudness / true peak | -14.2 LUFS / -1.5 dBTP | -14.1 LUFS / -1.5 dBTP | **SAME** |
| Render | s/khung (360×640, 6 mẫu, 1008 khung) | 6.08 | 5.74 | **BETTER** |
| Render | RAM đỉnh MiB / CPU % | 1560.8 / 187 | 1704.8 / 191 | **WORSE nhẹ (+9 % RAM)** |

## Kết luận
- **Đạt (đề nghị tích hợp, lane opt-in):** góc máy 9:16 (rig 3 đối tượng + lens_for_framing), mặt và khẩu hình (lipsync.py + bộ căn âm tiết Việt), lớp craft diễn xuất, look-dev nội cảnh, SFX earshot + mix theo đường bao giọng, QA nhịp (retention/rhythm), QA asset. Thời gian render không tăng (5,74 so với 6,08 s/khung), RAM +9 %.
- **Chưa đạt:** điểm giữ chân 68/100 vẫn thấp vì giữ cố định điểm cắt để so sánh (shot TB 4,2 s; Shorts nên 1,2–2 s ở đoạn mở), hook đến ở 2,4 s, một đoạn ít chuyển động 25,3–28,7 s, đoạn lặng 32,1–34,8 s (khoảng nghỉ hài có chủ ý nhưng nền quá nhỏ).
- **Còn yếu ở cả hai bản:** bối cảnh và trang phục hiện đại (đèn kim loại, áo sơ mi) không hợp truyện dân gian; tư thế "gãi đầu" đọc như giơ tay; chỉ một nhân vật trên hình; render thử 360×640.

## Lỗi tìm được trong quá trình thử (đã xử lý)
1. `anim_lib.key()/ease_move()` dùng API `Action.fcurves` đã bỏ ở Blender 5.x → runner tự key bằng `keyframe_insert`.
2. Đặt `sensor_width` 36 mm theo chiều ngang cho khung dọc làm toàn cảnh rộng 97° và tối → tính tiêu cự bằng `lens_for_framing` theo cỡ chủ thể.
3. Bloom ngưỡng 1,0 làm cháy da → ngưỡng 3,0 (chỉ đèn).
4. Insert trang sách bị lộn ngược và (ở bản trước) mờ hoàn toàn do lấy nét vào đầu → máy sau vai, lấy nét vào trang.
5. Nhân vật MPFB: z-fighting tóc–da 218 cặp, sai không gian màu → `fix_character_cp03.py` (6 → 4 lỗi, phần còn lại là thiết kế 2 lớp của mắt, giày, răng).
6. Catchlight gắn camera gây nhảy sáng 1 khung (f564) ở góc sát mặt bàn; không do che khuất, ngưỡng lấy mẫu hay compositor → bỏ catchlight cho góc đó, render lại 96 khung; quy tắc: chạy `qa_video` pops sau mọi đèn gắn camera.
7. Khẩu hình không có thời điểm từ lệch tới 6 khung → `vi_syllable_words.py`.

## Tệp
| Tệp | SHA-256 | Byte |
|---|---|---|
| Tam-dai-con-ga_TRUOC.mp4 | `b658dd5b6db6f458478715feaf07e59600421722b55378a30e100407843c38a7` | 9547711 |
| Tam-dai-con-ga_SAU.mp4 | `07dd24583c22a2da670c2372e32202f21b24834dc387ea49fe32e4b37e3af958` | 13819501 |
| Tam-dai-con-ga_SO-SANH.mp4 | `4b49ac5cdd1464d7cab2c48c08eee0d774d44120c04e6c67348259b273c449ce` | 8328177 |

MP4 không đưa vào Git. Kết nối Google Drive giới hạn khoảng 7 MB mỗi tệp nên 3 MP4 chưa lên Drive (đã gửi trực tiếp cho chủ kênh); trên Drive có báo cáo này và ảnh so sánh, thư mục "AI Film Production Studio – CP03 QA (2026-12-12)". Bằng chứng QA: `runs/CP03-skills-3d/evidence/`.
