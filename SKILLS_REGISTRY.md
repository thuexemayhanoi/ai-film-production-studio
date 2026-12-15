# SKILLS_REGISTRY · Đọc đúng lane

PASS tham chiếu khác PASS runtime. BLOCKED gồm không cần cài, chưa đủ quyền/license/phần cứng hoặc chưa chạy. FAIL chỉ ghi khi có bằng chứng.

## 19 nguồn đã pin

- [wuwangzhang1216/DirectorSKILL](https://github.com/wuwangzhang1216/DirectorSKILL/tree/c65ae0d14457053efb1e354c7e7f7e120d97fad1) · 2.1.0 · MIT. **PASS · cài local 45 tệp đã duyệt**. PASS kế hoạch/manifest; không phải renderer. Bật tay; loại CI, adapter không được quyền gọi vendor; giữ LICENSE.
- [dunkeyyfong/ai-film-director](https://github.com/dunkeyyfong/ai-film-director/tree/eeb6da7bf61efe0c12711f152ac74a068c1817f6) · Không ghi trong manifest · MIT. **PASS · tham chiếu Bible và QA**. Không kích hoạt; trùng DirectorSKILL. Prompt cho vendor chỉ tham khảo, không upload.
- [salomonMuriel/media-production-skills](https://github.com/salomonMuriel/media-production-skills/tree/6ba42845c9d355776fb10091e47ee32e035509fc) · 1.0.0 plugin · MIT. **PASS · tham chiếu kịch bản**. Không chạy script; trùng đạo diễn/audio. Vendor ElevenLabs, OpenAI, OpenRouter không được phép tự gọi.
- [iamaanahmad/agents-video-editing-skills](https://github.com/iamaanahmad/agents-video-editing-skills/tree/46b6dc3e4f8a5e2104d18ac13190d0d8a2fea932) · 0.1.0 · MIT + NOTICE. **PASS · tham chiếu FFmpeg và QA**. Không chạy installer; FFmpeg độc lập PASS. Installer có thể sửa nhiều thư mục agent và AGENTS/CLAUDE; giữ NOTICE.
- [madhavsomani/animation-skills](https://github.com/madhavsomani/animation-skills/tree/d2b562dd4a0aa1a8cf7d6a35b6719318cf372c51) · Không ghi trong manifest · MIT. **PASS · tham chiếu recipe**. Không kích hoạt / không gọi vendor. Không dùng media demo hoặc lệnh upload, ElevenLabs/HeyGen.
- [MuhammadaliMS/motion-video-director](https://github.com/MuhammadaliMS/motion-video-director/tree/d8ce6302ae023494fa9ebe69fabd6a3eb75e9d16) · Pin SHA · Chưa tìm được license cho wrapper. **BLOCKED · không sao chép/active**. Chưa thử. Cinetic MIT riêng không cấp quyền cho toàn wrapper.
- [jdjf39/video-creator-skills](https://github.com/jdjf39/video-creator-skills/tree/14eff9f5a5d65470d9c3151d13a8aa96a8ef6968) · Pin SHA · Root MIT; Cinetic MIT; Motionmaxxing Apache-2.0. **PASS · tham chiếu chọn lọc**. FAIL điều kiện an toàn installer; không chạy. Installer có thể xóa thư mục skill trùng và gọi npx global không ghim.
- [vercel-labs/skills](https://github.com/vercel-labs/skills/tree/2e23a462e251c5a93cb136196e6b01be07e3e748) · 1.10.1 · MIT. **BLOCKED · không cần CLI cài hàng loạt**. Chưa chạy. Installer có telemetry mặc định, scope chung, fallback xác thực; chỉ copy tay có whitelist.
- [heygen-com/hyperframes](https://github.com/heygen-com/hyperframes/tree/221e7ce5fe2a79fe3d23cfb86aac122c4f796a07) · 0.10.31 · Apache-2.0. **BLOCKED · chưa cài CLI trùng Remotion**. Chưa chạy CLI; Dot có skill tham chiếu. Không dùng beacon, bộ nhớ cá nhân, hosted/cloud hoặc global install.
- [remotion-dev/skills](https://github.com/remotion-dev/skills/tree/95b307d6c8b2de01548b5c8f8a1e396c18c83bbd) · 4.0.549 · Không thấy LICENSE trong repo ghim. **BLOCKED · không đóng gói bản skill**. Sample renderer riêng 30 s PASS; renderMedia native FAIL. Giấy phép của engine là riêng: kiểm điều kiện free/nhóm người dùng. Dùng bridge gốc.
- [savepong/code-motion-skill](https://github.com/savepong/code-motion-skill/tree/c0215dbc8c923016e66deffdba3c2e9655442370) · Pin SHA · MIT code/docs. **BLOCKED · không chạy đường mặc định**. Chưa chạy; overlap motion/audio. Edge TTS nối mạng, fallback ElevenLabs có thể tốn phí; asset/voice có quyền riêng.
- [ManimCommunity/manim](https://github.com/ManimCommunity/manim/tree/637c86fd63af247eee6adde55fb9280a8e2ac422) · 0.22.1 · MIT; giữ hai notices. **BLOCKED · đợi case toán cần**. Chưa chạy; thiếu phụ thuộc Cairo/AV. CPU Cairo có thể phù hợp với Whiteboard toán; chưa đo RAM/tốc độ.
- [FFmpeg/FFmpeg](https://github.com/FFmpeg/FFmpeg/tree/f5326266c916fea1288df0957d09de293f14adec) · Binary đã dùng 7.1.6; Git upstream riêng · LGPL/GPL tùy build; bản thử GPL. **PASS · dùng sẵn, không build trùng**. PASS 30.021 s synthetic + 45 s pilot + MP4 480 s. Không đóng gói binary; H.264/AAC đã probe, quyền media tách khỏi engine.
- [Comfy-Org/ComfyUI](https://github.com/Comfy-Org/ComfyUI/tree/9088485f9e8b7df968a10e4a5d6b80266285e596) · 0.48.0 · GPL-3.0 code; model riêng. **BLOCKED · pilot không cần sinh ảnh**. Chưa chạy; CPU chạy chậm. Tắt custom/partner nodes; offline app không thay cho chặn egress; không bind công khai.
- [leejet/stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp/tree/50caf6d45204e2abf81c257c2eb625309afc3b3a) · Pin SHA; version lấy Git · MIT code, model độc lập. **BLOCKED · chưa chọn model theo case**. Chưa chạy; RAM/tốc độ theo weights. SD1.5 mẫu là OpenRAIL-M có điều kiện; không chạy launcher hoặc tải model không rõ nguồn.
- [pnnbao97/VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS/tree/e5013a1cadc2c754e292edc89bc7da0abfb42c96) · 3.8.7 · Apache-2.0 code; Nano/Turbo chính thức có quyền output thương mại với giọng preset. **BLOCKED · chờ test runtime tiếng Việt**. Chưa thử. Nano ONNX là ứng viên CPU. Chỉ giọng stock có phép; không clone giọng; không cài multi-index mặc định.
- [hexgrad/kokoro](https://github.com/hexgrad/kokoro/tree/dfb907a02bba8152ca444717ca5d78747ccb4bec) · 0.9.4 · Apache-2.0 code và Kokoro-82M chính thức. **BLOCKED · chưa chạy SDK ghim**. Chưa thử SDK này; Flite offline đang PASS. PyTorch SDK tự tải voice/model; không chạy auto-fetch; ONNX cũ không chứng minh SDK ghim.
- [ACE-Music/ACE-Step](https://github.com/ACE-Music/ACE-Step/tree/1bee4c9f5b43e30995f8d4d33b3919197ce1bd68) · 0.2.0 SDK v1, không phải 1.5 · Apache-2.0 code và model v1 chính thức. **BLOCKED · CPU chưa đạt yêu cầu**. Chưa thử runtime mới. CPU offload không phải benchmark CPU; không bật Gradio share; kiểm nguồn nhạc.
- [ggml-org/whisper.cpp](https://github.com/ggml-org/whisper.cpp/tree/1cffd26ecde93c58913779ba22f66c90afc60ebd) · 1.9.6-dev · MIT code và bản chuyển đổi chính thức. **BLOCKED · chưa có CLI/weights đã kiểm**. Chưa chạy; pilot dùng SRT theo cue đã biết. Ưu tiên release ổn định, model có hash, không ghi âm microphone hoặc mạng.

## Inventory thực tế
- DirectorSKILL v2.1.0: 45 tệp project-local, kích hoạt tay. Vision Art Creator 1.3.1 (HEAD 9b93d243): 29 tệp tham khảo; không chạy installer.
- Blender 4.3.2, Python 3.12.16, Node 24.22.3, FFmpeg 7.1.6 + Flite và Pillow 13 có sẵn trong Dot Cloud.
- Lemo-Opuscar 2.0.0 439b98af đã thử lab riêng. Không xác minh được Lemon Video/Claude đang chạy bên ngoài.
- Remotion engine 4.0.549 có lock, tắt lifecycle scripts. [Điều khoản miễn phí](https://www.remotion.dev/pricing) theo đối tượng đủ điều kiện. Player PASS, native renderMedia FAIL ở interface.
- CPU logic thấy 9; RAM khoảng 9,7 GiB; không xác minh GPU. Không giọng clone, mua model, script upload hoặc publish.

## CP02 · Runtime CPU 2 vCPU / 6 GB (2026-12-10)

Phần CP01 bên trên giữ nguyên. CP02 chạy trên máy khác, yếu hơn, và cập nhật trạng thái **runtime** bằng bằng chứng mới. Chi tiết: `runs/CP02-runtime-cpu/RUNTIME_REPORT.md`; số đo: sheet `CP02_*` trong MASTER_MATRIX.xlsx.

| Repo | CP02 | Cách dùng |
|---|---|---|
| hyperframes 0.10.30 | **PASS** | `npm i --ignore-scripts`; luôn `init --skip-skills`; đặt `HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1`; không dùng tính năng HeyGen trả phí |
| Remotion engine 4.0.549 | **PASS** (CLI native) | `npx remotion render … --color-space=bt709`. Skill `remotion-dev/skills` vẫn BLOCKED đóng gói vì repo không có LICENSE |
| manim 0.22.1 | **PASS** | venv riêng; dùng `Text` với font có dấu tiếng Việt, không cần LaTeX |
| whisper.cpp `1cffd26` | **PASS** | Chỉ là lane QA. Tiếng Việt: large-v3-turbo-q5 (WER 4,5 %). Tiếng Anh: base |
| VieNeu-TTS | **PASS** | Qua skill `vieneu-tts` sẵn có. Không cài thêm bản thứ hai |
| kokoro | **PASS** | Ưu tiên skill `kokoro-english-voice` (ONNX, nhanh hơn). SDK 0.9.4 chạy được nếu cài trước weights và model spaCy ghim |
| FFmpeg 6.1.1 | **PASS** | Master cuối: loudnorm −14 LUFS và tag BT.709 |
| media-production-skills | **PASS** lane QA | Chỉ `video-director/scripts/qa_video.py` |
| agents-video-editing-skills | **PASS** lane QA | Chỉ `video-qa/scripts/probe.py` |
| ComfyUI `9088485` | **PASS** (chỉ chạy một mình) | CPU 229 s/ảnh SD 1.5 512². RAM đỉnh 5,95 GB: không chạy cùng việc nặng khác. `--disable-partner-nodes`, chỉ bind 127.0.0.1 |
| stable-diffusion.cpp `50caf6d` | **PASS** (chậm) | 643 s/ảnh SD 1.5 Q8_0, RAM 1,9 GB. Dùng khi cần chạy song song với việc khác. Build `--target sd-cli` |
| ACE-Step | BLOCKED phần cứng | Weights 8,28 GB lớn hơn RAM 6 GB |
| Các repo còn lại | Giữ kết luận CP01 | Không chạy thêm |

## CP03 · Voice Director (2026-12-11)

Chi tiết: `runs/CP03-voice-director/REPORT.md`, giấy phép: `voice_director/LICENSES.md`.

| Nguồn | CP03 | Cách dùng |
|---|---|---|
| [QwenLM/Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS/tree/022e286) + model 1.7B/0.6B CustomVoice | **PASS** (CPU chậm, RTF ~6) | venv riêng, `pip install --no-deps`, bf16; chỉ qua `voice_director/engines/qwen_worker.py` |
| [pnnbao97/VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) v3 Turbo | **PASS** (không đổi) | Qua skill `vieneu-tts` (`vtts`); không cài bản thứ hai |
| [rubykachu/agent-real-talk](https://github.com/rubykachu/agent-real-talk/tree/f474d00) | **Tham khảo kiến trúc** | Không có LICENSE: không chép mã/tài liệu, không dùng giọng mẫu |
| Rhubarb Lip Sync 1.14.0 | **PASS** | Khẩu hình cho `lipsync.json` (MIT) |

## CP06 · Horror (2026-12-13)

Chi tiết: `runs/CP06-horror/SKILL.md`, giấy phép: `runs/CP06-horror/LICENSES_AUDIT.md`.

| Nguồn | CP06 | Cách dùng |
|---|---|---|
| [supercollider/supercollider](https://github.com/supercollider/supercollider) 3.13 (apt) | **PASS** | NRT headless (`QT_QPA_PLATFORM=offscreen`); 180 cue/~20 s trên 2 vCPU. Output không chịu GPL |
| [makehumancommunity/mpfb2](https://github.com/makehumancommunity/mpfb2) v2.0.18 + system assets/dress01 **CC0** | **PASS** | Cài làm extension `bl_ext.user_default.mpfb` trên bpy 4.2; chỉ tải trên runner |
| [pnnbao97/VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) v3 Turbo 3.8.7 | **PASS** (Actions, pip `--no-deps`) | Preset Phạm Tuyên / Đoan Trang; cấm biến thể 0.3B/LoRA NC |
| [Stability-AI/stable-audio-3](https://github.com/Stability-AI/stable-audio-3) Small | **BLOCKED_OWNER_DECISION** | Weights gated + Stability Community License; cần chủ dự án đăng ký và cấp `HF_TOKEN` |
| [ACE-Music/ACE-Step-1.5](https://github.com/ACE-Music/ACE-Step-1.5) | BLOCKED phần cứng | MIT; ~10 GB weights > RAM runner |
| [mirli-ai/soundbox](https://github.com/mirli-ai/soundbox) | Không cài | Chỉ là vỏ app; gọi thư viện gốc đơn giản hơn |
| [OpenBMB/VoxCPM](https://github.com/OpenBMB/VoxCPM) VoxCPM2 | BLOCKED phần cứng | Apache-2.0, có tiếng Việt, 2,29B quá nặng cho CPU 7 GB |
| [OpenMOSS/MOSS-TTS](https://github.com/OpenMOSS/MOSS-TTS) | BLOCKED (tiếng Việt) | Bản có tiếng Việt 4,5–8,5B; Nano không có tiếng Việt |

## CP07 · YouTube skills (2026-12-15)
Chi tiết: `runs/CP07-youtube-agents/REPORT.md`; hash: `youtube_studio/vendor/VENDOR_MANIFEST.json`.

| Nguồn @ SHA | License | CP07 | Cách dùng |
|---|---|---|---|
| [ksriramreddy/ultimate-youtube-skill](https://github.com/ksriramreddy/ultimate-youtube-skill/tree/e5f1bf87209c28a5cc1710a21adc91c772f28dc2) | MIT | **PASS · cài** (test 20/20) | API publish/analytics qua `youtube_studio`; token riêng mỗi kênh qua `YT_SKILL_HOME` |
| [social-media-skills/youtube-skill](https://github.com/social-media-skills/youtube-skill/tree/0ea92bf1ecd0096ac1bcfcb8afad5a0d25aa7748) | MIT, font OFL | **PASS · cài** (bỏ upload WoopSocial) | youtube_pack, thumbnail (Inter cho tiếng Việt), suggest |
| [utillayer/youtube-agent-skill](https://github.com/utillayer/youtube-agent-skill/tree/e0ac1e7476e71bed780a6e2ae19a929e40146c87) | MIT | **PASS · cài 6 skill đo** (test 42/42) | hookscore, title, retention, shorts, chapters, deadair |
| [AgriciDaniel/claude-youtube](https://github.com/AgriciDaniel/claude-youtube/tree/6b4b9d94c3b2c0f07058610a7d241fb2cea53c1e) | MIT | PASS · tham khảo | Trùng ultimate |
| [AgriciDaniel/youtube-scout](https://github.com/AgriciDaniel/youtube-scout/tree/8edb2b66cb2da969d54ece257d0a81047f5f8c8e) | MIT | PASS · tham khảo (test 62/62) | Trùng; dựa yt-dlp |
| [adityaarsharma/youtube-marketing-skills](https://github.com/adityaarsharma/youtube-marketing-skills/tree/ccf3985b05f5a5b48c1c593658501bce88ed4aa4) | MIT | PASS · tham khảo | Trùng; token lưu cạnh mã |
| [mateogasme/youtube-studio-mcp](https://github.com/mateogasme/youtube-studio-mcp/tree/e464ef58ea8b721dacf2ad0d719ab3b2e2065994) | MIT | PASS · tham khảo | Trùng; có xoá video/bình luận |
