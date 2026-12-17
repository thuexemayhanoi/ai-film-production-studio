#!/usr/bin/env python3
"""Bước 1 · Kịch bản phim dài từ một dòng Master Matrix (Claude API qua tools/claude_api.py).

  python3 studio/longfilm/write.py HOR-003            # -> private/films/HOR-003/screenplay.json

Kịch bản là chuyển thể MỚI bằng tiếng Việt từ tác phẩm phạm vi công cộng / dữ kiện công khai; không chép bản dịch.
Đầu ra nằm trong private/ (gitignore): phim chưa phát hành không đưa lên GitHub.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATRIX = ROOT / "private/matrix/master68.json"
FILMS = ROOT / "private/films"

VOICES = ["Thiện Minh", "Thiền Tâm Đức", "Thanh Bình", "Hải Đăng", "Quốc Tuấn", "Xuân Vĩnh", "Phạm Tuyên", "Minh Đức",
          "Quang Sơn", "Thái Sơn", "Đức Trí", "Adam", "Ngọc Huyền", "Ngọc Linh", "Quỳnh Anh", "Đoan Trang", "Trúc Ly",
          "Mai Anh", "Ngọc Trân", "Thục Đoan", "Mỹ Duyên", "Kim Thanh"]
ACTS = ["idle", "enter_left", "enter_right", "exit_left", "exit_right", "walk_center", "kneel", "bow", "point",
        "recoil", "raise_arms", "look_back", "fall", "float", "vanish", "appear", "tremble", "write", "sit"]
SFX = ["thunder", "door", "bell", "gong", "footsteps", "wind_gust", "fire", "water", "chains", "whoosh", "heartbeat",
       "drum", "crow", "temple_bell", "knock", "glass", "horse"]
AMB = ["wind", "rain", "river", "forest_night", "temple", "indoor", "underworld", "storm", "sea", "crowd", "snow", "silence"]
LIGHTS = ["moon", "lantern", "candle", "fire", "daylight", "ghostfire", "dusk", "storm"]

SYSTEM = """Bạn là biên kịch phim kinh dị – bí ẩn tiếng Việt cho kênh YouTube "Bí Ẩn Sau Nửa Đêm".
Bạn chuyển thể tác phẩm cổ (phạm vi công cộng) hoặc dữ kiện công khai thành kịch bản phim hoạt hình 2D u tối,
có người kể chuyện và nhân vật nói thoại. Viết lời MỚI của riêng bạn, không chép nguyên văn bản dịch nào.
Nguyên tắc: hook mạnh trong 20 giây đầu; nhân quả rõ; nhân vật nhất quán; thoại tự nhiên, ngắn, hợp thời đại;
hồi hộp bằng không khí, âm thanh, khoảng lặng; KHÔNG máu me, không thương tích đồ họa, không bạo lực gây sốc;
trung thành với cốt truyện gốc (được thêm chi tiết dựng cảnh, không bóp méo kết cục). Với dữ kiện có thật: tách
rõ dữ kiện / giả thuyết / cảnh tái hiện, không khẳng định siêu nhiên.
Chỉ xuất MỘT đối tượng JSON hợp lệ, không markdown, không lời dẫn."""

PROMPT = """Phim: {id} — "{title}"
Nguồn: {src} — {author}. URL tham khảo: {url}
Hướng kịch bản: {hook}
Thời lượng mục tiêu: {minutes} phút (cho phép 10–30). Tổng lời đọc + thoại khoảng {syll} chữ (âm tiết tiếng Việt),
tức khoảng {beats_lo}–{beats_hi} beat. Phim dưới 10 phút là KHÔNG đạt, nên viết đủ dài.

Schema JSON:
{{
 "title": "tên phim tiếng Việt (giữ: {title})",
 "logline": "1 câu",
 "source_credit": "Phỏng theo ... (tác giả, tác phẩm, năm/thế kỷ)",
 "characters": [{{"id":"MA_IN_HOA","name":"tên","sex":"M|F","age":30,"kind":"human|ghost|demon|deity|creature",
    "height":1.0,
    "role":"vai trò ngắn","look":"MÔ TẢ BẰNG TIẾNG ANH cho họa sĩ: thời đại, trang phục, màu, tóc, vóc dáng, nét mặt",
    "voice":"một giọng trong danh sách"}}],
 "locations": [{{"id":"L1","name":"tên","look":"MÔ TẢ BẰNG TIẾNG ANH cho họa sĩ vẽ phông nền (kiến trúc, cây, vật, thời đại)",
    "time":"night|dusk|day","weather":"none|rain|fog|snow|wind|storm","ambience":"{amb}","light":"{lights}"}}],
 "scenes": [{{"id":"S01","location":"L1","chapter":"tên chương nếu cảnh mở chương mới, không thì rỗng",
    "mood":"calm|tense|dread|terror|sad|awe","music":"drone|pulse|sorrow|silence|ritual",
    "cast":["ID nhân vật có mặt trên hình, tối đa 3"],
    "beats":[
      {{"t":"narr","text":"lời người kể"}},
      {{"t":"line","who":"ID","text":"thoại","emo":"điềm tĩnh|sợ|giận|buồn|thì thầm|ngạc nhiên|lạnh lùng|van xin|cười"}},
      {{"t":"act","who":"ID","do":"{acts}","text":"(tùy chọn) lời kể đọc trong lúc hành động"}},
      {{"t":"sfx","cue":"{sfx}"}},
      {{"t":"shot","type":"wide|medium|close|insert"}}
    ]}}]
}}

Ràng buộc:
- 3–6 nhân vật (một nhân vật ID "NARRATOR" KHÔNG đưa vào characters; người kể dùng giọng "{narrator}").
- Giọng ("voice") chọn trong: {voices}. Mỗi nhân vật một giọng khác nhau, khác giọng người kể, đúng giới tính.
- 4–7 địa điểm, dùng lại nhiều lần. 14–24 cảnh. Mỗi cảnh 8–30 beat.
- Mỗi beat "narr"/"line" tối đa 45 chữ (câu dài thì tách beat). Thoại chiếm 30–45% số chữ.
- Nhân vật chỉ nói/hành động khi có trong "cast" của cảnh đó.
- Cảnh S01 là hook (một khoảnh khắc đáng sợ nhất hoặc câu hỏi lớn), sau đó mới kể từ đầu.
- 5–8 chương (trường "chapter"), chương đầu ở S01 là "Mở đầu".
- Kết bằng một câu kể đọng lại và lời mời: "Nếu bạn thích câu chuyện, hãy đăng ký kênh Bí Ẩn Sau Nửa Đêm."
- Tên riêng, chức danh Hán Việt viết đúng chính tả tiếng Việt; số viết bằng chữ."""


def call_claude(prompt: str, out: Path, system: str, max_tokens=32000, effort="medium", no_cache=False) -> str:
    cmd = [sys.executable, str(ROOT / "tools/claude_api.py"), "-e", effort, "--max-tokens", str(max_tokens),
           "--system", system, "-o", str(out)] + (["--no-cache"] if no_cache else []) + [prompt]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0 or not out.exists():
        raise SystemExit(f"claude_api lỗi ({p.returncode}): {p.stderr[-1500:]}")
    return out.read_text(encoding="utf-8")


def parse_json(txt: str) -> dict:
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        raise ValueError("không thấy JSON")
    return json.loads(m.group(0))


def validate(sp: dict) -> list[str]:
    errs = []
    chars = {c["id"]: c for c in sp.get("characters", [])}
    locs = {l["id"] for l in sp.get("locations", [])}
    voices = [c.get("voice") for c in chars.values()]
    for c in chars.values():
        if c.get("voice") not in VOICES:
            errs.append(f"giọng lạ {c['id']}: {c.get('voice')}")
    if len(set(voices)) != len(voices):
        errs.append("trùng giọng")
    syl = 0
    for s in sp.get("scenes", []):
        if s.get("location") not in locs:
            errs.append(f"{s.get('id')}: địa điểm lạ {s.get('location')}")
        cast = set(s.get("cast", []))
        for b in s.get("beats", []):
            if b.get("t") in ("line", "act") and b.get("who") not in cast:
                if b.get("who") in chars:
                    s.setdefault("cast", []).append(b["who"]); cast.add(b["who"])  # tự sửa: thêm vào cast
                else:
                    errs.append(f"{s['id']}: nhân vật lạ {b.get('who')}")
            if b.get("t") == "act" and b.get("do") not in ACTS:
                b["do"] = "idle"
            if b.get("t") == "sfx" and b.get("cue") not in SFX:
                b["t"] = "skip"
            syl += len(b.get("text", "").split())
        if len(s.get("cast", [])) > 3:
            s["cast"] = s["cast"][:3]
    sp["_syllables"] = syl
    return errs


def main():
    fid = sys.argv[1]
    row = json.loads(MATRIX.read_text(encoding="utf-8"))[fid]
    minutes = int(row.get("Phút/video kế hoạch") or 15)
    syll = int(minutes * 175)
    d = FILMS / fid
    d.mkdir(parents=True, exist_ok=True)
    narrator = "Thiện Minh"
    prompt = PROMPT.format(id=fid, title=row["Tên phim tiếng Việt"], src=row["Truyện / hồ sơ gốc"],
                           author=row["Tác giả / cơ quan"], url=row.get("URL nguồn (bấm mở)") or "",
                           hook=row.get("Hook / hướng kịch bản") or "", minutes=minutes, syll=syll,
                           beats_lo=syll // 22, beats_hi=syll // 14, amb="|".join(AMB), lights="|".join(LIGHTS),
                           acts="|".join(ACTS), sfx="|".join(SFX), narrator=narrator,
                           voices=", ".join(v for v in VOICES if v != narrator))
    raw = call_claude(prompt, d / "screenplay.raw.txt", SYSTEM, max_tokens=48000)
    sp = parse_json(raw)
    errs = validate(sp)
    sp.update({"id": fid, "narrator_voice": narrator, "minutes_target": minutes, "matrix_row": row})
    (d / "screenplay.json").write_text(json.dumps(sp, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": not errs, "errors": errs, "syllables": sp["_syllables"], "scenes": len(sp["scenes"]),
                      "characters": len(sp["characters"]), "locations": len(sp["locations"])}, ensure_ascii=False))


if __name__ == "__main__":
    main()
