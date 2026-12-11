# Context tối thiểu — mở đầu mỗi phiên
Đây là studio phim offline, không phải Toon Universe đang chạy. Không nạp tất cả skill; chọn lane theo việc:
- Kịch bản/camera: DirectorSKILL bật tay; Vision chỉ tham khảo.
- 2D: manifest + renderer hiện có. 3D: Blender/Lemo. Motion graphics: Remotion.
- Audio/export: TTS local hoặc WAV gốc, FFmpeg. Chỉ TTS/ASR thứ hai nếu có lý do.
- Không dịch vụ trả phí, không secret, không upload source cho vendor, không cài global.
- Mở CHECKPOINT.md → tiếp bước còn thiếu. So hash trước khi rerender.
- Dùng lại visual ID và cue sheet. Script làm việc lặp. Một tác nhân mặc định.
- 3D (CP03): lane opt-in `runs/CP03-skills-3d/pipeline/`; skill ngoài chỉ mở qua `tools/skill_pick.py <lane>` (tối đa 3 tệp).
