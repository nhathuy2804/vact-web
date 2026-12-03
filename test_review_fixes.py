import ast
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_review.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-review-fixes-unit-tests"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402


def _sample_questions():
    return [
        {
            "number": 1,
            "section": "Tiếng Việt",
            "stem": "Câu 1",
            "options": {"A": "A1", "B": "B1", "C": "C1", "D": "D1"},
            "correct_answer": "A",
            "explanation": "Vì A đúng",
        },
        {
            "number": 61,
            "section": "Toán học",
            "stem": "Câu 61",
            "options": {"A": "1", "B": "2", "C": "3", "D": "4"},
            "correct_answer": "B",
            "explanation": "Vì B đúng",
        },
    ]


class ReviewFixesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            cls.admin = vact_app.User(
                username="admin_tester",
                full_name="Admin Tester",
                password_hash=vact_app.hash_password("adminpass123"),
                role="admin",
            )
            cls.student = vact_app.User(
                username="student_tester",
                full_name="Student Tester",
                password_hash=vact_app.hash_password("studpass123"),
                role="user",
            )
            cls.peer = vact_app.User(
                username="peer_tester",
                full_name="Peer Tester",
                password_hash=vact_app.hash_password("peerpass123"),
                role="user",
            )
            cls.exam = vact_app.Exam(
                title="Đề Kiểm Chứng Fixes",
                description="Đề test",
                duration_minutes=60,
                total_questions=2,
                questions_json=json.dumps(_sample_questions(), ensure_ascii=False),
            )
            db.add_all([cls.admin, cls.student, cls.peer, cls.exam])
            db.commit()
            for obj in (cls.admin, cls.student, cls.peer, cls.exam):
                db.refresh(obj)
            cls.admin_headers = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(cls.admin)}",
            }
            cls.student_headers = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(cls.student)}",
            }
            cls.peer_headers = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(cls.peer)}",
            }

    @classmethod
    def tearDownClass(cls):
        vact_app.engine.dispose()
        _TMP_DIR.cleanup()

    def setUp(self):
        with vact_app.SessionLocal() as db:
            db.query(vact_app.CoopRoomMessage).delete()
            db.query(vact_app.CoopRoomAnswer).delete()
            db.query(vact_app.CoopRoomMember).delete()
            db.query(vact_app.CoopRoom).delete()
            db.query(vact_app.Submission).delete()
            db.query(vact_app.Mistake).delete()
            db.query(vact_app.Feedback).delete()
            db.commit()

    def test_gate_token_flow_and_health_and_csp(self):
        r = self.client.post("/api/gate/verify", json={"password": "testgate123"})
        self.assertEqual(r.status_code, 200)
        gate_token = r.json().get("gate_token")
        self.assertTrue(gate_token)

        # Gate token works instead of raw X-Gate-Password
        exams_r = self.client.get(
            "/api/exams",
            headers={
                "X-Gate-Token": gate_token,
                "Authorization": self.student_headers["Authorization"],
            },
        )
        self.assertEqual(exams_r.status_code, 200)
        csp = exams_r.headers.get("content-security-policy", "")
        self.assertIn("form-action 'self'", csp)
        self.assertIn("base-uri 'none'", csp)

        # Wrong gate password gets negative-cached
        bad = self.client.post("/api/gate/verify", json={"password": "wrong-password-xyz"})
        self.assertEqual(bad.status_code, 403)
        self.assertIn(vact_app._gate_cache_key("wrong-password-xyz"), vact_app._GATE_PASSWORD_CACHE)

        # Health endpoints
        self.assertEqual(self.client.get("/livez").status_code, 200)
        self.assertEqual(self.client.get("/readyz").status_code, 200)
        self.assertEqual(self.client.get("/healthz").status_code, 200)

    def test_idempotent_exam_submit_and_preserve_user_note(self):
        attempt_id = "test-attempt-uuid-001"
        # First submit: answer 1 wrong (B instead of A), 61 right (B)
        r1 = self.client.post(
            f"/api/exams/{self.exam.id}/submit",
            headers=self.student_headers,
            json={
                "mode": "countdown",
                "time_spent_seconds": 120,
                "answers": {"1": "B", "61": "B"},
                "attempt_uuid": attempt_id,
            },
        )
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertEqual(d1["correct_count"], 1)

        # Duplicate submit with same attempt_uuid must not insert a 2nd row
        r2 = self.client.post(
            f"/api/exams/{self.exam.id}/submit",
            headers=self.student_headers,
            json={
                "mode": "countdown",
                "time_spent_seconds": 120,
                "answers": {"1": "B", "61": "B"},
                "attempt_uuid": attempt_id,
            },
        )
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.json().get("idempotent"))
        self.assertEqual(r2.json()["submission_id"], d1["submission_id"])

        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Submission).count(), 1)
            mistake = db.query(vact_app.Mistake).filter_by(user_id=self.student.id, question_number=1).first()
            self.assertIsNotNone(mistake)
            mistake.user_note = "Ghi chú quan trọng cần giữ lại"
            db.commit()

        # Re-submit with new attempt_uuid answering Q1 correctly -> note must be preserved & mastered!
        r3 = self.client.post(
            f"/api/exams/{self.exam.id}/submit",
            headers=self.student_headers,
            json={
                "mode": "countup",
                "time_spent_seconds": 60,
                "answers": {"1": "A", "61": "B"},
                "attempt_uuid": "test-attempt-uuid-002",
            },
        )
        self.assertEqual(r3.status_code, 200)
        with vact_app.SessionLocal() as db:
            kept = db.query(vact_app.Mistake).filter_by(user_id=self.student.id, question_number=1).first()
            self.assertIsNotNone(kept)
            self.assertTrue(kept.is_mastered)
            self.assertEqual(kept.user_note, "Ghi chú quan trọng cần giữ lại")

        # Pagination on /api/mistakes
        m_resp = self.client.get("/api/mistakes?limit=1&offset=0", headers=self.student_headers)
        self.assertEqual(m_resp.status_code, 200)
        self.assertEqual(m_resp.json()["total"], 1)
        self.assertEqual(len(m_resp.json()["mistakes"]), 1)

    def test_coop_by_code_and_grade_excludes_left_members(self):
        create_r = self.client.post(
            "/api/coop/rooms",
            headers=self.student_headers,
            json={"exam_id": self.exam.id, "max_members": 4},
        )
        self.assertEqual(create_r.status_code, 200)
        room_id = create_r.json()["room_id"]
        code = create_r.json()["code"]

        by_code = self.client.get(f"/api/coop/rooms/by-code/{code}", headers=self.student_headers)
        self.assertEqual(by_code.status_code, 200)
        self.assertEqual(by_code.json()["exam_title"], self.exam.title)

        # Peer joins then leaves before finish
        self.assertEqual(
            self.client.post("/api/coop/rooms/join", headers=self.peer_headers, json={"code": code}).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(f"/api/coop/rooms/{room_id}/start", headers=self.student_headers).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(f"/api/coop/rooms/{room_id}/leave", headers=self.peer_headers).status_code,
            200,
        )
        finish_r = self.client.post(f"/api/coop/rooms/{room_id}/finish", headers=self.student_headers)
        self.assertEqual(finish_r.status_code, 200)
        self.assertEqual(finish_r.json()["members_graded"], 1)

        with vact_app.SessionLocal() as db:
            subs = db.query(vact_app.Submission).all()
            self.assertEqual(len(subs), 1)
            self.assertEqual(subs[0].user_id, self.student.id)

    def test_feedback_question_metadata_and_admin_users_sql_agg(self):
        fb_r = self.client.post(
            "/api/feedback",
            headers=self.student_headers,
            json={
                "rating": 5,
                "category": "exam_error",
                "exam_id": self.exam.id,
                "question_number": 61,
                "content": "Đáp án câu 61 cần kiểm tra lại.",
            },
        )
        self.assertEqual(fb_r.status_code, 200)
        fb = fb_r.json()["feedback"]
        self.assertEqual(fb["exam_id"], self.exam.id)
        self.assertEqual(fb["exam_title"], self.exam.title)
        self.assertEqual(fb["question_number"], 61)

        admin_fb = self.client.get("/api/admin/feedbacks", headers=self.admin_headers)
        self.assertEqual(admin_fb.status_code, 200)
        self.assertEqual(admin_fb.json()["feedbacks"][0]["question_number"], 61)

        # Admin users aggregation
        self.client.post(
            f"/api/exams/{self.exam.id}/submit",
            headers=self.student_headers,
            json={"mode": "countdown", "time_spent_seconds": 30, "answers": {"1": "A"}},
        )
        users_r = self.client.get("/api/admin/users", headers=self.admin_headers)
        self.assertEqual(users_r.status_code, 200)
        stud_row = next(u for u in users_r.json()["users"] if u["id"] == self.student.id)
        self.assertEqual(stud_row["submission_count"], 1)
        self.assertEqual(stud_row["best_score"], 10)
        self.assertEqual(stud_row["mistake_count"], 1)

    def test_no_unnecessary_async_routes_and_frontend_checks(self):
        app_path = Path(__file__).resolve().parent / "app.py"
        tree = ast.parse(app_path.read_text(encoding="utf-8"))
        bad_async = []
        for node in tree.body:
            if isinstance(node, ast.AsyncFunctionDef):
                has_await = any(isinstance(n, (ast.Await, ast.AsyncFor, ast.AsyncWith)) for n in ast.walk(node))
                if not has_await:
                    bad_async.append(node.name)
        self.assertEqual(bad_async, [])

        html = (Path(__file__).resolve().parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn('<meta name="robots" content="index,follow,max-image-preview:large" />', html)
        self.assertIn('<link rel="canonical" href="__PUBLIC_BASE_URL__/" />', html)
        self.assertNotIn('<meta name="canonical"', html)
        self.assertIn("renderChatRichText(", html)
        self.assertIn("openQuestionReportModal(", html)
        self.assertIn("reauthModalOpen", html)
        self.assertIn("safeSetLocalDraft(", html)
        self.assertIn("attempt_uuid:", html)


if __name__ == "__main__":
    unittest.main()
