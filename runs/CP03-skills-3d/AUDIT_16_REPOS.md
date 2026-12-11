# CP03 · Rà soát 16 repo skill + 3 công cụ bổ trợ (2026-12-12)

Máy thử: 2 vCPU Xeon, RAM 8 GB, không GPU. Blender `bpy` 5.3.1 (pip, CPU). Mỗi repo được clone nông vào thư mục cách ly, ghim commit, đọc README, SKILL.md, LICENSE, quét tĩnh (mạng, lệnh hệ thống, ghi vào HOME, dịch vụ trả phí, mã hóa che giấu, lệnh xóa) rồi đọc tay mọi chỗ bị gắn cờ trong phần được chọn. Không chạy installer nào của repo.

Trạng thái: **PASS-INSTALL** = đã sao chép phần cần thiết vào `vendor/skills/` (nguyên bản, có `PROVENANCE.json` + SHA-256 từng tệp) và đã chạy thật. **PASS-REF** = giấy phép dùng được nhưng trùng vai trò hoặc ít giá trị cho CPU/phim ngắn: chỉ ghi link ghim, không sao chép. **BLOCKED** = thiếu giấy phép, cần trả phí, cần phần cứng hoặc chưa chạy. **FAIL** = đã chạy và hỏng.

## Kết luận nhanh

| # | Repo (commit) | Giấy phép | Quyết định | Vai trò trong studio | Lý do |
|---|---|---|---|---|---|
| 1 | arjun988/blender-skills `7b6c2b1` | MIT | PASS-REF | Tra cứu phong cách | 95 skill Markdown (2 bản trùng), thiên về game/genre; không có script; trùng blender-agent-skills. Skill `meshy-3d` gọi dịch vụ trả phí |
| 2 | MRCalderon3D/everything-ai-filmmaking `b1901fb` | MIT | BLOCKED cài · PASS-REF | Tra cứu cấu trúc kịch bản | 35 skill × 3 bản cho 3 harness; `providers/` gọi fal, Replicate, ElevenLabs, Gemini (trả phí); `install.js`/`sync-harnesses.js` ghi vào thư mục agent toàn cục; trùng DirectorSKILL |
| 3 | 62656456/ai-film-skills `5fda574` | Apache-2.0 (+COMMERCIAL_USE.md cho phép thương mại) | PASS-REF | Tra cứu storyboard/hook | 22 module tiếng Trung, chủ yếu viết prompt cho dịch vụ sinh ảnh/video; repo 580 MB ảnh mẫu. Module ngoài `xianxia-visual-director` không có giấy phép: không dùng |
| 4 | Leonxlnx/earshot `7a7f7c5` | MIT; âm thanh tạo ra dùng thương mại không cần ghi công; nguồn CC0/PD | **PASS-INSTALL** | SFX, foley, nền | CPU, không model, không mạng. 922 thiết kế âm thanh. Đã dùng 14 SFX trong clip thử; 2,3 s/âm, 279 MiB |
| 5 | Evan1108-Coder/blender-cinematic-modeling-skill `526d4a9` | MIT | PASS-REF | Dựng bối cảnh thủ tục | Chỉ Markdown + script kiểm frontmatter; trùng blender-agent-skills |
| 6 | qiyascc/ai-skills `828c376` | MIT | **PASS-INSTALL (4/37)** | Nhịp phim, hook, giữ chân | Chép `retention-oracle`, `rhythm-architect`, `rule-of-six-judge`, `cut-point-finder` (numpy/OpenCV). Bỏ 33 skill trading, quảng cáo, bất động sản; `autonomous-director` trùng `qa_video.py` của CP02 |
| 7 | calesthio/generative-media-skills `8c85352` | MIT | **PASS-INSTALL (9/153, tham chiếu)** | Đạo diễn hình, diễn xuất, hook Shorts, foley, mix | Chép 9 bài craft (Markdown + `measure_loudness.py`). Bỏ ~70 bài hướng dẫn dịch vụ trả phí |
| 8 | UnderleveledBuilder/awesome-short-drama-skills `8f2168f` | CC0 | PASS-REF | Danh bạ tìm skill | Danh sách 90+ dự án phim ngắn (chủ yếu tiếng Trung); không có mã sản xuất |
| 9 | EL4CTEO/blender-skills `6a3a46f` | MIT | **PASS-INSTALL (13/28)** | Blender 5.3 headless: ánh sáng, giờ trong ngày, QA lưới, mặt, rig, tóc, áo, NPR | Script theo hợp đồng `run(**kwargs)`, import được trong `bpy`. Không chạy `install/` (ghi vào `~/.claude`). `qa_check.py` tìm ra 6 lỗi thật trên nhân vật MPFB |
| 10 | RobLe3/cc-blender-skill `a2634b5` | MIT | PASS-REF | Công thức camera/ánh sáng | Xây quanh Blender MCP; trùng EL4CTEO; mạnh về dựng lại mascot/logo, không cần cho phim |
| 11 | DisturbedMediaGroup/claude-animation-skill `f7db48f` | MIT | **PASS-INSTALL** (rig, toán khung hình) · **FAIL một phần** (hàm key) | Góc máy, ống kính, nhịp chuyển động | `camera_rig`, `distance_for_framing`, bảng overshoot/follow-through chạy tốt. `key()`/`ease_move()` dùng `Action.fcurves` đã bị bỏ ở Blender 5.x: runner CP03 tự key bằng `keyframe_insert`, không sửa tệp gốc |
| 12 | MartinRapcan/blender-claude-skill `ae55304` | MIT | PASS-REF | Tham chiếu bpy | Một SKILL.md tham chiếu Blender Python; trùng `blender-core` |
| 13 | mromidev/claude-blender-skills `567116b` | MIT | PASS-REF (loại `gen_sfx.py`) | Công thức phim ngắn | `gen_sfx.py` gọi API ElevenLabs trả phí: loại. `dl_ph.py` trùng `fetch_polyhaven.py` của cine3d |
| 14 | studioigor/3d-animator-skill `16919e1` | MIT | **PASS-INSTALL** | Khẩu hình, cảm xúc mặt, mocap, QA chuyển động | `lipsync.py` (ARKit 52, cảm xúc, chớp mắt, liếc mắt, gật đầu, QA khép môi) + `apply_face_curves.py` chạy trên MPFB. `fetch_library.py` chặn sẵn nguồn phi thương mại |
| 15 | Griff2325/cartoon-motion `96ea1b0` | MIT | **PASS-INSTALL (tham chiếu)** | Biểu cảm, cử chỉ hoạt hình | Chỉ Markdown, 44 KB; mở khi cần cường điệu hài |
| 16 | JCaraballo113/agent-skills → skills/blender-character `bb9c9dc` | **Không có LICENSE** (repo và package.json) | **BLOCKED** | — | Không có giấy phép = không được sao chép/sửa/dùng thương mại. Không chép, không dùng mã |
| T1 | makehumancommunity/mpfb2 2.0.18 `3dd4b20` | Mã GPL-3.0; tài sản CC0; đầu ra không bị ràng buộc (mục D LICENSE.md) | PASS (đã có, không cài trùng) | Nhân vật người | Đã cài trong `video-youtube/cine3d/blender` cùng commit. Dựng nhân vật thử: 11 s, 449 MiB |
| T2 | Poly Haven | CC0 | PASS (đã có) | Mô hình, vân bề mặt, HDRI | `fetch_polyhaven.py` của cine3d kiểm MD5 |
| T3 | DanielSWolf/rhubarb-lip-sync 1.14.0 | MIT | PASS (đã có) · nay là đường dự phòng | Khẩu hình 9 hình miệng | ~1,1 s/câu. Lane CP03 dùng `lipsync.py` vì đồng bộ 0 khung và có lớp cảm xúc |

## Ghi chú runtime
- **Cycles CPU: PASS**. EEVEE: **BLOCKED** (OpenGL phần mềm, 80 s cho khung 320×180). Workbench: PASS (0,36 s), chỉ để xem nhanh.
- **Mocap**: CMU (dùng thương mại, không bán lại dữ liệu), 100STYLE (CC BY 4.0, ghi công), Mesh2Motion (CC0/MIT) được phép. LAFAN1 (CC BY-NC-ND) và Bandai Namco (CC BY-NC): **BLOCKED** cho kênh có quảng cáo. Mixamo cần tài khoản Adobe của chủ kênh: BLOCKED cho autopilot. CP03 chưa retarget mocap vào MPFB: chưa chạy.
- **earshot extra `listen`** (CLAP 776 MB + torch): không cài, không cần.
- **Khẩu hình tiếng Việt không cần ASR**: `pipeline/vi_syllable_words.py` (một tiếng = một đỉnh năng lượng) cho `lipsync.py --words`. Tương quan miệng–giọng tăng từ 0,413 lên 0,478 (Rhubarb 0,448); độ lệch 0 khung trên cả 4 câu.

## An toàn
- Không repo nào được chạy installer. Không thêm hook, MCP server hay skill vào HOME.
- Các cờ quét tự động trong phần đã chép đều đã đọc tay: `curl` trong `groom.py` là tham số độ xoăn tóc; "openai" trong `lipsync.py` là thư viện Whisper chạy máy, không phải API; `fetch_library.py` chỉ tải nguồn thương mại khi không có `--accept-noncommercial`; `cut-point-finder`/`rule-of-six-judge` tải Haar cascade từ GitHub OpenCV (BSD/Apache) khi chạy lần đầu.
- Chi phí API: 0 đồng.
