# VS04a · Lát cắt A04 "Ngưỡng cửa" — đạo diễn, thoại, 3 máy đồng bộ, âm thanh

Cảnh A04 của phim BAIDAU_A60: MAI về nhà lúc tối, nhấc then, đẩy cửa, mang đèn
dầu vào đặt lên bàn, nhìn chiếc ghế của mẹ và nói "Mẹ ơi... con về rồi."
Dài 15 s (360 khung, 24 fps). Toàn bộ chạy CPU, chi phí runtime 0 USD.

## Kết quả (bản giao `out/A04_SLICE_V1.mp4`, không vào Git)

| Kiểm tra | Giá trị | Kết quả |
|---|---|---|
| Video | H.264, 1920×1080, 24 fps, yuv420p, 360 khung | PASS |
| Màu | bt709 primaries / transfer / matrix | PASS |
| Âm thanh | AAC 48 kHz stereo; dài bằng video (15,0 s) | PASS |
| Độ to | −14,0 LUFS (đích −14 ± 0,5) | PASS |
| True peak | −2,7 dBTP (giới hạn −1,5) | PASS |
| Khung đen | không có | PASS |
| Đồng bộ foley (9 cue) | lệch tối đa 0,0 khung (giới hạn 2) | PASS |
| Phụ đề ↔ thoại | lệch 0,0 khung | PASS |
| SRT | NFC, khớp kịch bản | PASS |

Bằng chứng: `evidence/qa.json`, `evidence/contact_a04_slice.jpg` (12 khung của bản
giao, gồm hai cú cắt f112 và f300), `evidence/split_3cam_sync.jpg` (3 máy cùng khung
50 / 170 / 340), `evidence/subtitles.srt`, `SHA256SUMS`.

## Quy trình (lệnh chạy lại)

```bash
# 0) Thoại: VieNeu-TTS v3 Turbo ONNX int8, preset "Trúc Ly" (giọng nữ miền Bắc có sẵn,
#    không nhân bản giọng người thật). Cài ngoài HOME tại /opt/vieneu-tts.
VIENEU_TTS_HOME=/opt/vieneu-tts /opt/vieneu-tts/venv/bin/python \
  ../video-youtube/vendor/vieneu-tts/scripts/vieneu_tts.py say "Mẹ ơi... con về rồi." \
  -o runs/VS04a-a04-slice/audio/mai_A04_L01.wav --voice "Trúc Ly"      # 1,94 s, ~3 s
# 1) Diễn: performance → compiled (kiểm tra SET_MISMATCH, mốc, va chạm)
python3 studio/virtual/director/performance.py compile films/BAIDAU_A60/performances/A04.json \
  -o films/BAIDAU_A60/performances/A04.compiled.json
# 2) Khẩu hình từ dạng sóng thoại
python3 studio/virtual/post/sound.py lipsync --wav runs/VS04a-a04-slice/audio/mai_A04_L01.wav \
  --start-s 13.0 --actor MAI --fps 24 -o films/BAIDAU_A60/audio/A04_lipsync.json
# 3) Cue âm thanh lấy thẳng từ bộ giải (bước chân, then, bản lề, đặt đèn)
node studio/virtual/post/export_cues.mjs films/BAIDAU_A60/shots/A04_CAM_FOLLOW.json \
  runs/VS04a-a04-slice/cues_A04.json
# 4) Render: mỗi máy một dải khung theo EDL (1080p), cùng một hàm tư thế theo khung
#    Dải khung là [start, end); thư mục đặt tên hd_<CAM>_<start> để assemble.py tìm thấy
node studio/virtual/render/render.mjs shot films/BAIDAU_A60/shots/A04_CAM_INSIDE.json \
  --width 1920 --height 1080 --quality high --start 112 --end 300 \
  --out runs/VS04a-a04-slice/hd_CAM_INSIDE_112
# 5) Dựng + mix + master + mã hoá, rồi QA
python3 studio/virtual/post/assemble.py --edl films/BAIDAU_A60/edit/A04_slice.edl.json \
  --frames-root runs/VS04a-a04-slice --out runs/VS04a-a04-slice/out
python3 studio/virtual/post/film_qa.py --edl films/BAIDAU_A60/edit/A04_slice.edl.json \
  --mp4 runs/VS04a-a04-slice/out/A04_SLICE_V1.mp4 --cues runs/VS04a-a04-slice/cues_A04.json \
  --sound films/BAIDAU_A60/edit/A04_sound.json --srt runs/VS04a-a04-slice/out/subtitles.srt \
  -o runs/VS04a-a04-slice/out/qa.json
```

Các lệnh trên đã đối chiếu với tham số thật của từng script.

## Thời gian đo trên 4 vCPU, không GPU

| Bước | Thời gian |
|---|---|
| Thoại VieNeu (1,94 s audio) | ~3 s, RTF 0,7 |
| Preview 3 máy 960×540 × 360 khung | 35,7 / 37,6 / 30,7 s |
| HD theo EDL: FOLLOW 0–112 / INSIDE 112–300 / FOLLOW 300–360 | 33,4 / 56,6 / 17,8 s |
| Mix + master + mã hoá + QA | < 30 s |

## Lỗi đã gặp và cách sửa

1. **Độ to −17,8 LUFS khi dùng loudnorm 2 lượt.** LRA đầu vào 24,6 LU vượt đích nên
   loudnorm tự chuyển sang chế độ động. Đã thay bằng tăng ích tuyến tính đo bằng ebur128.
2. **True peak +0,2 dBTP sau khi mã hoá.** Mix có crest factor lớn (nền đêm rất nhỏ, tiếng
   then/bước chân rất gắt) nên cần +6 dB, đẩy đỉnh vượt ngưỡng; alimiter ở 48 kHz chỉ chặn
   sample peak. Sửa ở 2 chỗ:
   - Cân lại mix: foley −7 dB, nền −6 dB, thoại giữ nguyên. Gain cần thiết giảm còn 1,1 dB.
   - Limiter chạy ở 192 kHz (gần true peak), chừa 1 dB cho AAC.
3. **Chạm tay sai số 28,7 cm, chạm cột −1,3 cm, NaN ở mốc đèn** (đã sửa ở VS03, set 1.0.1).

## Ghi chú đạo diễn (không phải lỗi, xem lại khi dựng Film A)

- f112: cắt vào máy trong nhà khi cánh cửa còn che MAI, ánh đèn lọt vào trước. Đây là nhịp
  chờ người bước vào có chủ ý. Nếu muốn MAI xuất hiện ngay thì dời cắt sang khoảng f124.
- f300: MAI quay nhìn ghế (look_at) làm đổi trục hành động. Hướng mắt ở cả hai máy đều về
  trái màn hình nên không gây giật trục.
- Khuôn mặt vẫn là kiểu tạo hình cách điệu (một khối cầu biến dạng); khẩu hình mở/đóng
  theo RMS, chưa theo âm vị.

## Không vào Git

`frames_*`, `hd_*`, `*.mp4`, `*.wav`, `audio/*_vieneu/` sinh lại được bằng các lệnh trên.
Phim chưa phát hành không được đưa lên mạng.
