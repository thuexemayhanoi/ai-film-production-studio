# Giấy phép — Voice Director (kiểm tra 2026-12-11)

Chỉ thành phần ở cột **Dùng** = CÓ được tích hợp. Mục đích: phim thương mại, bật kiếm tiền YouTube.

| Thành phần | Phiên bản / commit | Giấy phép | Thương mại + YouTube | Dùng | Ghi chú |
|---|---|---|---|---|---|
| VieNeu-TTS (code, `vieneu`) | 3.8.7 | Apache-2.0 | Được | CÓ | Qua CLI `vtts` của skill `vieneu-tts`, không cài bản thứ hai |
| VieNeu-TTS-v3-Turbo (weights) | HF `pnnbao-ump/VieNeu-TTS-v3-Turbo` @ b5daee790b | Apache-2.0 (model card, không gated) | Được | CÓ | Ghi công: "Giọng đọc: VieNeu-TTS (Phạm Nguyễn Ngọc Bảo), Apache-2.0" |
| 25 giọng preset v3 (`voices_v3_turbo.json`) | trong gói 3.8.7 | Theo gói Apache-2.0 | Được | CÓ | Xem `references/audit.md` của skill |
| Giọng v2 Binh, Tuyen, Vinh, Doan, Ly, Ngoc | gói v2 | **CC BY-NC 4.0** | **Cấm** | KHÔNG | Không có trong `presets/voices.json` |
| MOSS-Audio-Tokenizer-Nano (codec VieNeu) | HF | Apache-2.0 | Được | CÓ | Phụ thuộc của VieNeu |
| Qwen3-TTS (code `qwen-tts`) | QwenLM/Qwen3-TTS @ 022e286, 0.1.1 | Apache-2.0 (LICENSE) | Được | CÓ | Cài `--no-deps`, bỏ gradio (chỉ dùng cho demo web) |
| Qwen3-TTS-12Hz-1.7B-CustomVoice | @ 0c0e3051f1 | Apache-2.0 (không gated) | Được | CÓ | Model mặc định cho tiếng Anh/đa ngữ, có `instruct` cảm xúc |
| Qwen3-TTS-12Hz-0.6B-CustomVoice | @ 85e237c12c | Apache-2.0 | Được | CÓ (dự phòng) | Nhanh hơn ~25 %, **không** nhận `instruct` |
| 9 giọng preset Qwen (aiden, ryan, vivian, serena, uncle_fu, dylan, eric, ono_anna, sohee) | trong weights | Apache-2.0 | Được | CÓ | Giọng do model sinh, không phải clone người thật |
| Qwen3-TTS VoiceDesign 1.7B / Base 0.6B (clone) | @ 5ecdb67327 / 5d83992436 | Apache-2.0 | Được | CHƯA | Chưa cần; clone giọng người thật chỉ khi có đồng ý bằng văn bản |
| agent-real-talk (rubykachu) | @ f474d00 | **Không có LICENSE** → mặc định giữ mọi quyền | Không được chép mã | Chỉ tham khảo kiến trúc | Không chép code, prompt hay tài liệu. Hai giọng mẫu `male-warm.wav`, `female.wav` không rõ nguồn: KHÔNG dùng |
| faster-whisper + model small (QA ASR) | có sẵn trong venv VieNeu | MIT | Được | CÓ | Chỉ để kiểm lỗi, phụ đề lấy từ kịch bản |
| Rhubarb Lip Sync | 1.14.0 | MIT | Được | CÓ | Khẩu hình A–H, X |
| PyTorch CPU | 2.15.0+cpu | BSD-3-Clause | Được | CÓ | venv riêng `/root/.cine3d/qwen-tts-venv` |
| transformers / accelerate | 4.57.3 / 1.12.0 | Apache-2.0 | Được | CÓ | Pin theo `pyproject` của Qwen3-TTS |
| FFmpeg (rubberband, loudnorm, sidechaincompress, libass) | bản hệ thống | LGPL/GPL (bản build) | Được dùng như công cụ | CÓ | Không phân phối lại binary |
| earshot (SFX thủ tục, không model) | 1.0.0 | xem venv earshot (đã duyệt trước đây) | Được | CÓ | SFX sinh bằng thuật toán, có seed |
| Nhạc nền thử `celshaded.ogg` | repo video-youtube | Tự sản xuất bằng ACE-Step (Apache-2.0) | Được | CÓ | |

## Những gì đã tham khảo từ agent-real-talk (chỉ ý tưởng, tự viết lại)
- Mỗi câu thoại là một clip riêng, có cache theo nội dung và giọng.
- Từ đệm/tiếng cười tách thành clip riêng, nhỏ hơn câu chính khoảng 2 dB.
- Khoảng nghỉ đổi lượt có quy tắc (nhanh/thường/đổi cảnh/chen ngang chồng tiếng).
- Kiểm tra lại bằng ASR, phụ đề lấy từ chữ kịch bản.
- Mix có ducking nhạc dưới lời thoại.

Mã nguồn `voice_director/` viết mới hoàn toàn. Không tệp nào sao chép từ agent-real-talk.

## Nghĩa vụ khi đăng YouTube
- Mô tả video ghi: "Giọng đọc: VieNeu-TTS (Apache-2.0), Qwen3-TTS (Apache-2.0, Alibaba Qwen)".
- Giọng tổng hợp giống người thật → bật nhãn "nội dung thay đổi/tổng hợp" của YouTube.
- Không clone giọng người thật nếu không có văn bản đồng ý.
