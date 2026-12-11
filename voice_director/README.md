# Voice Director — đạo diễn giọng nói AI cho sản xuất phim hàng loạt

Chạy CPU, offline, không API trả phí. Một lệnh biến kịch bản nhiều nhân vật thành:
lời thoại đã dàn dựng, stem theo nhân vật, phụ đề SRT, khẩu hình, nhạc nền có ducking, SFX và master −14 LUFS, kèm QA.

```
kịch bản .vd ─► phân vai tự động ─► voice bible (lock) ─► mỗi câu 1 clip (cache theo hash)
   ─► ASR kiểm lời + tự thu lại (take) ─► hậu kỳ cảm xúc (tempo/pitch/gain) ─► quy tắc đổi lượt
   ─► dialogue.wav + stems/ + timing.json + dialogue.srt + lipsync.json
   ─► nhạc (sidechain duck) + SFX ─► master.wav −14 LUFS / −1.5 dBTP ─► qa.json/qa.md + manifest.json
```

## Engine

| Ngôn ngữ | Engine | Gọi bằng | Cảm xúc |
|---|---|---|---|
| Tiếng Việt | VieNeu-TTS v3 Turbo (25 giọng preset) | CLI `vtts` của skill `vieneu-tts` (không cài bản thứ hai) | Hậu kỳ: tempo, pitch, gain, lọc thì thầm, dấu câu |
| Anh, Trung, Nhật, Hàn, Đức, Pháp, Nga, Bồ, Tây Ban Nha, Ý | Qwen3-TTS 1.7B CustomVoice (9 giọng preset) | `engines/qwen_worker.py` trong venv riêng | `instruct` của model + tempo/gain |

Giấy phép: `LICENSES.md`. Model nằm trong cache HuggingFace, không đưa vào Git.

## Cài đặt (một lần mỗi máy)

```sh
# VieNeu: skill vieneu-tts → sh <skill>/scripts/setup.sh ; vtts doctor
python3 -m venv /root/.cine3d/qwen-tts-venv && . /root/.cine3d/qwen-tts-venv/bin/activate
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install "transformers==4.57.3" "accelerate==1.12.0" librosa soundfile einops onnxruntime sox "huggingface_hub[cli]"
pip install --no-deps git+https://github.com/QwenLM/Qwen3-TTS@022e286      # bỏ gradio
hf download Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice --revision 0c0e3051f1     # 4,3 GB, vào ~/.cache/huggingface
```

Đường dẫn đổi được bằng biến môi trường: `VD_VTTS`, `VD_ASR_PY`, `VD_QWEN_PY`, `VD_RHUBARB`, `VD_CACHE`
(mặc định `~/.cache/voice-director`), `HF_HUB_CACHE`, `VD_QWEN_DTYPE` (bf16|fp32), `VD_VIENEU_PRECISION`.
Script chính chỉ cần Python 3.10+ với numpy và FFmpeg có rubberband, sidechaincompress, loudnorm, libass.

## Kịch bản (.vd)

```
@title: Gánh trà sáng
@music: bed.ogg -18            # hoặc --music trên dòng lệnh
@sfxdir: sfx                   # thư mục WAV hiệu ứng, tên file = tên cue
# Cảnh 1 — Đầu ngõ             # đổi cảnh: thêm 0,8 s
[sfx: motorcycle_pass -14]     # cue âm thanh tại thời điểm hiện tại (gain dB, @+0.3 để lệch)
BÀ TƯ {vui}: Trà nóng đây! [cười]
TOM {en, curious, slow}: Is this green tea?
>> CU TÍ {hào hứng}: Bà ơi!    # chen ngang: chồng tiếng 0,18 s
NGƯỜI KỂ {calm}: Câu dài [nghỉ 0.4] rồi đọc tiếp.
```

Thẻ trong `{}`: mã ngôn ngữ (`vi`, `en`, `ja`…), cảm xúc (tiếng Việt hoặc Anh: `vui`, `buồn`, `giận`, `sợ`,
`thì thầm`, `ngạc nhiên`, `hào hứng`, `tò mò`, `trêu`, `tự hào`, `điềm tĩnh`…), nhịp (`nhanh`, `chậm`, `rất nhanh`),
`gap=+0.3`. Bảng đầy đủ và tham số: `presets/emotions.json`.

## Phân vai và giữ giọng nhất quán

`cast.json` mô tả nhân vật (`lang`, `gender`, `age` child|young|adult|elder, `role`, `region`, tùy chọn `voice`,
`laugh`, `speed`, `pitch`, `gain`). `vd.py cast` chấm điểm từng giọng trong `presets/voices.json` và chọn giọng
hợp nhất, không trùng giọng nhân vật khác. Kết quả ghi vào **voice bible** `voice_bible.lock.json`: engine, giọng, model và
revision, seed, tiếng cười riêng. Mọi tập sau dùng lại file lock này nên nhân vật giữ nguyên giọng suốt bộ phim. Hồ sơ
nhân vật đổi thì công cụ cảnh báo nhưng không tự đổi giọng; muốn đổi phải `--recast TÊN`.

## Cache và sản xuất hàng loạt

- Clip thô: khóa SHA-256 của (engine, model, revision, precision/dtype, giọng, chữ sẽ đọc, ngôn ngữ, instruct, seed/take).
  Đổi bất kỳ yếu tố nào → khóa mới → tổng hợp lại đúng clip đó, clip khác giữ nguyên.
- Hậu kỳ (tempo/pitch/lọc) cache riêng theo (clip thô, tham số), nên chỉnh cảm xúc không phải sinh lại giọng.
- Khẩu hình Rhubarb cache theo clip đã hậu kỳ. Kết quả ASR lưu kèm clip, không chạy lại.
- Cache dùng chung giữa các tập và các phim (`VD_CACHE`); câu lặp lại (khẩu hiệu, lời chào) chỉ tổng hợp một lần.

## Lệnh

```sh
VD=voice_director/vd.py
python3 $VD cast   script.vd --cast cast.json --lock voice_bible.lock.json
python3 $VD plan   script.vd --cast cast.json --lock voice_bible.lock.json   # chữ engine sẽ đọc, cache hay SYNTH
python3 $VD render script.vd --cast cast.json --lock voice_bible.lock.json -o renders/run1 --music bed.ogg --music-db -19
python3 $VD preview renders/run1 -o renders/run1/preview.mp4                # phim thử khẩu hình + phụ đề, BT.709
```

Mã thoát của `render`: 0 = PASS, 2 = WARN (có câu cần nghe lại), 1 = FAIL.

## Đầu ra (`-o OUT`)

| File | Dùng cho |
|---|---|
| `master.wav` | Âm thanh hoàn chỉnh 48 kHz stereo 24-bit, −14 LUFS, true peak ≤ −1,5 dBTP |
| `dialogue.wav`, `stems/<nhân vật>.wav`, `sfx.wav` | Dựng lại trong NLE, ducking riêng |
| `timing.json` | Từng câu: thời điểm, người nói, giọng, cảm xúc, các clip con (take, CER) và cue SFX |
| `dialogue.srt` | Phụ đề lấy đúng chữ kịch bản, tối đa 2 dòng × 42 ký tự, không chồng nhau |
| `lipsync.json` | Khẩu hình Rhubarb A–H, X theo thời gian tuyệt đối cho từng nhân vật (Cine3D, Blender, Lemo, Remotion) |
| `qa.json`, `qa.md` | Loudness, true peak, CER, mỗi nhân vật một giọng, độ lệch cao độ, khẩu hình |
| `manifest.json` | Hash đầu vào/đầu ra, phiên bản engine, thời gian từng bước, RSS, `api_usd: 0` |
| `voice_bible.lock.json` | Bản sao lock tại thời điểm render |

## Quy tắc dàn dựng (tự viết, tham số trong `presets/emotions.json`)

- Mở đầu 0,5 s; cùng người nói tiếp 0,22 s; đổi lượt 0,38 s; trả lời câu hỏi 0,22 s; đổi cảnh +0,8 s;
  chen ngang `>>` chồng 0,18 s. Cảm xúc cộng/trừ khoảng nghỉ. Thêm ±0,05 s ngẫu nhiên có seed để không đều như máy.
- Tiếng cười `[cười]` là clip riêng bằng chính giọng nhân vật (chữ trong `laugh` của voice bible), nhỏ hơn 2 dB.
- Mỗi clip được cắt lặng hai đầu, cân mức về −20 dBFS RMS lời nói, rồi cộng gain theo cảm xúc.

## Giới hạn đã đo

- Qwen3-TTS trên CPU chậm: RTF 4,5–8 (1.7B bf16, 2 luồng, máy đang render). 10 phút thoại tiếng Anh ≈ 1–1,5 giờ.
  Bản 0.6B nhanh hơn khoảng 25 % nhưng không điều khiển được cảm xúc.
- Qwen3-TTS không có tiếng Việt; VieNeu không đọc tốt tiếng Anh. Một nhân vật = một ngôn ngữ. Nhân vật nói xen
  hai thứ tiếng cần hai mục nhân vật và sẽ có hai giọng khác nhau.
- VieNeu v3 Turbo không có tham số cảm xúc. Cảm xúc tiếng Việt chỉ đến từ hậu kỳ và dấu câu, nên biên độ nhỏ hơn Qwen.
- Bộ preset VieNeu không có giọng trẻ em thật (Quỳnh Anh gần nhất).
- Rhubarb nhận dạng âm vị theo tiếng Anh. Với tiếng Việt, Nhật dùng bộ phonetic: khẩu hình đúng nhịp, sai một phần hình miệng.
- RAM: Qwen 1.7B bf16 khoảng 4,8 GB. Không chạy song song với render nặng trên máy 6 GB.
