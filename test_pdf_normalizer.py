import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_pdf_norm.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-pdf-normalizer-tests"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402
from services.pdf_normalizer import normalize_and_audit_pdf_questions  # noqa: E402


class PdfNormalizerTests(unittest.TestCase):
    @classmethod
    def tearDownClass(cls):
        vact_app.engine.dispose()
        if not vact_app.engine.url.database or Path(vact_app.engine.url.database).parent != Path(_TMP_DIR.name):
            _TMP_DIR.cleanup()

    def test_strip_prefixes_and_convert_underline_outside_math(self):
        questions = [
            {
                "number": 35,
                "section": "Tiếng Anh",
                "stem": "**[EMPIRE TEAM] Câu 35:** She __have__ been working $x_1 + x_2$ here.",
                "options": {"A": "have", "B": "been", "C": "working", "D": "here"},
                "correct_answer": "A",
                "explanation": "Sửa &#x20;thành has.",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="combined")
        self.assertEqual(len(res), 1)
        q = res[0]
        self.assertEqual(q["stem"], "She <u>have</u> been working $x_1 + x_2$ here.")
        self.assertEqual(q["explanation"], "Sửa  thành has.")
        self.assertFalse(q["needs_review"], q["quality_issues"])

    def test_toan_hoc_bare_math_flagged(self):
        questions = [
            {
                "number": 65,
                "section": "Toán học",
                "stem": "Áp dụng định lý sin ta có x = 2.",
                "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
                "correct_answer": "B",
                "explanation": "Vì $x = 2$.",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="combined")
        q = res[0]
        self.assertTrue(q["needs_review"])
        self.assertTrue(any("sin" in issue for issue in q["quality_issues"]))

    def test_toan_hoc_prose_false_positives_allowed(self):
        questions = [
            {
                "number": 1,
                "section": "Toán học",
                "passage": "Ngày 15/03/2026, trên tờ giấy A4, nước đá tan chảy.",
                "stem": "Bước 1 → Bước 2, tìm $x$ biết $x + 1 = 2$.",
                "options": {"A": "1", "B": "2", "C": "3", "D": "Không có lời giải thích"},
                "correct_answer": "A",
                "explanation": "Suy ra $x = 1$.",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="combined")
        self.assertFalse(res[0]["needs_review"], res[0]["quality_issues"])

    def test_source_mode_question_allows_empty_answer(self):
        questions = [
            {
                "number": 10,
                "section": "Tiếng Việt",
                "stem": "Câu 10: Chọn từ đúng.",
                "options": {"A": "A1", "B": "B1", "C": "C1", "D": "D1"},
                "correct_answer": "",
                "explanation": "",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="question")
        self.assertFalse(res[0]["needs_review"], res[0]["quality_issues"])

    def test_source_mode_solution_allows_missing_stem_and_options(self):
        questions = [
            {
                "number": 10,
                "section": "Tiếng Việt",
                "stem": "",
                "options": {"A": "", "B": "", "C": "", "D": ""},
                "correct_answer": "C",
                "explanation": "Chọn C vì đúng ngữ cảnh.",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="solution")
        self.assertFalse(res[0]["needs_review"], res[0]["quality_issues"])

    def test_pure_number_option_trailing_dot_stripped(self):
        # "1." alone becomes an empty Markdown <ol> in the frontend and vanishes;
        # normalize pure-numeric options by dropping the trailing sentence dot.
        questions = [
            {
                "number": 61,
                "section": "Toán học",
                "stem": "Phương trình có bao nhiêu nghiệm?",
                "options": {"A": "0.", "B": "1.5.", "C": "$1.$", "D": "-3."},
                "correct_answer": "A",
                "explanation": "Vậy có $0$ nghiệm.",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="combined")
        opts = res[0]["options"]
        self.assertEqual(opts["A"], "0")
        self.assertEqual(opts["B"], "1.5")
        self.assertEqual(opts["C"], "$1.$")
        self.assertEqual(opts["D"], "-3")

    def test_pua_spillover_and_unclosed_u_tag_flagged(self):
        questions = [
            {
                "number": 40,
                "section": "Tiếng Anh",
                "stem": "Choose <u>wrong",
                "options": {
                    "A": "wrong",
                    "B": "Lời giải: B sai",
                    "C": "ok\ue001",
                    "D": "fine",
                },
                "correct_answer": "A",
            }
        ]
        res = normalize_and_audit_pdf_questions(questions, source_mode="combined")
        issues_text = " | ".join(res[0]["quality_issues"])
        self.assertTrue(res[0]["needs_review"])
        self.assertIn("thiếu thẻ đóng </u>", issues_text)
        self.assertIn("dính lời giải", issues_text)
        self.assertIn("Private Use Area", issues_text)

    def test_parse_pdf_chunk_rejects_invalid_source_mode(self):
        client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            admin = vact_app.User(
                username="pdf_norm_admin",
                full_name="PDF Admin",
                password_hash=vact_app.hash_password("adminpass123"),
                role="admin",
            )
            db.add(admin)
            db.commit()
            db.refresh(admin)
            headers = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(admin)}",
            }

        resp = client.post(
            "/api/admin/parse-pdf-chunk",
            headers=headers,
            json={
                "raw_text": "test",
                "page_images_b64": ["data:image/jpeg;base64,abc"],
                "page_numbers": [1],
                "source_mode": "invalid_mode",
            },
        )
        self.assertEqual(resp.status_code, 422)


if __name__ == "__main__":
    unittest.main()
