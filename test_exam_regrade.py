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
        if not vact_app.engine.url.database or Path(vact_app.engine.url.database).parent != Path(_TMP_DIR.name):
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


    def test_regrade_selective_scope_ignores_mistakes_from_other_attempts(self):
        # Bài full bỏ trống q1 -> có mistake q1. Bài chọn lọc chỉ gồm q2,q3.
        self._submit({"2": "A", "3": "A"}, "regrade-full-blank-q1")
        d2 = self._submit({"2": "A", "3": "A"}, "regrade-selective-23", question_numbers=[2, 3])
        self.assertEqual((d2["correct_count"], d2["total_questions"]), (2, 2))
        self._edit(copy.deepcopy(QUESTIONS))  # sửa tiêu đề/dữ liệu như cũ, không đổi đáp án
        with vact_app.SessionLocal() as db:
            rows = db.query(vact_app.Submission).order_by(vact_app.Submission.id).all()
            selective = [s for s in rows if (s.scope_name or "") != "full"]
            self.assertEqual(len(selective), 1)
            self.assertEqual((selective[0].total_score, selective[0].total_questions), (20, 2))

    def test_regrade_section_scope_keeps_original_question_set(self):
        # Luyện riêng section Tiếng Việt gồm q1,q2. Sau đó q2 đổi sang Toán học.
        d = self._submit({"1": "A", "2": "B"}, "regrade-section-tv", question_numbers=[1, 2])
        self.assertEqual(d["correct_count"], 1)
        edited = copy.deepcopy(QUESTIONS)
        edited[1]["section"] = "Toán học"
        self._edit(edited)
        with vact_app.SessionLocal() as db:
            sub = db.query(vact_app.Submission).one()
            self.assertEqual((sub.total_score, sub.total_questions), (10, 2))
            sections = json.loads(sub.section_scores_json)
            self.assertEqual(sections["Tiếng Việt"]["total"], 1)
            self.assertEqual(sections["Toán học"]["total"], 1)
            self.assertEqual(sections["Toán học"]["correct"], 0)

    def test_regrade_broken_answers_json_scores_zero_without_crashing(self):
        self._submit({"1": "A", "2": "A", "3": "A"}, "regrade-broken-1")
        with vact_app.SessionLocal() as db:
            sub = db.query(vact_app.Submission).one()
            sub.answers_json = "{broken-json"
            db.commit()
        self._edit(copy.deepcopy(QUESTIONS))
        score, correct, total, _sections = self._only_submission()
        self.assertEqual((score, correct, total), (0, 0, 3))

    def test_regrade_bookmarked_now_correct_mistake_is_kept(self):
        self._submit({"1": "A", "2": "B", "3": "A"}, "regrade-bookmark-1")
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            m.is_bookmarked = True
            db.commit()
        edited = copy.deepcopy(QUESTIONS)
        edited[1]["correct_answer"] = "B"  # q2 giờ đúng
        self._edit(edited)
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            self.assertIsNotNone(m)
            self.assertTrue(m.is_mastered)

    def test_regrade_preserves_manual_mastered_on_still_wrong_mistake(self):
        self._submit({"1": "A", "2": "B", "3": "A"}, "regrade-mastered-1")
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            m.is_mastered = True  # học viên tự đánh dấu đã thuộc
            db.commit()
        self._edit(copy.deepcopy(QUESTIONS))  # sửa không liên quan q2
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            self.assertIsNotNone(m)
            self.assertTrue(m.is_mastered)

    def test_other_to_normal_without_subject_field_keeps_book_or_400(self):
        book_id, toc_id = self._create_book_with_toc()
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề TN", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Khác", "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r.status_code, 200, r.text)
        other_id = r.json()["exam_id"]
        # Payload cũ (thiếu hẳn subject + book) không được âm thầm tháo sách/đổi môn.
        r2 = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "id": other_id, "title": "Đề TN", "duration_minutes": 30,
            "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r2.status_code, 400, r2.text)
        with vact_app.SessionLocal() as db:
            ex = db.query(vact_app.Exam).filter_by(id=other_id).one()
            self.assertEqual(ex.subject, "Khác")
            self.assertEqual(ex.book_id, book_id)
        # Chuyển đổi chủ ý (gửi tường minh subject rỗng) vẫn được phép.
        r3 = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "id": other_id, "title": "Đề TN", "duration_minutes": 30,
            "subject": "", "book_id": None, "toc_id": None,
            "questions": copy.deepcopy(QUESTIONS)})
        self.assertEqual(r3.status_code, 200, r3.text)
        self.assertIsNone(r3.json().get("subject"))


    def test_regrade_creates_mistake_for_newly_wrong_question(self):
        # Làm đúng cả 3 câu -> không có mistake nào. Sửa key q1 thành B -> q1 thành sai.
        self._submit({"1": "A", "2": "A", "3": "A"}, "regrade-newly-wrong-1")
        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Mistake).count(), 0)
        edited = copy.deepcopy(QUESTIONS)
        edited[0]["correct_answer"] = "B"
        self._edit(edited)
        with vact_app.SessionLocal() as db:
            m = db.query(vact_app.Mistake).filter_by(question_number=1).first()
            self.assertIsNotNone(m)
            self.assertEqual(m.user_answer, "A")
            self.assertEqual(m.correct_answer, "B")
            self.assertEqual(m.section, "Tiếng Việt")

    def test_regrade_no_new_mistake_when_latest_attempt_still_correct(self):
        # Sai q1 ở bài 1, đúng q1 ở bài 2 (mistake bị xóa lúc nộp bài 2).
        # Sửa không liên quan (key q3) -> q1 vẫn đúng theo bài mới nhất, không tạo mistake.
        self._submit({"1": "B", "2": "A", "3": "A"}, "regrade-latest-1")
        self._submit({"1": "A", "2": "A", "3": "A"}, "regrade-latest-2")
        edited = copy.deepcopy(QUESTIONS)
        edited[2]["correct_answer"] = "B"
        self._edit(edited)
        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Mistake).filter_by(question_number=1).count(), 0)
            # q3 vừa thành sai -> có mistake mới cho q3
            self.assertEqual(db.query(vact_app.Mistake).filter_by(question_number=3).count(), 1)


    def test_other_subject_accepts_custom_sections(self):
        book_id, toc_id = self._create_book_with_toc()
        qs = [copy.deepcopy(QUESTIONS[0]), copy.deepcopy(QUESTIONS[1])]
        qs[0]["section"] = "Toán"
        qs[1]["section"] = "Lý"
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề TN tự do", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Khác", "questions": qs})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("subject"), "Khác")

    def test_normal_exam_rejects_custom_section(self):
        qs = [copy.deepcopy(QUESTIONS[0])]
        qs[0]["section"] = "Lý"
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề thường", "duration_minutes": 30, "questions": qs})
        self.assertEqual(r.status_code, 400, r.text)

    def test_other_subject_rejects_empty_custom_section(self):
        book_id, toc_id = self._create_book_with_toc()
        qs = [copy.deepcopy(QUESTIONS[0])]
        qs[0]["section"] = "   "
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề TN trống phân môn", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Khác", "questions": qs})
        self.assertEqual(r.status_code, 400, r.text)

    def test_declared_subject_requires_all_questions_in_subject(self):
        book_id, toc_id = self._create_book_with_toc()
        mixed = [copy.deepcopy(QUESTIONS[0]), copy.deepcopy(QUESTIONS[2])]  # Tiếng Việt + Toán học
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề luyện lệch môn", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Tiếng Việt", "questions": mixed})
        self.assertEqual(r.status_code, 400, r.text)
        pure = [copy.deepcopy(QUESTIONS[0]), copy.deepcopy(QUESTIONS[1])]
        r2 = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề luyện Tiếng Việt", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Tiếng Việt", "questions": pure})
        self.assertEqual(r2.status_code, 200, r2.text)

    def test_section_migration_rewrites_other_and_declared_subject_exams(self):
        # Đề thường 3 câu (TV, TV, Toán) nộp đủ, rồi gán subject Khác như dữ liệu cũ.
        self._submit({"1": "A", "2": "B", "3": "A"}, "regrade-migrate-1")
        with vact_app.SessionLocal() as db:
            ex = db.query(vact_app.Exam).filter_by(id=self.exam_id).one()
            ex.subject = "Khác"
            ex.book_id = None
            db.commit()
        vact_app._migrate_exam_section_rules()
        with vact_app.SessionLocal() as db:
            ex = db.query(vact_app.Exam).filter_by(id=self.exam_id).one()
            sections = [q["section"] for q in json.loads(ex.questions_json)]
            self.assertEqual(sections, ["Khác", "Khác", "Khác"])
            sub = db.query(vact_app.Submission).one()
            stats = json.loads(sub.section_scores_json)
            self.assertEqual(stats["Khác"]["total"], 3)
            self.assertEqual(stats["Khác"]["correct"], 2)
            m = db.query(vact_app.Mistake).filter_by(question_number=2).first()
            self.assertIsNotNone(m)
            self.assertEqual(m.section, "Khác")
        # Chạy lại: idempotent, không đổi nữa.
        vact_app._migrate_exam_section_rules()
        with vact_app.SessionLocal() as db:
            ex = db.query(vact_app.Exam).filter_by(id=self.exam_id).one()
            self.assertEqual([q["section"] for q in json.loads(ex.questions_json)], ["Khác"] * 3)


    def test_converted_score_10_half_up_two_decimals(self):
        self.assertEqual(vact_app._converted_score_10(27, 40), 6.75)
        self.assertEqual(vact_app._converted_score_10(1, 3), 3.33)
        self.assertEqual(vact_app._converted_score_10(2, 3), 6.67)
        self.assertEqual(vact_app._converted_score_10(0, 10), 0.0)
        self.assertEqual(vact_app._converted_score_10(5, 0), 0.0)

    def test_other_exam_submit_uses_score_10(self):
        book_id, toc_id = self._create_book_with_toc()
        qs = [copy.deepcopy(QUESTIONS[0]), copy.deepcopy(QUESTIONS[1]), copy.deepcopy(QUESTIONS[2])]
        qs[0]["section"] = "Toán"
        qs[1]["section"] = "Lý"
        qs[2]["section"] = "Hóa"
        r = self.client.post("/api/admin/exams", headers=self.admin_headers, json={
            "title": "Đề TN thang 10", "duration_minutes": 30, "book_id": book_id, "toc_id": toc_id,
            "subject": "Khác", "questions": qs})
        self.assertEqual(r.status_code, 200, r.text)
        exam_id = r.json()["exam_id"]
        # 2/3 đúng -> thang 10 = 6,67
        r = self.client.post(f"/api/exams/{exam_id}/submit", headers=self.student_headers, json={
            "mode": "countdown", "time_spent_seconds": 60,
            "answers": {"1": "A", "2": "B", "3": "A"}, "attempt_uuid": "other-score10-1"})
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body.get("subject"), "Khác")
        self.assertEqual(body.get("converted_score_10"), 6.67)
        # Danh sách đề (thẻ trong sách) cũng có best_score_10
        lst = self.client.get("/api/exams", headers=self.student_headers).json()["exams"]
        row = next(e for e in lst if e["id"] == exam_id)
        self.assertEqual(row.get("best_score_10"), 6.67)
        self.assertEqual(row.get("last_score_10"), 6.67)
        # Lịch sử làm bài cũng có converted_score_10 + subject
        hist = self.client.get("/api/submissions", headers=self.student_headers).json()["submissions"]
        hrow = next(s for s in hist if s["exam_id"] == exam_id)
        self.assertEqual(hrow.get("converted_score_10"), 6.67)
        self.assertEqual(hrow.get("subject"), "Khác")

    def test_normal_exam_submit_has_no_score_10(self):
        d = self._submit({"1": "A", "2": "A", "3": "A"}, "normal-score10-1")
        self.assertIsNone(d.get("converted_score_10"))
        self.assertEqual(d.get("converted_score_300"), 300)


if __name__ == "__main__":
    unittest.main()
