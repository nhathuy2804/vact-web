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
        if not vact_app.engine.url.database or Path(vact_app.engine.url.database).parent != Path(_TMP_DIR.name):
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

    def test_coop_full_room_on_ranked_exam_counts_dashboard_and_leaderboard(self):
        with vact_app.SessionLocal() as db:
            ex = db.query(vact_app.Exam).filter_by(id=self.exam.id).one()
            ex.counts_for_ranking = True
            db.commit()
        create_r = self.client.post(
            "/api/coop/rooms", headers=self.student_headers,
            json={"exam_id": self.exam.id, "max_members": 4},
        )
        self.assertEqual(create_r.status_code, 200, create_r.text)
        room_id = create_r.json()["room_id"]
        code = create_r.json()["code"]
        self.assertEqual(
            self.client.post("/api/coop/rooms/join", headers=self.peer_headers, json={"code": code}).status_code, 200,
        )
        self.assertEqual(
            self.client.post(f"/api/coop/rooms/{room_id}/start", headers=self.student_headers).status_code, 200,
        )
        for num, ans in ((1, "A"), (61, "B")):
            self.assertEqual(
                self.client.post(
                    f"/api/coop/rooms/{room_id}/answers", headers=self.student_headers,
                    json={"question_number": num, "answer": ans},
                ).status_code,
                200,
            )
        finish_r = self.client.post(f"/api/coop/rooms/{room_id}/finish", headers=self.student_headers)
        self.assertEqual(finish_r.status_code, 200, finish_r.text)
        self.assertEqual(finish_r.json()["members_graded"], 2)

        with vact_app.SessionLocal() as db:
            subs = db.query(vact_app.Submission).all()
            self.assertEqual(len(subs), 2)
            for sub in subs:
                self.assertEqual((sub.scope_name or "full"), "full")
                self.assertEqual(json.loads(sub.scope_question_numbers_json or "[]"), [1, 61])

        dash = self.client.get("/api/dashboard", headers=self.student_headers).json()
        self.assertEqual(dash["personal"]["attempt_count"], 1)
        self.assertEqual(dash["personal"]["average_score_1200"], 1200)
        names = [row["display_name"] for row in dash["leaderboard"]]
        self.assertIn(self.student.full_name, names)

    def test_coop_end_without_submit_saves_drafts_and_submit_clears_solo_draft(self):
        with vact_app.SessionLocal() as db:
            db.query(vact_app.ExamDraft).delete()
            db.commit()

        # Room 1: host ends WITHOUT submitting -> per-member drafts, no grading.
        create_r = self.client.post(
            "/api/coop/rooms",
            headers=self.student_headers,
            json={"exam_id": self.exam.id, "max_members": 4, "timer_mode": "countdown", "duration_minutes": 60},
        )
        self.assertEqual(create_r.status_code, 200)
        room1 = create_r.json()["room_id"]
        code1 = create_r.json()["code"]
        self.assertEqual(self.client.post("/api/coop/rooms/join", headers=self.peer_headers, json={"code": code1}).status_code, 200)
        self.assertEqual(self.client.post(f"/api/coop/rooms/{room1}/start", headers=self.student_headers).status_code, 200)
        self.assertEqual(
            self.client.post(f"/api/coop/rooms/{room1}/answers", headers=self.student_headers, json={"question_number": 1, "answer": "A"}).status_code,
            200,
        )
        # Only the host may end the room.
        self.assertEqual(self.client.post(f"/api/coop/rooms/{room1}/finish-draft", headers=self.peer_headers).status_code, 403)
        draft_r = self.client.post(f"/api/coop/rooms/{room1}/finish-draft", headers=self.student_headers)
        self.assertEqual(draft_r.status_code, 200)
        self.assertEqual(draft_r.json()["outcome"], "drafted")
        self.assertEqual(draft_r.json()["drafts_saved"], 2)

        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Submission).count(), 0)
            for uid in (self.student.id, self.peer.id):
                row = db.query(vact_app.ExamDraft).filter_by(user_id=uid, exam_id=self.exam.id, scope_name="full").one()
                self.assertEqual(json.loads(row.answers_json), {"1": "A"})
                self.assertEqual(row.answered_count, 1)
                self.assertEqual(row.mode, "countdown")
                self.assertGreater(row.timer_seconds, 0)
                self.assertLessEqual(row.timer_seconds, 3600)

        state_r = self.client.get(f"/api/coop/rooms/{room1}/state", headers=self.student_headers)
        self.assertEqual(state_r.json()["room"]["status"], "finished")
        self.assertEqual(state_r.json()["room"]["outcome"], "drafted")
        # A drafted room cannot be submitted afterwards, and cannot be drafted twice.
        self.assertEqual(self.client.post(f"/api/coop/rooms/{room1}/finish-draft", headers=self.student_headers).status_code, 409)
        self.client.post(f"/api/coop/rooms/{room1}/finish", headers=self.student_headers)
        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Submission).count(), 0)

        # Room 2: room submit grades everyone and clears their matching solo draft.
        put_r = self.client.put(
            f"/api/exams/{self.exam.id}/draft",
            headers=self.student_headers,
            json={"scope_name": "full", "mode": "countup", "timer_seconds": 30, "answers": {"61": "B"}},
        )
        self.assertEqual(put_r.status_code, 200)
        create2 = self.client.post(
            "/api/coop/rooms",
            headers=self.peer_headers,
            json={"exam_id": self.exam.id, "max_members": 4},
        )
        room2 = create2.json()["room_id"]
        code2 = create2.json()["code"]
        self.assertEqual(self.client.post("/api/coop/rooms/join", headers=self.student_headers, json={"code": code2}).status_code, 200)
        self.assertEqual(self.client.post(f"/api/coop/rooms/{room2}/start", headers=self.peer_headers).status_code, 200)
        self.assertEqual(self.client.post(f"/api/coop/rooms/{room2}/finish", headers=self.peer_headers).status_code, 200)
        with vact_app.SessionLocal() as db:
            self.assertEqual(db.query(vact_app.Submission).count(), 2)
            self.assertIsNone(
                db.query(vact_app.ExamDraft).filter_by(user_id=self.student.id, exam_id=self.exam.id, scope_name="full").first()
            )
            room2_row = db.query(vact_app.CoopRoom).filter_by(id=room2).one()
            self.assertEqual(room2_row.outcome, "submitted")

        html = (Path(__file__).resolve().parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("finish-draft", html)
        self.assertIn("coopEndModalOpen", html)
        self.assertIn("outcome", html)

    def test_feedback_reply_unread_badge_flow(self):
        fb_r = self.client.post(
            "/api/feedback",
            headers=self.student_headers,
            json={"rating": 4, "category": "general", "content": "Xin hỏi cách xem điểm."},
        )
        self.assertEqual(fb_r.status_code, 200)
        fid = fb_r.json()["feedback"]["id"]

        before = self.client.get("/api/feedback/my", headers=self.student_headers).json()
        self.assertGreaterEqual(before["unread_response_count"], 0)
        base_unread = before["unread_response_count"]

        # Admin replies: status auto-advances pending -> reviewed, response becomes unread for student.
        patch_r = self.client.patch(
            f"/api/admin/feedbacks/{fid}",
            headers=self.admin_headers,
            json={"status": "pending", "admin_response": "Đã ghi nhận, cảm ơn bạn."},
        )
        self.assertEqual(patch_r.status_code, 200)
        mine = self.client.get("/api/feedback/my", headers=self.student_headers).json()
        self.assertEqual(mine["unread_response_count"], base_unread + 1)
        item = next(f for f in mine["feedbacks"] if f["id"] == fid)
        self.assertEqual(item["status"], "reviewed")
        self.assertEqual(item["admin_response"], "Đã ghi nhận, cảm ơn bạn.")
        self.assertIsNotNone(item["responded_at"])
        self.assertIsNone(item["student_seen_at"])

        seen_r = self.client.post("/api/feedback/my/mark-seen", headers=self.student_headers)
        self.assertEqual(seen_r.status_code, 200)
        after = self.client.get("/api/feedback/my", headers=self.student_headers).json()
        self.assertEqual(after["unread_response_count"], 0)
        item2 = next(f for f in after["feedbacks"] if f["id"] == fid)
        self.assertIsNotNone(item2["student_seen_at"])

        html = (Path(__file__).resolve().parent / "templates" / "index.html").read_text(encoding="utf-8")
        self.assertIn("myFeedbackUnreadCount", html)
        self.assertIn("mark-seen", html)

    def test_admin_feedback_status_counts_split_and_ui_markers(self):
        # Runs first alphabetically: fresh DB, so exact counts are safe.
        ids = []
        for i in range(4):
            r = self.client.post(
                "/api/feedback",
                headers=self.student_headers,
                json={"rating": 4, "category": "general", "content": f"Góp ý tách đếm {i}"},
            )
            self.assertEqual(r.status_code, 200)
            ids.append(r.json()["feedback"]["id"])
        for fid, status in zip(ids[1:], ["reviewed", "resolved", "dismissed"]):
            pr = self.client.patch(
                f"/api/admin/feedbacks/{fid}",
                headers=self.admin_headers,
                json={"status": status},
            )
            self.assertEqual(pr.status_code, 200)

        admin_fb = self.client.get("/api/admin/feedbacks", headers=self.admin_headers)
        self.assertEqual(admin_fb.status_code, 200)
        data = admin_fb.json()
        expected = {"pending": 1, "reviewed": 1, "resolved": 1, "dismissed": 1}
        self.assertEqual(data["summary"]["status_counts"], expected)
        self.assertEqual(data["status_counts"], expected)
        # pending_count kept for the sidebar badge.
        self.assertEqual(data["summary"]["pending_count"], 1)
        self.assertEqual(data["pending_count"], 1)

        html = (Path(__file__).resolve().parent / "templates" / "index.html").read_text(encoding="utf-8")
        # Admin KPI: separate counter per status.
        # Reply box must send the typed draft, not the stale stored response.
        self.assertIn("admin_response: fb._replyDraft", html)
        self.assertIn("status_counts?.pending", html)
        self.assertIn("status_counts?.reviewed", html)
        self.assertIn("status_counts?.resolved", html)
        self.assertIn("status_counts?.dismissed", html)
        # Practice-book exam cards reuse the library completion tags ("Chưa làm" appears twice).
        self.assertGreaterEqual(html.count("Chưa làm"), 2)
        # Section practice: source/tag filter.
        self.assertIn('id="practice-source-filter"', html)
        self.assertIn("filteredPracticeExams()", html)
        # Tutor FAB: translucent + bottom scroll room in the content column only;
        # sidebar is fixed so it never drifts with the extra scroll room.
        self.assertIn("vact-tutor-fab", html)
        self.assertIn("scroll-padding-bottom", html)
        # Blank scroll room sits between content and footer (footer flush at the
        # page bottom). Tutor FAB rests at the bottom-right corner as before and
        # rises by the footer's visible height as it scrolls in, never covering it.
        self.assertNotIn("#main-view-container { padding-bottom:", html)
        self.assertIn('aria-hidden="true" class="h-20 shrink-0"', html)
        self.assertIn('id="site-footer"', html)
        self.assertIn('id="tutor-fab-wrap"', html)
        self.assertIn("bottom: calc(1.25rem + env(safe-area-inset-bottom, 0px))", html)
        self.assertIn("translateY(-' + visible + 'px)", html)
        self.assertNotIn("bottom: calc(4rem + env(safe-area-inset-bottom, 0px))", html)
        self.assertIn("md:ml-[264px]", html)
        self.assertNotIn("md:sticky", html)
        # GitHub repo links: topbar, gate page, sidebar footer, login page, page footer.
        self.assertGreaterEqual(html.count("https://github.com/nhathuy2804/vact-web"), 5)
        # Full/section sub-tab active state is no longer near-black lacquer.
        self.assertIn("bg-[#C83228] text-[#FBF9F5] border-[#C83228]", html)
        # Browser-back navigation: leveled paths, guards, drawer integration.
        self.assertIn("pushNavPath", html)
        self.assertIn("replaceNavPath", html)
        self.assertIn("setLibrarySubTab", html)
        self.assertIn("toggleSidebar", html)
        self.assertIn("handlePopState", html)
        self.assertIn("seedHistoryParents", html)
        self.assertIn("/training/book/", html)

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

        # Raw migration DDL must stay PostgreSQL-compatible (Render), not just SQLite:
        # TIMESTAMP exists in both dialects, DATETIME does not exist in PostgreSQL.
        app_source = (app_path.parent / "db.py").read_text(encoding="utf-8")
        self.assertIn("ADD COLUMN responded_at TIMESTAMP NULL", app_source)
        self.assertIn("ADD COLUMN student_seen_at TIMESTAMP NULL", app_source)
        self.assertNotIn("ADD COLUMN responded_at DATETIME", app_source)
        self.assertNotIn("ADD COLUMN student_seen_at DATETIME", app_source)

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
