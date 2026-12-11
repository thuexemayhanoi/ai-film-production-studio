# SKILL_CATALOG · nạp đúng skill cho đúng việc (CP03)

Không bao giờ nạp cả `vendor/skills/`. Mỗi việc mở tối đa 3 tệp; script thì chạy, không đọc.

```bash
python3 tools/skill_pick.py --list         # danh sách lane
python3 tools/skill_pick.py camera         # tệp cần mở + script cần chạy cho 1 việc
python3 tools/skill_pick.py --measure      # số byte mở theo lane so với cả thư viện
```

| Lane | Việc | Mở trước (byte) | Chạy | Nguồn |
|---|---|---|---|---|
| `script-hook` | Kịch bản, hook 0–2 s, bảng beat Shorts | social-short-production (33,7 KB) | — | calesthio (MIT). DirectorSKILL vẫn là skill chính |
| `camera` | Góc máy, ống kính, chuyển động máy, khung 9:16 | animation-direction/SKILL.md (12,7 KB) | `anim_lib.py`: rig, `distance_for_framing`, bảng overshoot | DisturbedMediaGroup (MIT). Không dùng `key()`/`ease_move()` trên Blender 5.x |
| `acting-body` | Anticipation, overshoot, follow-through, cử chỉ hài | 3d-animator/references/performance.md (11,3 KB) | runner CP03 (`craft`) | studioigor, Griff2325 (MIT) |
| `face-lipsync` | Khẩu hình, cảm xúc mặt, chớp mắt, liếc mắt | 3d-animator/references/facial-animation.md (26,8 KB) | `vi_syllable_words.py` → `lipsync.py --words` → `make_face.py` → `apply_face_curves.py` | studioigor (MIT) |
| `lighting` | Ánh sáng theo giờ, đèn thực tế, rim, catchlight | blender-time-of-day/SKILL.md (6,8 KB) | `scene_mood.py` (ngoại cảnh); runner CP03 `look` (nội cảnh) | EL4CTEO (MIT) |
| `materials` | Da, vải, gỗ, kim loại | blender-pbr-materials/SKILL.md (6,1 KB) | — | EL4CTEO |
| `character-build` | Nhân vật MPFB, tóc, áo, rig | blender-clothing/SKILL.md (5,2 KB) | `build_character.py` (cine3d) → `fix_character_cp03.py` | MPFB2 (CC0 tài sản) |
| `stylized-look` | Cel/toon, viền nét | blender-stylized-npr/SKILL.md (5,8 KB) | `toon_setup.py` | EL4CTEO |
| `render-cpu` | Cycles CPU | blender-rendering/SKILL.md (5,9 KB) | số đo: `runs/CP03-skills-3d/BENCH.md` | EL4CTEO |
| `sfx-foley` | SFX, foley, nền | earshot/SKILL.md (47,8 KB) | `earshot make "<mô tả tiếng Anh>" -o x.wav` | Leonxlnx (MIT, đầu ra tự do) |
| `pacing-retention` | Nhịp, hook, chỗ người xem bỏ đi | retention-oracle/SKILL.md (3,3 KB) | `retention.py`, `rhythm.py` | qiyascc (MIT) |
| `qa-art-tech` | Lỗi lưới, contact sheet, cắt | blender-asset-qa/SKILL.md (5,2 KB) | `qa_check.py`, `contact_sheet.py`, CP02 `qa_video.py --cuts`, `probe.py` | EL4CTEO, studioigor |
| `mix-master` | Trộn, master | — | `mix_cp03.py` (−14 LUFS, −1,5 dBTP) | đường CP02 giữ nguyên |

Đo bằng `skill_pick.py --measure`: thư viện Markdown đã chép 1.089.762 byte; một việc mở 3,3–47,8 KB (ít hơn 95,6–99,7 %). Đây là byte UTF-8, không phải token hay quota.

## Không nạp
- Repo PASS-REF chỉ ghi link ghim trong `runs/CP03-skills-3d/AUDIT_16_REPOS.md`: mở khi có lý do cụ thể.
- `JCaraballo113/agent-skills/blender-character`: không có giấy phép. Không dùng.
- Mọi hướng dẫn gọi dịch vụ trả phí (fal, Replicate, ElevenLabs, Meshy, Runway…): không dùng khi chưa được duyệt chi phí.
