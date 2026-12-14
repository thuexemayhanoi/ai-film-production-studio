"""CP07 · Đạo diễn bằng Claude API: MỘT lượt gọi ra kịch bản + storyboard + shot manifest.

    python3 scripts/director.py            # dùng cache nếu BRIEF/schema/model không đổi; nếu không thì gọi API
    python3 scripts/director.py --force    # bỏ cache, gọi lại (tốn tiền)

Kết quả:
  out/manifest.json     manifest đã chuẩn hoá cho renderer (kèm _meta: nguồn, hash đề bài)
  out/api_ledger.json   mọi lượt gọi API: token vào/ra, USD, thời gian, model thực sự trả lời
  out/api_status.json   trạng thái bước API của lần chạy này: cached | called | missing_key | api_error
Không có khoá (ANTHROPIC_API_KEY hoặc CLAUDE_API_KEY) hoặc API lỗi: dùng manifest/sample_manifest.json, ghi rõ trạng thái.
Không in khoá, không in toàn văn trả lời ra log CI.
"""
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from schema import SCHEMA, normalize  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
OUT.mkdir(exist_ok=True)
MAN, LEDGER, STATUS = OUT / "manifest.json", OUT / "api_ledger.json", OUT / "api_status.json"
SAMPLE = ROOT / "manifest" / "sample_manifest.json"
MODEL = os.environ.get("FILM_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("FILM_EFFORT", "medium")
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}  # USD / 1M token
BUDGET = float(os.environ.get("FILM_BUDGET_USD", "3"))

SYSTEM = """Bạn là đạo diễn kiêm biên kịch phim hoạt hình thủy mặc (tranh mực nước) cho khán giả Việt Nam trưởng thành.
Phim được vẽ hoàn toàn bằng code theo ngữ pháp tranh thủy mặc: giấy trống chiếm 60–80% khung, mực năm sắc độ,
vật thể được "vẽ ra" từng nét, chuyển cảnh bằng loang mực hoặc sương, không dùng hoà tan thông thường.
Bạn chỉ được chọn shot.kind và elements trong danh sách enum; engine không vẽ được gì khác.
Viết nguyên bản: không chép câu chữ của truyện, phim, thơ hay tranh có sẵn. Không bạo lực, không nội dung nhạy cảm.
Mọi chữ hiển thị và lời dẫn bằng tiếng Việt có dấu, chính tả chuẩn.
Quy ước số: dur_s và at_s tính bằng giây (at_s tính từ đầu shot); amount, mist, ink, depth, speed, length, gain trong 0..1;
flow trong -1..1 (âm = nước chảy ngược dòng, nhìn thấy là sóng trôi từ phải sang trái); duration_s là tổng các dur_s, 34–42.
narration.start_s là giây tính từ đầu phim. Lời dẫn đúng một câu, 14–26 chữ, đặt lúc khung đang trống và yên.
storyboard: mỗi shot một mục, mô tả khung hình, bố cục (chỗ để trống giấy), và sắc độ mực."""


def brief_hash():
    h = hashlib.sha256()
    for part in ((ROOT / "BRIEF.md").read_bytes(), json.dumps(SCHEMA, sort_keys=True).encode(), SYSTEM.encode(), MODEL.encode(), EFFORT.encode()):
        h.update(part)
    return h.hexdigest()[:16]


def ledger():
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {"calls": [], "total_usd": 0.0}


def status(**kw):
    kw["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    STATUS.write_text(json.dumps(kw, ensure_ascii=False, indent=1))
    print("API:", json.dumps({k: v for k, v in kw.items() if k != "warnings"}, ensure_ascii=False))


def save(m, meta, warn):
    m["_meta"] = meta
    m["_meta"]["normalize_warnings"] = warn
    MAN.write_text(json.dumps(m, ensure_ascii=False, indent=1))


def use_sample(state, bh, err=None):
    m, warn = normalize(json.loads(SAMPLE.read_text()))
    save(m, {"source": "sample", "brief_hash": bh}, warn)
    status(state=state, source="sample", api_calls=0, usd=0.0, error=err)


def call_api(key, bh):
    import anthropic
    led = ledger()
    if led["total_usd"] >= BUDGET:
        raise RuntimeError(f"đã dùng ${led['total_usd']:.2f} ≥ ngân sách ${BUDGET}")
    client = anthropic.Anthropic(api_key=key, max_retries=3)
    t0 = time.time()
    with client.beta.messages.stream(
        model=MODEL, max_tokens=32000, system=SYSTEM,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": (ROOT / "BRIEF.md").read_text(encoding="utf-8")}],
    ) as st:
        msg = st.get_final_message()
    secs = round(time.time() - t0, 1)
    u = msg.usage
    pin, pout = PRICE.get(msg.model, PRICE.get(MODEL, (4.0, 20.0)))
    usd = round((u.input_tokens * pin + u.output_tokens * pout) / 1e6, 4)
    led = ledger()
    led["calls"].append({"step": "script+storyboard+manifest", "model_requested": MODEL, "model": msg.model, "effort": EFFORT,
                         "in": u.input_tokens, "out": u.output_tokens, "usd": usd, "secs": secs, "stop": msg.stop_reason,
                         "request_id": getattr(msg, "_request_id", None), "brief_hash": bh,
                         "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    led["total_usd"] = round(sum(c["usd"] for c in led["calls"]), 4)
    LEDGER.write_text(json.dumps(led, indent=1))
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={msg.stop_reason}")
    text = next(b.text for b in msg.content if b.type == "text")
    m, warn = normalize(json.loads(text))
    save(m, {"source": "api", "brief_hash": bh, "model": msg.model, "request_id": led["calls"][-1]["request_id"]}, warn)
    status(state="called", source="api", api_calls=1, usd=usd, tokens_in=u.input_tokens, tokens_out=u.output_tokens,
           secs=secs, model=msg.model, warnings=warn)


def main():
    bh = brief_hash()
    if "--force" not in sys.argv and MAN.exists():
        cur = json.loads(MAN.read_text()).get("_meta", {})
        if cur.get("source") == "api" and cur.get("brief_hash") == bh:
            status(state="cached", source="api", api_calls=0, usd=0.0, brief_hash=bh,
                   note="manifest API đã lưu, đề bài không đổi: không gọi lại")
            return
    key = (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_API_KEY") or "").strip()
    if not key:
        use_sample("missing_key", bh, "không có ANTHROPIC_API_KEY/CLAUDE_API_KEY: dùng manifest mẫu")
        return
    try:
        call_api(key, bh)
    except Exception as e:  # API lỗi vẫn render bằng manifest mẫu, ghi rõ lý do
        use_sample("api_error", bh, f"{type(e).__name__}: {str(e)[:300]}")


if __name__ == "__main__":
    main()
