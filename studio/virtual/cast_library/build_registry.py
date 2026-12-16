#!/usr/bin/env python3
"""Sinh CAST_REGISTRY.json: thư viện 50 diễn viên HQ (MakeHuman CC0) cho STUDIO-01.

    python3 studio/virtual/cast_library/build_registry.py          # ghi registry + đồng bộ cast_hq.json
    python3 studio/virtual/cast_library/build_registry.py --check  # chỉ kiểm tra (trùng mặt, ID, giọng)

Quy tắc:
- 6 diễn viên đang dùng trong phim giữ nguyên ID (MAI, ME, ONG_LAO, CHU_TRUNG, ANH_TRE, CO_TRUNG); 4 người đã có
  spec HQ thì spec đó KHÔNG bị ghi đè (phim HQ đang render dựa vào nó).
- Khuôn mặt riêng: mỗi nhân vật có bộ modifier hình khối mặt MakeHuman sinh tất định từ cast_id (không sao chép mặt).
- Trạng thái (PLANNED/BUILT/RENDERED/QA_FAILED/QA_PASS) giữ lại từ registry cũ; chỉ run_batch.py được đổi.
"""
import hashlib
import json
import pathlib
import random
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CAST_HQ = ROOT / "studio/virtual/hq/cast_hq.json"
REG = HERE / "CAST_REGISTRY.json"
MPFB_TARGETS = pathlib.Path("/root/.config/blender/5.3/extensions/user_default/mpfb/data/targets/target.json")

# ---- bảng nhân vật: (cast_id, actor_id, tên, nhóm, giới, tuổi, cao m, dáng, vai/nghề, tính cách, giọng, chỉnh giọng) ----
# dáng: slim|average|stocky|heavy|frail|athletic ; giọng: preset VieNeu v3 (Apache-2.0, voice_director/presets/voices.json)
C = [
    # Nhóm A · người dân
    ("A01", "ANH_TRE", "Anh Tuấn (chàng trai trẻ)", "A", "M", 24, 1.70, "slim", "thanh niên làng, đi làm xa về", "thẳng thắn, liều", "Hải Đăng", 0.0),
    ("A02", "A02", "Khánh", "A", "M", 21, 1.68, "athletic", "sinh viên về quê nghỉ hè", "tò mò, hay đùa", "Xuân Vĩnh", 0.0),
    ("A03", "A03", "Đạt", "A", "M", 27, 1.72, "stocky", "thợ xây", "ít nói, gan", "Quốc Tuấn", 0.0),
    ("A04", "A04", "Phong", "A", "M", 19, 1.66, "slim", "phụ quán, chạy xe ôm", "nhút nhát", "Adam bựa", -0.5),
    ("A05", "MAI", "Mai", "A", "F", 22, 1.58, "slim", "con gái út, ở nhà chăm mẹ", "hiền, cảnh giác", "Trúc Ly", 0.0),
    ("A06", "A06", "Lan", "A", "F", 25, 1.60, "average", "cô giáo trường làng", "điềm tĩnh, lý trí", "Đoan Trang", 0.6),
    ("A07", "A07", "Hà", "A", "F", 20, 1.56, "slim", "công nhân may", "nhanh nhảu, dễ hoảng", "Ngọc Trân", 0.0),
    ("A08", "A08", "Thảo", "A", "F", 27, 1.62, "average", "y tá trạm xá", "bình tĩnh, tốt bụng", "Mai Anh", -0.3),
    ("A09", "CHU_TRUNG", "Chú Trung", "A", "M", 48, 1.68, "stocky", "trưởng thôn", "nghiêm, giấu chuyện", "Phạm Tuyên", 0.0),
    ("A10", "A10", "Bác Hùng", "A", "M", 52, 1.65, "heavy", "chủ quán nước đầu làng", "xởi lởi, mê tín", "Quang Sơn", 0.0),
    ("A11", "A11", "Anh Sáu", "A", "M", 42, 1.70, "athletic", "thợ mộc", "cục tính", "Minh Đức", 0.0),
    ("A12", "A12", "Chú Bình", "A", "M", 55, 1.63, "slim", "cán bộ xã về hưu", "cẩn trọng", "Đức Trí", 0.0),
    ("A13", "CO_TRUNG", "Cô Trung (vợ trưởng thôn)", "A", "F", 45, 1.55, "average", "nội trợ, bán tạp hóa", "lo âu, thương người", "Đoan Trang", -1.0),
    ("A14", "A14", "Chị Hạnh", "A", "F", 40, 1.57, "slim", "thợ may", "sắc sảo", "Ngọc Linh", 0.0),
    ("A15", "A15", "Cô Nga", "A", "F", 50, 1.54, "heavy", "bán bún sáng", "ồn ào, tốt bụng", "Thùy Dung", 0.0),
    ("A16", "ME", "Mẹ (mẹ của Mai)", "A", "F", 58, 1.52, "average", "người mẹ goá", "dịu dàng, bí ẩn", "Ngọc Huyền", 0.0),
    ("A17", "ONG_LAO", "Ông Tư (ông lão)", "A", "M", 78, 1.60, "frail", "cụ già giữ đình", "thông thái, ít lời", "Thiền Tâm Đức", 0.0),
    ("A18", "A18", "Cụ Lộc", "A", "M", 84, 1.58, "frail", "cụ đồ dạy chữ Hán ngày xưa", "chậm rãi, hay kể chuyện cũ", "Thiền Tâm Đức", -1.2),
    ("A19", "A19", "Bà Năm", "A", "F", 76, 1.48, "frail", "bà cụ trầu cau", "hiền, lẫn", "Kim Thanh", 0.0),
    ("A20", "A20", "Cụ Thìn", "A", "F", 85, 1.45, "frail", "bà cụ biết chuyện làng", "khó tính, linh cảm", "Kim Thanh", -1.0),
    # Nhóm B · trẻ em, thiếu niên
    ("B01", "B01", "Bé Tí", "B", "M", 7, 1.20, "slim", "cậu bé nghịch ngợm", "hiếu động", "Quỳnh Anh", -2.0),
    ("B02", "B02", "Cu Bin", "B", "M", 9, 1.30, "average", "cậu bé chăn trâu", "gan, hay chọc", "Quỳnh Anh", -2.5),
    ("B03", "B03", "Bé Na", "B", "F", 6, 1.15, "slim", "bé gái út nhà Bác Hùng", "ngây thơ", "Quỳnh Anh", 0.5),
    ("B04", "B04", "Bé Thơ", "B", "F", 10, 1.36, "slim", "chị cả trông em", "chững chạc", "Quỳnh Anh", 0.0),
    ("B05", "B05", "Hiếu", "B", "M", 15, 1.62, "slim", "học sinh lớp 9", "cứng đầu, tò mò", "Xuân Vĩnh", 1.5),
    ("B06", "B06", "Ngân", "B", "F", 14, 1.52, "slim", "học sinh lớp 8", "nhạy cảm, hay nhìn thấy điều lạ", "Ngọc Trân", 1.0),
    # Nhóm C · nghề nghiệp, dân gian
    ("C01", "C01", "Thầy Cả (thầy cúng)", "C", "M", 62, 1.64, "slim", "thầy cúng làng", "uy nghiêm, đáng ngờ", "Minh Đức", -1.5),
    ("C02", "C02", "Sư Minh Tịnh (nhà sư)", "C", "M", 46, 1.68, "slim", "sư trụ trì chùa làng", "từ bi, điềm tĩnh", "Thiện Minh", -0.5),
    ("C03", "C03", "Chị Mận (bán hàng rong)", "C", "F", 34, 1.56, "slim", "gánh hàng rong", "lanh lợi", "Mỹ Duyên", 0.0),
    ("C04", "C04", "Bà Tám (bán hàng chợ)", "C", "F", 60, 1.50, "heavy", "sạp rau chợ phiên", "chua ngoa, nhiều chuyện", "Kim Thanh", 0.8),
    ("C05", "C05", "Anh Lực (đánh cá)", "C", "M", 38, 1.69, "athletic", "người đánh cá sông", "chất phác", "Thái Sơn", 0.0),
    ("C06", "C06", "Dì Sáu (lái đò)", "C", "F", 52, 1.53, "average", "người lái đò bến sông", "trầm, biết nhiều", "Ngọc Huyền", -1.0),
    ("C07", "C07", "Chú Mạnh (làm ruộng)", "C", "M", 47, 1.66, "athletic", "nông dân", "hiền lành", "Phạm Tuyên", -0.8),
    ("C08", "C08", "Ông Khuê (trông nghĩa trang)", "C", "M", 66, 1.62, "slim", "người canh nghĩa địa", "lầm lì, kỳ quặc", "Quang Sơn", -1.5),
    ("C09", "C09", "Anh Cường (bảo vệ)", "C", "M", 35, 1.74, "stocky", "bảo vệ đêm nhà máy", "thực tế, không tin ma", "Quốc Tuấn", -1.0),
    ("C10", "C10", "Chị Vy (điều tra viên)", "C", "F", 33, 1.63, "athletic", "điều tra viên hư cấu", "sắc bén, hoài nghi", "Mai Anh", 0.0),
    # Nhóm D · ma, thực thể (hư cấu)
    ("D01", "D01", "Ma nữ áo trắng", "D", "F", 22, 1.60, "slim", "hồn ma thiếu nữ", "u uất", "Trúc Ly", -1.0),
    ("D02", "D02", "Ma nữ tóc dài", "D", "F", 25, 1.62, "slim", "hồn ma tóc phủ mặt", "im lặng, rình rập", "Đoan Trang", -2.0),
    ("D03", "D03", "Ma nữ áo đỏ", "D", "F", 24, 1.61, "slim", "oán hồn áo đỏ", "giận dữ", "Ngọc Trân", -1.5),
    ("D04", "D04", "Hồn ma cô dâu", "D", "F", 21, 1.58, "slim", "cô dâu chết trước ngày cưới", "buồn, níu kéo", "Trúc Ly", -0.5),
    ("D05", "D05", "Hồn ma ông lão", "D", "M", 80, 1.58, "frail", "hồn ông cụ về nhà cũ", "lặng lẽ, nhắc nhở", "Thiền Tâm Đức", -2.0),
    ("D06", "D06", "Hồn ma bà lão", "D", "F", 82, 1.46, "frail", "hồn bà cụ ngồi đầu giường", "ám ảnh", "Kim Thanh", -2.0),
    ("D07", "D07", "Bóng ma trẻ em", "D", "F", 7, 1.18, "slim", "hồn bé gái chết đuối", "đòi chơi", "Quỳnh Anh", -1.0),
    ("D08", "D08", "Ma không mặt", "D", "F", 30, 1.60, "slim", "thực thể không mặt", "câm lặng", "Mỹ Duyên", -3.0),
    ("D09", "D09", "Bóng đen hình người", "D", "M", 35, 1.92, "slim", "bóng đen đứng cuối hành lang", "không nói", "Minh Đức", -4.0),
    ("D10", "D10", "Vong hồn bên sông", "D", "F", 28, 1.58, "slim", "vong người chết đuối", "lạnh, gọi tên", "Ngọc Linh", -2.0),
    ("D11", "D11", "Hồn ma cổ trang", "D", "M", 40, 1.66, "average", "vong quan lại thời phong kiến (hư cấu)", "kiêu, oán", "Đức Trí", -2.5),
    ("D12", "D12", "Người bị nhập", "D", "F", 30, 1.57, "slim", "người phụ nữ bị vong nhập", "thất thường", "Thùy Dung", -2.0),
    ("D13", "D13", "Thực thể biến dạng", "D", "M", 40, 2.05, "frail", "thực thể siêu nhiên méo mó", "không người", "Minh Đức", -5.0),
    ("D14", "D14", "Quỷ dân gian (hư cấu)", "D", "M", 45, 1.85, "stocky", "quỷ hư cấu, không mô phỏng tín ngưỡng thật", "hung, xảo", "Quang Sơn", -4.0),
]

# ---- tạo hình (ngoài tuổi/giới/dáng): tóc, mày, áo, nón, fx ----
LOOK = {
    "A02": dict(hair="short02", brow="eyebrow001", shirt=("#5a6a72", "hip", "short"), trousers=("#2c2a28", "long")),
    "A03": dict(hair="short01", brow="eyebrow009", shirt=("#4b4a3c", "hip", "short"), trousers=("#3b3a35", "long")),
    # lô 1 vòng 5: A02/A04 trùng tóc (short03 bị đổi ngẫu nhiên thành short02) -> short04 nhuộm nâu kiểu thanh niên xe ôm
    "A04": dict(hair="short04", hair_tint=[0.11, 0.07, 0.045], brow="eyebrow003", shirt=("#7a6a55", "hip", "long"), trousers=("#24221f", "long")),
    "A01": dict(hair="short04", brow="eyebrow005", shirt=("#39424c", "hip", "long"), trousers=("#23211f", "long")),
    "A06": dict(hair="bob02", brow="eyebrow010", shirt=("#e6e1d3", "hip", "long"), trousers=("#1e1c1a", "long")),
    "A07": dict(hair="braid01", brow="eyebrow011", shirt=("#8a4b55", "hip", "short"), trousers=("#2a2622", "long")),
    "A08": dict(hair="short03", brow="eyebrow012", shirt=("#d9dfe2", "hip", "long"), trousers=("#3a4048", "long")),
    "A10": dict(hair="short04", brow="eyebrow004", shirt=("#6b5a3f", "hip", "short"), trousers=("#2d2a25", "calf")),
    "A11": dict(hair="short03", brow="eyebrow006", shirt=("#3e4a3a", "hip", "short"), trousers=("#2a2724", "long")),
    "A12": dict(hair="short01", brow="eyebrow008", shirt=("#c9c3b4", "hip", "long"), trousers=("#3a3631", "long")),
    "A13": dict(hair="bob02", brow="eyebrow007", shirt=("#5b3a3a", "hip", "long"), trousers=("#1c1a18", "long")),
    "A14": dict(hair="long01", brow="eyebrow011", shirt=("#2f4a4f", "hip", "long"), trousers=("#1c1a18", "long")),
    "A15": dict(hair="bob01", brow="eyebrow002", shirt=("#7a5c3a", "hip", "short"), trousers=("#201e1c", "long")),
    "A18": dict(hair="short04", brow="eyebrow004", shirt=("#d8d1c0", "knee", "long"), trousers=("#d6cfbf", "long"), hair_grey=0.8),
    "A19": dict(hair="bob01", brow="eyebrow002", shirt=("#3a2f28", "hip", "long"), trousers=("#151412", "long"), hair_grey=0.7),
    "A20": dict(hair="braid01", brow="eyebrow007", shirt=("#4a3c33", "hip", "long"), trousers=("#151412", "long"), hair_grey=0.85),
    "B01": dict(hair="short01", brow="eyebrow001", shirt=("#b8a46a", "hip", "short"), trousers=("#3a3f46", "shorts")),
    "B02": dict(hair="short02", brow="eyebrow003", shirt=("#6f7f86", "hip", "short"), trousers=("#2c2a26", "knee"), hat="non_la"),
    "B03": dict(hair="ponytail01", brow="eyebrow010", shirt=("#c98a8f", "hip", "short"), trousers=("#5a3d45", "shorts")),
    "B04": dict(hair="braid01", brow="eyebrow012", shirt=("#e7e2d6", "hip", "long"), trousers=("#2a2d38", "long")),
    "B05": dict(hair="short03", brow="eyebrow005", shirt=("#eceae4", "hip", "short"), trousers=("#2b3442", "long")),
    "B06": dict(hair="long01", brow="eyebrow011", shirt=("#eceae4", "hip", "long"), trousers=("#2b3442", "long")),
    "C01": dict(hair="short04", brow="eyebrow004", shirt=("#20181a", "ankle", "long"), trousers=("#d9d2c2", "long"), hair_grey=0.5),
    "C02": dict(hair=None, brow="eyebrow006", shirt=("#7a6448", "calf", "long"), trousers=("#6e5c44", "long")),
    "C03": dict(hair="ponytail01", brow="eyebrow010", shirt=("#7d5d6e", "hip", "long"), trousers=("#151412", "long"), hat="non_la"),
    "C04": dict(hair="bob02", brow="eyebrow002", shirt=("#5d6a4a", "hip", "long"), trousers=("#151412", "long"), hair_grey=0.4),
    "C05": dict(hair="short02", brow="eyebrow009", shirt=("#6a6150", "hip", "short"), trousers=("#3b3830", "knee"), hat="non_la", barefoot=True),
    "C06": dict(hair="bob01", brow="eyebrow007", shirt=("#4a3a2c", "hip", "long"), trousers=("#151412", "long"), hat="non_la", hair_grey=0.2),
    "C07": dict(hair="short01", brow="eyebrow008", shirt=("#57503f", "hip", "short"), trousers=("#2e2b26", "calf"), hat="non_la", barefoot=True),
    "C08": dict(hair="short04", brow="eyebrow004", shirt=("#2c2a28", "hip", "long"), trousers=("#24221f", "long"), hair_grey=0.65),
    # đồng phục bảo vệ kaki (lô 7: sơ mi xanh + jean thời trang sai nghề)
    "C09": dict(hair="short03", brow="eyebrow009", shirt=("#6b6747", "hip", "long"), trousers=("#4b4835", "long")),
    "C10": dict(hair="bob02", brow="eyebrow012", mh_clothes=["female_elegantsuit01", "shoes05"]),
    "D01": dict(hair="long01", brow="eyebrow011", shirt=("#e8e6df", "ankle", "long"), trousers=None,
                fx=dict(alpha=0.22, skin_tint=[0.62, 0.66, 0.70], emit=[0.55, 0.65, 0.8, 0.12], eye="white")),
    "D02": dict(hair="long01",  # vòng 7: tóc dài + rèm tóc rủ trước mặt (mh_actor.hair_veil); braid01 là bob ngắn
                brow="eyebrow010", shirt=("#cfc9bb", "ankle", "long"), trousers=None,
                fx=dict(skin_tint=[0.58, 0.60, 0.62], eye="black", hair_veil=1.0)),
    "D03": dict(hair="long01", brow="eyebrow011", shirt=("#6e0d12", "ankle", "long"), trousers=None,
                fx=dict(skin_tint=[0.66, 0.64, 0.64], eye="black", alpha=0.1)),
    # lô 8: không đọc ra cô dâu, mái bob che mắt -> búi gọn + khăn vấn đỏ, áo dài đỏ thẫm
    "D04": dict(hair="ponytail01", brow="eyebrow012", shirt=("#7a0f14", "ankle", "long"), trousers=None, hat="khan_van",
                fx=dict(alpha=0.18, skin_tint=[0.7, 0.7, 0.72], emit=[0.8, 0.5, 0.45, 0.06])),
    "D05": dict(hair="short04", brow="eyebrow004", shirt=("#e1ddd2", "calf", "long"), trousers=("#e1ddd2", "long"), hair_grey=0.95,
                fx=dict(alpha=0.3, skin_tint=[0.65, 0.68, 0.7], emit=[0.6, 0.7, 0.85, 0.1])),
    "D06": dict(hair="ponytail01",  # lô 9: bob nấm che 70% mặt, không hợp bà cụ -> búi
                brow="eyebrow002", shirt=("#2e2924", "hip", "long"), trousers=("#151412", "long"), hair_grey=0.9,
                fx=dict(alpha=0.3, skin_tint=[0.6, 0.62, 0.64], eye="white")),
    # lô 9: chết đuối mà tóc khô bồng, áo khô -> tóc dài bết, mọi vật liệu ướt (fx wet), da tái xanh
    "D07": dict(hair="long01", brow="eyebrow010", shirt=("#b9bcb2", "knee", "short"), trousers=None,
                fx=dict(alpha=0.3, skin_tint=[0.55, 0.65, 0.66], eye="black", emit=[0.5, 0.6, 0.75, 0.06], wet=True)),
    "D08": dict(hair="long01", brow="eyebrow011", shirt=("#bdbab2", "ankle", "long"), trousers=None,
                fx=dict(faceless=True, skin_tint=[0.72, 0.72, 0.72])),
    "D09": dict(hair=None, brow="eyebrow001", shirt=("#050505", "ankle", "long"), trousers=None, fx=dict(shadow=True)),
    "D10": dict(hair="long01", brow="eyebrow011", shirt=("#3b4740", "ankle", "long"), trousers=None,
                fx=dict(alpha=0.2, skin_tint=[0.45, 0.58, 0.56], eye="white", emit=[0.3, 0.55, 0.5, 0.06], wet=True)),  # lô 10: chết đuối phải ướt
    # lô 10: không đọc ra nam/quan lại -> khăn xếp đen, chòm râu (ma trong suốt nay được mọc râu), mày đậm
    "D11": dict(hair="ponytail01", brow="eyebrow006",  # búi tó của nam thời phong kiến dưới khăn xếp
                shirt=("#1d2a44", "ankle", "long"), trousers=None, hat="khan_xep",
                fx=dict(alpha=0.2, skin_tint=[0.62, 0.64, 0.68], eye="black")),
    "D12": dict(hair="long01", brow="eyebrow010", shirt=("#6b6157", "hip", "long"), trousers=("#1a1816", "long"),
                # lô 10: không thấy dấu hiệu bị nhập -> mắt đen, quầng mắt sâu, nét mặt lệch (key nướng sẵn)
                fx=dict(skin_tint=[0.56, 0.56, 0.55], eye="black",
                        bake_keys={"mouthSmileLeft": 0.55, "browDownRight": 0.6, "eyeSquintLeft": 0.35, "noseSneerRight": 0.3}),
                extra_mods={"eyes/l-eye-bag-in|l-eye-bag-out": 1.0, "eyes/r-eye-bag-in|r-eye-bag-out": 1.0,
                            "eyes/l-eye-bag-decr|l-eye-bag-incr": 1.0, "eyes/r-eye-bag-decr|r-eye-bag-incr": 1.0}),
    "D13": dict(hair=None, brow="eyebrow001", shirt=("#1b1a18", "calf", "long"), trousers=None,
                fx=dict(skin_tint=[0.42, 0.42, 0.44], eye="black", warp=1.0),
                extra_mods={"head/head-scale-vert-decr|head-scale-vert-incr": 0.9, "neck/neck-scale-vert-decr|neck-scale-vert-incr": 1.0,
                            "head/head-scale-horiz-decr|head-scale-horiz-incr": -0.6,
                            "chin/chin-jaw-drop-decr|chin-jaw-drop-incr": 0.8,
                            # lô 10: "biến dạng" mà thân/mặt bình thường -> lệch trái phải mạnh, tay dài, ngón dài
                            "eyes/l-eye-scale-decr|l-eye-scale-incr": 1.0, "eyes/r-eye-scale-decr|r-eye-scale-incr": -0.8,
                            "eyes/l-eye-trans-down|l-eye-trans-up": -1.0, "head/head-angle-in|head-angle-out": 1.0,
                            "mouth/mouth-angles-down|mouth-angles-up": -1.0,
                            "arms/l-lowerarm-scale-vert-decr|l-lowerarm-scale-vert-incr": 1.0,
                            "arms/r-lowerarm-scale-vert-decr|r-lowerarm-scale-vert-incr": 1.0,
                            "arms/l-upperarm-scale-vert-decr|l-upperarm-scale-vert-incr": 0.6,
                            "arms/r-upperarm-scale-vert-decr|r-upperarm-scale-vert-incr": 0.6,
                            "hands/l-hand-fingers-length-decr|l-hand-fingers-length-incr": 1.0,
                            "hands/r-hand-fingers-length-decr|r-hand-fingers-length-incr": 1.0}),
    "D14": dict(hair=None, brow="eyebrow009", shirt=("#2a1210", "hip", "short"), trousers=("#1a0e0c", "knee"),
                fx=dict(skin_tint=[0.40, 0.08, 0.06], eye="black", horns=True)),
}

FACE_GROUPS = ("head", "nose", "mouth", "eyes", "chin", "cheek", "forehead", "ears", "eyebrows")
BUILD = {"slim": (0.36, 0.30), "average": (0.5, 0.5), "stocky": (0.78, 0.74), "heavy": (0.5, 1.0),
         "frail": (0.22, 0.22), "athletic": (0.92, 0.42)}  # (muscle, weight) — vòng 2: nới rộng để dáng đọc được
# modifier thân theo dáng (cộng thêm, MakeHuman target CC0)
BUILD_MODS = {  # vòng 3: mạnh hơn — áo bà ba rộng che thân, dáng phải đọc qua vai, cổ, tay, mặt
    "athletic": {"torso/torso-vshape-decr|torso-vshape-incr": 0.9,  # không tăng cơ ngực: dưới áo rộng trông như ngực nữ
                 "arms/l-upperarm-muscle-decr|l-upperarm-muscle-incr": 0.9, "arms/r-upperarm-muscle-decr|r-upperarm-muscle-incr": 0.9,
                 "arms/l-upperarm-shoulder-muscle-decr|l-upperarm-shoulder-muscle-incr": 0.8,
                 "arms/r-upperarm-shoulder-muscle-decr|r-upperarm-shoulder-muscle-incr": 0.8,
                 "torso/measure-shoulder-dist-decr|measure-shoulder-dist-incr": 0.8, "neck/neck-scale-horiz-decr|neck-scale-horiz-incr": 0.4},
    "stocky": {"torso/torso-scale-horiz-decr|torso-scale-horiz-incr": 0.8, "neck/neck-scale-horiz-decr|neck-scale-horiz-incr": 0.8,
               "torso/measure-shoulder-dist-decr|measure-shoulder-dist-incr": 0.6, "head/head-fat-decr|head-fat-incr": 0.35,
               "torso/measure-waist-circ-decr|measure-waist-circ-incr": 0.5, "arms/l-upperarm-fat-decr|l-upperarm-fat-incr": 0.5,
               "arms/r-upperarm-fat-decr|r-upperarm-fat-incr": 0.5},
    "heavy": {"stomach/stomach-pregnant-decr|stomach-pregnant-incr": 0.75, "torso/torso-scale-depth-decr|torso-scale-depth-incr": 0.6,
              "hip/hip-scale-horiz-decr|hip-scale-horiz-incr": 0.4, "arms/l-upperarm-fat-decr|l-upperarm-fat-incr": 0.7,
              "arms/r-upperarm-fat-decr|r-upperarm-fat-incr": 0.7, "head/head-fat-decr|head-fat-incr": 0.7,
              "neck/neck-double-decr|neck-double-incr": 0.7, "torso/measure-waist-circ-decr|measure-waist-circ-incr": 0.6},
    "frail": {"head/head-fat-decr|head-fat-incr": -0.5, "torso/torso-scale-horiz-decr|torso-scale-horiz-incr": -0.35,
              "neck/neck-scale-horiz-decr|neck-scale-horiz-incr": -0.4},
    "slim": {"head/head-fat-decr|head-fat-incr": -0.3, "neck/neck-scale-horiz-decr|neck-scale-horiz-incr": -0.15},
}
OUTDOOR = {"A01", "A03", "A10", "A11", "B02", "C03", "C04", "C05", "C06", "C07", "C08", "C09"}
# lông mày theo giới (đã xem ảnh mẫu eyebrow001–012)
BROW_M = ["eyebrow008", "eyebrow009", "eyebrow012", "eyebrow001", "eyebrow002"]
BROW_F = ["eyebrow005", "eyebrow006", "eyebrow007", "eyebrow010", "eyebrow011", "eyebrow004"]


def brow_for(cid, sex, want):
    pool = BROW_M if sex == "M" else BROW_F
    return want if want in pool else pool[_rng(cid + "brow").randrange(len(pool))]


FRINGE = {"bob01"}  # vòng 7: mh_actor.fringe_lift vén mái bob02/short03/braid01 khỏi mặt; bob01 vẫn còn sợi vắt ngang mặt
HAIR_M = ["short01", "short02", "short04"]
HAIR_F = ["ponytail01", "long01"]
# râu sợi thật (vòng 5) theo vai: sư cạo râu, ma/thực thể không râu, cụ đồ râu dài
FACIAL = {"A01": "stubble", "A02": "none", "A03": "stubble_heavy", "A04": "none", "A09": "mustache",
          "A10": "stubble_heavy", "A11": "stubble_heavy", "A12": "mustache", "A17": "goatee", "A18": "beard_long",
          "C01": "goatee", "C02": "none", "C05": "stubble_heavy", "C07": "stubble", "C08": "stubble_heavy",
          "C09": "stubble", "D05": "goatee", "D09": "none", "D11": "goatee", "D13": "none", "D14": "none"}


def facial_for(cid, sex, y):
    if sex != "M" or y < 18:
        return "none"
    return FACIAL.get(cid, "stubble" if y >= 25 else "none")


def hair_for(cid, sex, y, grp, want):
    if not want or grp == "D" or want not in FRINGE:
        return want
    pool = HAIR_M if sex == "M" else (["ponytail01"] if y >= 40 else HAIR_F)
    return pool[_rng(cid + "hair").randrange(len(pool))]


def shoes_for(cid, sex, y, grp, look):
    """Giày dép MakeHuman CC0. Nông dân/đánh cá đi chân đất (đúng văn hoá); ma: không giày."""
    if grp == "D" or look.get("barefoot") or look.get("mh_clothes"):
        return None
    if y < 13:
        return None  # trẻ làng quê đi chân đất (Vision lô 5: giày thể thao xanh giống nhau, lệch bối cảnh)
    if y < 16:
        return "shoes04"
    if sex == "M":
        return "shoes04" if y >= 45 else ["shoes01", "shoes02", "shoes04"][_rng(cid).randrange(3)]
    return "shoes04" if y >= 45 else ["shoes05", "shoes06", "shoes04"][_rng(cid).randrange(3)]


def _rng(key):
    return random.Random(int(hashlib.sha256(key.encode()).hexdigest()[:12], 16))


def age_macro(y):
    """Tuổi (năm) -> macro Age của MakeHuman (0 = 1 tuổi, 0.1875 = 11, 0.5 = 25, 1 = 90)."""
    if y <= 11:
        return max(0.0, (y - 1) / 10 * 0.1875)
    if y <= 25:
        return 0.1875 + (y - 11) / 14 * 0.3125
    # lô 7: mọi người lớn trông trẻ hơn hồ sơ 10–20 tuổi (Vision) -> từ 30 tuổi cộng dồn tới +0,07 (~+9 năm thang MH)
    return min(1.0, 0.5 + (y - 25) / 65 * 0.5 + (min(0.07, (y - 30) / 15 * 0.07) if y > 30 else 0.0))


def height_macro(h, sex, y):
    """Chiều cao (m) -> macro Height xấp xỉ (MakeHuman đã tự thu nhỏ theo tuổi; chỉ chỉnh lệch so với chuẩn)."""
    if y < 16:
        return 0.5
    ref = 1.66 if sex == "M" else 1.56
    return max(0.0, min(1.0, 0.5 + (h - ref) / 0.30))


def skin_for(sex, y):
    s = "male" if sex == "M" else "female"
    return f"{'young' if y < 30 else ('middleage' if y < 50 else 'old')}_asian_{s}"  # vòng 5/lô 7: người lớn trông trẻ (Vision)


def face_modifiers(cast_id, n=30, sex="M", y=30, build="average"):
    """Bộ modifier mặt tất định theo cast_id (vòng 2): 24 hạng mục ngẫu nhiên σ0.55 (±0.95) + lớp đặc điểm
    tuổi/giới/dáng (người lớn trông đúng tuổi, nam có hàm/xương gò má rõ). Trái/phải cùng giá trị."""
    t = json.load(open(MPFB_TARGETS))
    cats = []
    for g in FACE_GROUPS:
        for c in t[g]["categories"]:
            o = c.get("opposites")
            if not o:
                continue
            nm = o["negative-unsided"] or o["negative-left"] or ""
            if g in ("head", "ears") and "trans" in nm:  # dịch chuyển cả đầu/tai: không làm mặt khác đi
                continue
            if nm.endswith("age-decr") or "fat-decr" in nm:  # do lớp đặc điểm quyết định
                continue
            if o["negative-unsided"] and o["positive-unsided"]:
                cats.append([f"{g}/{o['negative-unsided']}|{o['positive-unsided']}"])
            elif o["negative-left"] and o["positive-left"]:
                cats.append([f"{g}/{o['negative-left']}|{o['positive-left']}", f"{g}/{o['negative-right']}|{o['positive-right']}"])
    rng = _rng(cast_id)
    shapes = [f"head/{c['targets'][0]}" for c in t["head"]["categories"] if not c.get("opposites") and len(c["targets"]) == 1]
    out = {rng.choice(shapes): round(rng.uniform(0.4, 0.9), 3)}  # dáng đầu (oval/tròn/vuông/tam giác...)
    for names in rng.sample(cats, n):
        v = round(max(-1.0, min(1.0, rng.gauss(0, 0.72))), 3)  # vòng 5: σ0.55 -> 0.72 (Vision: "cùng base mesh")
        for nm in names:
            out[nm] = v

    def add(k, v, sided=False):
        ks = [k.replace("/", "/l-", 1).replace("|", "|l-"), k.replace("/", "/r-", 1).replace("|", "|r-")] if sided else [k]
        for kk in ks:
            out[kk] = round(max(-1.0, min(1.0, out.get(kk, 0.0) + v)), 3)
    if y >= 18:  # đúng tuổi: MakeHuman mặc định trông non
        add("head/head-age-decr|head-age-incr", min(1.0, 0.25 + (y - 18) / 45))
    if y >= 38:
        add("eyes/eye-bag-decr|eye-bag-incr", min(0.9, (y - 38) / 35), sided=True)
    if y >= 16 and sex == "M":
        add("chin/chin-width-decr|chin-width-incr", 0.6); add("chin/chin-bones-decr|chin-bones-incr", 0.5)
        add("nose/nose-scale-horiz-decr|nose-scale-horiz-incr", 0.2); add("mouth/mouth-scale-horiz-decr|mouth-scale-horiz-incr", 0.15)
        add("chin/chin-prominent-decr|chin-prominent-incr", 0.3); add("cheek/cheek-bones-decr|cheek-bones-incr", 0.3, sided=True)
        add("eyebrows/eyebrows-trans-down|eyebrows-trans-up", -0.2); add("forehead/forehead-scale-vert-decr|forehead-scale-vert-incr", -0.35)
    elif y >= 16:
        add("chin/chin-width-decr|chin-width-incr", -0.15); add("forehead/forehead-scale-vert-decr|forehead-scale-vert-incr", -0.3)
    for k, v in BUILD_MODS.get(build, {}).items():
        out[k] = round(max(-1.0, min(1.0, out.get(k, 0.0) + v)), 3)
    for k in list(out):  # vòng 7: mũi hếch cực đại lộ lòng lỗ mũi hồng (A19)
        if "nose-point-down" in k or "nostrils-angle" in k:
            out[k] = round(max(-0.42, min(0.42, out[k])), 3)
    return out


def all_modifier_names():
    t = json.load(open(MPFB_TARGETS)); names = set()
    for g, v in t.items():
        if not isinstance(v, dict) or "categories" not in v:
            continue
        for c in v["categories"]:
            o = c.get("opposites")
            if o:
                for side in ("unsided", "left", "right"):
                    n, p = o.get("negative-" + side), o.get("positive-" + side)
                    if n and p:
                        names.add(f"{g}/{n}|{p}")
            else:
                names.update(f"{g}/{tg}" for tg in c["targets"])
    return names


def hq_spec(row, look):
    cid, aid, name, grp, sex, y, h, build, *_ = row
    mus, wei = BUILD[build]
    spec = {"macro": {"gender": 1.0 if sex == "M" else 0.0, "age": round(age_macro(y), 4), "muscle": mus,
                      "weight": wei, "height": round(height_macro(h, sex, y), 3), "proportions": 0.5},
            "skin": skin_for(sex, y), "eyes": "high-poly", "eye_mat": "brown",
            "eyebrows": brow_for(cid, sex, look.get("brow", "")), "height_m": h, "eyelashes": "eyelashes02" if sex == "F" else "eyelashes01"}
    look = dict(look, hair=hair_for(cid, sex, y, grp, look.get("hair")))
    if look.get("hair"):
        g = look.get("hair_grey", 0.0)
        base = (0.035, 0.028, 0.024)
        spec["hair"] = look["hair"]
        spec["hair_tint"] = look.get("hair_tint") or [round(b + (0.45 - b) * g, 3) for b in base]
    spec["modifiers"] = dict(face_modifiers(cid, sex=sex, y=y, build=build), **look.get("extra_mods", {}))
    if y < 12:
        # lô 9: bé 7 tuổi đọc ra thiếu niên (đầu nhỏ, chân dài, có eo) -> đầu to hơn, tỉ lệ thường không lý tưởng hoá
        spec["macro"]["proportions"] = 0.2
        spec["modifiers"].pop("head/head-fat-decr|head-fat-incr", None)
        spec["modifiers"].update({"head/head-scale-horiz-decr|head-scale-horiz-incr": 0.25,
                                  "head/head-scale-vert-decr|head-scale-vert-incr": 0.2,
                                  "head/head-scale-depth-decr|head-scale-depth-incr": 0.2})
    if sex == "M":
        # nam: lưới MH để ngực nhô (trẻ) hoặc chảy xệ (già), áo đẩy theo pháp tuyến thành dáng ngực nữ
        # (lỗi B05 vòng 5; vòng 6: cụ ông A17/A18 'áo lộ ngực dáng nữ')
        spec["modifiers"].update({"torso/torso-muscle-pectoral-decr|torso-muscle-pectoral-incr": -0.6 if y < 30 else -0.3,
                                  "breast/breast-point-decr|breast-point-incr": -1.0,
                                  "breast/nipple-point-decr|nipple-point-incr": -1.0})
        if y >= 45:
            spec["modifiers"]["breast/breast-volume-vert-down|breast-volume-vert-up"] = min(1.0, 0.4 + (y - 45) / 50)
            spec["modifiers"]["breast/breast-trans-down|breast-trans-up"] = min(0.8, 0.3 + (y - 45) / 60)
    if cid in OUTDOOR:
        spec["skin_tone"] = "tan"  # rám nắng: làm việc ngoài trời
    sh = shoes_for(cid, sex, y, grp, look)
    if sh:
        spec["shoes"] = sh
    if cid == "D13":
        spec["macro"].update(proportions=0.0, weight=0.15, muscle=0.2)
    if look.get("mh_clothes"):
        spec["mh_clothes"] = look["mh_clothes"]
    else:
        col, hem, sleeve = look["shirt"]
        outfit = {"shirt": {"style": "ao_ba_ba" if hem == "hip" else "ao_dai_rong", "color": col, "hem": hem,
                            "sleeve": sleeve, "buttons": hem == "hip"}}
        outfit["trousers"] = {"length": "none"} if look.get("trousers") is None else \
            {"color": look["trousers"][0], "length": look["trousers"][1]}
        spec["outfit"] = outfit
    for k in ("hat", "fx"):
        if look.get(k):
            spec[k] = look[k]
    return spec


def main(check_only=False):
    cast_hq = json.load(open(CAST_HQ))
    old = json.load(open(REG)) if REG.exists() else {"actors": []}
    old_state = {a["cast_id"]: a for a in old["actors"]}
    actors, problems = [], []
    seen_ids = set()
    for row in C:
        cid, aid, name, grp, sex, y, h, build, role, persona, voice, pitch = row
        if aid in seen_ids:
            problems.append(f"trùng actor_id {aid}")
        seen_ids.add(aid)
        legacy_hq = aid in cast_hq["actors"] and cid not in LOOK
        spec = dict(cast_hq["actors"][aid]) if legacy_hq else hq_spec(row, LOOK.get(cid, {}))
        spec["facial_hair"] = facial_for(cid, sex, y)  # chỉ bản thư viện; cast_hq.json của phim không đổi
        prev = old_state.get(cid, {})
        actors.append({
            "cast_id": cid, "actor_id": aid, "name": name, "group": grp, "sex": sex, "age": y, "height_m": h,
            "build": build, "role": role, "persona": persona, "legacy_film_id": aid in {"MAI", "ME", "ONG_LAO",
                                                                                         "CHU_TRUNG", "ANH_TRE", "CO_TRUNG"},
            "spec_locked": legacy_hq,
            "voice": {"engine": "vieneu", "preset": voice, "pitch_semitones": pitch,
                      "post": "ghost_whisper_reverb" if grp == "D" else "none",
                      "seed": int(hashlib.sha256(("voice" + cid).encode()).hexdigest()[:6], 16)},
            "hq": spec,
            "variants": {"rehearsal": "Three.js body.js (studio/virtual/cast/<ID>.json) hoặc HQ proxy, không SSS",
                         "hq": f"$STUDIO_ASSETS/actors/{aid}.blend"},
            "status": prev.get("status", "PLANNED"), "qa": prev.get("qa", {}), "history": prev.get("history", []),
        })
    # mặt không trùng: so bộ modifier
    sig = {}
    for a in actors:
        k = json.dumps(a["hq"].get("modifiers", {}), sort_keys=True) + a["hq"]["skin"] + str(a["hq"]["macro"])
        if k in sig:
            problems.append(f"{a['cast_id']} trùng hình với {sig[k]}")
        sig[k] = a["cast_id"]
    valid = all_modifier_names()
    for a in actors:
        for m in a["hq"].get("modifiers", {}):
            if m not in valid:
                problems.append(f"{a['cast_id']}: modifier không tồn tại {m}")
    groups = {g: sum(1 for a in actors if a["group"] == g) for g in "ABCD"}
    print(f"[registry] {len(actors)} diễn viên {groups}; lỗi: {problems or 'không'}")
    if problems or len(actors) != 50:
        sys.exit(1)
    if check_only:
        return
    reg = {"schema": "studio.cast_registry/1", "studio": "STUDIO-01", "count": len(actors),
           "statuses": ["PLANNED", "BUILT", "RENDERED", "QA_FAILED", "QA_PASS"],
           "pass_rule": "QA_PASS chỉ khi MỌI tiêu chí >= 7/10 (không lấy trung bình), có ảnh render và đánh giá Vision",
           "actors": actors}
    REG.write_text(json.dumps(reg, ensure_ascii=False, indent=1))
    # đồng bộ cast_hq.json: thêm mới, KHÔNG sửa 4 spec đã khóa
    changed = 0
    for a in actors:
        if not a["spec_locked"] and cast_hq["actors"].get(a["actor_id"]) != a["hq"]:
            cast_hq["actors"][a["actor_id"]] = a["hq"]; changed += 1
    CAST_HQ.write_text(json.dumps(cast_hq, ensure_ascii=False, indent=1))
    print(f"[registry] ghi {REG.relative_to(ROOT)}; cast_hq.json +{changed} spec")


if __name__ == "__main__":
    main("--check" in sys.argv)
