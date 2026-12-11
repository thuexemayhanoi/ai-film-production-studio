# CP03 · Kiểm thử runtime CPU trong Codex Cloud

CP03 dùng nghiên cứu CP02 và bản Studio tại `main@9f0278780ce04f4895b9c9c47b2559db55eb59`. Đã đối chiếu 60 blob với Git tree rồi đọc Master Matrix, báo cáo, workflow, bộ cài và QA của CP02. Môi trường mới là Debian 13.7, AMD EPYC với quota 4 vCPU, 16 GiB RAM cgroup, 30 GiB trống ban đầu và không thấy GPU. Runtime ở workspace riêng. Lượt thử dùng tài sản cục bộ, chi phí API 0 đồng.

## Kết quả đo

| Công cụ | Runtime | Phép thử | Kết quả QA |
|---|---|---|---|
| Manim 0.22.1 | PASS | 35 giây 1080p30, dựng 49,46 giây | FAIL QA hình vì 6 khoảng hold từ mẫu CP02. Đã bổ sung BT.709 và faststart bằng remux |
| HyperFrames 0.10.30 | PASS | 31 giây 1080p30, render riêng 72,4 giây; 213,99 giây gồm chờ lock | FAIL QA hình vì 8 khoảng chuyển động dưới ngưỡng freeze của mẫu whiteboard. Không chớp đen |
| Remotion 4.0.549 | PASS | 40 giây 1080p30, dựng 125,82 giây | PASS QA hình, một cảnh báo thiếu audio của mẫu hình. Điều kiện thương mại còn phụ thuộc đối tượng sử dụng |
| Blender 4.3.2 | PASS | 360 khung trong 25,34 giây, xuất 30 giây 480×270 | PASS kỹ thuật render. Một sample mỗi khung dùng cho kiểm CPU nên hình có nhiễu |
| Lemo-Opuscar 2.0.0 | PASS | 360 khung trong 32,23 giây, xuất 30 giây 640×360 | PASS render cảnh Canvas tự viết. Tag chính thức là `2ef41cc`, khác SHA `439b98af` ghi trong ghi chú CP01 |
| DirectorSKILL 2.1.0 | PASS | 45 tệp đầu vào khớp hash, manifest 3 cảnh/30 giây được bridge chấp nhận | PASS QA bàn giao. Bản hướng dẫn cục bộ giới hạn vào renderer offline |
| VieNeu-TTS v3 Turbo INT8 | PASS | Synth 16,520 giây trong 9,43 giây, ghép mẫu MP4 30 giây | PASS waveform và lời thoại Việt trên mẫu |
| Kokoro SDK 0.9.4 | PASS | Synth 21,375 giây trong 36,55 giây, ghép mẫu MP4 30 giây | PASS waveform và lời thoại Anh trên mẫu |
| whisper.cpp `1cffd26` | PASS | Chạy trên 30 giây mỗi ngôn ngữ, bản Việt 69,38 giây và bản Anh 3,87 giây | WER 0% trên 57 từ tiếng Việt và 45 từ tiếng Anh sau chuẩn hóa dấu câu/chữ hoa |
| ComfyUI `9088485` | PASS | SD 1.5 512², 20 bước trong 475,59 giây, RSS đỉnh 6,60 GiB. Ghép ảnh thành clip 30 giây | PASS ảnh và MP4. Helper CP02 trả lỗi sau khi suy luận vì tìm tệp trong sai thư mục, đã lấy ảnh từ output server và sửa đường dẫn trong helper CP03 |
| FFmpeg 7.1.5 Debian | PASS | Mẫu 30 giây dựng và giải mã trong 4,90 giây; ghép master 8 phút | PASS codec/mux/decode. Dùng bản hệ thống có sẵn, khác 6.1.1 / 7.1.6 của CP02 |

Hai script QA từ `media-production-skills` và `agents-video-editing-skills` đã chạy độc lập. Master Matrix ghi đủ 19 nguồn CP02, hai công cụ Blender/Lemo ngoài bảng CP02 và phép thử pipeline. Các mục tham chiếu được xếp BLOCKED ở cột runtime CP03 khi chưa chạy lại. `stable-diffusion.cpp` giữ bằng chứng CP02, ComfyUI là lane ảnh đã kiểm ở CP03. ACE-Step giữ BLOCKED do phần cứng. Các phiên bản và khóa phụ thuộc được ghi trong `qa/dependencies/`. Số đo trong run có chồng lấn tải CPU; RSS là peak của tiến trình được đo, không phải tổng RAM mọi tiến trình con.

## Bản ghép song ngữ 8 phút

`assemble.py` nhận danh sách cảnh 30–90 giây và tổng thời lượng 8–30 phút. Phép thử là bản kỹ thuật gồm 16 đoạn 30 giây lặp từ hai cảnh quỹ đạo, với 14 lần dùng cache. Ghép, đo loudness, mã hóa AAC và giải mã kiểm tra toàn bộ mất 83,92 giây. MP4 dài 480,000 giây, H.264/yuv420p/BT.709/faststart, hai track AAC stereo 48 kHz, hai track phụ đề mềm và 64 cue mỗi SRT. Đây là cùng một nội dung thử lặp lại, với hai track thoại tương ứng.

QA sau AAC của lần đầu phát hiện true peak −1,24 dBTP tiếng Việt và −1,38 dBTP tiếng Anh. Sau khi đặt mục tiêu trước encode −2,2 dBTP, kết quả đạt −14,23 LUFS / −1,95 dBTP (VI) và −14,39 LUFS / −1,99 dBTP (EN). Xem `qa/episode-master.json` và `qa/episode-master-first-aac.json`.

## Kiểm tra cài đặt và quyền sử dụng

- **Cô lập và pin.** Các gói Node cài với `--ignore-scripts`, tắt telemetry trong lượt render. Dùng Chromium hệ thống. HyperFrames và Remotion cần chạy qua môi trường cho phép Chromium mở Crashpad/loopback sau lỗi sandbox đầu tiên. `npm audit --omit=dev` trả 0 cảnh báo cho ba lockfile HyperFrames, Remotion và Lemo tại thời điểm chạy. Đã dùng kết quả rà mã CP02 và đối chiếu nguồn được kích hoạt ở CP03; kết quả npm chỉ bao phủ gói Node.
- **Remotion.** License 4.0.549 cho phép đánh giá phi thương mại và quy định miễn phí cho cá nhân, tổ chức phi lợi nhuận và doanh nghiệp tối đa 3 nhân viên. Kết quả CP03 là đánh giá kỹ thuật. Skill `remotion-dev/skills` vẫn BLOCKED đóng gói vì nguồn được ghi ở CP02 thiếu LICENSE. [Điều khoản 4.0.549](https://github.com/remotion-dev/remotion/blob/v4.0.549/LICENSE.md)
- **Lemo.** Code bộ render là MIT. Docs/prompts dùng CC BY-NC với quyền bổ sung làm phim của mình hoặc khách hàng, có giới hạn về phân phối; demo và tài sản bên thứ ba có điều khoản riêng. Mẫu CP03 dùng cảnh gốc cùng helper runtime. [LICENSE](https://github.com/lemomo-ai/lemo-opuscar/blob/v2.0.0/LICENSE)
- **TTS và ASR.** Ghim model card chính thức theo revision và kiểm hash lfs/git blob của tệp đã tải. Model và giọng preset VieNeu/Kokoro có Apache-2.0; thử bằng preset có sẵn. Codec OpenMOSS Apache-2.0, gói spaCy khớp checksum và Whisper base/turbo khớp hai SHA-256 CP02. [VieNeu](https://huggingface.co/pnnbao-ump/VieNeu-TTS-v3-Turbo) · [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) · [Whisper](https://huggingface.co/ggerganov/whisper.cpp)
- **Ảnh.** ComfyUI GPL-3.0 chạy CPU trên loopback, tắt partner nodes và toàn bộ custom nodes. Weights safetensors khớp SHA-256 CP02. SD 1.5 CreativeML OpenRAIL-M có các điều kiện sử dụng cần giữ khi dùng thương mại. Không có OOM kill trong lượt thử. [Model SD 1.5](https://huggingface.co/Comfy-Org/stable-diffusion-1.5)
- **FFmpeg, Blender.** Dùng binary của môi trường. FFmpeg build Debian bật GPL. Giấy phép binary và quyền đối với tài sản nguồn được kiểm riêng. [FFmpeg](https://ffmpeg.org/legal.html) · [Blender](https://www.blender.org/about/license/)
