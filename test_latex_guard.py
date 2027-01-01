import asyncio
import time
import unittest
from pathlib import Path

import app  # noqa: F401 — ensure app initializes before services.ai_router
from services.latex_guard import sanitize_latex, validate_latex
from services.ai_router import AIRouter


class LatexGuardTests(unittest.TestCase):
    def test_sanitize_unwraps_backticks_and_fixes_envs(self):
        raw = "Ta có `$x^2 + 1$` và \\(\\begin{align}a &= 1\\\\b &= 2\\end{align}\\) với $\\mathscr{R}$."
        cleaned = sanitize_latex(raw)
        self.assertIn("$x^2 + 1$", cleaned)
        self.assertNotIn("`$x^2 + 1$`", cleaned)
        self.assertIn("$$\\begin{aligned}a &= 1\\\\b &= 2\\end{aligned}$$", cleaned)
        self.assertIn("$\\mathcal{R}$", cleaned)
        self.assertEqual(validate_latex(cleaned), [])

    def test_sanitize_balances_braces_and_left_right(self):
        raw = "Kết quả: $\\frac{a}{b$ và $\\left(x + 1$."
        cleaned = sanitize_latex(raw)
        self.assertIn("$\\frac{a}{b}$", cleaned)
        self.assertIn("$\\left(x + 1 \\right.$", cleaned)
        self.assertEqual(validate_latex(cleaned), [])

    def test_validate_detects_unfixable_errors(self):
        self.assertTrue(validate_latex("Lỗi phân số $\\frac{a}$"))
        self.assertTrue(validate_latex("Dấu đô la lẻ $x + 1"))
        self.assertTrue(validate_latex("Môi trường thiếu $\\begin{cases}x=1$"))
        self.assertEqual(validate_latex("Đúng hoàn toàn: $\\frac{1}{2} + \\sqrt{x}$."), [])

    def test_finalize_tutor_reply_retries_once_on_validation_error(self):
        calls = []

        async def fake_retry(repair_prompt: str) -> str:
            calls.append(repair_prompt)
            return "Đã sửa: $\\frac{a}{b}$."

        async def run():
            return await AIRouter._finalize_tutor_reply(
                raw_reply="Lỗi: $\\frac{a}$",
                original_prompt="Giải câu 1",
                retry_call=fake_retry,
                deadline=time.monotonic() + 20.0,
                provider_timeout=10.0,
            )

        result = asyncio.run(run())
        self.assertEqual(len(calls), 1)
        self.assertIn("LỖI ĐỊNH DẠNG LATEX", calls[0])
        self.assertEqual(result, "Đã sửa: $\\frac{a}{b}$.")

    def test_finalize_tutor_reply_resets_stream_when_repaired(self):
        events = []

        async def fake_retry(repair_prompt: str) -> str:
            return "Chuẩn: $x^2$."

        async def on_reset():
            events.append("reset")

        async def on_chunk(chunk: str):
            events.append(("chunk", chunk))

        async def run():
            return await AIRouter._finalize_tutor_reply(
                raw_reply="Lỗi: $x^2",
                original_prompt="Giải",
                retry_call=fake_retry,
                deadline=time.monotonic() + 20.0,
                provider_timeout=10.0,
                on_chunk=on_chunk,
                on_reset=on_reset,
                chunks_sent=2,
            )

        result = asyncio.run(run())
        self.assertEqual(result, "Chuẩn: $x^2$.")
        self.assertEqual(events, ["reset", ("chunk", "Chuẩn: $x^2$.")])

    def test_frontend_escapes_lone_number_dot_before_marked(self):
        # "1." alone parses as an empty Markdown <ol><li></li></ol> and the
        # number disappears (Tailwind preflight hides the list marker).
        html = (Path(__file__).parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn(r"([ \t]*-?\d+(?:[.,]\d+)?)\.", html)
        self.assertIn("'$1$2\\\\.'", html)
        self.assertIn("marked.parse(markedText", html)

    def test_frontend_template_has_katex_safety_and_mhchem(self):
        html = (Path(__file__).parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("contrib/mhchem.min.js", html)
        self.assertIn("throwOnError: true", html)
        self.assertIn("autoFixLatex(", html)


if __name__ == "__main__":
    unittest.main()
