# LICENSE_REGISTER · Thư viện 50 diễn viên HQ (STUDIO-01)

Cập nhật 2026-12-16. Chỉ tài sản có trong bảng với trạng thái **USE** mới được tích hợp. Tài sản bên thứ ba **không** vào Git: nằm ở `/opt/mh`, `/opt/studio_assets*` (máy dựng); repo chỉ chứa script, manifest, ảnh bằng chứng JPG nhỏ.

| Tài sản / công cụ | Dùng làm gì | Giấy phép | Kiểm chứng | Trạng thái |
|---|---|---|---|---|
| MakeHuman system assets (lưới gốc, target/modifier mặt-thân, da, mắt, lông mày, mi, răng, lưỡi, tóc, rig `default`) | Toàn bộ thân, mặt, tóc 50 diễn viên | CC0 1.0 | Đầu mỗi `.mhclo/.mhmat` ghi "explicitly released as CC0 in september 2020" (30/30 quần áo + tóc, 23/23 da, 14/14 mày/mắt đã grep); MPFB2 `LICENSE.md` mục C | USE |
| MakeHuman clothes `female_elegantsuit01`, giày `shoes01/02/04/05/06` | Vest điều tra viên (C10), giày người lớn | CC0 1.0 | Header file `.mhclo` | USE (không dùng áo thun in logo MakeHuman). C09 nay mặc đồng phục kaki sinh thủ tục |
| MPFB2 (addon Blender) | Công cụ dựng người bằng script | Mã GPL-3.0-or-later; tài sản CC0 | `blender_manifest.toml`, `LICENSE.md` mục B–D: "no claim whatsoever over output… saved model files, renderings" | USE như công cụ; **không chép mã vào repo** |
| Blender 5.3 / bpy, Cycles, OIDN | Dựng, render | GPL / Apache-2.0 (OIDN) | Công cụ; đầu ra thuộc người dùng | USE |
| Áo bà ba, áo dài rộng/áo ma (vạt loft), nón lá, khăn vấn/khăn xếp, sừng quỷ hư cấu, râu sợi, tóc tơ chân tóc, biến dạng `warp_head`; vòng 7: `face_morph` (tỉ lệ mặt), `build_morph` (dáng béo/cơ/gầy), `fringe_lift` (vén mái tóc CC0 bob02/short03/braid01), `hair_veil` | Sinh thủ tục trong `studio/virtual/hq/mh_actor.py`, `facial_hair.py`, `hair_strands.py` | Mã của dự án | Không dùng mesh ngoài | USE |
| Poly Haven texture/HDRI (vải `rough_linen`, HDRI) | Vải, ánh sáng môi trường | CC0 | `studio/virtual/hq/assets_manifest.json` | USE |
| VieNeu-TTS v3 Turbo + 22 giọng preset | Hồ sơ giọng 50 nhân vật | Apache-2.0 (mã, trọng số, preset v3) | `voice_director/presets/voices.json`, `voice_director/LICENSES.md` | USE; **không** giọng v2 (CC BY-NC), không clone giọng người thật |
| Claude API (Opus 5.5) | Vision chấm QA, nghiên cứu | Điều khoản Anthropic; đầu ra thuộc người dùng | `tools/claude_api.py` ghi sổ chi phí | USE trong ngân sách 80 USD (nâng từ 40 USD theo duyệt của Tổng Thống) |

## Chưa tích hợp (cần quyết định/kiểm chứng trước)
| Tài sản | Lý do chưa dùng |
|---|---|
| CMU Motion Capture Database (BVH) | Trang CMU cho phép dùng tự do kể cả thương mại, cấm bán lại dữ liệu thô. Chưa tải, chưa kiểm bản BVH cụ thể → PLANNED cho thư viện chuyển động |
| Mixamo | Miễn phí bản quyền cho phim nhưng cấm phân phối lại file thô và cần tài khoản Adobe → không tự đăng ký thay chủ dự án |
| AMASS, SMPL/SMPL-X, Bandai Namco motion | Giấy phép phi thương mại hoặc hạn chế → **không dùng** |
| MediaPipe Face Landmarker | Apache-2.0; dự kiến cho biểu cảm từ video diễn viên thật (cần video có văn bản đồng ý) → PLANNED |

## Nguyên tắc nội dung
- Ma, quỷ, thực thể là **hư cấu**; D14 "Quỷ dân gian (hư cấu)" không mô phỏng thần linh, tượng thờ hay tín ngưỡng có thật.
- Không dựng khuôn mặt người thật, người nổi tiếng; mặt sinh từ modifier ngẫu nhiên tất định (`build_registry.py`).
