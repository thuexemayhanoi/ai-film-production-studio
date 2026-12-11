# CP03 · Báo cáo thử nghiệm đạo diễn giọng nói (2026-12-12)

Máy: 2 vCPU (AVX-512 VNNI), ~7 GB RAM, không GPU. Repo đích: `thuexemayhanoi/ai-film-production-studio`
(`shophn/ai-film-production-studio` không truy cập được từ phiên này).

## Bài thử 60 giây · "Thầy đồ tiếp khách Tây" (kịch bản viết mới)
5 nhân vật: KE (kể, VieNeu Thiện Minh = "Anh Khôi" trên card), THAY (Hải Đăng = "Minh Quân"), TI (Xuân Vĩnh),
CO (Trúc Ly), JOHN (tiếng Anh, Qwen3 Ryan). 14 câu, 59,4 s, 2 SFX, nhạc nền thủ tục.

| Chỉ số | Kết quả |
|---|---|
| QA | **PASS** |
| CER trung bình (ASR round-trip) | 0.044 · câu lỗi: không |
| Tự retake | retake line 2 take 2: CER 0.278 -> 0.194; retake line 6 take 2: CER 0.226 -> 0.0; retake line 2 take 3: CER 0.194 -> 0.139 |
| Master WAV / AAC | -14.6 LUFS, -2.0 dBTP / -14.7 LUFS, -1.8 dBTP |
| Tương quan miệng–âm lượng (60 fps) | KE 0.74, THAY 0.76, TI 0.8, JOHN 0.64, CO 0.72; miệng mở khi nói 77–89 %, khi im 0–4 % |
| Lip-sync QA | 14 câu; 1 câu có 1 lần giật hàm → làm mượt median 3 khung trong mouth.json |
| Tốc độ đọc (trung vị) | 3.725 từ/s |
| Animatic kiểm đồng bộ | `preview.mp4` 1280x720 H.264 BT.709 + AAC 48 kHz: probe.py OK, film_qa PASS (WARN đứng hình: animatic tĩnh, đúng dự kiến) |

## Hiệu năng
| Lần chạy | Thời gian | RSS đỉnh | Cache |
|---|---|---|---|
| Lạnh (cache trống) | 228 s | 5,0 GB | 0/14 |
| Ấm (cache đủ) | 25 s | 0,55 GB | 14/14 |
| Sửa 1 câu tiếng Anh | 68 s | – | 13/14 |
| Batch tập 1 + tập 2 (5 câu mới) | 100 s | 4,7 GB | tập 1 14/14 |

Engine (lần lạnh): vieneu-v3-turbo: 11 câu, tổng hợp 20.3 s cho 33.0 s âm thanh (RTF 0.62), qwen3-tts: 3 câu, tổng hợp 103.1 s cho 17.7 s âm thanh (RTF 5.82), vieneu-v3-turbo: 2 câu, tổng hợp 3.5 s cho 5.4 s âm thanh (RTF 0.65), vieneu-v3-turbo: 1 câu, tổng hợp 1.3 s cho 1.8 s âm thanh (RTF 0.72).
Chạy lại lạnh cho kết quả giống hệt (CER, retake): tái lập được nhờ seed theo khoá nội dung.

## Nhất quán giọng
Tập 2 cùng series `afps-test`: KE, THAY, TI, JOHN giữ đúng giọng; kịch bản tập 2 cố đổi THAY sang `Ngọc` → sổ vai giữ
Hải Đăng và ghi cảnh báo (`--recast` mới đổi).

## Giới hạn
Xem `voice/README.md` mục "Giới hạn thực tế". Âm thanh/video thử ở Drive, không ở Git.
