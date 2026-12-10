# Quy trình sản xuất phim 8–30 phút trên CPU (số đo CP02)

Bổ sung cho `WORKFLOW-8-30.md` của CP01. Các bước khóa kịch bản, Bible và manifest vẫn giữ nguyên. File này thêm hai thứ: công cụ nào dựng lane nào, và thời gian render đo được trên 2 vCPU / 6 GB RAM.

## 1. Tốc độ đo được (1080p30, 2 vCPU)

| Công cụ | Phép đo | Hệ số so với thời lượng phim | 10 phút phim cần khoảng |
|---|---|---|---|
| Manim 0.22.1 | 35 s phim → 28 s render | 0,8× | 8 phút |
| HyperFrames 0.10.30 | 30 s phim → 49 s render | 1,6× | 16 phút |
| Remotion 4.0.549 | 40 s phim → 123 s render | 3,1× | 31 phút |
| FFmpeg (ghép, master) | 30 s → 15 s (mã hóa lại); master âm thanh 3 s | 0,1–0,5× | 1–5 phút |
| VieNeu-TTS v3 Turbo int8 | RTF 0,62 | 0,62× thời lượng thoại | 6 phút |
| Kokoro (ONNX) | 28,3 s → 20,6 s, tính cả nạp model | 0,73× | 7 phút |
| Kokoro (SDK PyTorch) | RTF 1,02 khi CPU đang build | ~1× | 10 phút |
| whisper.cpp large-v3-turbo-q5 (tiếng Việt, QA) | RTF 2,0 | 2× | 20 phút (tùy chọn) |
| whisper.cpp base (tiếng Anh, QA) | RTF 0,15 | 0,15× | 1,5 phút |
| Ảnh AI SD 1.5 512×512, 20 bước | ComfyUI 229 s/ảnh (RAM 6 GB); sd.cpp 643 s/ảnh (RAM 1,9 GB) | Tính theo số ảnh | 40 ảnh chính ≈ 2,5 giờ (ComfyUI) đến 7 giờ (sd.cpp) |

Các con số trên đo trên clip ngắn. Phim dài phải tách cảnh 30–90 s, render từng cảnh rồi ghép bằng FFmpeg. Thời gian thực tế phụ thuộc độ phức tạp của cảnh. Đo lại khi đổi preset.

## 2. Chọn lane theo thể loại

| Thể loại | Hình chính | Lớp chữ, chú thích | Giọng | Ghi chú |
|---|---|---|---|---|
| 2D | Remotion (asset theo ID trong Bible) hoặc renderer 2D của CP01 | Remotion | VieNeu (Việt), Kokoro (Anh) | Remotion chậm nhất (3,1×). Tách cảnh, render qua đêm |
| 3D | Blender/Lemo-Opuscar theo CP01 | HyperFrames cho tiêu đề | VieNeu / Kokoro | CP02 không đo 3D. Không suy tốc độ 3D từ số 2D |
| Manga | Panel do người vẽ hoặc đã duyệt; ảnh SD 1.5 chỉ làm nháp | Remotion: khung panel, bong bóng thoại, pan/zoom | Nhiều giọng preset | Không dùng nhân vật có bản quyền |
| Comic History | Remotion panel (T03 đã thử) | Chú thích nguồn trong mô tả | VieNeu | Bảng nguồn cho mỗi niên đại, tên người, địa danh. Ghi rõ cảnh nào là minh họa |
| Whiteboard | HyperFrames nét SVG (T04, T11) hoặc skill `whiteboard-video-factory-ultra` có sẵn | Cùng công cụ | VieNeu / Kokoro | Giữ nét vẽ chạy liên tục để không có đoạn đứng hình > 1 s |
| Khoa học | Manim (T02, T10) | HyperFrames tiêu đề | VieNeu / Kokoro | Nhanh nhất (0,8×). Công thức không cần LaTeX: dùng `Text` |
| Lịch sử | Lane Comic History + bản đồ | Remotion / HyperFrames | VieNeu | Tách tư liệu thật và tái dựng. Ảnh tư liệu phải có giấy phép |
| Nhiều tập | Lane của thể loại chính | Template chung | Giữ một giọng cho mỗi nhân vật | Bible, ID và hash dùng chung. Mỗi tập một thư mục run riêng |

## 3. Các bước cho một tập phim

1. **Kịch bản và shot list.** Dùng DirectorSKILL (bật tay). Xuất `shots.json`: ID cảnh, thời lượng, camera, lời thoại, SFX.
2. **Thoại trước, hình sau.** Sinh giọng bằng VieNeu hoặc Kokoro, lấy thời lượng thật từ `timeline.json` / `manifest.json`, rồi chỉnh thời gian của hình theo giọng (cách làm của T11).
3. **Dựng từng cảnh 30–90 s** bằng lane đã chọn. Mỗi cảnh có hash đầu vào. Đầu vào không đổi thì không render lại.
4. **Nhạc.** Nhạc tự tổng hợp (sox), nhạc tự sáng tác, hoặc WAV ACE-Step v1.5 làm trên máy GPU. Ghi giấy phép vào `CREDITS`.
5. **Ghép và master bằng FFmpeg:** nối cảnh, trộn thoại/nhạc có ducking, loudnorm −14 LUFS / −1,5 dBTP, tag màu BT.709, `+faststart`.
6. **Phụ đề:** dùng chữ kịch bản (đúng 100 %). Whisper chỉ dùng để kiểm tra lại. Giao `.srt` riêng và kèm luồng phụ đề mềm.
7. **QA tự động:** `probe.py` (đúng spec) và `qa_video.py --cuts <các điểm cắt>` (chớp hình, đứng hình, tag màu, độ dài âm thanh). PASS mới được giao.
8. **Checkpoint:** ghi hash, log render, thời gian, RSS vào thư mục run của tập. Không ghi đè tập cũ.

## 4. Giới hạn của máy 2 vCPU / 6 GB

- Không chạy song song ComfyUI với build hoặc render nặng: CP02 đã bị kernel dừng tiến trình vì hết RAM khi làm vậy.
- Không chạy ACE-Step (8,28 GB weights).
- Ảnh AI rất chậm trên CPU. Phim dài nên dùng hình vector, vẽ bằng code (SVG, canvas, Manim). Ảnh AI chỉ cho vài khung hình chính, hoặc làm trên máy GPU.
- Video ≥ 8 phút: render qua đêm theo từng cảnh, có checkpoint, để không phải làm lại từ đầu khi bị ngắt.
