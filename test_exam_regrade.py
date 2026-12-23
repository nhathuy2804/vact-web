import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_exam_regrade.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-exam-regrade-tests"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402


def _q(num, section, correct="A"):
    return {
        "number": num,
        "section": section,
        "passage": "",
        "stem": f"Câu {num}?",
        "options": {"A": "a", "B": "b", "C": "c", "D": "d"},
        "correct_answer": correct,
        "explanation": "Giải thích.",
    }


QUESTIONS = [_q(1, "Tiếng Việt"), _q(2, "Tiếng Việt"), _q(3, "Toán học")]


class ExamRegradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            cls.admin = vact_app.User(username="regrade_admin", full_name="Admin",
                                      password_hash=vact_app.hash_password("adminpass123"), role="admin")
            cls.student = vact_app.User(username="regrade_student", full_name="Student",
                                        password_hash=vact_app.hash_password("studpass123"), role="user")
            db.add_all([cls.admin, cls.student])
            db.commit()
            db.refresh(cls.admin)
            db.refresh(cls.student)
            cls.admin_headers = {"x-gate-password": "testgate123",
                                 "Authorization": f"Bearer {vact_app.create_user_token(cls.admin)}"}
            cls.student_headers = {"x-gate-password": "testgate123",
                                   "Authorization": f"Bearer {vact_app.create_user_token(cls.student)}"}

    @classmethod
    def tearDownClass(cls):
        vact_app.engine.dispose()
        _TMP_DIR.cleanup()

    def setUp(self):
        with vact_app.SessionLocal() as db:
            db.query(vact_app.Mistake).delete()
            db.query(vact_app.Submission).delete()
            db.query(vact_app.Exam).delete()
            db.query(vact_app.PracticeTocEntry).delete()
            db.query(vact_app.PracticeBook).delete()
            db.commit()
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề chấm lại", "duration_minutes": 30, "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r.status_code, 200, r.text)
        self.exam_id = r.json()["exam_id"]

    def _submit(self, answers, attempt, **extra):
        payload = {"mode": "countdown", "time_spent_seconds": 60, "answers": answers, "attempt_uuid": attempt}
        payload.update(extra)
        r = self.client.post(f"/api/exams/{self.exam_id}/submit", headers=self.student_headers, json=payload)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def _edit(self, questions):
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "id": self.exam_id, "title": "Đề chấm lại", "duration_minutes": 30, "questions": questions})
        self.assertEqual(r.status_code, 200, r.text)

    def _only_submission(self):
        with vact_app.SessionLocal() as db:
            rows = db.query(vact_app.Submission).all()
            self.assertEqual(len(rows), 1)
            sub = rows[0]
            db.refresh(sub)
            return sub.total_score, sub.correct_count, sub.total_questions, json.loads(sub.section_scores_json)

    def test_regrade_after_answer_key_change_updates_score_sections_and_mistakes(self):
        # q1 A đúng, q2 B sai (key A), q3 A đúng -> 20 điểm, mistake ở q2
        d = self._submit({"1": "A", "2": "B", "3": "A"}, "regrade-attempt-001")
        self.assertEqual(d["correct_count"], 2)
        edited = copy.deepcopy(QUESTIONS)
        edited[0]["correct_answer"] = "B"  # q1: A thành sai
        edited[1]["correct_answer"] = "B"  # q2: B thành đúng
        self._edit(edited)
        score, correct, total, sections = self._only_submission()
        self.assertEqual((score, correct, total), (20, 2, 3))
        self.assertEqual(sections["Tiếng Việt"]["correct"], 1)
        self.assertEqual(sections["Tiếng Việt"]["total"], 2)
        self.assertEqual(sections["Toán học"]["correct"], 1)
        with vact_app.SessionLocal() as db:
            # Mistake q2 hết sai (không note) -> bị bỏ
            self.assertEqual(db.query(vact_app.Mistake).filter_by(question_number=2).count(), 0)

    def test_regrade_keeps_noted_mistake_as_mastered(self):
        self._submit({"1": "A", "2": "B", "3": "A"}, "regrade-attempt-002")
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            m.user_note = "Nhớ kỹ câu này"
            db.commit()
        edited = copy.deepcopy(QUESTIONS)
        edited[1]["correct_answer"] = "B"
        self._edit(edited)
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            self.assertIsNotNone(m)
            self.assertTrue(m.is_mastered)
            self.assertEqual(m.correct_answer, "B")
            self.assertEqual(m.user_note, "Nhớ kỹ câu này")

    def test_regrade_after_delete_question_and_section_change(self):
        self._submit({"1": "A", "2": "B", "3": "A"}, "regrade-attempt-003")
        edited = [copy.deepcopy(QUESTIONS[0]), copy.deepcopy(QUESTIONS[1])]
        edited[1]["section"] = "Toán học"  # q2 chuyển môn, vẫn sai (B vs A)
        self._edit(edited)  # q3 bị xóa khỏi đề
        score, correct, total, sections = self._only_submission()
        self.assertEqual((score, correct, total), (10, 1, 2))
        self.assertEqual(sections["Tiếng Việt"]["total"], 1)
        self.assertEqual(sections["Toán học"]["total"], 1)
        self.assertEqual(sections["Toán học"]["correct"], 0)
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            self.assertIsNotNone(m)
            self.assertEqual(m.section, "Toán học")  # mistake chuyển theo môn mới


    def _create_book_with_toc(self):
        r = self.client.post("/api/admin/practice-books", headers=self.admin_headers,
                             json={"name": "Sách tốt nghiệp", "description": ""})
        self.assertEqual(r.status_code, 200, r.text)
        book_id = r.json()["book"]["id"]
        r = self.client.post(f"/api/admin/practice-books/{book_id}/toc", headers=self.admin_headers,
                             json={"title": "Đề TN"})
        self.assertEqual(r.status_code, 200, r.text)
        return book_id, r.json()["entry"]["id"]

    def test_other_subject_requires_practice_book(self):
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề TN không sách", "duration_minutes": 30,
            "subject": "Khác", "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r.status_code, 400, r.text)

    def test_invalid_subject_rejected(self):
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề môn lạ", "duration_minutes": 30,
            "subject": "Sinh học", "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r.status_code, 400, r.text)

    def test_other_subject_forces_no_ranking_and_skips_dashboard(self):
        book_id, toc_id = self._create_book_with_toc()
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề Toán TN", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Khác", "counts_for_ranking": True, "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body.get("subject"), "Khác")
        self.assertFalse(body["counts_for_ranking"])
        exam_id = body["exam_id"]
        before = self.client.get("/api/dashboard", headers=self.student_headers).json()
        self.assertEqual(before["personal"]["total_attempt_count"], 0)
        r = self.client.post(f"/api/exams/{exam_id}/submit", headers=self.student_headers, json={
            "mode": "countdown", "time_spent_seconds": 60,
            "answers": {"1": "A", "2": "A", "3": "A"}, "attempt_uuid": "other-subject-attempt-1"})
        self.assertEqual(r.status_code, 200, r.text)
        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Submission).count(), 1)  # lịch sử vẫn có
        after = self.client.get("/api/dashboard", headers=self.student_headers).json()
        self.assertEqual(after["personal"]["total_attempt_count"], 0)
        self.assertEqual(after["personal"]["answered_questions"], 0)
        self.assertEqual(after["personal"]["sections"][0]["total"], 0)
        self.assertNotIn("regrade_student", [row["display_name"] for row in after["leaderboard"]])


if __name__ == "__main__":
    unittest.main()
