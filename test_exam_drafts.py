import os
import sys
import json
import tempfile
import unittest
from pathlib import Path

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_drafts.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-drafts-unit-tests"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402


def _build_full_exam_questions():
    sections = [
        ("Tiếng Việt", 1, 30),
        ("Tiếng Anh", 31, 60),
        ("Toán học", 61, 90),
        ("Tư duy khoa học", 91, 120),
    ]
    questions = []
    for sec_name, start, end in sections:
        for num in range(start, end + 1):
            questions.append({
                "number": num,
                "section": sec_name,
                "stem": f"Câu {num} ({sec_name})",
                "options": {"A": "A1", "B": "B1", "C": "C1", "D": "D1"},
                "correct_answer": "A",
                "explanation": "Đáp án A",
            })
    return questions


class ExamDraftSyncTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            user_a = vact_app.User(
                username="student_a",
                full_name="Student A",
                password_hash=vact_app.hash_password("pass12345"),
                role="user",
            )
            user_b = vact_app.User(
                username="student_b",
                full_name="Student B",
                password_hash=vact_app.hash_password("pass12345"),
                role="user",
            )
            exam = vact_app.Exam(
                title="Đề Test Draft Sync",
                description="Đề chuẩn 120 câu",
                duration_minutes=150,
                total_questions=120,
                questions_json=json.dumps(_build_full_exam_questions(), ensure_ascii=False),
            )
            db.add_all([user_a, user_b, exam])
            db.commit()
            db.refresh(user_a)
            db.refresh(user_b)
            db.refresh(exam)
            cls.user_a_id = user_a.id
            cls.user_b_id = user_b.id
            cls.exam_id = exam.id
            cls.headers_a = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(user_a)}",
            }
            cls.headers_b = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(user_b)}",
            }

    @classmethod
    def tearDownClass(cls):
        vact_app.engine.dispose()
        # Keep _TMP_DIR alive when unittest discover shares the cached `app` engine across modules.
        if not vact_app.engine.url.database or Path(vact_app.engine.url.database).parent != Path(_TMP_DIR.name):
            _TMP_DIR.cleanup()

    def setUp(self):
        with vact_app.SessionLocal() as db:
            if hasattr(vact_app, "ExamDraft"):
                db.query(vact_app.ExamDraft).delete()
            db.query(vact_app.Submission).delete()
            db.query(vact_app.Mistake).delete()
            db.commit()

    def test_upsert_get_and_cross_device_isolation(self):
        put_resp = self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={
                "scope_name": "Toán học",
                "mode": "countup",
                "timer_seconds": 325,
                "answers": {"61": "a", "62": "B", "63": "INVALID", "999": "C"},
                "bookmarks": [61, 65],
                "highlights": {"61": ["đáp án"]},
                "whiteboard_strokes": [{"id": "s1", "tool": "pen"}],
            },
        )
        self.assertEqual(put_resp.status_code, 200)
        body = put_resp.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["answered_count"], 2)

        # User A fetches from another device
        get_resp = self.client.get(
            f"/api/exams/{self.exam_id}/draft",
            params={"scope_name": "Toán học"},
            headers=self.headers_a,
        )
        self.assertEqual(get_resp.status_code, 200)
        draft = get_resp.json()["draft"]
        self.assertIsNotNone(draft)
        self.assertEqual(draft["mode"], "countup")
        self.assertEqual(draft["timerSeconds"], 325)
        self.assertEqual(draft["answers"], {"61": "A", "62": "B"})
        self.assertEqual(draft["bookmarks"], [61, 65])
        self.assertEqual(draft["highlights"], {"61": ["đáp án"]})
        self.assertEqual(draft["whiteboardStrokes"], [{"id": "s1", "tool": "pen"}])

        # User B does not see User A's draft
        other_resp = self.client.get(
            f"/api/exams/{self.exam_id}/draft",
            params={"scope_name": "Toán học"},
            headers=self.headers_b,
        )
        self.assertEqual(other_resp.status_code, 200)
        self.assertIsNone(other_resp.json()["draft"])

    def test_list_exams_exposes_nonempty_draft_scopes_and_ignores_zero_answers(self):
        # 0-answer draft for Tiếng Anh should NOT appear in draft_scopes
        r0 = self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={
                "scope_name": "Tiếng Anh",
                "mode": "countup",
                "timer_seconds": 10,
                "answers": {},
            },
        )
        self.assertEqual(r0.status_code, 200)

        # 5-answer draft for Toán học + 12-answer draft for full
        self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={
                "scope_name": "Toán học",
                "mode": "countup",
                "timer_seconds": 120,
                "answers": {str(n): "A" for n in range(61, 66)},
            },
        )
        self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={
                "scope_name": "full",
                "mode": "countdown",
                "timer_seconds": 8000,
                "answers": {str(n): "B" for n in range(1, 13)},
            },
        )

        exams_resp = self.client.get("/api/exams", headers=self.headers_a)
        self.assertEqual(exams_resp.status_code, 200)
        exam_item = next(e for e in exams_resp.json()["exams"] if e["id"] == self.exam_id)
        draft_scopes = exam_item["draft_scopes"]
        self.assertNotIn("Tiếng Anh", draft_scopes)
        self.assertEqual(draft_scopes["Toán học"]["answered_count"], 5)
        self.assertEqual(draft_scopes["Toán học"]["total_count"], 30)
        self.assertEqual(draft_scopes["full"]["answered_count"], 12)
        self.assertEqual(draft_scopes["full"]["total_count"], 120)

    def test_submit_clears_matching_draft_and_preserves_both_completed_and_new_draft(self):
        # Create both full draft and Tiếng Việt draft
        self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={"scope_name": "full", "mode": "countdown", "timer_seconds": 7000, "answers": {"1": "A"}},
        )
        self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={"scope_name": "Tiếng Việt", "mode": "countup", "timer_seconds": 200, "answers": {"1": "A", "2": "B"}},
        )

        # Submit Tiếng Việt section practice
        sub_resp = self.client.post(
            f"/api/exams/{self.exam_id}/submit",
            headers=self.headers_a,
            json={
                "mode": "countup",
                "time_spent_seconds": 240,
                "answers": {"1": "A", "2": "B"},
                "question_numbers": list(range(1, 31)),
            },
        )
        self.assertEqual(sub_resp.status_code, 200)

        # Tiếng Việt draft should be cleared; full draft untouched
        exams_data = self.client.get("/api/exams", headers=self.headers_a).json()["exams"][0]
        self.assertIn("Tiếng Việt", exams_data["completed_sections"])
        self.assertNotIn("Tiếng Việt", exams_data["draft_scopes"])
        self.assertIn("full", exams_data["draft_scopes"])

        # Start Tiếng Việt again and leave a new 7/30 draft -> BOTH completed & draft_scopes present
        self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={
                "scope_name": "Tiếng Việt",
                "mode": "countup",
                "timer_seconds": 90,
                "answers": {str(n): "C" for n in range(1, 8)},
            },
        )
        exams_data2 = self.client.get("/api/exams", headers=self.headers_a).json()["exams"][0]
        self.assertIn("Tiếng Việt", exams_data2["completed_sections"])
        self.assertEqual(exams_data2["draft_scopes"]["Tiếng Việt"]["answered_count"], 7)
        self.assertEqual(exams_data2["draft_scopes"]["Tiếng Việt"]["total_count"], 30)

        # Delete full draft explicitly
        del_resp = self.client.delete(
            f"/api/exams/{self.exam_id}/draft",
            params={"scope_name": "full"},
            headers=self.headers_a,
        )
        self.assertEqual(del_resp.status_code, 200)
        exams_data3 = self.client.get("/api/exams", headers=self.headers_a).json()["exams"][0]
        self.assertNotIn("full", exams_data3["draft_scopes"])

    def test_invalid_scope_or_mode_rejected(self):
        bad_scope = self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={"scope_name": "UnknownSection", "mode": "countup", "timer_seconds": 10, "answers": {"1": "A"}},
        )
        self.assertEqual(bad_scope.status_code, 400)

        bad_mode = self.client.put(
            f"/api/exams/{self.exam_id}/draft",
            headers=self.headers_a,
            json={"scope_name": "full", "mode": "invalid_mode", "timer_seconds": 10, "answers": {"1": "A"}},
        )
        self.assertEqual(bad_mode.status_code, 400)

    def test_frontend_template_contains_practice_and_library_draft_tags(self):
        html = (Path(__file__).resolve().parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("practicePartDone(part.section)", html)
        self.assertIn("practicePartDraft(part.section)", html)
        self.assertIn("examFullDraft(ex)", html)
        self.assertIn("/api/exams/${examId}/draft", html)


if __name__ == "__main__":
    unittest.main()
