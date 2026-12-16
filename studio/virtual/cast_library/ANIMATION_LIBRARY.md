# ANIMATION_LIBRARY · Thư viện diễn xuất dùng chung (STUDIO-01)

Cập nhật 2026-12-16. Mọi diễn viên HQ dùng **chung một khung xương** MakeHuman `default` (163 xương, có ngón tay, mắt, hàm).
Chuyển động được giải ở engine Three.js (`studio/virtual/actors/actors.js`, tư thế là hàm thuần của khung) rồi retarget sang
rig HQ (`studio/virtual/hq/hq_rig.py: Retarget`) khi render Cycles. Vì vậy **một lần diễn dùng được cho cả 50 diễn viên**
(rig được co theo chiều cao mắt từng người).

Trạng thái: **READY** = có code + đã render thật + QA tự động; **PARTIAL** = có nhưng chưa QA hoặc chưa đủ tự nhiên;
**PLANNED** = chưa làm (ghi đường làm). Không đánh dấu READY khi chưa render và kiểm tra.

## A. Thân và di chuyển
| Động tác | Trạng thái | Nguồn / bằng chứng | Ghi chú, đường nâng cấp |
|---|---|---|---|
| Đứng (idle, thở) | READY | `actors.js` 'idle' + `breath`; VS03 | Thở/dồn trọng tâm còn đều, chưa ngẫu nhiên |
| Đi (walk_to, theo đường) | READY | `actors.js` 'walk_to'; `tests/actor_qa.mjs` trượt chân 0 cm | Dáng đi thủ tục, gối gập ít → nâng cấp bằng mocap CMU |
| Ngồi / đứng dậy | PARTIAL | 'sit', 'stand_up' | Chưa QA va chạm ghế cho thân HQ đầy đặn |
| Tay buông thả lỏng, ngón khép | READY (ảnh nghiệm thu) | `hq_rig.Retarget.curl_fingers` (vòng 5; trục X cục bộ, đã thử X/Z trên A11) | Chưa nối vào lần diễn Three.js: bake chưa có góc ngón riêng |
| Quay người, quay đầu, nhìn quanh | READY | 'turn_to', 'look_at' (vặn thân khi ngoảnh, commit fa7319d) | — |
| Chạy, bỏ chạy | PLANNED | — | CMU mocap (chạy) → retarget BVH sang rig `default`; QA trượt chân |
| Cúi, quỳ, nằm | PLANNED | — | Tư thế khoá (pose library) + IK chân chạm sàn |
| Bò, kéo lê chân, đi lén | PLANNED | — | Mocap + chỉnh tay; cần QA xuyên sàn |
| Lùi lại, giật mình, run rẩy | PLANNED | — | Lớp cộng (additive) trên đi/đứng: giật vai, run tay tần số 6–9 Hz |

## B. Tương tác đạo cụ
| Động tác | Trạng thái | Nguồn / bằng chứng | Ghi chú |
|---|---|---|---|
| Mở cửa (đẩy/kéo), đóng cửa | READY | 'push_open', 'pull_open', 'close'; QA Q03 cửa chặn/mở/qua ngưỡng | — |
| Cài then / nhấc then | READY | 'latch', 'unlatch'; `performance.py` bắt DOOR_LATCHED_PASS | — |
| Cầm đèn dầu, đặt, nhặt, đưa, nhận | READY | 'pick', 'place', 'give', 'receive'; tay–đích ≤ 0,7 cm (VS03) | HQ: đèn không bị quần/vạt áo chắn (shadow linking, commit bd29572) |
| Cầm nến | PLANNED | — | Dùng lại logic đèn (`lamp`) với đạo cụ nến + nguồn sáng nhỏ |
| Chỉ tay, cử chỉ | PARTIAL | 'gesture', 'reach' | Bàn tay mới có tư thế ngón cơ bản |
| Gánh đòn gánh | PARTIAL | `body.js` 'carrying_pole' | Lần diễn Mẹ chưa QA |

## C. Mặt: biểu cảm, khẩu hình, mắt
| Hạng mục | Trạng thái | Nguồn | Ghi chú |
|---|---|---|---|
| 52 face unit ARKit + 15 viseme Meta | READY (mọi diễn viên HQ) | MPFB `FaceService` (CC0) trong `mh_actor.py` | Bảng nghiệm thu mỗi diễn viên có mặt sợ + viseme "a" |
| Sợ, buồn, giận, trung tính | READY | `actor_sheet.py` EXPR | Cường độ còn nhẹ (Vision chấm biểu cảm) |
| Khóc, cười, hoảng loạn | PLANNED | — | Thêm EXPR + nước mắt (vật liệu ướt) |
| Răng/lưỡi theo khẩu hình | READY (sau lô 6) | `mh_actor.link_mouth_keys`: driver AVERAGE nối key răng/lưỡi với key thân | Trước đó hàm dưới đứng yên ở mọi diễn viên, kể cả phim CP07-V3 đã render |
| Mày/mi/tóc theo biểu cảm | PARTIAL (vòng 7, ảnh thử) | `link_mouth_keys` mở rộng: mọi lưới con có shape key cùng tên (lông mày, lông mi, tấm tóc) nhận driver từ thân | Trước vòng 7 mày đứng yên khi trán nhướng → "sợ" đọc thành "giận"; chớp mắt mi không khép. Phim CP07-V3 dính lỗi này. Chờ Vision vòng 7 |
| Tỉ lệ mặt riêng, dấu tuổi | PARTIAL (vòng 7) | `face_morph`: hàm, gò má, mặt dài/ngắn, sống/cánh mũi, cung mày, cằm, sọ, miệng, môi; ≥32 tuổi: rãnh mũi–má, má xệ, hàm bạnh; già gầy: má hóp. Cộng vào mọi key nên vẫn diễn được | Tắt bằng `HQ_FACE_MORPH=0` (dựng lại diễn viên phim cũ y hệt) |
| Khẩu hình tiếng Việt theo âm vị | READY (thử nghiệm) | `studio/virtual/hq/vi_visemes.py` (G2P Việt → viseme) + đường bao âm | Cần nghe-nhìn đối chiếu từng câu; "Mai" từng bị đọc lệch thanh |
| Râu/ria đi theo khẩu hình | READY (ảnh viseme "a") | `hq/facial_hair.py`: hệ hạt lông mọc trên lưới da, đi theo shape key | Tóc đầu là Curves gắn xương đầu: đúng khi quay đầu, không biến dạng theo cơ mặt |
| Chớp mắt, nhìn theo | READY | 'blink', `eyes` trong bake | — |

## D. Ma và siêu nhiên
| Hiệu ứng | Trạng thái | Nguồn | Ghi chú |
|---|---|---|---|
| Ma trong suốt theo viền (Fresnel) | READY (vật liệu) | `mh_actor.py: apply_fx` (`fx.alpha`), D01, D04–D07, D10, D11 | Giữa mặt đặc, viền mờ; răng/lưỡi giữ lại (sau lô 8), khăn/nón dựng sau fx nên đặc |
| Da tái, mắt trắng/đen, phát sáng lạnh | READY (vật liệu) | `fx.skin_tint`, `fx.eye`, `fx.emit` | — |
| Không mặt (D08) | READY (hình, ảnh thử) | `fx.faceless` + `faceless_smooth` (làm phẳng vùng mặt trên lưới, tắt key biểu cảm, ẩn răng/lưỡi) | Còn vệt mí mờ; chưa qua Vision sau sửa |
| Bóng đen (D09) | READY (vật liệu) | `fx.shadow` | Cần sương/ngược sáng để đọc được hình |
| Tóc dài rủ phủ mặt (D02) | PARTIAL (vòng 7, ảnh thử) | `fx.hair_veil` → `hair_veil`: bản sao tấm tóc làm rèm khép trước mặt, chừa khe giữa; tóc gốc giữ nguyên | Thử 1 dời tấm gốc → hai bên đầu hói |
| Biến dạng (D13), sừng quỷ hư cấu (D14) | READY (hình, ảnh thử) | `fx.warp` → `warp_head` (nửa mặt xệ, sọ lệch, hàm dài lệch; mắt/mày/răng cùng trường, vẫn diễn được) + tay/ngón dài; `add_horns` | Sừng còn trơn như nhựa |
| Xuất hiện / biến mất | PARTIAL | engine 'appear', 'disappear' (bật/tắt) | Cần mờ dần theo khung ở `hq_render.py` (hòa lớp) |
| Ma chết đuối ướt (D07, D10) | READY (vật liệu, ảnh thử) | `fx.wet`: nhám thấp mọi vật liệu, vải sẫm, tóc sợi bóng bết | Chưa có nước nhỏ giọt/rong |
| Người bị nhập (D12): nét mặt lệch nướng sẵn | READY (shape key) | `fx.bake_keys` | hq_render đặt lại key mỗi khung: cần cộng thêm thay vì ghi đè |
| Bay lơ lửng, di chuyển giật cục bất thường | PLANNED | — | Lệch gốc rig theo hàm khung (nhấp nhô 2–4 cm, nhảy khung 1–2 frame) |

## Kiểm tra bắt buộc trước khi dùng trong phim
`node studio/virtual/tests/actor_qa.mjs` (trượt chân ≤ 2 cm, tay ≤ 1 cm, đặt đèn, thân cách vật ≥ 0,2 m) và
`python3 studio/virtual/director/performance.py check` cho từng lần diễn. Với rig HQ: render 1 khung mỗi cảnh trước (`hq_render.py --frames`).
