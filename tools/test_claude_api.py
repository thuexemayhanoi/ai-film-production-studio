#!/usr/bin/env python3
"""Kiểm thử tools/claude_api.py bằng client giả — không gọi mạng, không cần khóa."""
import io
import json
import os
import pathlib
import sys
import tempfile
import types
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import claude_api as ca  # noqa: E402

FAKE_KEY = "sk-ant-" + "x" * 40


class FakeStream:
    def __init__(self, chunks, stop, fail_after=None, out_tokens=100):
        self.chunks, self.stop, self.fail_after, self.out_tokens = chunks, stop, fail_after, out_tokens

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    @property
    def text_stream(self):
        for i, c in enumerate(self.chunks):
            if self.fail_after is not None and i == self.fail_after:
                raise type("APIConnectionError", (Exception,), {})("đứt")
            yield c

    def get_final_message(self):
        u = types.SimpleNamespace(input_tokens=10, output_tokens=self.out_tokens,
                                  cache_read_input_tokens=0, cache_creation_input_tokens=500)
        return types.SimpleNamespace(usage=u, model="claude-opus-5-5", stop_reason=self.stop)


class FakeClient:
    def __init__(self, script):
        self.script, self.calls = list(script), []
        self.messages = types.SimpleNamespace(count_tokens=lambda **k: types.SimpleNamespace(input_tokens=500))
        self.beta = types.SimpleNamespace(messages=types.SimpleNamespace(stream=self._stream))

    def _stream(self, **kw):
        self.calls.append(kw)
        return self.script.pop(0)


def make_args(**kw):
    a = dict(prompt="viết hàm", file=[], model="claude-opus-5-5", effort="medium", max_tokens=8000,
             system=ca.SYSTEM, out=None, timeout=60, max_continues=2, no_cache=False, dry_run=False, stdin_text="")
    a.update(kw)
    return types.SimpleNamespace(**a)


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["CLAUDE_API_STATE"] = self.tmp.name
        self.sd = ca.state_dir()
        self.cfg = dict(ca.DEFAULTS)

    def tearDown(self):
        self.tmp.cleanup()

    def go(self, client, **kw):
        out, err = io.StringIO(), io.StringIO()
        rc = ca.run(client, make_args(**kw), self.cfg, self.sd, FAKE_KEY, out=out, err=err)
        return rc, out.getvalue(), err.getvalue()

    def test_secret_in_prompt_blocked(self):
        with self.assertRaises(ca.SecretFound):
            self.go(FakeClient([]), prompt="khóa là " + FAKE_KEY)

    def test_own_key_blocked_even_if_unusual(self):
        with self.assertRaises(ca.SecretFound):
            ca.scan_secrets("abc ZZZZZZZZZZ def", "x", key="ZZZZZZZZZZ")

    def test_secret_file_name_blocked(self):
        p = pathlib.Path(self.tmp.name) / ".env"
        p.write_text("A=1")
        with self.assertRaises(ca.SecretFound):
            self.go(FakeClient([]), file=[str(p)])

    def test_secret_inside_file_blocked(self):
        p = pathlib.Path(self.tmp.name) / "a.py"
        p.write_text("TOKEN='ghp_" + "a" * 36 + "'\n")
        with self.assertRaises(ca.SecretFound):
            self.go(FakeClient([]), file=[str(p)])

    def test_redact_output(self):
        self.assertNotIn(FAKE_KEY, ca.redact("x " + FAKE_KEY + " y", FAKE_KEY))

    def test_budget_clamps_max_tokens(self):
        self.cfg["per_call_usd"] = 0.10  # 0.1 USD với giá chặn 25 USD/1M → ~3.700 token sau đầu vào
        b = ca.plan_budget(self.cfg, [], 500, 64000, "2026-12-16")
        self.assertLess(b["max_tokens"], 4000)
        self.assertLessEqual(b["worst_usd"], 0.10 + 1e-9)

    def test_budget_refuses_when_exhausted(self):
        self.cfg["total_usd"] = 1.0
        ca.append_ledger(self.sd, {"time": "2026-01-01T00:00:00", "usd": 1.0})
        with self.assertRaises(ca.BudgetExceeded):
            self.go(FakeClient([]))

    def test_image_attached_and_keyed(self):
        png = pathlib.Path(self.tmp.name) / "a.png"
        png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 64)
        c = FakeClient([FakeStream(["7/10"], "end_turn")])
        rc, out, _ = self.go(c, image=[str(png)])
        self.assertEqual(rc, 0)
        blocks = c.calls[0]["messages"][0]["content"]
        self.assertEqual(blocks[0]["type"], "image")
        self.assertEqual(blocks[0]["source"]["media_type"], "image/png")
        self.assertEqual(blocks[-1]["type"], "text")
        png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"1" * 64)  # ảnh khác -> không được lấy cache cũ
        c2 = FakeClient([FakeStream(["5/10"], "end_turn")])
        rc2, out2, _ = self.go(c2, image=[str(png)])
        self.assertEqual(out2.strip(), "5/10")

    def test_success_then_cache_hit(self):
        c = FakeClient([FakeStream(["xin ", "chào"], "end_turn")])
        rc, out, _ = self.go(c)
        self.assertEqual((rc, out.strip()), (0, "xin chào"))
        rc2, out2, err2 = self.go(FakeClient([]))  # không còn kịch bản: phải lấy từ cache
        self.assertEqual((rc2, out2.strip()), (0, "xin chào"))
        rows = ca.ledger(self.sd)
        self.assertTrue(rows[-1]["cache_hit"])
        self.assertEqual(rows[-1]["usd"], 0.0)

    def test_interrupt_then_resume_writes_whole_file(self):
        o = pathlib.Path(self.tmp.name) / "out.py"
        c1 = FakeClient([FakeStream(["def f():\n", "    return ", "1\n"], "end_turn", fail_after=2)])
        rc, _, err = self.go(c1, out=str(o))
        self.assertEqual(rc, 3)
        self.assertIn("chạy lại đúng lệnh", err)
        self.assertTrue(ca.ledger(self.sd)[-1]["estimated"])
        c2 = FakeClient([FakeStream(["1\n"], "end_turn")])
        rc2, _, err2 = self.go(c2, out=str(o))
        self.assertEqual(rc2, 0)
        self.assertEqual(o.read_text(), "def f():\n    return 1\n")
        msgs = c2.calls[0]["messages"]
        self.assertEqual([m["role"] for m in msgs], ["user", "assistant", "user"])
        self.assertEqual(msgs[1]["content"], "def f():\n    return ")

    def test_timeout_interrupts(self):
        c = FakeClient([FakeStream(["a"] * 5, "end_turn")])
        rc, _, err = self.go(c, timeout=-1)
        self.assertEqual(rc, 3)
        self.assertIn("quá thời gian", err)

    def test_auto_continue_on_max_tokens(self):
        c = FakeClient([FakeStream(["phần 1 "], "max_tokens"), FakeStream(["phần 2"], "end_turn")])
        rc, out, _ = self.go(c)
        self.assertEqual(rc, 0)
        self.assertEqual(len(c.calls), 2)
        self.assertIn("phần 1 phần 2", out)

    def test_dry_run_makes_no_stream_call(self):
        c = FakeClient([])
        rc, _, err = self.go(c, dry_run=True)
        self.assertEqual(rc, 0)
        self.assertEqual(c.calls, [])
        self.assertIn("worst_usd", err)

    def test_ledger_never_stores_prompt(self):
        self.go(FakeClient([FakeStream(["ok"], "end_turn")]), prompt="bí mật kinh doanh 123")
        raw = (self.sd / "ledger.jsonl").read_text()
        self.assertNotIn("bí mật kinh doanh", raw)
        self.assertEqual(oct((self.sd / "ledger.jsonl").stat().st_mode & 0o777), "0o600")

    def test_stats(self):
        self.go(FakeClient([FakeStream(["ok"], "end_turn")]))
        s = ca.stats(self.sd, self.cfg)
        self.assertEqual(s["total"]["calls"], 1)
        self.assertGreater(s["total"]["usd"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
