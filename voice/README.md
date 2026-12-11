# Đạo diễn giọng nói AI (CP03) · `voice/`

Biến một kịch bản hội thoại thành: phân vai, giọng riêng từng nhân vật, cảm xúc / tốc độ / khoảng nghỉ / tiếng cười,
timeline, phụ đề, đường cong khẩu hình, nhạc nền + SFX có ducking, master −14 LUFS và báo cáo QA. Chạy CPU, offline sau
lần tải model đầu, 0 đồng API.

| Ngôn ngữ | Engine | Giấy phép (đã kiểm) |
|---|---|---|
| Tiếng Việt | VieNeu-TTS v3 Turbo (ONNX, int8 khi CPU có VNNI) | Code Apache-2.0; model card Apache-2.0, giọng preset được đồng ý, âm thanh dùng thương mại / kiếm tiền được |
| Anh + 9 ngôn ngữ Qwen | Qwen3-TTS-12Hz-0.6B-CustomVoice (torch CPU) | Code + model Apache-2.0 |
| ASR (QA + mốc từ) | faster-whisper small int8 | MIT |
| Khẩu hình | `third_party/lipsync/lipsync.py` (studioigor/3d-animator-skill, MIT, nguyên bản) + espeak-ng | MIT / GPL-3 (chỉ là công cụ) |

`rubykachu/agent-real-talk` **không có giấy phép** → chỉ đọc để tham khảo ý tưởng kiến trúc (cache từng câu, take,
kiểm ASR, timing JSON); **không sao chép mã hay tài liệu**. Toàn bộ `voice/` là mã viết mới.

## Cài đặt (ngoài Git)
```sh
sh voice/setup.sh            # /root/afps: voice-venv, qwen3-venv (torch CPU), model 2,4 GB vào /root/afps/models, espeak-ng
sh voice/setup.sh check
```
VieNeu dùng lại bộ `vieneu-tts` đã pin (`~/.vieneu-tts`, vieneu 3.8.7). Model và cache **không bao giờ** vào Git.

## Dùng
```sh
PY=/root/afps/voice-venv/bin/python
$PY voice/director.py cast   tap01.md --series truyen-cuoi           # xem/chốt vai, chưa tạo âm thanh
$PY voice/director.py render tap01.md --out build/tap01               # một tập
$PY voice/director.py batch  tap*.md --out-root build --series truyen-cuoi   # hàng loạt: nạp mỗi engine 1 lần
$PY voice/preview.py build/tap01                                      # animatic kiểm đồng bộ (miệng + phụ đề + mix)
```

## Định dạng kịch bản
```text
# title: Thầy đồ tiếp khách Tây
# series: truyen-cuoi                 ← sổ vai cùng series = giọng nhất quán xuyên phim
# lang: vi
# cast KE: narrator male
# cast THAY: male old proud            ← gợi ý: male/nữ, old/young, narrator, bắc/nam/trung, en, voice="Ngọc Linh", pace=0.95, gain=-1, temp=0.45
# cast JOHN: en male
# music: bed=auto gain=-18 tail=2.5   ← hoặc file=nhac.wav (đã có quyền); bed=none
KE (kể chuyện): Ở làng nọ có một ông thầy đồ...
{sfx: es:sound=rooster/crow at=-1.2 gain=-14}    ← file.wav hoặc earshot "es:"; at=+x sau câu trước, -x trước khi câu trước hết, số = tuyệt đối
THAY (tự đắc, chậm): Tí! Hôm nay có khách phương xa đến hỏi chữ.
TI (thì thầm, nhanh): Thầy ơi, là cơm đấy thầy.
JOHN (en, laugh): Ha! Then you are a true master of rice!
[nghỉ 0.7]
CO (cười, pause=0.4): Ông nhà tôi biết chữ cơm...  ← overlap=0.2 để chen lời; at=12.5 đặt mốc tuyệt đối
```
Chỉ dẫn trong ngoặc: cảm xúc `calm narrate happy laugh sad sigh angry shout whisper surprised scared proud sarcastic
curious hesitant` (hoặc tiếng Việt: vui, cười, buồn, thở dài, giận, hét, thì thầm, ngạc nhiên, sợ, khoe/tự đắc, mỉa,
tò mò, ngập ngừng, bình thản, kể chuyện); nhịp `nhanh/chậm/rất nhanh/rất chậm` hoặc `pace=1.1`; `pause=`, `lang=en`.

## Cách hoạt động
1. **Phân vai**: theo giới tính / tuổi / vai kể / vùng / ngôn ngữ trong `# cast`, chọn giọng **có tên trên model card**
   (`voices.json`, `card_listed`), không trùng giọng trong cùng series, hoà điểm bằng hash (tái lập được). Ghi vào
   `voice/cast/<series>.json` và **khoá**: tập sau giữ nguyên giọng, kịch bản đòi đổi giọng thì chỉ cảnh báo
   (`--recast` mới đổi).
2. **Cảm xúc**: VieNeu → nhiệt độ lấy mẫu + cue `[cười]` `[thở dài]` `[hắng giọng]`; Qwen → câu `instruct`. Tốc độ:
   `atempo` (giữ cao độ) sau tổng hợp; mức âm: mỗi câu chuẩn −20 LUFS + bù theo cảm xúc (hét +4 dB, thì thầm −6 dB).
3. **Cache**: khoá SHA-256 của (phiên bản cache, engine, giọng, chữ, nhiệt độ, instruct, take) → `VOICE_CACHE`
   (mặc định `/root/afps/voice-cache`). Đổi tốc độ/mức âm không tổng hợp lại; đổi một câu chỉ tạo lại câu đó.
   ASR cũng có cache. Đổi `CACHE_VERSION` để xoá hiệu lực toàn bộ.
4. **Tự sửa câu đọc sai**: ASR round-trip từng câu; CER > 0,15 → tạo take mới (seed mới), tối đa 2 lần, giữ take
   tốt nhất; CER > 0,25 sau đó → FAIL.
5. **Timeline**: khoảng nghỉ tự nhiên theo người nói / dấu câu / lời kể; `[nghỉ x]`, `pause=`, `overlap=`, `at=`.
6. **Đầu ra** (`--out`): `mix.wav` (−14 LUFS, −2 dBTP) + `mix.m4a` (AAC ≤ −1,5 dBTP), `stems/<nhân vật>.wav`,
   `stems/dialog|music|sfx.wav`, `timeline.json`, `subtitles.srt/.vtt` (chữ kịch bản, không phải chữ ASR),
   `mouth.json` (60 fps: `open`, `wide`, `blink`, `visemes` cho từng nhân vật — cùng định dạng Cine3D `face.py`),
   `qa.json` / `qa.md`.
7. **QA** PASS khi: mọi câu CER ≤ 0,25, không chồng lời ngoài ý muốn, master −14 ±1 LUFS, AAC ≤ −1,5 dBTP, lip-sync
   không lỗi cứng, tương quan miệng–âm lượng ≥ 0,5 cho mọi nhân vật.

## Nối vào các lane dựng hình
`timeline.json` (mốc câu) + `mouth.json` (khẩu hình) + `subtitles.srt` + `mix.wav`/stems là hợp đồng chung:
Remotion/HyperFrames đọc timeline + SRT; Blender/Lemo/three.js đọc `mouth.json` (jaw = `open`, độ rộng = `wide`,
chớp mắt = `blink`, viseme Oculus 15 cho rig có shape key). Thoại làm trước, hình theo thoại.

## Giới hạn thực tế (đo trên 2 vCPU / ~7 GB, không GPU)
- Qwen3 0.6B trên CPU: RTF ≈ 5,8 (17,7 s tiếng Anh mất 103 s). Phim nhiều thoại tiếng Anh sẽ chậm; bản 1.7B chưa thử.
- Qwen3 CustomVoice chỉ có **2 giọng Anh bản ngữ, đều nam** (Ryan, Aiden). Nhân vật nữ nói tiếng Anh: dùng Vivian/Serena
  (giọng bản ngữ Trung, có accent) hoặc clone giọng đã được đồng ý bằng model Base — chưa tích hợp.
- VieNeu Turbo không có tham số tốc độ/cao độ; cue cảm xúc mới ở mức thử nghiệm (3 cue). Tiếng cười là cười trong câu,
  không phải tràng cười riêng.
- RAM đỉnh ≈ 5 GB khi Qwen + Whisper chạy liền nhau: không chạy song song với render nặng trên máy 6 GB.
- CER tiếng Việt có nền nhiễu ASR ≈ 0,05; ngưỡng 0,15/0,25 là quy ước của studio, vẫn cần nghe lại câu được retake.
- Hai giọng VieNeu không có tên trên model card (`Adam bựa`, `Thiền Tâm Đức`) bị loại khỏi phân vai tự động cho tới khi
  xác minh nguồn.
