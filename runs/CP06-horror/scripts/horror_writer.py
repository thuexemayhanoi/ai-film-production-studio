#!/usr/bin/env python3
"""CP06 · Biên kịch kinh dị bằng Claude API (Opus) → screenplay.json đúng từ vựng mà pipeline dựng được.
Key lấy từ env ANTHROPIC_API_KEY (không in ra). Ghi chi phí vào out/api_ledger.json.
Dùng: ANTHROPIC_API_KEY=... python3 horror_writer.py --out ../out [--effort medium]
"""
import argparse, json, time
from pathlib import Path
import anthropic

PRICE_IN, PRICE_OUT = 4.0, 20.0  # USD / MTok, claude-opus-5-5
SYSTEM = """Bạn là biên kịch phim kinh dị Việt Nam cho người lớn (không máu me rẻ tiền, sợ bằng không khí, khoảng lặng và điều không nói ra).
Viết NGUYÊN BẢN, không dựa trên phim/truyện có bản quyền. Văn hoá dân gian Việt (ma nữ, bàn thờ, đèn dầu, tiếng tắc kè, chuông chùa xa) dùng tinh tế.
Chỉ trả về MỘT đối tượng JSON hợp lệ, không markdown, không giải thích."""

SPEC = """Viết phim ngắn 80–90 giây, 8–10 shot, MỘT bối cảnh: căn nhà gỗ ba gian ở làng quê Bắc Bộ, đêm mưa phùn, mất điện.
Nhân vật (chỉ 2, dựng bằng người 3D tả thực):
- "chong": đàn ông ~35 tuổi, áo sơ mi cũ, cầm đèn dầu. Vợ mất 49 ngày (chưa từng xuất hiện bằng xương thịt).
- "ma": ma nữ, váy trắng, tóc đen dài che một phần mặt. Không bao giờ chạy, không gào; chỉ đứng, nghiêng đầu, xuất hiện/biến mất.
Thoại tiếng Việt ít, đắt, tự nhiên (tổng ≤ 10 câu, mỗi câu ≤ 14 từ). Có thể có 1–2 câu thì thầm của ma. Có twist nhẹ ở cuối.
Từ vựng BẮT BUỘC (chỉ dùng các giá trị này):
- action của chong: idle | walk_slow | turn_head_left | turn_head_right | look_back | raise_lamp | kneel_altar | freeze
- action của ma: absent | stand_still | head_tilt | appear | vanish | step_closer
- camera.type: wide | medium | close_face | over_shoulder | pov_dolly | low_angle | insert_altar
- camera.subject: chong | ma | altar | window | door
- light: lamp_only | lamp_moon | lightning_flash | darkness
- position (đứng ở đâu trong nhà): door | altar | window | center | corridor
- sound events (type): scare | door | steps | knock | whisper | breath | creak | bell | gong | mo | gecko | owl | dog | drip | glass | clock | static | scrape | thunder | danbau | dannhi | ru
- mood: calm | unease | dread | terror | silence | release ; location luôn "indoor"
Mỗi shot dài 5–14 giây. Tối đa 2 event "scare" trong cả phim, đặt có chủ đích.
Schema JSON:
{"title": str, "logline": str, "shots": [{"id": "H01", "dur": float, "mood": str, "location": "indoor", "light": str,
  "camera": {"type": str, "subject": str, "move": "static|slow_push|slow_pull|pan"},
  "chong": {"action": str, "position": str}, "ma": {"action": str, "position": str},
  "events": [{"t": float, "type": str, "pan": float(-1..1), "dist": "near|far"}],
  "lines": [{"at": float, "speaker": "chong|ma", "text": str, "delivery": "whisper|normal|shaky|cold"}],
  "note": "1 câu mô tả hình ảnh"}]}"""


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--effort", default="medium")
    a = ap.parse_args(); out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    client = anthropic.Anthropic()
    t0 = time.time()
    with client.messages.stream(model="claude-opus-5-5", max_tokens=24000, system=SYSTEM,
                                thinking={"type": "adaptive"}, output_config={"effort": a.effort},
                                messages=[{"role": "user", "content": SPEC}]) as st:
        msg = st.get_final_message()
    text = "".join(b.text for b in msg.content if b.type == "text").strip()
    (out / "raw_horror_writer.txt").write_text(text)
    if msg.stop_reason != "end_turn":
        raise SystemExit(f"stop_reason={msg.stop_reason}")
    i, j = text.find("{"), text.rfind("}")
    sp = json.loads(text[i:j + 1])
    u = msg.usage; cost = u.input_tokens / 1e6 * PRICE_IN + u.output_tokens / 1e6 * PRICE_OUT
    led = out / "api_ledger.json"
    L = json.loads(led.read_text()) if led.exists() else {"calls": [], "total_usd": 0}
    L["calls"].append({"step": "horror_screenplay", "model": "claude-opus-5-5", "effort": a.effort, "in": u.input_tokens, "out": u.output_tokens,
                       "usd": round(cost, 4), "s": round(time.time() - t0, 1)})
    L["total_usd"] = round(sum(c["usd"] for c in L["calls"]), 4); led.write_text(json.dumps(L, indent=1))
    (out / "screenplay.json").write_text(json.dumps(sp, ensure_ascii=False, indent=1))
    tot = sum(s["dur"] for s in sp["shots"])
    print(json.dumps({"title": sp["title"], "shots": len(sp["shots"]), "dur": tot, "lines": sum(len(s.get("lines", [])) for s in sp["shots"]),
                      "usd": round(cost, 4)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
