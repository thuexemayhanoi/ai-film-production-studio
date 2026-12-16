#!/usr/bin/env python3
"""Trợ lý viết code qua Claude API — có ngân sách, thống kê token, giới hạn thời gian, cache và chạy tiếp.

Khóa API chỉ đọc từ biến môi trường CLAUDE_API_KEY. Không nhận khóa qua tham số dòng lệnh,
không ghi khóa ra đĩa, log, cache hay stdout. Dữ liệu trạng thái nằm trong thư mục
`.claude_api/` ở gốc repo (đã gitignore) hoặc CLAUDE_API_STATE.

Ví dụ:
  python3 tools/claude_api.py "Viết hàm kiểm tra ID trùng trong shots.json"
  python3 tools/claude_api.py -f studio/virtual/post/sound.py -o /tmp/sound.py "Thêm tiếng gà"
  python3 tools/claude_api.py --dry-run -f big.js "..."      # chỉ ước tính chi phí
  python3 tools/claude_api.py --stats                         # thống kê token và ngân sách
  python3 tools/claude_api.py --import-log ~/tools/claude_api_usage.log

Mã thoát: 0 xong · 2 vượt ngân sách · 3 bị ngắt (chạy lại đúng lệnh để tiếp tục) ·
          4 phát hiện bí mật trong đầu vào · 5 lỗi API/cấu hình.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sys
import time

MODEL = "claude-opus-5-5"
# USD / 1M token: input, output, cache read, cache write (5 phút)
PRICE = {
    "claude-opus-5-5": (4.00, 20.00, 0.20, 5.00),
    "claude-opus-4-8": (5.00, 25.00, 0.50, 6.25),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 2.50),
    "claude-sonnet-5": (2.00, 10.00, 0.20, 2.50),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.125),
}
# Giá dùng để chặn ngân sách: lấy mức cao nhất có thể bị chuyển sang khi refusal fallback.
BUDGET_PRICE = tuple(max(p[i] for p in PRICE.values()) for i in range(4))
DEFAULTS = {"total_usd": 40.0, "daily_usd": 15.0, "per_call_usd": 3.0, "timeout_s": 1800, "max_continues": 3}
SYSTEM = (
    "Bạn là kỹ sư phần mềm cấp cao. Trả lời bằng tiếng Việt, ngắn gọn. "
    "Khi viết code: đưa code đầy đủ, chạy được, kèm lệnh kiểm tra. "
    "Khi sửa file: chỉ đưa phần thay đổi dưới dạng unified diff hoặc khối code rõ vị trí."
)
FILE_MODE = (" CHẾ ĐỘ GHI FILE: chỉ trả về DUY NHẤT nội dung file hoàn chỉnh, "
             "không lời dẫn, không giải thích, không rào markdown.")
CONTINUE = ("Câu trả lời trước bị ngắt giữa chừng (ở trên). Viết tiếp CHÍNH XÁC từ ký tự cuối cùng, "
            "không lặp lại phần đã có, không lời dẫn, không rào markdown mới.")

# ---------- Bảo mật ----------
SECRET_PATTERNS = [
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9_\-]{16,}")),
    ("openai_key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_token", re.compile(r"\b(?:ghp|gho|ghs|ghu|ghr)_[A-Za-z0-9]{30,}\b|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("slack_token", re.compile(r"\bxox[abposr]-[A-Za-z0-9\-]{10,}")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
]
SECRET_FILE_RE = re.compile(r"(^|/)(\.env(\..*)?|.*\.(pem|key|p12|pfx|keystore)|id_(rsa|ed25519|ecdsa)(\.pub)?|"
                            r"credentials(\.json)?|secrets?(\..*)?|\.netrc|\.npmrc|\.pypirc)$", re.I)


class SecretFound(Exception):
    pass


class BudgetExceeded(Exception):
    pass


class Interrupted(Exception):
    pass


def scan_secrets(text: str, where: str, key: str | None = None) -> None:
    """Từ chối gửi nếu đầu vào chứa thứ trông như bí mật (kể cả chính khóa đang dùng)."""
    if key and len(key) >= 8 and key in text:
        raise SecretFound(f"{where}: chứa đúng khóa CLAUDE_API_KEY")
    for name, rx in SECRET_PATTERNS:
        m = rx.search(text)
        if m:
            line = text.count("\n", 0, m.start()) + 1
            raise SecretFound(f"{where}:{line}: giống {name} — hãy xóa/che trước khi gửi")


def redact(text: str, key: str | None = None) -> str:
    if key and len(key) >= 8:
        text = text.replace(key, "[ĐÃ CHE]")
    for _, rx in SECRET_PATTERNS:
        text = rx.sub("[ĐÃ CHE]", text)
    return text


# ---------- Trạng thái trên đĩa ----------
def repo_root() -> pathlib.Path:
    p = pathlib.Path(__file__).resolve().parent
    for q in [p, *p.parents]:
        if (q / ".git").exists():
            return q
    return p.parent


def state_dir() -> pathlib.Path:
    d = pathlib.Path(os.environ.get("CLAUDE_API_STATE") or repo_root() / ".claude_api")
    for sub in ("", "cache", "runs"):
        (d / sub).mkdir(parents=True, exist_ok=True, mode=0o700)
    return d


def write_private(path: pathlib.Path, text: str) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def load_config(sd: pathlib.Path) -> dict:
    cfg = dict(DEFAULTS)
    f = sd / "config.json"
    if f.exists():
        cfg.update(json.loads(f.read_text(encoding="utf-8")))
    for k, env in (("total_usd", "CLAUDE_API_BUDGET_TOTAL"), ("daily_usd", "CLAUDE_API_BUDGET_DAILY"),
                   ("per_call_usd", "CLAUDE_API_BUDGET_CALL")):
        if os.environ.get(env):
            cfg[k] = float(os.environ[env])
    return cfg


def ledger(sd: pathlib.Path) -> list[dict]:
    f = sd / "ledger.jsonl"
    if not f.exists():
        return []
    out = []
    for line in f.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def append_ledger(sd: pathlib.Path, rec: dict) -> None:
    f = sd / "ledger.jsonl"
    fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def spent(rows: list[dict], day: str | None = None) -> float:
    return sum(r.get("usd", 0.0) for r in rows if day is None or r.get("time", "").startswith(day))


def cost_of(model: str, tin: int, tout: int, cr: int, cw: int) -> float:
    pin, pout, pcr, pcw = PRICE.get(model, BUDGET_PRICE)
    return (tin * pin + tout * pout + cr * pcr + cw * pcw) / 1e6


# ---------- Ngân sách ----------
def plan_budget(cfg: dict, rows: list[dict], in_tokens: int, want_out: int, today: str) -> dict:
    """Trả về max_tokens được phép để lượt gọi này KHÔNG THỂ vượt ngân sách (tính giá cao nhất)."""
    pin, pout, _, pcw = BUDGET_PRICE
    room = min(cfg["total_usd"] - spent(rows), cfg["daily_usd"] - spent(rows, today), cfg["per_call_usd"])
    cost_in = in_tokens * max(pin, pcw) / 1e6
    allowed = int(max(0.0, room - cost_in) / pout * 1e6)
    return {"room_usd": round(room, 4), "cost_in_worst": round(cost_in, 4),
            "max_tokens": min(want_out, allowed), "worst_usd": round(cost_in + min(want_out, allowed) * pout / 1e6, 4)}


# ---------- Gọi API ----------
def request_key(model: str, effort: str, system: str, content: str, max_tokens: int) -> str:
    blob = json.dumps([model, effort, system, content, max_tokens], ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]


def count_input(client, model: str, system: str, messages: list) -> int:
    try:
        return int(client.messages.count_tokens(model=model, system=system, messages=messages).input_tokens)
    except Exception:  # ước tính an toàn nếu không đếm được (≈ 2,5 ký tự/token cho tiếng Việt + code; ~1.600 token/ảnh)
        n = 0
        for m in messages:
            c = m["content"]
            for b in (c if isinstance(c, list) else [{"type": "text", "text": c}]):
                n += 1600 * 2.5 if b.get("type") == "image" else len(b.get("text", ""))
        return int(n / 2.5) + len(system)


IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
IMAGE_MAX_BYTES = 3_700_000  # base64 phải dưới 5 MB


def image_block(path: str) -> tuple[dict, str]:
    """Khối ảnh base64 cho Messages API và mã băm nội dung (để cache theo đúng ảnh)."""
    p = pathlib.Path(path)
    mt = IMAGE_TYPES.get(p.suffix.lower())
    if not mt:
        raise SystemExit(f"[API] {p}: chỉ nhận ảnh {', '.join(IMAGE_TYPES)}")
    data = p.read_bytes()
    if len(data) > IMAGE_MAX_BYTES:
        raise SystemExit(f"[API] {p}: {len(data)} byte, quá {IMAGE_MAX_BYTES}; thu nhỏ ảnh trước (vd. JPEG 1600px)")
    return ({"type": "image", "source": {"type": "base64", "media_type": mt, "data": base64.b64encode(data).decode("ascii")}},
            hashlib.sha256(data).hexdigest()[:16])


def stream_once(client, *, model, effort, system, messages, max_tokens, deadline, on_text):
    """Một lượt stream. Ném Interrupted khi quá hạn hoặc mất kết nối; phần chữ đã nhận vẫn qua on_text."""
    kw = dict(model=model, max_tokens=max_tokens, system=system, thinking={"type": "adaptive"},
              output_config={"effort": effort}, cache_control={"type": "ephemeral"}, messages=messages)
    if model in ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable-5-2"):
        kw.update(betas=["server-side-fallback-2026-07-01"], fallbacks="default")
    try:
        with client.beta.messages.stream(**kw) as stream:
            for text in stream.text_stream:
                on_text(text)
                if time.monotonic() > deadline:
                    raise Interrupted("quá thời gian cho phép (--timeout)")
            return stream.get_final_message()
    except Interrupted:
        raise
    except KeyboardInterrupt:
        raise Interrupted("người dùng ngắt (Ctrl-C)")
    except Exception as e:  # lỗi mạng giữa chừng: giữ phần đã nhận để chạy tiếp
        name = type(e).__name__
        if "Connection" in name or "Timeout" in name or "RemoteProtocol" in name or "ReadError" in name:
            raise Interrupted(f"mất kết nối ({name})")
        raise


def run(client, args, cfg: dict, sd: pathlib.Path, key_value: str | None, out=sys.stdout, err=sys.stderr) -> int:
    system = args.system + (FILE_MODE if args.out else "")
    parts = []
    for f in args.file:
        p = pathlib.Path(f)
        if SECRET_FILE_RE.search(str(p)):
            raise SecretFound(f"{p}: tên file thuộc loại bí mật, không gửi")
        body = p.read_text(encoding="utf-8", errors="replace")
        scan_secrets(body, str(p), key_value)
        parts.append(f'<file path="{p}">\n{body}\n</file>')
    if args.stdin_text:
        scan_secrets(args.stdin_text, "stdin", key_value)
        parts.append(f"<stdin>\n{args.stdin_text}\n</stdin>")
    scan_secrets(args.prompt, "prompt", key_value)
    parts.append(args.prompt or "Xử lý nội dung trên.")
    content = "\n\n".join(parts)
    imgs = [image_block(f) for f in getattr(args, "image", [])]
    rkey = request_key(args.model, args.effort, system, content + "".join(f"\n<img {h}>" for _, h in imgs), args.max_tokens)
    today = dt.date.today().isoformat()
    rows = ledger(sd)
    cache_f, run_f = sd / "cache" / f"{rkey}.json", sd / "runs" / f"{rkey}.json"

    def deliver(text: str, note: str) -> None:
        text = redact(text, key_value)
        if args.out:
            m = re.match(r"\s*```[\w.+-]*\n(.*?)\n```\s*$", text, re.S)
            text = m.group(1) if m else text
            o = pathlib.Path(args.out)
            o.parent.mkdir(parents=True, exist_ok=True)
            o.write_text(text.rstrip() + "\n", encoding="utf-8")
            print(f"[API] {note}: đã ghi {o} ({len(text.splitlines())} dòng)", file=err)
        else:
            out.write(text + ("\n" if not text.endswith("\n") else ""))

    if not args.no_cache and cache_f.exists():
        c = json.loads(cache_f.read_text(encoding="utf-8"))
        deliver(c["text"], "cache")
        append_ledger(sd, {"time": dt.datetime.now().isoformat(timespec="seconds"), "req": rkey, "model": c["model"],
                           "cache_hit": True, "in": 0, "out": 0, "cache_read": 0, "cache_write": 0, "usd": 0.0})
        return 0

    state = json.loads(run_f.read_text(encoding="utf-8")) if run_f.exists() else {"text": "", "turns": 0}
    if state["text"]:
        print(f"[API] chạy tiếp lượt bị ngắt {rkey} ({len(state['text'])} ký tự đã có)", file=err)
    base_msgs = [{"role": "user", "content": [b for b, _ in imgs] + [{"type": "text", "text": content}] if imgs else content}]
    deadline = time.monotonic() + args.timeout
    total = {"in": 0, "out": 0, "cache_read": 0, "cache_write": 0, "usd": 0.0}
    model_used = args.model

    while True:
        msgs = list(base_msgs)
        if state["text"]:
            msgs += [{"role": "assistant", "content": state["text"]}, {"role": "user", "content": CONTINUE}]
        n_in = count_input(client, args.model, system, msgs)
        b = plan_budget(cfg, ledger(sd), n_in, args.max_tokens, today)
        if b["max_tokens"] < 1024:
            raise BudgetExceeded(f"còn {b['room_usd']} USD cho lượt này, đầu vào tối đa {b['cost_in_worst']} USD — "
                                 "không đủ chỗ cho câu trả lời. Tăng ngân sách trong .claude_api/config.json nếu chủ dự án duyệt.")
        if args.dry_run:
            print(json.dumps({"req": rkey, "input_tokens": n_in, **b, "budget": cfg,
                              "spent_total": round(spent(ledger(sd)), 4)}, ensure_ascii=False, indent=1), file=err)
            return 0
        got: list[str] = []

        def on_text(t: str) -> None:
            got.append(t)
            if not args.out:
                out.write(redact(t, key_value))
                out.flush()
            if len(got) % 50 == 0:  # lưu dần để chạy tiếp khi gián đoạn
                write_private(run_f, json.dumps({"text": state["text"] + "".join(got), "turns": state["turns"]},
                                                ensure_ascii=False))
        try:
            msg = stream_once(client, model=args.model, effort=args.effort, system=system, messages=msgs,
                              max_tokens=b["max_tokens"], deadline=deadline, on_text=on_text)
        except Interrupted as e:
            state["text"] += "".join(got)
            state["turns"] += 1
            write_private(run_f, json.dumps(state, ensure_ascii=False))
            # Không biết số token thật khi bị ngắt: ghi ước tính bảo thủ để ngân sách không bị hụt.
            est_out = int(len("".join(got)) / 2) + 2000
            est = round(cost_of(args.model, 0, est_out, 0, n_in), 4)
            append_ledger(sd, {"time": dt.datetime.now().isoformat(timespec="seconds"), "req": rkey, "model": args.model,
                               "stop": "interrupted", "estimated": True, "in": 0, "out": est_out, "cache_read": 0,
                               "cache_write": n_in, "usd": est})
            print(f"\n[API] bị ngắt: {e}. Đã lưu {len(state['text'])} ký tự; chạy lại đúng lệnh để tiếp tục. "
                  f"(ước tính đã tốn ~${est})", file=err)
            return 3
        u = msg.usage
        cr, cw = u.cache_read_input_tokens or 0, u.cache_creation_input_tokens or 0
        model_used = msg.model
        usd = cost_of(msg.model, u.input_tokens, u.output_tokens, cr, cw)
        for k, v in (("in", u.input_tokens), ("out", u.output_tokens), ("cache_read", cr), ("cache_write", cw), ("usd", usd)):
            total[k] += v
        append_ledger(sd, {"time": dt.datetime.now().isoformat(timespec="seconds"), "req": rkey, "model": msg.model,
                           "effort": args.effort, "stop": msg.stop_reason, "in": u.input_tokens, "out": u.output_tokens,
                           "cache_read": cr, "cache_write": cw, "usd": round(usd, 4)})
        state["text"] += "".join(got)
        state["turns"] += 1
        if msg.stop_reason == "refusal":
            print("\n[!] Model từ chối yêu cầu (refusal); không lưu cache.", file=err)
            run_f.unlink(missing_ok=True)
            return 5
        if msg.stop_reason == "max_tokens" and state["turns"] <= args.max_continues:
            write_private(run_f, json.dumps(state, ensure_ascii=False))
            print(f"\n[API] chạm max_tokens — tự viết tiếp (lượt {state['turns']}/{args.max_continues})", file=err)
            continue
        break

    if args.out:
        deliver(state["text"], "xong")
    else:
        out.write("\n")
    if msg.stop_reason == "end_turn":
        write_private(cache_f, json.dumps({"model": model_used, "text": redact(state["text"], key_value)}, ensure_ascii=False))
    run_f.unlink(missing_ok=True)
    print(f"[API] {model_used} effort={args.effort} lượt={state['turns']} in={total['in']} out={total['out']} "
          f"cache_read={total['cache_read']} cache_write={total['cache_write']} ~ ${total['usd']:.4f} · "
          f"đã dùng {spent(ledger(sd)):.2f}/{cfg['total_usd']:.2f} USD", file=err)
    return 0 if msg.stop_reason == "end_turn" else 3


# ---------- Thống kê ----------
def stats(sd: pathlib.Path, cfg: dict) -> dict:
    rows = ledger(sd)
    today = dt.date.today().isoformat()
    agg = lambda rs: {"calls": len(rs), "cache_hits": sum(1 for r in rs if r.get("cache_hit")),
                      "in": sum(r.get("in", 0) for r in rs), "out": sum(r.get("out", 0) for r in rs),
                      "cache_read": sum(r.get("cache_read", 0) for r in rs),
                      "cache_write": sum(r.get("cache_write", 0) for r in rs),
                      "usd": round(spent(rs), 4), "estimated_rows": sum(1 for r in rs if r.get("estimated"))}
    by_day, by_model = {}, {}
    for r in rows:
        by_day.setdefault(r.get("time", "?")[:10], []).append(r)
        by_model.setdefault(r.get("model", "?"), []).append(r)
    return {"total": agg(rows), "budget": {**cfg, "left_total": round(cfg["total_usd"] - spent(rows), 4),
                                           "left_today": round(cfg["daily_usd"] - spent(rows, today), 4)},
            "by_day": {k: agg(v) for k, v in sorted(by_day.items())},
            "by_model": {k: agg(v) for k, v in sorted(by_model.items())}}


def import_log(sd: pathlib.Path, path: str) -> int:
    have = {(r.get("time"), r.get("out")) for r in ledger(sd)}
    n = 0
    for line in pathlib.Path(path).expanduser().read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (r.get("time"), r.get("out")) in have:
            continue
        append_ledger(sd, {k: r.get(k) for k in ("time", "model", "effort", "stop", "in", "out", "cache_read",
                                                   "cache_write", "usd")} | {"imported": True})
        n += 1
    return n


def parse(argv=None):
    ap = argparse.ArgumentParser(description="Claude API cho việc viết code (khóa: biến môi trường CLAUDE_API_KEY)")
    ap.add_argument("prompt", nargs="*", help="Yêu cầu (bỏ trống thì đọc stdin)")
    ap.add_argument("-f", "--file", action="append", default=[], help="File đính kèm làm ngữ cảnh (lặp lại được)")
    ap.add_argument("-i", "--image", action="append", default=[], help="Ảnh gửi kèm để model xem (png/jpg/webp, lặp lại được)")
    ap.add_argument("-m", "--model", default=MODEL)
    ap.add_argument("-e", "--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    ap.add_argument("--max-tokens", type=int, default=64000)
    ap.add_argument("--system", default=SYSTEM)
    ap.add_argument("-o", "--out", help="Ghi nội dung file (bỏ rào ```) vào đường dẫn này")
    ap.add_argument("--timeout", type=int, default=None, help="Giới hạn thời gian thực (giây) cho cả lệnh")
    ap.add_argument("--max-continues", type=int, default=None, help="Số lần tự viết tiếp khi chạm max_tokens")
    ap.add_argument("--no-cache", action="store_true", help="Bỏ qua cache câu trả lời cục bộ")
    ap.add_argument("--dry-run", action="store_true", help="Chỉ đếm token và ước tính chi phí tối đa")
    ap.add_argument("--stats", action="store_true", help="In thống kê token, chi phí và ngân sách")
    ap.add_argument("--import-log", metavar="FILE", help="Nhập sổ chi phí cũ vào sổ cái")
    return ap.parse_args(argv)


def main(argv=None) -> int:
    args = parse(argv)
    sd = state_dir()
    cfg = load_config(sd)
    if args.stats:
        print(json.dumps(stats(sd, cfg), ensure_ascii=False, indent=1))
        return 0
    if args.import_log:
        print(f"Đã nhập {import_log(sd, args.import_log)} dòng", file=sys.stderr)
        return 0
    args.timeout = args.timeout or int(cfg["timeout_s"])
    args.max_continues = cfg["max_continues"] if args.max_continues is None else args.max_continues
    args.prompt = " ".join(args.prompt).strip()
    args.stdin_text = "" if sys.stdin.isatty() else sys.stdin.read()
    if not args.prompt and not args.stdin_text:
        print("Chưa có yêu cầu", file=sys.stderr)
        return 5
    key = os.environ.get("CLAUDE_API_KEY")
    if not key:
        print("Thiếu biến môi trường CLAUDE_API_KEY (không nhận khóa qua tham số)", file=sys.stderr)
        return 5
    import anthropic
    client = anthropic.Anthropic(api_key=key, base_url=os.environ.get("CLAUDE_API_BASE_URL", "https://api.anthropic.com"),
                                 timeout=600.0, max_retries=2)
    try:
        return run(client, args, cfg, sd, key)
    except SecretFound as e:
        print(f"[CHẶN] {e}", file=sys.stderr)
        return 4
    except BudgetExceeded as e:
        print(f"[NGÂN SÁCH] {e}", file=sys.stderr)
        return 2
    except anthropic.APIStatusError as e:
        print(f"Lỗi API {e.status_code}: {redact(str(e.message), key)}", file=sys.stderr)
        return 5


if __name__ == "__main__":
    sys.exit(main())
