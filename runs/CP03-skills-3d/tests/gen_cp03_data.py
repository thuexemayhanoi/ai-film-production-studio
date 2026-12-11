"""Gom số liệu CP03 (audit, catalog, A/B QA, rollout) thành cp03_data.json cho build_matrix_cp03.py.
usage: python3 gen_cp03_data.py <studio repo> <film dir> <qa dir> <out.json>"""
import json, os, subprocess, sys
S, FD, QA, OUT = sys.argv[1:5]

audit = [
 [1, "DisturbedMediaGroup/claude-animation-skill", "f7db48f", "MIT", "PASS-INSTALL · PARTIAL (key trên 5.x)", "Góc máy, ống kính, nhịp chuyển động", 15, "camera_rig + framing + bảng overshoot/follow chạy trong clip A/B", "key()/ease_move() dùng Action.fcurves đã bị bỏ ở Blender 5.x; runner tự key"],
 [2, "studioigor/3d-animator-skill", "16919e1", "MIT", "PASS-INSTALL", "Khẩu hình, cảm xúc mặt, mocap, QA", 23, "lipsync.py 4 câu Việt QA ok; apply_face_curves 32 ARKit keys trên MPFB", "fetch_library chặn LAFAN1/Bandai (phi thương mại) mặc định"],
 [3, "EL4CTEO/blender-skills", "6a3a46f", "MIT", "PASS-INSTALL", "Blender 5.3 headless: ánh sáng, QA lưới, mặt, rig, tóc, áo, NPR", 59, "qa_check.py tìm 6 lỗi thật trên nhân vật; công thức lighting-lookdev dùng trong clip", "Không chạy install/ (ghi ~/.claude)"],
 [4, "Leonxlnx/earshot", "7a7f7c5", "MIT; đầu ra tự do; nguồn CC0/PD", "PASS-INSTALL", "SFX, foley, nền", 5, "14 SFX trong clip; 2,3 s/âm; 279 MiB", "Không cài extra listen (torch + 776 MB)"],
 [5, "qiyascc/ai-skills", "828c376", "MIT", "PASS-INSTALL", "Nhịp phim, hook, giữ chân", 9, "retention.py + rhythm.py chạy trên cả 2 clip", "Bỏ 33 skill trading/quảng cáo; autonomous-director trùng qa_video CP02"],
 [6, "calesthio/generative-media-skills", "8c85352", "MIT", "PASS-INSTALL", "Tham chiếu đạo diễn hình, diễn xuất, Shorts, foley, mix", 21, "Dùng làm quy tắc cho camera/mix CP03", "Bỏ ~70 bài hướng dẫn dịch vụ trả phí"],
 [7, "Griff2325/cartoon-motion", "96ea1b0", "MIT", "PASS-INSTALL", "Tham chiếu biểu cảm hoạt hình", 7, "Chỉ Markdown", "—"],
 [8, "RobLe3/cc-blender-skill", "a2634b5", "MIT", "PASS-REF", "Công thức camera/ánh sáng (MCP)", 0, "Không chạy", "Trùng EL4CTEO"],
 [9, "MartinRapcan/blender-claude-skill", "ae55304", "MIT", "PASS-REF", "Tham chiếu bpy", 0, "Không chạy", "Trùng blender-core"],
 [10, "mromidev/claude-blender-skills", "567116b", "MIT", "PASS-REF", "Công thức phim ngắn", 0, "Không chạy", "gen_sfx.py gọi ElevenLabs trả phí: loại"],
 [11, "Evan1108-Coder/blender-cinematic-modeling-skill", "526d4a9", "MIT", "PASS-REF", "Dựng bối cảnh thủ tục", 0, "Không chạy", "Chỉ Markdown"],
 [12, "arjun988/blender-skills", "7b6c2b1", "MIT", "PASS-REF", "Tra cứu phong cách", 0, "Không chạy", "Thiên về game; meshy-3d trả phí"],
 [13, "MRCalderon3D/everything-ai-filmmaking", "b1901fb", "MIT", "BLOCKED cài · PASS-REF", "Cấu trúc kịch bản", 0, "Không chạy", "Installer ghi thư mục agent; nhà cung cấp fal/Replicate/ElevenLabs/Gemini"],
 [14, "62656456/ai-film-skills", "5fda574", "Apache-2.0", "PASS-REF", "Storyboard/hook (tiếng Trung)", 0, "Không chạy", "Prompt cho dịch vụ sinh ảnh/video; module xianxia không giấy phép"],
 [15, "UnderleveledBuilder/awesome-short-drama-skills", "8f2168f", "CC0", "PASS-REF", "Danh bạ skill phim ngắn", 0, "Không chạy", "Không có mã sản xuất"],
 [16, "JCaraballo113/agent-skills (blender-character)", "bb9c9dc", "Không có LICENSE", "BLOCKED", "—", 0, "Không chạy", "Không có giấy phép: không chép, không dùng"],
 ["T1", "makehumancommunity/mpfb2 2.0.18", "3dd4b20", "GPL-3.0 mã / CC0 tài sản / đầu ra tự do", "PASS", "Nhân vật người", 0, "Dựng nhân vật 11 s, 449 MiB", "Đã có trong cine3d, không cài trùng"],
 ["T2", "Poly Haven", "—", "CC0", "PASS", "Mô hình, vân, HDRI", 0, "Bối cảnh A/B", "Đã có trong cine3d"],
 ["T3", "DanielSWolf/rhubarb-lip-sync 1.14.0", "release", "MIT", "PASS", "Khẩu hình 9 hình (dự phòng)", 0, "~1,1 s/câu, bản trước", "Đã có trong cine3d"],
 ["R1", "Blender EEVEE (bpy 5.3.1, không GPU)", "—", "GPL", "BLOCKED", "Render", 0, "80 s/khung 320×180 (OpenGL phần mềm)", "Dùng Cycles CPU"],
 ["R2", "Mocap LAFAN1 / Bandai Namco", "—", "CC BY-NC-ND / CC BY-NC", "BLOCKED", "Chuyển động", 0, "Không tải", "Phi thương mại"],
]
cat = json.load(open(os.path.join(S, "vendor", "catalog.json"), encoding="utf-8"))
meas = json.loads(subprocess.run([sys.executable, os.path.join(S, "tools", "skill_pick.py"), "--measure"], capture_output=True, text=True).stdout)
mb = {r["lane"]: r["open_bytes"] for r in meas["lanes"]}
catalog = [[k, v["vi"], "; ".join(v.get("open", [])) or v.get("with", ""), mb.get(k, 0), "; ".join(v.get("run", [])), ""] for k, v in cat["lanes"].items()]
ab = json.load(open(os.path.join(QA, "ab_rows.json"), encoding="utf-8"))
rollout = [
 [1, "Clip A/B 42 s 'Tam đại con gà'", "Cùng kịch bản, cùng nhân vật/bối cảnh/cắt/thiết lập render", "XONG"],
 [2, "Duyệt bằng mắt của chủ kênh", "Xem before/after/side-by-side trên Drive; đồng ý hay yêu cầu sửa", "CHỜ DUYỆT"],
 [3, "3 tập thí điểm (Shorts 9:16)", "Bối cảnh làng/lớp học, trang phục truyền thống, 2 nhân vật; render thử 30–60 s trước", "CHƯA CHẠY"],
 [4, "60 Shorts", "Theo lô 5 tập; mỗi lô QA PASS (qa_video, retention, lip-sync ≥ before) mới chạy lô sau", "CHƯA CHẠY"],
 [5, "211 truyện cười dân gian", "Kịch bản kiểm nguồn dân gian (public domain), không bôi nhọ nhóm người; render theo lô qua đêm", "CHƯA CHẠY"],
]
json.dump({"audit": audit, "catalog": catalog, "ab": ab, "rollout": rollout}, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("ok", len(audit), len(catalog), len(ab))
