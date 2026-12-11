# Quy trình dựng phim 8–30 phút trên CPU

Ví dụ kỹ thuật dài 8 phút gồm 16 đoạn 30 giây, luân phiên hai cảnh quỹ đạo gốc Blender và Lemo. Cùng một đoạn thoại được lặp lại để kiểm đường ghép và cache. Mỗi ngôn ngữ có một track AAC và một track phụ đề mềm. Bản mẫu thử đường kỹ thuật, với độ phân giải 640×360 và 12 FPS.

## Từ kịch bản đến các tệp cảnh

1. Soạn kịch bản tiếng Việt và tiếng Anh, chốt Bible và camera. Dùng các mẫu DirectorSKILL cục bộ và `bridge/manifest_gate.py` để kiểm tra thứ tự cảnh, IDs, thời điểm thoại và bàn giao JSON.
2. Tổng hợp thoại bằng VieNeu-TTS v3 Turbo ONNX cho tiếng Việt và Kokoro 0.9.4 cho tiếng Anh. Đo trên waveform, ghi các khoảng phụ đề bằng mili giây và khóa thời lượng theo bản thoại dài hơn. Nếu có nhạc hoặc hiệu ứng, trộn/ducking vào bản WAV của từng ngôn ngữ trước khi đưa vào bước ghép. Giữ giấy phép cho giọng, model và từng tài sản trong CREDITS của tập.
3. Render hình từng cảnh 30–90 giây. Manim cho khoa học, HyperFrames cho whiteboard và chữ động, Remotion cho 2D/comic khi đáp ứng giấy phép, Blender và Lemo cho 3D hoặc các cảnh động bằng mã. ComfyUI là nguồn ảnh tĩnh tùy cảnh.
4. Tạo JSON theo `episode-test.json`. Mỗi cảnh cần `id`, `duration_s`, tệp `video`, hai tệp âm thanh `voice.vi`/`voice.en`, danh sách `cues.vi`/`cues.en` dạng `[bắt_đầu_ms, kết_thúc_ms, chữ]`. Các đường dẫn tính từ thư mục manifest. Với bản sản xuất SDR 1080p30, đặt `"video": [1920, 1080, 30]` và xác nhận màu SDR BT.709 từ các renderer trước khi ghép.
5. Ghép bản song ngữ và chạy QA local trong thư mục run.

```bash
python3 assemble.py episode-test.json episode
python3 tests/qa_master.py episode
```

Kết quả gồm `episode.mp4`, `vi.srt`, `en.srt` và `assembly.json`. Để dùng chung cache giữa hai bản dựng, truyền `--cache /đường/dẫn/cache-cảnh` cùng một thư mục đầu ra mới. Công thức hash gồm phiên bản FFmpeg, script, hai audio, hình, duration và preset hình. Cache kiểm SHA-256 khi dùng lại. Sửa chữ phụ đề không buộc mã hóa lại cảnh.

Sau ghép, kiểm cả hai bản WAV bằng Whisper, so với chữ đã duyệt và ghi WER theo ngôn ngữ. Xem các điểm cắt và đoạn đứng hình bằng `qa_video.py --cuts ...`, khai báo hold có chủ đích dựa trên storyboard. QA bản cuối đo lại LUFS và true peak sau mã hóa AAC, kiểm BT.709, phát nhanh, codec và cue. Với bản xuất riêng cho mỗi ngôn ngữ, có thể chọn track cần bằng FFmpeg `-map 0:v:0 -map 0:a:0 -c copy` cho tiếng Việt hoặc `-map 0:v:0 -map 0:a:1 -c copy` cho tiếng Anh, đi kèm SRT tương ứng.

## Tài nguyên và tái chạy

- Trên máy 4 vCPU, dùng 1–2 worker Chromium, 2–3 luồng cho tác vụ CPU và đo riêng từng nhóm trước khi chạy đồng thời. ComfyUI chiếm khoảng 6 GiB RSS ngay trong lần chạy; xếp hàng riêng khi xuất bản nặng. Các số đo CP03 thực hiện trong một lượt kiểm thử có chồng lấn tác vụ, vì vậy dùng chúng để lên lịch sơ bộ.
- Lưu model theo revision và checksum, giữ cache theo hash. Tách bước synth giọng, render cảnh, ghép AAC và QA để tiếp tục từ phần đã hoàn tất.
- Phiên tiếp nối bắt đầu từ checkpoint CP03 và chỉ đọc dòng công cụ cần trong Master Matrix cùng báo cáo CP02. Dùng script để đo thời lượng, số khung, lời thoại, hash và cache. Chi phí API của mẫu là 0. Quota và số token không có phép đo trong run này.
