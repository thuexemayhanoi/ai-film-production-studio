# CP03 · Voice Director: đạo diễn giọng AI cho sản xuất phim hàng loạt (2026-12-11)

Máy thử: 4 vCPU (AVX-512 VNNI, AMX-BF16), RAM 15 GB, không GPU. Trong lúc đo, máy đồng thời chạy một render Blender
3 luồng, nên số tốc độ dưới đây là số **khi có tải**.

## Kết quả
| Hạng mục | Trạng thái | Bằng chứng |
|---|---|---|
| Kiểm giấy phép code, model, giọng | PASS | `voice_director/LICENSES.md` (VieNeu v3, Qwen3-TTS: Apache-2.0; giọng VieNeu v2 CC BY-NC bị loại; agent-real-talk không có LICENSE → chỉ tham khảo kiến trúc) |
| VieNeu-TTS cho tiếng Việt | PASS | Dùng lại skill `vieneu-tts` (vtts, int8), không cài bản thứ hai |
| Qwen3-TTS cho tiếng Anh và đa ngữ (CPU) | PASS (chậm) | venv riêng `/root/.cine3d/qwen-tts-venv`, torch 2.15 CPU, model 1.7B CustomVoice bf16 trong cache HF |
| Tự phân vai + voice bible khóa giọng | PASS | `test/voice_bible.lock.json`; 5 nhân vật, 5 giọng khác nhau |
| Cảm xúc, tốc độ, ngữ điệu, cười, khoảng nghỉ, chen ngang | PASS | `presets/emotions.json`; `timing.json` (L015 chen ngang, 3 tiếng cười, `[nghỉ 0.3]`) |
| Đồng bộ lời, phụ đề, khẩu hình, nhạc, SFX | PASS | `dialogue.srt`, `lipsync.json` (Rhubarb), nhạc sidechain duck, 5 SFX earshot, video thử |
| Cache âm thanh | PASS | Chạy lại không đổi: 0 tổng hợp, 13,3 s, master giống từng byte |
| Hội thoại đa nhân vật 60 s | PASS | run3: 60,22 s, 17 câu, 3 ngôn ngữ, QA PASS, `film_qa.py` PASS |

## Bài thử: "Gánh trà sáng" (`test/script.vd`)
5 nhân vật: Người kể (VieNeu Thiện Minh), Bà Tư (VieNeu Kim Thanh), Cu Tí (VieNeu Quỳnh Anh),
Tom (Qwen aiden, tiếng Anh), Yuki (Qwen ono_anna, tiếng Nhật). 17 câu, 3 tiếng cười, 1 chen ngang, 6 cue SFX, nhạc nền ACE-Step.

| Lần chạy | Thay đổi | Câu | Tổng hợp mới / cache | Thu lại | Tổng thời gian | QA |
|---|---|---|---|---|---|---|
| run1 | Lạnh (cache trống) | 14 | 20 / 0 | 3 | 332,8 s (50,4 s thoại) | WARN: thước đo CER chưa đổi số → chữ |
| run2 | Thêm 3 câu, sửa thước đo CER | 17 | 4 / 20 | 2 | 102,4 s | WARN: cao độ Tom lệch 4,44 bán cung |
| run3 | Neo persona + cao độ trong `instruct` Qwen | 17 | 2 / 21* | 1 | 231,6 s | **PASS** |
| run4 | Không đổi gì | 17 | 0 / 23 | 0 mới | **13,3 s** | PASS, master giống run3 từng byte |

\* run3 bị dừng một lần vì Qwen sinh lan man không dừng (xem Giới hạn). Các clip đã tạo trước khi dừng vẫn ở trong cache.

**run3 (bản giao):** −14,0 LUFS, true peak −1,5 dBTP (video AAC −1,4), CER trung bình 0,077, tối đa 0,286
(câu "Hai chén mười nghìn ạ!", Whisper-small nghe sai câu ngắn tiếng Việt; đã thu lại 2 lần và giữ bản tốt nhất).
Video thử 1280×720/24p, BT.709, `film_qa.py` PASS.

### Nhất quán giọng (F0 trung vị, chỉ câu không mang cảm xúc mạnh)
| Nhân vật | Giọng | F0 | Lệch tối đa run2 | Lệch tối đa run3 |
|---|---|---|---|---|
| Người kể | Thiện Minh | 113 Hz | 0,68 st | 0,68 st |
| Bà Tư | Kim Thanh | 246 Hz | 1,24 st | 1,24 st |
| Tom | aiden | 171 Hz | **4,44 st** | **1,92 st** |
| Yuki | ono_anna | 271 Hz | 2,33 st | 1,86 st |

`instruct` cảm xúc của Qwen làm cao độ trôi. Thêm mô tả persona của giọng và câu neo "giữ cao độ tự nhiên" vào
mỗi `instruct` thì độ lệch giảm khoảng một nửa. Câu ngạc nhiên ("Wow, it's hot!") vẫn cao hơn 7,3 st. Đó là diễn xuất,
QA báo riêng và không tính lỗi.

### Tốc độ và RAM (đang có render Blender song song)
| Engine | Số đo |
|---|---|
| VieNeu v3 Turbo int8 (qua vtts) | 11 clip / 70 s ở lần lạnh, kể cả nạp model. Khoảng 1,5× thời lượng thoại khi máy có tải |
| Qwen3-TTS 1.7B bf16, 2 luồng | RTF 5,8–6,9; RSS 4,7–5,1 GB |
| Qwen3-TTS 0.6B bf16 (đo riêng) | RTF 4,5–5,7; RSS 3,1 GB; không nhận `instruct` |
| Qwen3-TTS 0.6B fp32 (đo riêng) | RTF 5,9–7,0; RSS 5,7 GB → bf16 tốt hơn trên CPU có AMX |
| ASR QA faster-whisper small int8 | Vài giây cho 18 clip |
| Rhubarb + hậu kỳ rubberband | 33 s cho 23 clip ở lần đầu; cache sau đó |
| Mix, master, QA | 4–6 s |

## Giới hạn kỹ thuật thực tế
1. **Qwen3-TTS trên CPU chậm**: khoảng 6× thời gian thực. 10 phút thoại tiếng Anh ≈ 1 giờ. Nên chạy đêm và chia cảnh. Cache bảo đảm không phải làm lại.
2. **Qwen sinh lan man không dừng**: model mặc định `max_new_tokens=8192` (khoảng 11 phút audio). Đã gặp một lần (treo hơn 8 phút một clip).
   Đã thêm giới hạn theo độ dài chữ trong `qwen_worker.py`. Clip chạm giới hạn sẽ có CER cao và được tự thu lại.
3. Qwen không nói tiếng Việt, VieNeu không đọc tốt tiếng Anh. Một nhân vật chỉ nên có một ngôn ngữ.
4. VieNeu v3 Turbo không có tham số cảm xúc. Cảm xúc tiếng Việt đến từ tempo/pitch/gain hậu kỳ và dấu câu, biên độ nhỏ hơn Qwen.
5. Whisper-small nghe sai câu tiếng Việt rất ngắn (CER 0,29 dù giọng nghe được). CER chỉ là bộ lọc lỗi nặng, vẫn cần tai người cho câu bị gắn cờ.
6. Rhubarb nhận dạng âm vị tiếng Anh. Tiếng Việt và Nhật dùng bộ phonetic: khẩu hình đúng nhịp, chỉ gần đúng hình miệng.
7. Bộ preset VieNeu không có giọng trẻ em thật. Quỳnh Anh là giọng gần nhất.
8. RAM: Qwen 1.7B chiếm khoảng 5 GB. Lần đo đầu (fp32), chạy song song với hai render Blender làm kernel dừng một render vì hết RAM. Từ đó dùng bf16 và không chạy song song việc nặng.

## Tệp
- Code: `voice_director/` (vd.py, engines/qwen_worker.py, presets/, README.md, LICENSES.md)
- Bài thử: `test/script.vd`, `test/cast.json`, `test/voice_bible.lock.json`, `test/make_sfx.sh`
- Bằng chứng (chỉ văn bản): `evidence/run1..run4-cache/` (qa, manifest), `evidence/run3/` (timing, SRT, lipsync, film QA, ảnh preview)
- Không đưa vào Git: `renders/` (WAV, MP4), model trong cache HF, cache `~/.cache/voice-director` (24 MB)
