# CP07-V3 · Nâng cấp toàn diện STUDIO-01 lên HQ (Blender Cycles CPU)

Trạng thái: **QA KỸ THUẬT PASS · NGHỆ THUẬT CHƯA ĐẠT** (Vision 4–6/10, mục tiêu 7–9). Chưa sản xuất hàng loạt.

## Mở ở đâu
| Bằng chứng | Tệp |
|---|---|
| 12 khung trích từ clip 30 s | `clip_frames_30s.jpg` |
| Trước/sau cùng góc (Three.js → Cycles) | `ba_A04_470.jpg`, `ba_A04_700.jpg`, `ba_A05_880.jpg`, `ba_A06_1000.jpg`, `ba_day_700.jpg` |
| Cận mặt 8 biểu cảm/khẩu hình | `faces_MAI.jpg`, `faces_ME.jpg`, `eye_fix_v2.jpg` |
| Toàn thân ngày/đêm/nghiêng | `body_MAI_ME.jpg` |
| QA kỹ thuật clip | `clip_qa_technical.json` |
| Bảng dựng (EDL) | `clip_edl.json` |
| Chấm 13 hạng mục (Claude Vision) | `vision_v3_scores.json` |

Clip MP4 (`/opt/hqwork/clip/HQ_A_30s.mp4`, 183 MB) **không đưa lên Git**: phim chưa phát hành.

## Clip diễn thử 30 s
- Đoạn khung 408–1127 của phim A60, 24 fps, 720 khung, render Cycles CPU **1600×900, 6 spp**, `--no-fog`.
- **Không phải render gốc 1080p.** Ảnh được upscale 1600×900 → 1920×1080 (lanczos) khi dựng.
- Thời gian render: 10:01–15:44 UTC (khoảng 5 giờ 45 phút trên 4 vCPU, dùng chung CPU với lô diễn viên), kể cả một lần container khởi động lại ở khung 791. `run_final.sh` bỏ qua các khung đã có. Độ sáng khung 788–791 đã kiểm tra liền mạch.
- Bước nhảy độ sáng duy nhất ở khung 984 là **điểm cắt cảnh** (đổi góc máy), đã xem trực tiếp, không phải lỗi render.

### QA kỹ thuật (`hq_assemble.py`): PASS
h264 1920×1080 · 24 fps · 720 khung · yuv420p · BT.709 (primaries/transfer/matrix) · AAC 48 kHz stereo · độ dài video = audio = 30,0 s · **−13,9 LUFS** · true peak **−1,7 dBTP** · không có khung đen · phụ đề NFC.

## Chấm nghệ thuật 13 hạng mục (Claude Vision, chấm riêng, không lấy trung bình)
| Hạng mục | Mục tiêu | Điểm | Ghi chú |
|---|---|---|---|
| Kiến trúc | 8 | 6 | chất liệu tốt hơn hẳn Three.js; không gian lặp, thiếu kết cấu mái/xà |
| Cây cối | 8 | — | clip không có ngoại cảnh |
| Đạo cụ | 8 | 5 | thưa, hình khối đơn giản |
| Khuôn mặt | 8 | 6 | da nhựa CG; MAI và ME khác nhau chưa rõ |
| Thân hình/trang phục | 8 | 5 | vải cứng không nếp; **áo lộ ngực, cần sửa** |
| Biểu cảm | 8 | 5 | sad/angry gần như neutral |
| Chuyển động | 7 | — | ảnh tĩnh không chấm được |
| Khẩu hình tiếng Việt | 7 | — | không có cận cảnh đang nói |
| Ánh sáng | 9 | 6 | có chất điện ảnh nhưng vùng tối bị bóp đen |
| Hiệu ứng kinh dị | 9 | 4 | chưa có beat dọa cụ thể |
| Máy quay | 8 | 4 | lạm dụng góc sau gáy, cột tiền cảnh che chủ thể |
| Âm thanh | 9 | — | số đo đạt chuẩn; ảnh không nghe được |
| Liên tục | 9 | 4 | màu áo nhảy giữa các shot dưới đèn khác nhau |

**Kết luận: QA kỹ thuật PASS không có nghĩa là đạt nghệ thuật.** Chưa hạng mục nào đạt mục tiêu.

## Việc cần làm tiếp (theo thứ tự)
1. **Phơi sáng:** thêm fill/rim mờ và khoá một độ phơi sáng cùng một LUT cho mọi shot.
2. **Trang phục:**
   - áo có lót, độ dày vải, cloth sim nhẹ;
   - khoá vật liệu áo theo bible để màu áo liên tục giữa các shot.
3. **Shot list:**
   - viết lại, có beat dọa (bóng lạ, ME sau lưng, cận mặt sợ);
   - đa dạng cỡ cảnh;
   - không để cột tiền cảnh che chủ thể.
4. **Thử nghe:** người thật nghe và chấm âm thanh, khẩu hình. Vision không thay được bước này.
