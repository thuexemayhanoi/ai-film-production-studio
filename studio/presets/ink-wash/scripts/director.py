"""Preset ink-wash · đạo diễn bằng Claude API: MỘT lượt gọi → kịch bản + storyboard + ý đồ shot (JSON schema),
rồi biên dịch tất định thành manifest render. Dùng chung cho mọi tập.

    python3 director.py <runDir>          # cache nếu BRIEF/schema/model không đổi → 0 lượt gọi
    python3 director.py <runDir> --force  # gọi lại (tốn tiền)

<runDir>/BRIEF.md là đề bài. Kết quả trong <runDir>/out/: intent.json (nguyên văn ý đồ mô hình), manifest.json (render),
api_ledger.json (token, USD, model thật), api_status.json (cached | called | missing_key | api_error).
Khoá: ANTHROPIC_API_KEY hoặc CLAUDE_API_KEY (biến môi trường / GitHub Secret), truyền thẳng vào client, không in ra.
Thiếu khoá hoặc lỗi: dùng manifest mẫu của preset (hoặc <runDir>/sample_manifest.json) và ghi rõ trạng thái.
"""
import hashlib, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from manifest import SCHEMA, compile_manifest, SETTINGS, CREATURES, KINDS, MOVES  # noqa: E402

RUN = Path(sys.argv[1]).resolve()
OUT = RUN / "out"; OUT.mkdir(parents=True, exist_ok=True)
INTENT, MAN, LEDGER, STATUS = OUT / "intent.json", OUT / "manifest.json", OUT / "api_ledger.json", OUT / "api_status.json"
SAMPLE = RUN / "sample_manifest.json" if (RUN / "sample_manifest.json").exists() else HERE.parent / "manifest" / "sample_giao_long.json"
MODEL = os.environ.get("FILM_MODEL", "claude-opus-5-5")
EFFORT = os.environ.get("FILM_EFFORT", "medium")
PRICE = {"claude-opus-5-5": (4.0, 20.0), "claude-sonnet-5-5": (2.0, 10.0), "claude-haiku-5-5": (0.10, 0.50)}
BUDGET = float(os.environ.get("FILM_BUDGET_USD", "3"))

SYSTEM = f"""Bạn là đạo diễn kiêm biên kịch phim hoạt hình thủy mặc Việt Nam (tranh mực nước vẽ bằng code) cho khán giả trưởng thành.
Ngữ pháp hình: giấy dó trống chiếm phần lớn khung, mực năm sắc độ, sương che nối cảnh, camera chậm; linh thú KHÔNG bao giờ lộ toàn thân,
chỉ bóng thân chìm dưới nước và một dải vảy chạm mặt nước. Nhịp bí ẩn, tiết chế, không giật gân.
Engine là một thế giới liên tục; bạn chỉ chọn trong enum: setting {list(SETTINGS)}, creature {list(CREATURES)}, beat.kind {KINDS}
(mở bằng mist_bank, có đúng một creature_pass, kết bằng coda), camera_move {list(MOVES)}.
Số: dur_s giây (3–16, tổng 34–42); light 0.45–1 (creature_pass nên tối hơn, 0.55–0.7, nhưng vẫn nhìn rõ);
mist, depth, length, speed, band trong 0..1; sfx.at_s tính từ đầu beat; narration.start_s tính từ đầu phim, đặt trong beat đầu khi khung yên.
Lời dẫn: đúng MỘT câu tiếng Việt có dấu, 14–26 chữ, giọng kể dân gian ven sông, nguyên bản (không chép truyện, thơ, phim có sẵn).
Âm thanh: tiếng nước làm nền; nhạc (danbau, guqin) thưa, tiết chế; dùng silence trước khoảnh khắc linh thú; một drum_low khi linh thú lướt qua.
script/storyboard: mỗi beat một mục, mô tả hành động, khung hình, bố cục (chỗ giấy trống) và sắc độ mực."""


def brief_hash():
    h = hashlib.sha256()
    for part in ((RUN / "BRIEF.md").read_bytes(), json.dumps(SCHEMA, sort_keys=True).encode(), SYSTEM.encode(), MODEL.encode(), EFFORT.encode()):
        h.update(part)
    return h.hexdigest()[:16]


def ledger():
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {"calls": [], "total_usd": 0.0}


def status(**kw):
    kw["at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    STATUS.write_text(json.dumps(kw, ensure_ascii=False, indent=1))
    print("API:", json.dumps({k: v for k, v in kw.items() if k != "warnings"}, ensure_ascii=False))


def save(m, meta):
    m["_meta"] = meta
    MAN.write_text(json.dumps(m, ensure_ascii=False, indent=1))


def use_sample(state, bh, err=None):
    m = json.loads(SAMPLE.read_text()); m.pop("_meta", None)
    save(m, {"source": "sample", "brief_hash": bh, "sample": SAMPLE.name})
    status(state=state, source="sample", api_calls=0, usd=0.0, error=err)


def call_api(key, bh):
    import anthropic
    if ledger()["total_usd"] >= BUDGET:
        raise RuntimeError(f"đã dùng ≥ ngân sách ${BUDGET}")
    client = anthropic.Anthropic(api_key=key, max_retries=3)
    t0 = time.time()
    with client.beta.messages.stream(
        model=MODEL, max_tokens=32000, system=SYSTEM,
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT, "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": (RUN / "BRIEF.md").read_text(encoding="utf-8")}],
    ) as st:
        msg = st.get_final_message()
    secs = round(time.time() - t0, 1); u = msg.usage
    pin, pout = PRICE.get(msg.model, PRICE.get(MODEL, (4.0, 20.0)))
    usd = round((u.input_tokens * pin + u.output_tokens * pout) / 1e6, 4)
    led = ledger()
    led["calls"].append({"step": "script+storyboard+shot-intent", "model_requested": MODEL, "model": msg.model, "effort": EFFORT,
                         "in": u.input_tokens, "out": u.output_tokens, "usd": usd, "secs": secs, "stop": msg.stop_reason,
                         "request_id": getattr(msg, "_request_id", None), "brief_hash": bh, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    led["total_usd"] = round(sum(c["usd"] for c in led["calls"]), 4)
    LEDGER.write_text(json.dumps(led, indent=1))
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={msg.stop_reason}")
    intent = json.loads(next(b.text for b in msg.content if b.type == "text"))
    INTENT.write_text(json.dumps(intent, ensure_ascii=False, indent=1))
    m, warn = compile_manifest(intent)
    save(m, {"source": "api", "brief_hash": bh, "model": msg.model, "compile_warnings": warn})
    status(state="called", source="api", api_calls=1, usd=usd, tokens_in=u.input_tokens, tokens_out=u.output_tokens, secs=secs, model=msg.model, warnings=warn)


def main():
    if "--force" not in sys.argv and MAN.exists() and json.loads(MAN.read_text()).get("_meta", {}).get("source") == "derived":
        cur = json.loads(MAN.read_text())["_meta"]   # bản cắt dựng lại từ ý đồ API của tập khác: không bao giờ gọi API
        status(state="cached", source="derived", api_calls=0, usd=0.0, from_run=cur.get("from_run"), note="manifest dẫn xuất từ intent đã lưu (derive.py): không gọi API")
        return
    bh = brief_hash()
    if "--force" not in sys.argv and MAN.exists():
        cur = json.loads(MAN.read_text()).get("_meta", {})
        if cur.get("source") == "api" and cur.get("brief_hash") == bh:
            status(state="cached", source="api", api_calls=0, usd=0.0, brief_hash=bh, note="manifest API đã lưu, đề bài không đổi: không gọi lại")
            return
    key = (os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("CLAUDE_API_KEY") or "").strip()
    if not key:
        use_sample("missing_key", bh, "không có ANTHROPIC_API_KEY/CLAUDE_API_KEY: dùng manifest mẫu"); return
    try:
        call_api(key, bh)
    except Exception as e:
        use_sample("api_error", bh, f"{type(e).__name__}: {str(e)[:300]}")


if __name__ == "__main__":
    if "--recompile" in sys.argv:   # biên dịch lại intent đã lưu (sau khi sửa preset), 0 lượt gọi
        m, warn = compile_manifest(json.loads(INTENT.read_text()))
        meta = json.loads(MAN.read_text()).get("_meta", {}); meta["compile_warnings"] = warn
        save(m, meta); print("recompiled", warn)
    else:
        main()
