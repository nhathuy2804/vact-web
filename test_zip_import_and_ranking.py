import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

_TMP_DIR = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = f"sqlite:///{Path(_TMP_DIR.name) / 'test_zip_ranking.db'}"
os.environ["SITE_PASSWORD"] = "testgate123"
os.environ["SECRET_KEY"] = "test-secret-key-for-zip-import-and-ranking-tests"

sys.path.insert(0, str(Path(__file__).resolve().parent))

from fastapi.testclient import TestClient  # noqa: E402
import app as vact_app  # noqa: E402


def _make_zip_bytes(manifest: dict, questions: list, extra_entries: dict | None = None) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
        zf.writestr("questions.json", json.dumps({"questions": questions}, ensure_ascii=False))
        for name, data in (extra_entries or {}).items():
            zf.writestr(name, data)
    return buf.getvalue()


def _make_question(num: int, section: str, stem: str = "Câu hỏi mẫu", answer: str = "A") -> dict:
    return {
        "number": num,
        "section": section,
        "passage": "",
        "stem": stem,
        "options": {"A": "Phương án A", "B": "Phương án B", "C": "Phương án C", "D": "Phương án D"},
        "correct_answer": answer,
        "explanation": "Giải thích chi tiết.",
    }


def _make_standard_120() -> list:
    qs = []
    for n in range(1, 31):
        qs.append(_make_question(n, "Tiếng Việt"))
    for n in range(31, 61):
        qs.append(_make_question(n, "Tiếng Anh"))
    for n in range(61, 91):
        qs.append(_make_question(n, "Toán học", stem=f"Cho $x = {n}$, tính $x + 1$."))
    for n in range(91, 121):
        qs.append(_make_question(n, "Tư duy khoa học"))
    return qs


class ZipImportAndRankingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(vact_app.app)
        with vact_app.SessionLocal() as db:
            cls.admin = vact_app.User(
                username="zip_admin",
                full_name="Zip Admin",
                password_hash=vact_app.hash_password("adminpass123"),
                role="admin",
            )
            cls.student = vact_app.User(
                username="zip_student",
                full_name="Zip Student",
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
            db.commit()

    def test_import_standalone_134_math_zip_and_false_positive_prose(self):
        questions = [
            _make_question(
                n,
                "Toán học",
                stem=f"Ngày 15/03/2026 trên tờ giấy A4, nước đá tan chảy (Bước 1 → Bước 2). Giá trị $x={n}$?",
            )
            for n in range(1, 135)
        ]
        questions[0]["options"]["B"] = "Không tìm được lời giải thích phù hợp"
        zip_bytes = _make_zip_bytes(
            {
                "format": "vact-exam-package",
                "version": 1,
                "title": "Chuyên đề Toán học 134 câu",
                "duration_minutes": 180,
                "total_questions": 134,
            },
            questions,
            extra_entries={"__MACOSX/._manifest.json": b"junk", ".DS_Store": b"junk"},
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bytes,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        pdata = prev.json()
        self.assertFalse(pdata["requires_confirmation"])
        self.assertFalse(pdata["exam"]["counts_for_ranking"])
        self.assertEqual(len(pdata["exam"]["questions"]), 134)

        save_r = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={
                "title": pdata["exam"]["title"],
                "description": pdata["exam"]["description"],
                "duration_minutes": pdata["exam"]["duration_minutes"],
                "counts_for_ranking": pdata["exam"]["counts_for_ranking"],
                "questions": pdata["exam"]["questions"],
            },
        )
        self.assertEqual(save_r.status_code, 200, save_r.text)
        exam_id = save_r.json()["exam_id"]
        self.assertFalse(save_r.json()["counts_for_ranking"])

        # Submit 67 correct answers out of 134 -> 670/1340 pts, converted_score_300 == 150
        answers = {str(n): "A" for n in range(1, 68)}
        sub_r = self.client.post(
            f"/api/exams/{exam_id}/submit",
            headers=self.student_headers,
            json={"mode": "countup", "time_spent_seconds": 600, "answers": answers},
        )
        self.assertEqual(sub_r.status_code, 200, sub_r.text)
        sdata = sub_r.json()
        self.assertEqual(sdata["total_score"], 670)
        self.assertEqual(sdata["max_score"], 1340)
        self.assertEqual(sdata["converted_score_300"], 150)
        self.assertFalse(sdata["counts_for_ranking"])

        # Dashboard: section radar counts Toán học 67/134 (50%), but leaderboard & avg_1200 exclude it!
        dash_r = self.client.get("/api/dashboard", headers=self.student_headers)
        self.assertEqual(dash_r.status_code, 200)
        ddata = dash_r.json()
        self.assertEqual(ddata["personal"]["attempt_count"], 0)
        self.assertEqual(ddata["personal"]["non_ranked_attempts"], 1)
        self.assertEqual(ddata["personal"]["average_score_1200"], 0)
        self.assertIsNone(ddata["personal"]["rank"])
        self.assertEqual(ddata["leaderboard"], [])
        toan = next(s for s in ddata["personal"]["sections"] if s["section"] == "Toán học")
        self.assertEqual(toan["correct"], 67)
        self.assertEqual(toan["total"], 134)
        self.assertEqual(toan["percent"], 50.0)

    def test_preview_warns_for_confirmation_on_issues_and_ranking_flags(self):
        # Disordered numbers + missing answer on Q2 -> preview succeeds with confirmation_warnings
        q_bad = [
            _make_question(5, "Tiếng Anh", stem="Q5"),
            _make_question(2, "Tiếng Anh", stem="Q2", answer=""),
        ]
        zip_bad = _make_zip_bytes(
            {"format": "vact-exam-package", "version": 1, "title": "Đề lẻ lỗi nhẹ", "total_questions": 2},
            q_bad,
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bad,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        pdata = prev.json()
        self.assertTrue(pdata["requires_confirmation"])
        self.assertTrue(any("tăng dần" in w for w in pdata["confirmation_warnings"]))
        self.assertTrue(any("Câu 2" in w for w in pdata["confirmation_warnings"]))

        # Standard 120-question 4-section exam auto-enables counts_for_ranking and enters leaderboard
        qs_120 = _make_standard_120()
        zip_120 = _make_zip_bytes(
            {"format": "vact-exam-package", "version": 1, "title": "Đề chuẩn 120 câu", "total_questions": 120},
            qs_120,
        )
        prev_120 = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_120,
        )
        self.assertEqual(prev_120.status_code, 200, prev_120.text)
        self.assertTrue(prev_120.json()["exam"]["counts_for_ranking"])

        save_120 = self.client.post(
            "/api/admin/exams",
            headers=self.admin_headers,
            json={
                "title": "Đề chuẩn 120 câu",
                "duration_minutes": 150,
                "questions": prev_120.json()["exam"]["questions"],
            },
        )
        self.assertEqual(save_120.status_code, 200, save_120.text)
        self.assertTrue(save_120.json()["counts_for_ranking"])
        exam_120_id = save_120.json()["exam_id"]

        # Manifest override counts_for_ranking = false on a 120-question exam is honored
        zip_120_unranked = _make_zip_bytes(
            {
                "format": "vact-exam-package",
                "version": 1,
                "title": "Đề 120 câu không xếp hạng",
                "total_questions": 120,
                "counts_for_ranking": False,
            },
            qs_120,
        )
        prev_unranked = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_120_unranked,
        )
        self.assertEqual(prev_unranked.status_code, 200)
        self.assertFalse(prev_unranked.json()["exam"]["counts_for_ranking"])

        # Submit full 120 ranked exam (90/120 correct = 900/1200 = 75%)
        ans_120 = {str(n): ("A" if n <= 90 else "B") for n in range(1, 121)}
        self.client.post(
            f"/api/exams/{exam_120_id}/submit",
            headers=self.student_headers,
            json={"mode": "countdown", "time_spent_seconds": 1200, "answers": ans_120},
        )
        dash = self.client.get("/api/dashboard", headers=self.student_headers).json()
        self.assertEqual(dash["personal"]["attempt_count"], 1)
        self.assertEqual(dash["personal"]["average_score_1200"], 900)
        self.assertEqual(dash["personal"]["rank"], 1)
        self.assertEqual(len(dash["leaderboard"]), 1)

    def test_standard_definition_requires_30_per_section(self):
        # 120 questions but skewed distribution is NOT a standard exam.
        skewed = (
            [_make_question(n, "Toán học") for n in range(1, 118)]
            + [
                _make_question(118, "Tiếng Việt"),
                _make_question(119, "Tiếng Anh"),
                _make_question(120, "Tư duy khoa học"),
            ]
        )
        self.assertFalse(vact_app.is_standard_vact_exam(skewed))
        self.assertTrue(vact_app.is_standard_vact_exam(_make_standard_120()))

        zip_bytes = _make_zip_bytes(
            {"format": "vact-exam-package", "version": 1, "title": "Đề 120 lệch phân môn", "total_questions": 120},
            skewed,
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bytes,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        self.assertFalse(prev.json()["exam"]["counts_for_ranking"])

    def test_skewed_manifest_true_is_preserved_with_warning(self):
        # Đã bỏ cơ chế tự nhận diện chuẩn/riêng: preview giữ khai báo manifest=true,
        # chỉ cảnh báo đề không chuẩn để admin quyết định ở tab nhập chuẩn.
        skewed = (
            [_make_question(n, "Toán học") for n in range(1, 118)]
            + [
                _make_question(118, "Tiếng Việt"),
                _make_question(119, "Tiếng Anh"),
                _make_question(120, "Tư duy khoa học"),
            ]
        )
        zip_bytes = _make_zip_bytes(
            {
                "format": "vact-exam-package",
                "version": 1,
                "title": "Đề 120 lệch khai BXH",
                "total_questions": 120,
                "counts_for_ranking": True,
            },
            skewed,
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bytes,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        pdata = prev.json()
        self.assertTrue(pdata["exam"]["counts_for_ranking"])
        all_warnings = " ".join(pdata["warnings"] + pdata["confirmation_warnings"])
        self.assertIn("không chuẩn", all_warnings)

    def test_converted_score_300_half_up_rounding(self):
        self.assertEqual(vact_app._converted_score_300(67, 134), 150)
        self.assertEqual(vact_app._converted_score_300(67, 200), 101)  # 100.5 -> half-up 101
        self.assertEqual(vact_app._converted_score_300(45, 134), 101)  # 100.74 -> 101
        self.assertEqual(vact_app._converted_score_300(0, 134), 0)
        self.assertEqual(vact_app._converted_score_300(10, 0), 0)

    def test_preview_honors_package_declared_needs_review_flags(self):
        # Structurally clean questions whose package declares review flags must
        # stay flagged in preview so the NEEDS_REVIEW filter can find them.
        q_declared = _make_question(1, "Tiếng Việt")
        q_declared["needs_review"] = True
        q_declared["quality_note"] = "Công thức trên ảnh gốc chưa đọc chắc"
        q_expl = _make_question(2, "Tiếng Việt")
        q_expl["explanation_needs_review"] = True
        q_clean = _make_question(3, "Tiếng Việt")
        q_note_only = _make_question(4, "Tiếng Việt")
        q_note_only["quality_note"] = "Ghi chú định dạng thông thường"
        zip_bytes = _make_zip_bytes(
            {"format": "vact-exam-package", "version": 1, "title": "Đề khai cờ rà soát", "total_questions": 4},
            [q_declared, q_expl, q_clean, q_note_only],
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bytes,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        pdata = prev.json()
        by_number = {q["number"]: q for q in pdata["exam"]["questions"]}
        self.assertTrue(by_number[1]["needs_review"])
        self.assertTrue(any("needs_review" in i or "Công thức" in i for i in by_number[1]["quality_issues"]))
        self.assertTrue(by_number[2]["needs_review"])
        self.assertFalse(by_number[3]["needs_review"])
        self.assertFalse(by_number[4]["needs_review"])  # quality_note alone is not a review flag
        self.assertTrue(any("Câu 1" in w and "Câu 2" in w for w in pdata["confirmation_warnings"]))

    def test_plugin_validator_accepts_standalone_section_zip(self):
        validator = Path(
            os.environ.get(
                "VACT_PLUGIN_VALIDATOR",
                r"C:\Users\HuyNhat\Documents\V-ACT\web\vact-web-kết nối github\vact-exam-package-builder-chinh-thuc\vact-exam-package-builder\skills\vact-exam-package\scripts\validate_vact_package.py",
            )
        )
        if not validator.is_file():
            self.skipTest(f"plugin validator not found at {validator} (set VACT_PLUGIN_VALIDATOR)")
        questions = [
            _make_question(
                n,
                "Toán học",
                stem=f"Ngày 15/03/2026 trên tờ giấy A4, nước đá tan chảy. Tính $x={n}$.",
            )
            for n in range(1, 31)
        ]
        zip_bytes = _make_zip_bytes(
            {
                "format": "vact-exam-package",
                "version": 1,
                "title": "Toán 30 câu",
                "total_questions": 30,
                "counts_for_ranking": False,
            },
            questions,
        )
        tmp_zip = Path(_TMP_DIR.name) / "math_30.zip"
        tmp_zip.write_bytes(zip_bytes)

        ok_proc = subprocess.run(
            [sys.executable, str(validator), str(tmp_zip)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(ok_proc.returncode, 0, ok_proc.stdout + ok_proc.stderr)

        full_proc = subprocess.run(
            [sys.executable, str(validator), str(tmp_zip), "--require-full"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(full_proc.returncode, 0)


    def test_preview_other_subject_forces_ranking_off(self):
        zip_bytes = _make_zip_bytes(
            {
                "format": "vact-exam-package",
                "version": 1,
                "title": "Đề Toán TN nhập ZIP",
                "total_questions": 2,
                "subject": "Khác",
                "counts_for_ranking": True,
            },
            [_make_question(1, "Toán học"), _make_question(2, "Toán học")],
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bytes,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        pdata = prev.json()
        self.assertEqual(pdata["exam"]["subject"], "Khác")
        self.assertFalse(pdata["exam"]["counts_for_ranking"])
        self.assertTrue(pdata["requires_confirmation"])
        self.assertIn("Khác", " ".join(pdata["warnings"] + pdata["confirmation_warnings"]))

    def test_plugin_validator_other_subject_rules(self):
        candidates = [
            Path(os.environ.get("VACT_PLUGIN_VALIDATOR", "")),
            Path(r"C:\Users\HuyNhat\Documents\V-ACT\web\vact-web-kết nối github\vact-exam-package-builder-chinh-thuc\vact-exam-package-builder\skills\vact-exam-package\scripts\validate_vact_package.py"),
        ]
        validator = next((p for p in candidates if str(p) and p.is_file()), None)
        if validator is None:
            self.skipTest("plugin validator not found (set VACT_PLUGIN_VALIDATOR)")
        questions = [_make_question(1, "Tiếng Việt"), _make_question(2, "Tiếng Việt")]

        def run(manifest, name):
            path = Path(_TMP_DIR.name) / name
            path.write_bytes(_make_zip_bytes(manifest, questions))
            return subprocess.run([sys.executable, str(validator), str(path)],
                                  capture_output=True, text=True, encoding="utf-8")

        base = {"format": "vact-exam-package", "version": 1, "title": "Đề TN", "total_questions": 2}
        bad = run({**base, "subject": "Khác", "counts_for_ranking": True}, "other_true.zip")
        self.assertNotEqual(bad.returncode, 0, bad.stdout + bad.stderr)
        good = run({**base, "subject": "Khác", "counts_for_ranking": False}, "other_false.zip")
        self.assertEqual(good.returncode, 0, good.stdout + good.stderr)
        invalid = run({**base, "subject": "Sinh học", "counts_for_ranking": False}, "other_invalid.zip")
        self.assertNotEqual(invalid.returncode, 0, invalid.stdout + invalid.stderr)


    def test_preview_invalid_subject_requires_confirmation(self):
        zip_bytes = _make_zip_bytes(
            {
                "format": "vact-exam-package",
                "version": 1,
                "title": "Đề khai subject sai",
                "total_questions": 2,
                "subject": "Sinh học",
                "counts_for_ranking": False,
            },
            [_make_question(1, "Tiếng Việt"), _make_question(2, "Tiếng Việt")],
        )
        prev = self.client.post(
            "/api/admin/exams/import-package/preview",
            headers={**self.admin_headers, "Content-Type": "application/zip"},
            content=zip_bytes,
        )
        self.assertEqual(prev.status_code, 200, prev.text)
        pdata = prev.json()
        self.assertIsNone(pdata["exam"]["subject"])
        self.assertTrue(pdata["requires_confirmation"])
        self.assertIn("subject", " ".join(pdata["confirmation_warnings"]))


if __name__ == "__main__":
    unittest.main()
