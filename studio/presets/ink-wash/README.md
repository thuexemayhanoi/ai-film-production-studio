# Preset `ink-wash@1` · Rồng và linh thú thủy mặc

Preset này dùng lại được cho nhiều tập. Mỗi tập chỉ cần một thư mục run có `BRIEF.md`; muốn đổi bối cảnh, linh thú, lời dẫn hay thời lượng thì sửa manifest. Toàn bộ khâu render, ghép tiếng và QA chạy trên CPU (Chromium với WebGL2 SwiftShader, cộng FFmpeg), dùng chung quy trình với CP05 và CP07.

```
studio/presets/ink-wash/
  vendor/shanshui/      engine + thư viện vẽ của Shanshui (MIT, b5357c0a), chép nguyên (SOURCE.md, LICENSE)
  runtime/              trang render: main.js (camera theo beat, sương nối cảnh, chữ đề, dấu son),
                        settings/song_hong_de.js (bối cảnh), creatures/longchain.js (linh thú thân dài)
  scripts/manifest.py   schema "ý đồ đạo diễn" cho API + trình biên dịch ra manifest render (toạ độ là của preset)
  scripts/director.py   MỘT lượt gọi Anthropic API → kịch bản + storyboard + shot intent, có cache theo brief_hash
  scripts/audio.py      nước, gió lau, đàn bầu/cổ cầm tiết chế, trống, chiêng, lời dẫn edge-tts → Piper (dùng lại từ CP07)
  scripts/render.mjs    harness Chromium → JPEG, chia shard bằng --worker i n
  scripts/assemble.sh   ghép, −14 LUFS / −1,5 dBTP, BT.709, faststart; scripts/qa.py kiểm tra
  manifest/sample_giao_long.json   manifest mẫu, dùng khi thiếu API key
```

## Làm một tập mới
1. Tạo `runs/<CPxx-ten-tap>/BRIEF.md`, chọn `setting`, `creature`, mạch beat (`mist_bank` → … → `creature_pass` → `coda`), lời dẫn và thời lượng (30–45 s).
2. Chạy `python3 studio/presets/ink-wash/scripts/director.py runs/<tap>`. Lệnh này gọi API **một lượt** rồi lưu `out/intent.json` và `out/manifest.json`. Chạy lại khi đề bài không đổi thì không gọi API. Nếu chỉ sửa preset, dùng `--recompile` để biên dịch lại ý đồ đã lưu mà không tốn lượt gọi.
3. Đẩy lên GitHub và chạy workflow `.github/workflows/ink-preset.yml` với `run_dir=runs/<tap>`. Video được đưa vào Artifacts và nhánh `renders/<run_id>`.

Các trường đổi được trong manifest:
- `setting.id`, `mist`
- `creature.id`, `depth`, `length`, `speed`, `band`
- `beats[]`: `kind`, `dur_s`, `camera_move`, `light`, `transition_in`
- `narration`
- `sfx[]`
- `title_card`

Muốn thêm bối cảnh mới: viết `runtime/settings/<id>.js` (gồm back, front, fg và meta), rồi khai báo lane, khung camera ở `SETTINGS` trong `manifest.py`. Muốn thêm linh thú mới: viết `runtime/creatures/<id>.js`, rồi khai báo trong `CREATURES` ở hai phía.

## Kỹ thuật lấy từ đâu
| Nguồn | Commit | Giấy phép | Dùng thế nào |
|---|---|---|---|
| Shanshui (Leonxlnx/shanshui) | b5357c0a | MIT | Chép nguyên `src/engine` và `src/lib`: compositor WebGL2 2.5D, sương lớp, mặt nước phối cảnh, tre, nét bút, inkify, dấu son. Cảnh của tác giả không chép |
| World Model (cclank/world-model) | 592be724 | MIT | Học ý tưởng thân rồng dạng chuỗi lò xo (đầu đi theo đường uốn, các đốt bám theo đốt trước). Viết lại thành mô phỏng tất định theo t, vẽ bằng mực. Không chép mã |
| Lemo-Opuscar #21 ink-wash | 439b98af | MIT (mã), CC BY-NC 4.0 + quyền làm phim (tài liệu) | Ngữ pháp style (giấy trống, năm sắc độ mực, chữ đề và dấu son, im lặng thật). Dùng `pluck.py`/`sfx.py` (MIT) cho đàn |
| Hand-Drawn Storybook (lhlGitHub) | 15759be4 | **Không có LICENSE** | Chỉ tham khảo cách kể bằng chuyển cảnh. Không đưa mã hay tài sản vào repo |
| Mesh2Motion | 342da149 | MIT (mã) + CC0 (rig, animation) | Đánh giá cho các tập linh thú 3D sau này, chưa tích hợp (xem RESEARCH.md) |

Font Cormorant Garamond theo SIL OFL 1.1. Lời dẫn edge-tts tuân theo điều khoản dịch vụ của Microsoft. Giọng Piper vi_VN-vais1000 lấy từ rhasspy/piper-voices, có model card riêng.
