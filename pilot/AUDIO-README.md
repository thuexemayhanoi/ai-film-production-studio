# THE LISTENING WINDOW · âm thanh offline

Tái tạo soundtrack từ đúng một bản `shots.json`: `python make_pilot_audio.py --manifest shots.json --out .` (thêm `--wav` nếu muốn master PCM trung gian). Cần Python 3 + NumPy và FFmpeg/ffprobe có bộ lọc Flite (đã thử FFmpeg 7.1.6). Không tải model, không gọi dịch vụ giọng đọc hoặc API. FFmpeg và Flite là các phụ thuộc của môi trường, không được đóng gói trong phim.

- AX: Flite RMS xử lý bộ đàm; Mara: SLT; Iri: AWB. Lời thoại khớp bản shot manifest, không huấn luyện hoặc sao chép giọng cá nhân.
- Nhạc hợp âm, mô-típ ba nốt và tiếng bước chân, âm chuyển cảnh, tiếng rè, tiếng cổng đều do script tổng hợp bằng sóng/nhịp/ngẫu nhiên cố định. Toàn bộ nội dung phát sinh tại chỗ.
- `pilot-audio.m4a`: AAC 128 kb/s, stereo 48 kHz, 480 giây; `dialogue.srt`: phụ đề theo đúng mốc âm thanh; `pilot-audio-qa.json`: số liệu ebur128, mốc lời/hiệu ứng và kiểm tra thời lượng.
- Mức mục tiêu −15 LUFS-I, giới hạn true peak −1,8 dBTP ở bước master; số đo sau mã hóa trong JSON. Nhạc/foley hạ khoảng 13 dB quanh thoại. Cue voice dùng thời gian tuyệt đối `at_s`; cũng hỗ trợ `offset_s` tương đối tính từ đầu shot. Câu quá sát được báo lỗi hoặc tăng tempo tối đa 1,56×; kiểm tra mục tempo_adjustments trước khi khóa.
- Nguồn: [FFmpeg Flite filter](https://ffmpeg.org/ffmpeg-filters.html#flite), [Flite license](https://raw.githubusercontent.com/festvox/flite/master/COPYING).
