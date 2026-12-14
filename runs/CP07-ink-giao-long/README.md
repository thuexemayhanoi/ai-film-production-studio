# CP07 · Pilot thủy mặc "Giao long sông Hồng"

Bản pilot tích hợp style #21 **Chinese Ink Wash** (`ink-wash`) của Lemo-Opuscar 2.0.0, commit `439b98af`. Cảnh dựng nguyên bản theo kiểu thủy mặc Việt Nam: bờ sông Hồng trong sương, mặt nước gợn chảy ngược dòng, bóng giao long lướt qua chân đê, khép phim bằng tên phim và con dấu son. Phim xuất MP4 1920×1080, 16:9, 24 fps, dài 30–45 s.

## Quy trình

| Bước | Công cụ | Gọi API? |
|---|---|---|
| Kịch bản, storyboard và shot manifest (gom trong **một** lượt gọi, JSON schema) | `scripts/director.py` + `scripts/schema.py`, đề bài `BRIEF.md` | Có, 1 lượt; sau đó dùng cache `out/manifest.json` |
| Vẽ khung hình | `engine/` (ink.js, comp.js, land.js, seal.js của Lemo + `film.js` viết mới), `scripts/render.mjs` (Chromium + SwiftShader) | Không |
| Âm thanh | `scripts/audio.py`: nước, gió lau, đàn bầu/cổ cầm mô phỏng (pluck.py của Lemo), trống, chiêng; lời dẫn edge-tts `vi-VN-NamMinhNeural`, dự phòng Piper | Không |
| Ghép và QA | `scripts/assemble.sh` (−14 LUFS, TP −1,5 dBTP, BT.709, faststart), `scripts/qa.py` | Không |
| CI | `.github/workflows/cp07-ink.yml`: plan → 4 shard render → assemble → nhánh `renders/<run_id>` | 0 lượt khi cache còn hợp lệ |

Cache được xác định bằng `brief_hash`, là sha256 của BRIEF.md, schema, system prompt, model và effort. Khi đề bài không đổi thì không gọi lại API. Muốn gọi lại, chạy `python3 scripts/director.py --force`. Nếu thiếu cả `ANTHROPIC_API_KEY` lẫn `CLAUDE_API_KEY`, pipeline dùng `manifest/sample_manifest.json` và ghi `state: missing_key` vào `out/api_status.json`.

Chạy tại máy:
```bash
python3 scripts/director.py                       # cache → 0 lượt gọi
cp out/manifest.json engine/film.json
python3 scripts/audio.py engine/film.json out/audio
node scripts/render.mjs engine /tmp/frames --worker 0 1
```

## Ghi công và giấy phép
- **Lemo-Opuscar** by Lemomo (LemoLab), https://github.com/lemomo-ai/lemo-opuscar, commit 439b98af. Mã (`engine/ink.js`, `comp.js`, `land.js`, `seal.js`, `engine/core/lib.js`, `scripts/lemo_audio/*`) theo giấy phép MIT, xem `LEMO-MIT.txt`. Tài liệu style (STYLE.md) theo CC BY-NC 4.0 kèm quyền bổ sung cho phép dùng để làm phim, kể cả phim thương mại, xem `LEMO-LICENSE.txt`. Engine chỉ tham khảo ngữ pháp style, không sao chép văn bản STYLE.md. Riêng `seal.js` đã sửa một dòng import (hằng `VERM`).
- Font **Cormorant Garamond** (500 italic), SIL OFL 1.1, lấy từ `@fontsource/cormorant-garamond` 5.3.1.
- Lời dẫn edge-tts dùng giọng của Microsoft và tuân theo điều khoản của dịch vụ đó. Giọng này không thuộc giấy phép của Lemo.
- Cảnh, bố cục, đê, lũy tre, giao long, kịch bản và âm thanh tổng hợp là nội dung nguyên bản của CP07.
