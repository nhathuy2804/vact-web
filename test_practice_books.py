import base64
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_practice_books.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-practice-books-tests"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402

PNG_DATA_URI = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nfake-cover").decode()


def _make_question(num: int, section: str = "Toán học") -> dict:
    return {
        "number": num,
        "section": section,
        "passage": "",
        "stem": f"Câu {num} mẫu?",
        "options": {"A": "Phương án A", "B": "Phương án B", "C": "Phương án C", "D": "Phương án D"},
        "correct_answer": "A",
        "explanation": "Giải thích.",
    }


class PracticeBooksTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            cls.admin = vact_app.User(
                username="book_admin",
                full_name="Book Admin",
                password_hash=vact_app.hash_password("adminpass123"),
                role="admin",
            )
            cls.student = vact_app.User(
                username="book_student",
                full_name="Book Student",
                password_hash=vact_app.hash_password("studpass123"),
                role="user",
            )
            db.add_all([cls.admin, cls.student])
            db.commit()
            db.refresh(cls.admin)
            db.refresh(cls.student)
            cls.admin_headers = {
                "x-gate-password": "testgate123",
                "Authorization": f"Bearer {vact_app.create_user_token(cls.admin)}",
            }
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
            db.query(vact_app.Submission).delete()
            db.query(vact_app.Mistake).delete()
            db.query(vact_app.Exam).delete()
            db.query(vact_app.PracticeTocEntry).delete()
            db.query(vact_app.PracticeBook).delete()
            db.query(vact_app.ExamSource).delete()
            db.commit()

    def _create_book(self, name="Sách Toán luyện tập"):
        r = self.client.post(
            "/api/admin/practice-books",
            headers=self.admin_headers,
            json={"name": name, "description": "Mô tả sách", "cover_image": PNG_DATA_URI},
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["book"]

    def _create_toc(self, book_id, title, parent_id=None):
        payload = {"title": title}
        if parent_id is not None:
            payload["parent_id"] = parent_id
        r = self.client.post(
            f"/api/admin/practice-books/{book_id}/toc",
            headers=self.admin_headers,
            json=payload,
        )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["entry"]

    def test_book_requires_name_and_valid_cover_and_admin_role(self):
        r = self.client.post("/api/admin/practice-books", headers=self.admin_headers, json={"name": "  "})
        self.assertEqual(r.status_code, 400, r.text)
        r = self.client.post(
            "/api/admin/practice-books",
            headers=self.admin_headers,
            json={"name": "Sách lỗi", "cover_image": "data:image/gif;base64,AAAA"},
        )
        self.assertEqual(r.status_code, 400, r.text)
        r = self.client.post(
            "/api/admin/practice-books",
            headers=self.student_headers,
            json={"name": "Sách của học sinh"},
        )
        self.assertEqual(r.status_code, 403, r.text)

    def test_toc_three_levels_labels_and_depth_limit(self):
        book = self._create_book()
        ch1 = self._create_toc(book["id"], "Chương một")
        ch2 = self._create_toc(book["id"], "Chương hai")
        sec1 = self._create_toc(book["id"], "Mục 1.1", parent_id=ch1["id"])
        sub_a = self._create_toc(book["id"], "Mục nhỏ a", parent_id=sec1["id"])
        sub_b = self._create_toc(book["id"], "Mục nhỏ b", parent_id=sec1["id"])
        self.assertEqual((ch1["level"], ch1["label"]), (1, "I"))
        self.assertEqual((ch2["label"]), "II")
        self.assertEqual((sec1["level"], sec1["label"], sec1["full_label"]), (2, "1", "I.1"))
        self.assertEqual((sub_a["level"], sub_a["label"]), (3, "a"))
        self.assertEqual(sub_b["full_label"], "I.1.b")

        too_deep = self.client.post(
            f"/api/admin/practice-books/{book['id']}/toc",
            headers=self.admin_headers,
            json={"title": "Cấp 4", "parent_id": sub_a["id"]},
        )
        self.assertEqual(too_deep.status_code, 400, too_deep.text)

    def test_save_practice_exam_requires_book_toc_and_defaults_unticked(self):
        book = self._create_book()
        other = self._create_book("Sách khác")
        toc = self._create_toc(book["id"], "Chương 1")
        other_toc = self._create_toc(other["id"], "Chương khác")
        questions = [_make_question(1), _make_question(2)]

        # Thiếu mục lục -> lỗi
        r = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={"title": "Đề thiếu mục lục", "duration_minutes": 30, "book_id": book["id"], "questions": questions},
        )
        self.assertEqual(r.status_code, 400, r.text)

        # Mục lục thuộc sách khác -> lỗi
        r = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={
                "title": "Đề sai sách",
                "duration_minutes": 30,
                "book_id": book["id"],
                "toc_id": other_toc["id"],
                "questions": questions,
            },
        )
        self.assertEqual(r.status_code, 400, r.text)

        # Hợp lệ, không truyền counts_for_ranking -> không tick BXH
        r = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={
                "title": "Đề luyện riêng trong sách",
                "duration_minutes": 30,
                "book_id": book["id"],
                "toc_id": toc["id"],
                "questions": questions,
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertFalse(r.json()["counts_for_ranking"])
        self.assertEqual(r.json()["book_id"], book["id"])
        self.assertEqual(r.json()["toc_id"], toc["id"])

        listed = self.client.get("/api/exams", headers=self.admin_headers).json()["exams"]
        mine = next(e for e in listed if e["title"] == "Đề luyện riêng trong sách")
        self.assertEqual(mine["book_id"], book["id"])
        self.assertEqual(mine["toc_id"], toc["id"])

        books = self.client.get("/api/practice-books", headers=self.student_headers).json()["books"]
        mine_book = next(b for b in books if b["id"] == book["id"])
        self.assertEqual(mine_book["exam_count"], 1)
        self.assertEqual(mine_book["toc"][0]["exam_count"], 1)
        self.assertEqual(mine_book["cover_image"], PNG_DATA_URI)

    def test_save_standard_exam_defaults_ticked_without_structure_detection(self):
        # Đề ngắn không chuẩn, tab chuẩn mặc định tick và admin tự quyết (không bị ép untick)
        r = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={"title": "Đề ngắn tab chuẩn", "duration_minutes": 30, "questions": [_make_question(1)]},
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertTrue(r.json()["counts_for_ranking"])
        self.assertIsNone(r.json()["book_id"])

    def test_practice_exam_gets_default_luyen_tap_source_label_for_coop(self):
        book = self._create_book()
        toc = self._create_toc(book["id"], "Chương 1")
        r = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={
                "title": "Đề luyện riêng gắn nhãn",
                "duration_minutes": 30,
                "book_id": book["id"],
                "toc_id": toc["id"],
                "questions": [_make_question(1)],
            },
        )
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json().get("source_name"), "Đề luyện tập")

        exam = next(
            e for e in self.client.get("/api/exams", headers=self.admin_headers).json()["exams"]
            if e["title"] == "Đề luyện riêng gắn nhãn"
        )
        self.assertEqual(exam["source_name"], "Đề luyện tập")
        self.assertIsNotNone(exam["source_id"])

        # Coop lọc theo nhãn nguồn: nhãn "Đề luyện tập" phải tìm thấy đúng đề này.
        sources = self.client.get("/api/exam-sources", headers=self.admin_headers).json()["sources"]
        label = next(s for s in sources if s["name"] == "Đề luyện tập")
        self.assertEqual(label["exam_count"], 1)
        self.assertEqual(exam["source_id"], label["id"])

        # Đề chuẩn không bị gắn nhãn mặc định.
        r2 = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={"title": "Đề chuẩn không nhãn", "duration_minutes": 30, "questions": [_make_question(1)]},
        )
        self.assertEqual(r2.status_code, 200, r2.text)
        standard = next(
            e for e in self.client.get("/api/exams", headers=self.admin_headers).json()["exams"]
            if e["title"] == "Đề chuẩn không nhãn"
        )
        self.assertIsNone(standard["source_id"])

    def test_backfill_labels_existing_practice_exams_without_source(self):
        book = self._create_book()
        toc = self._create_toc(book["id"], "Chương 1")
        with vact_app.SessionLocal() as db:
            db.add(
                vact_app.Exam(
                    title="Đề riêng cũ chưa có nhãn",
                    duration_minutes=30,
                    total_questions=1,
                    questions_json="[]",
                    book_id=book["id"],
                    toc_id=toc["id"],
                    source_id=None,
                )
            )
            db.add(
                vact_app.Exam(
                    title="Đề chuẩn cũ",
                    duration_minutes=30,
                    total_questions=1,
                    questions_json="[]",
                    book_id=None,
                    source_id=None,
                )
            )
            db.commit()
        vact_app.migrate_schema()
        with vact_app.SessionLocal() as db:
            practice = db.query(vact_app.Exam).filter_by(title="Đề riêng cũ chưa có nhãn").one()
            self.assertIsNotNone(practice.source_id)
            self.assertEqual(db.query(vact_app.ExamSource).filter_by(id=practice.source_id).one().name, "Đề luyện tập")
            standard = db.query(vact_app.Exam).filter_by(title="Đề chuẩn cũ").one()
            self.assertIsNone(standard.source_id)
        # Chạy lại migration không tạo trùng thẻ nguồn.
        vact_app.migrate_schema()
        with vact_app.SessionLocal() as db:
            self.assertEqual(
                db.query(vact_app.ExamSource).filter_by(normalized_name="đề luyện tập").count(), 1
            )

    def test_toc_parent_filter_uses_equality_not_is_for_postgres(self):
        # Postgres rejects "parent_id IS $1::INTEGER" (SQLite tests could not catch it).
        # The max-position query must compare with == (None still becomes IS NULL).
        source = Path("app.py").read_text(encoding="utf-8")
        self.assertNotIn(".is_(req.parent_id)", source)
        self.assertIn("PracticeTocEntry.parent_id == req.parent_id", source)

    def test_frontend_template_has_library_subtabs_training_and_import_kinds(self):
        html = Path("templates/index.html").read_text(encoding="utf-8")
        for needle in [
            "Luyện full đề",
            "Luyện từng phần",
            "Luyện tập",
            "Nhập đề chuẩn",
            "Nhập đề luyện riêng",
            "Tạo sách mới",
            "Tạo mục lục",
            "Ảnh bìa sách",
        ]:
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
