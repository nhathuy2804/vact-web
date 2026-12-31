import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_study_notes.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-study-notes-markdown"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402


class StudyNotesMarkdownTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            cls.student = vact_app.User(
                username="notes_student",
                full_name="Notes Student",
                password_hash=vact_app.hash_password("studpass123"),
                role="user",
            )
            db.add(cls.student)
            db.commit()
            db.refresh(cls.student)
            cls.student_headers = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(cls.student)}",
            }

    @classmethod
    def tearDownClass(cls):
        vact_app.engine.dispose()
        if not vact_app.engine.url.database or Path(vact_app.engine.url.database).parent != Path(_TMP_DIR.name):
            _TMP_DIR.cleanup()

    def setUp(self):
        with vact_app.SessionLocal() as db:
            db.query(vact_app.AIStudyNote).delete()
            db.commit()

    def test_prompt_builder_requests_markdown_for_both_modes(self):
        sel_prompt = vact_app._build_study_note_prompt(
            target_text="take into account",
            section="Tiếng Anh",
            context="We must take into account all factors.",
            exam_title="Đề số 1",
            question_number=25,
            from_selection=True,
        )
        prev_prompt = vact_app._build_study_note_prompt(
            target_text="Phương trình bậc hai",
            section="Toán học",
            context="",
            from_selection=False,
        )
        for prompt in (sel_prompt, prev_prompt):
            self.assertIn("ĐỊNH DẠNG MARKDOWN", prompt)
            self.assertIn("**in đậm**", prompt)
            self.assertIn("meaning_vi, usage và example", prompt)
        self.assertIn("ĐỀ THI: Đề số 1", sel_prompt)
        self.assertNotIn("ĐỀ THI:", prev_prompt)

    def test_parse_study_note_json_preserves_multiline_markdown(self):
        raw = """```json
{"expression":"**take** into account","meaning_vi":"- **Nghĩa chính:** cân nhắc, tính đến","usage":"- `take + N + into account`\n- Thường dùng trong văn viết","example":"We must **take** this into account.\n*Chúng ta phải cân nhắc điều này.*"}
```"""
        parsed = vact_app._parse_study_note_json(raw)
        self.assertEqual(parsed["expression"], "**take** into account")
        self.assertIn("**Nghĩa chính:**", parsed["meaning_vi"])
        self.assertIn("`take + N + into account`", parsed["usage"])
        self.assertIn("\n", parsed["usage"])
        self.assertIn("*Chúng ta phải cân nhắc điều này.*", parsed["example"])

    def test_ai_notes_generate_preview_create_and_patch_preserve_markdown(self):
        mock_reply = {
            "reply": json.dumps(
                {
                    "expression": "on behalf of",
                    "meaning_vi": "- **Thay mặt cho**, đại diện cho ai đó",
                    "usage": "- `on behalf of + sb/sth`\n- Dùng ở đầu hoặc giữa câu trang trọng",
                    "example": "**On behalf of** the team, thank you.\n*Thay mặt cả nhóm, xin cảm ơn.*",
                },
                ensure_ascii=False,
            ),
            "provider": "gemini",
        }
        with patch.object(vact_app.AIRouter, "ask_tutor", new=AsyncMock(return_value=mock_reply)):
            gen_r = self.client.post(
                "/api/ai-notes/generate",
                headers=self.student_headers,
                json={
                    "selected_text": "on behalf of",
                    "section": "Tiếng Anh",
                    "exam_title": "Đề Test",
                    "question_number": 12,
                    "question_context": "On behalf of my class...",
                },
            )
            self.assertEqual(gen_r.status_code, 200)
            note = gen_r.json()["note"]
            self.assertIn("**Thay mặt cho**", note["meaning_vi"])
            self.assertIn("`on behalf of + sb/sth`", note["usage"])

            prev_r = self.client.post(
                "/api/ai-notes/preview",
                headers=self.student_headers,
                json={"term": "on behalf of", "section": "Tiếng Anh", "context": ""},
            )
            self.assertEqual(prev_r.status_code, 200)
            self.assertIn("**Thay mặt cho**", prev_r.json()["meaning_vi"])

        # Manual create & patch with Markdown
        create_r = self.client.post(
            "/api/ai-notes",
            headers=self.student_headers,
            json={
                "expression": "Định lý Vi-ét",
                "meaning_vi": "- Liên hệ giữa **nghiệm** và **hệ số**",
                "usage": "- $x_1 + x_2 = -\\frac{b}{a}$\n- $x_1 x_2 = \\frac{c}{a}$",
                "example": "Với $x^2 - 5x + 6 = 0$: **tổng** bằng $5$.",
                "section": "Toán học",
            },
        )
        self.assertEqual(create_r.status_code, 200)
        created_id = create_r.json()["note"]["id"]

        patch_r = self.client.patch(
            f"/api/ai-notes/{created_id}",
            headers=self.student_headers,
            json={"meaning_vi": "- **Cập nhật:** liên hệ nghiệm & hệ số"},
        )
        self.assertEqual(patch_r.status_code, 200)
        self.assertEqual(patch_r.json()["note"]["meaning_vi"], "- **Cập nhật:** liên hệ nghiệm & hệ số")

    def test_frontend_study_notes_markdown_and_autogrow_markup(self):
        html = (Path(__file__).resolve().parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("vact-note-markdown", html)
        self.assertIn("vact-autogrow-textarea", html)
        self.assertIn("renderStudyNoteField(", html)
        self.assertIn("startEditStudyNote(", html)
        self.assertIn("toggleExpandStudyNote(", html)
        self.assertIn("createNotePreviewMode", html)
        self.assertIn("autoResizeTextarea(", html)
        # Collapsed preview must render Markdown (not raw x-text) and clamp to 2 lines.
        self.assertIn('x-html="renderRichText(note.meaning_vi', html)
        self.assertIn("vact-note-preview", html)
        self.assertNotIn('x-text="studyNotePreview(note)"', html)


if __name__ == "__main__":
    unittest.main()
