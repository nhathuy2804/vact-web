# Exam Regrade, Draft Exit, Palette Height, Other Subject Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Sửa đề (đáp án/section/xóa câu) chấm lại toàn bộ bài cũ + lỗi sai; lưu nháp rời thẳng về thư viện không hiện overlay tạm dừng; phiếu trả lời desktop cap tổng 75dvh; thêm môn chủ đề "Khác" cho đề (chỉ trong Sách luyện tập, loại hoàn toàn khỏi dashboard/BXH) và đồng bộ vào skill `vact-exam-package`.

**Architecture:** Thêm một hàm chấm lại phía server dùng chung logic với vòng chấm ở submit (`app.py:3369-3438`), gọi sau khi lưu sửa đề thành công. Thêm cột `Exam.subject` (NULL = đề thường như cũ, `"Khác"` = đề ngoài V-ACT) theo mẫu migration `counts_for_ranking`; dashboard bỏ qua submission của đề Khác, BXH đã loại qua `counts_for_ranking` (bị ép false cho đề Khác). Frontend: cờ `examExiting` loại khỏi điều kiện overlay + nút lưu nháp bỏ confirm và chuyển thẳng thư viện; CSS flex-column cap `75dvh` cho card phiếu ở `lg`.

**Tech Stack:** Python/FastAPI/SQLAlchemy (`app.py` đơn file), SQLite/Postgres, Alpine.js + Tailwind trong `templates/index.html`, pytest (test file gốc rễ repo như `test_practice_books.py`).

**Spec:** `docs/superpowers/specs/2026-12-23-exam-regrade-draft-exit-palette-other-subject-design.md`

## Global Constraints

- Xóa toàn bộ đề giữ nguyên hành vi hiện tại (xóa submissions/mistakes/drafts, `app.py:5058-5068`) — không soft-delete.
- Câu bị xóa khỏi đề rời khỏi mẫu số khi chấm lại; đáp án của học viên lấy từ `Submission.answers_json`.
- Đề `"Khác"` bắt buộc có `book_id` (+ `toc_id` hợp lệ như đề luyện riêng hiện tại `app.py:4984-4993`); thiếu sách → HTTP 400. Server ép `counts_for_ranking=False` cho đề Khác bất kể input.
- Bài nộp đề Khác vẫn hiện ở lịch sử/thư viện (best/last score), nhưng không vào bất kỳ con số dashboard nào (kể cả tổng số bài, `non_ranked_attempts`) và không vào BXH.
- Migration cột mới phải idempotent, dữ liệu cũ giữ nguyên: `subject` NULL = đề thường, không đổi hành vi dashboard/BXH/thư viện cho đề cũ.
- Chiều cao phiếu: chỉ desktop (`lg`, ≥1024px) cap tổng `75dvh` bằng `dvh` (Modern Web Guidance: responsive-design/css-layout); mobile/tablet giữ nguyên 38vh hiện tại.
- Không pause-on-tab-hide, không snapshot đáp án lúc nộp — ngoài phạm vi spec.

## Review Focus

- Bài luyện theo từng section (`scope_name` là tên section) và "Luyện chọn lọc" sau khi câu bị đổi section/xóa: tập câu chấm lại phải suy ra ổn định từ `scope_name` hiện tại (xem Task 1), không được tính nhầm sang toàn bộ đề.
- Submission có `answers_json` rỗng (bỏ trống toàn bộ) hoặc JSON hỏng: chấm lại cho 0 điểm, mẫu số đúng, không crash cả lần lưu đề.
- Đổi đề từ thường → Khác (hoặc ngược lại) khi sửa đề: dashboard/BXH áp dụng ngay cho bài cũ; chuyển Khác→thường mà thiếu sách hiện có phải báo 400 chứ không âm thầm mất sách.
- Import package zip khai `subject="Khác"` nhưng thiếu `book_id` trong manifest: phải bị từ chối rõ ràng, không tạo đề Khác mồ côi ngoài thư viện.
- Mạng chậm/offline khi bấm lưu nháp: vẫn rời về thư viện ngay nhờ localStorage ghi đồng bộ trước (đường lưu hiện tại `index.html:6060-6095`), không chờ flush server.

---

### Task 1: Hàm chấm lại submission + mistake khi sửa đề

**Files:**
- Modify: `app.py` — thêm helper cạnh logic chấm điểm submit (gần `app.py:3348-3438`), gọi trong `api_admin_save_exam` (`app.py:5008-5036`) chỉ ở nhánh update (`req.id`), sau `db.commit()` của lần lưu chính thì commit riêng phần chấm lại (hoặc cùng transaction trước commit — chọn: gọi trước khi commit lần lưu để lỗi thì rollback cả sửa đề; giữ nguyên dòng `_EXAM_SECTION_COUNTS_CACHE.pop`).
- Test: `test_exam_regrade.py` (mới, theo mẫu setup của `test_practice_books.py`/`test_exam_drafts.py`).

**Interfaces:**
- Produces: `_regrade_exam_submissions(db: Session, exam: Exam) -> int` (số submission đã chấm lại) và `_regrade_exam_mistakes(db: Session, exam: Exam, questions_by_number: dict) -> None`. Cả hai dùng chung bởi Task 1; Task 2 không đổi chữ ký.
- Tập câu cho mỗi submission: `scope_name == "full"` (hoặc rỗng) → toàn bộ câu hiện tại; `scope_name` ∈ `VALID_SECTIONS` → câu hiện tại có `section == scope_name`; còn lại ("Luyện chọn lọc") → các số câu trong `answers_json` ∪ `Mistake.question_number` của (user, exam) đó. Câu đã xóa khỏi đề bị loại khỏi mọi tập.
- Chấm: đáp án học viên từ `answers_json` (chuẩn hóa `A`–`D` như `app.py:3376-3381`), đúng/sai theo `correct_answer` hiện tại; ghi lại `total_score = correct*10`, `correct_count`, `total_questions = len(tập câu)` (tối thiểu 1 như submit), `section_scores_json` dựng lại đúng cấu trúc submit (4 section chuẩn + section lạ nếu có, kèm `score`/`max_score`).
- Mistake: có câu hiện tại → cập nhật `correct_answer`, `section`, `question_data_json`; nếu đáp án cũ của học viên (`user_answer` ∈ A–D) giờ đúng: có `user_note` thì giữ, đặt `is_mastered=True` và cập nhật snapshot, không có note thì xóa (theo `app.py:3415-3424`). Câu đã bị xóa: xóa mistake nếu không bookmark và không có `user_note`; nếu có một trong hai thì giữ snapshot nguyên trạng.

- [ ] **Step 1: Viết test hỏng**

```python
def test_regrade_after_answer_key_change(client, admin_headers, created_exam_with_submission):
    # submission cũ: 3 câu, học viên trả lời A ở câu 1 (đúng theo key cũ), điểm 10
    resp = client.post("/api/admin/exams", headers=admin_headers, json=edited_exam_payload(correct_answer_of_q1="B"))
    assert resp.status_code == 200
    rows = db_submissions_for(exam_id)
    assert rows[0].total_score == expected_after_key_change  # câu 1 giờ sai
```

Thêm case: xóa 1 câu → `total_questions` giảm 1 và điểm tính theo key mới; đổi section câu → `section_scores_json` chuyển đúng môn; mistake của câu giờ-đúng bị xóa (không note) / giữ mastered (có note).

- [ ] **Step 2: Chạy test, xác nhận FAIL** — `python -m pytest test_exam_regrade.py -x` (điểm cũ không đổi).
- [ ] **Step 3: Cài đặt** `_regrade_exam_submissions` + `_regrade_exam_mistakes` trong `app.py` dùng lại đúng chuẩn hóa của submit; gọi trong nhánh update của `api_admin_save_exam` trước commit.
- [ ] **Step 4: Chạy test + test liên quan** — `python -m pytest test_exam_regrade.py test_exam_drafts.py test_practice_books.py -x` PASS.
- [ ] **Step 5: Commit** — `feat: regrade submissions and mistakes when exam is edited`

### Task 2: Cột `subject` cho Exam — migration, API lưu/import, dashboard, thư viện

**Files:**
- Modify: `app.py:220-233` (thêm cột), `app.py:521-542` cạnh migration `counts_for_ranking` (thêm `ALTER TABLE exams ADD COLUMN subject VARCHAR(50)` khi thiếu — không backfill), `app.py:1841-1851` (`SaveExamRequest.subject: Optional[str] = None`), `app.py:4982-5036` (validate + ép cờ + lưu), các response trả exam (`app.py:2053`, `2182`, `2395`, `2421`, `5041-5049`), dashboard `app.py:2677-2743`, leaderboard filter `app.py:2762-2765`, import manifest quanh `app.py:1336-1365`, list exams `app.py:2044-2055`.
- Test: `test_exam_regrade.py` (thêm case) + mở rộng `test_zip_import_and_ranking.py`.

**Interfaces:**
- Produces: `VALID_EXAM_SUBJECTS = (None, "Tiếng Việt", "Tiếng Anh", "Toán học", "Tư duy khoa học", "Khác")` (chuỗi rỗng → None); `Exam.subject = Column(String(50), nullable=True)`.
- Validate trong `api_admin_save_exam`: subject ngoài danh sách → 400; `subject == "Khác"` và `book_id is None` → 400 "Đề Khác chỉ được lưu trong Sách luyện tập..."; `subject == "Khác"` → `counts_for_ranking = False` bất kể giá trị gửi lên.
- Dashboard: mở rộng `exam_rank_map` (`app.py:2680`) thành map `exam_id -> (counts_for_ranking, subject)`; vòng lặp `app.py:2716` bỏ qua (continue) mọi row của đề Khác **trước** mọi phép cộng (kể cả `non_ranked_attempts` ở `app.py:2743` — tính lại từ số row không phải Khác).
- Leaderboard: thêm điều kiện loại đề Khác làm phòng thủ: `or_(Exam.subject.is_(None), Exam.subject != "Khác")` cạnh `counts_for_ranking.is_(True)`.
- Import zip: manifest có khóa `subject` tùy chọn; giá trị hợp lệ như trên; Khác mà manifest thiếu `book_id` → từ chối import với thông báo rõ (theo cơ chế báo lỗi import hiện có); Khác → ép `counts_for_ranking=False`.
- Mọi response exam thêm `"subject": ex.subject` (giữ `None` cho đề cũ).

- [ ] **Step 1: Viết test hỏng**

```python
def test_other_subject_requires_practice_book(client, admin_headers):
    resp = client.post("/api/admin/exams", headers=admin_headers, json=make_exam_payload(subject="Khác", book_id=None))
    assert resp.status_code == 400

def test_other_subject_forces_no_ranking_and_skips_dashboard(client, ...):
    # tạo sách + đề Khác (counts_for_ranking=true trong payload), nộp 1 bài full
    assert exam.counts_for_ranking is False
    dash = client.get("/api/dashboard", headers=user_headers).json()
    assert dash["personal"]["total_attempts_or_equivalent"] == baseline_before  # không tăng
    assert user not in leaderboard_users(dash)
```

Dùng khóa số bài hiện có trong response dashboard thực tế tại thời điểm cài đặt (đọc `app.py:2787+`); không bịa tên khóa.

- [ ] **Step 2: Chạy test, xác nhận FAIL.**
- [ ] **Step 3: Cài đặt** migration + request/validate/lưu + dashboard/leaderboard/import/response như Interfaces.
- [ ] **Step 4: Chạy** `python -m pytest test_exam_regrade.py test_zip_import_and_ranking.py test_practice_books.py -x` PASS; kiểm tra migration trên DB cũ: chạy app với DB test cũ, cột được thêm, đề cũ `subject IS NULL`.
- [ ] **Step 5: Commit** — `feat: exam subject column with Other = practice-book only, excluded from dashboard/ranking`

### Task 3: Frontend editor — chọn môn của đề + gửi subject

**Files:**
- Modify: `templates/index.html` — editor metadata quanh ô tick `counts_for_ranking` (tìm trong khối editor `index.html:2500-2835`), `editExistingExam()` (`index.html:8534-8555`), `saveEditorExam()` (`index.html:9153-9208`).
- Test: không có JS test harness; kiểm chứng bằng chạy app + thao tác tay ở bước 4 (ghi rõ trong commit/PR sau này).

**Interfaces:**
- Consumes: `subject` từ admin exam payload (Task 2), endpoint `POST /api/admin/exams`.
- Thêm `<select>` môn của đề: rỗng ("Không chọn — như hiện tại"), 4 môn, "Khác". Chọn "Khác": coi như practice — bắt buộc `book_id`/`toc_id` (tái dùng alert + đường validate ở `index.html:9158-9161`), khóa/disabled ô tick BXH (server vẫn ép false).
- `saveEditorExam()`: payload thêm `subject: this.editorExam.subject || null`; nếu subject Khác thì không được rơi vào nhánh xóa `book_id` của tab chuẩn (`index.html:9163-9166`) — đặt `isPractice` theo `importKind === 'practice' || subject === 'Khác'` cho đường lưu này.
- `editExistingExam()`: nạp `subject` từ response vào `editorExam.subject` (mặc định `""` khi null).

- [ ] **Step 1:** Thêm select môn + logic khóa BXH khi Khác trong editor.
- [ ] **Step 2:** Nạp subject trong `editExistingExam`, gửi subject trong `saveEditorExam`.
- [ ] **Step 3:** Chạy app dev, sửa 1 đề thường → chọn Khác mà chưa chọn sách: bị chặn phía trước; chọn sách xong lưu OK; mở lại đề thấy subject = Khác; đổi ngược về rỗng lưu OK.
- [ ] **Step 4:** Commit — `feat: exam subject picker in editor (Other requires practice book)`

### Task 4: Lưu nháp rời đi thẳng về thư viện, không hiện overlay

**Files:**
- Modify: `templates/index.html` — `examOverlayActive()` (`index.html:5707-5709`), `exitExamRoom()` (`index.html:6179-6213`), các nút gọi `exitExamRoom` (overlay `index.html:1670-1677`, topbar `index.html:1703-1706`).
- Test: thao tác tay (không có JS harness).

**Interfaces:**
- Thêm state `examExiting: false` (khởi tạo cạnh các cờ `examStarted`/`examPaused`); `examOverlayActive()` thêm `&& !this.examExiting`.
- `exitExamRoom(opts)` nhận `{ fromSaveDraft = false }`: nút ở overlay truyền `fromSaveDraft: true` → bỏ `confirmAction` (`index.html:6184-6193`); nút topbar giữ nguyên confirm.
- Luồng mới (thay khối `index.html:6194-6212`): `this.examExiting = true` **trước** mọi await; `await this.saveExamDraft({ syncServer: true, immediate: true })` như cũ (localStorage ghi đồng bộ trước ở `index.html:6060+`); clear timer; đặt `examStarted/examPaused = false`; `practiceScope='full'`; **bỏ hẳn** nhánh `history.back()` + fallback 350ms → gọi thẳng `await this.switchTab('library')` (đích đến đã chốt); cuối cùng `this.examExiting = false` sau khi đã đổi tab (hoặc reset trong `switchTab`). Review mode giữ nguyên đường `exitReviewMode()` đầu hàm.

- [ ] **Step 1:** Thêm cờ `examExiting` + sửa `examOverlayActive()`.
- [ ] **Step 2:** Viết lại thân `exitExamRoom` theo Interfaces; truyền `fromSaveDraft` từ nút overlay.
- [ ] **Step 3:** Kiểm tra tay: vào phòng thi làm vài câu → bấm "Lưu nháp & Rời phòng thi" ở overlay tạm dừng → về thẳng thư viện, không nháy popup; topbar Thoát vẫn hỏi xác nhận rồi về thư viện; mở lại đề thấy nháp còn. Lặp lại với mạng tắt (DevTools offline) vẫn rời đi được.
- [ ] **Step 4:** Commit — `fix: save-draft exits straight to library without pause overlay flash`

### Task 5: Phiếu trả lời desktop cap tổng 75dvh

**Files:**
- Modify: `templates/index.html:1937` (card), `templates/index.html:1946` (vùng cuộn), `templates/index.html:1964` (legend), CSS `templates/index.html:329-336`.
- Test: kiểm tra bằng mắt ở cửa sổ thấp + responsive; không có JS/CSS test.

**Interfaces:**
- Thêm class `exam-palette-card` cho card ở `index.html:1937`. Trong `@media (min-width: 1024px)` sẵn có (`index.html:332-336`) thêm:

```css
.exam-palette-card { display: flex; flex-direction: column; max-block-size: 75dvh; }
.exam-palette-card > div:first-child { flex: none; } /* header không co */
.exam-palette-card .exam-palette-groups { flex: 1 1 auto; min-height: 0; }
.exam-palette-card .exam-palette-legend { flex: none; }
```

- Ghi đè `lg:max-h-[65vh]` của vùng cuộn ở desktop bằng rule trên (độ ưu tiên của class tự định nghĩa trong cùng media thắng utility nếu đặt sau — kiểm tra thực tế; nếu không thắng thì bỏ class `lg:max-h-[65vh]` ở `index.html:1946`). Mobile (<1024) không đổi: giữ `max-h-[38vh]` và layout static hiện tại (`index.html:337-344` giữ nguyên; lưu ý rule mới nằm trong media ≥1024 nên không dính mobile).

- [ ] **Step 1:** Thêm class + CSS như trên.
- [ ] **Step 2:** Kiểm tra tay desktop cửa sổ thấp (vd 1280×600): toàn bộ phiếu (gồm legend) không tràn khỏi đáy màn hình, vùng câu cuộn bên trong; cửa sổ cao: không vượt 75dvh. Mobile 390px: phiếu vẫn như cũ.
- [ ] **Step 3:** Commit — `fix: cap answer-sheet card at 75dvh on desktop`

### Task 6: Skill `vact-exam-package` — thêm lựa chọn môn "Khác"

**Files:**
- Modify: `C:\Users\HuyNhat\Documents\V-ACT\web\vact-web-kết nối github\vact-exam-package-builder-chinh-thuc\vact-exam-package-builder\skills\vact-exam-package\SKILL.md` (canonical; `~/.config/opencode/skills/vact-exam-package` là junction trỏ về đây) (mục `## Required workflow` bước 7 "Build package" và ghi chú `counts_for_ranking` quanh dòng 153/159/181-187/200-201 theo bản hiện tại — đọc file trước khi sửa để bám số dòng thực tế); nếu skill có script validator (mục `## References and scripts`) thì sửa cùng chỗ validate `counts_for_ranking`/standard-shape.
- Test: chạy validator của skill trên một package mẫu Khác tự tạo; chạy `test_zip_import_and_ranking.py`.

**Interfaces:**
- SKILL.md thêm: package được khai `subject: "Khác"` cho đề luyện ngoài 4 môn V-ACT (vd đề Toán/Lý/Hóa thi tốt nghiệp THPT); khi đó package **bắt buộc** khai `counts_for_ranking: false` và gắn vào sách luyện tập (`book_id`/cơ chế gắn sách hiện có của package) — đề Khác không vào Thư viện đề, không tính dashboard/BXH. Validator phải báo lỗi nếu package Khác khai `counts_for_ranking: true` hoặc thiếu gắn sách.
- Khớp khóa manifest `subject` mà Task 2 đọc khi import; không thêm khóa mới ngoài `subject`.

- [ ] **Step 1:** Đọc SKILL.md + liệt kê script validator; sửa văn bản skill (đúng các mục nêu).
- [ ] **Step 2:** Sửa validator (nếu có) theo Interfaces; tạo package mẫu Khác nhỏ, chạy validator: bản đúng pass, bản `counts_for_ranking: true` fail.
- [ ] **Step 3:** Import thử package Khác qua app: đề vào sách luyện tập, vắng ở thư viện, dashboard không đổi sau khi làm thử.
- [ ] **Step 4:** Commit (phần repo) — `docs: vact-exam-package skill supports Other subject (practice book only)`. File skill nằm ngoài repo: báo rõ trong tóm tắt, không commit nhầm.

---

## Self-Review

- **Spec coverage:** chấm lại toàn bộ + mistake (Task 1), xóa đề giữ nguyên (không task nào đụng `api_admin_delete_exam` — đúng spec), lưu nháp thẳng thư viện (Task 4), phiếu 75dvh desktop (Task 5), môn Khác theo đề + loại dashboard/BXH + ép ranking + sửa lại được + bắt buộc sách + skill (Tasks 2, 3, 6). Migration/rollback: cột nullable additive ở Task 2, rollback = không dùng cột.
- **Step scan:** mỗi task có bước test/kiểm tra + commit riêng; Task 3–5 kiểm chứng tay vì repo không có JS harness (đã ghi rõ, không bịa test).
- **Type consistency:** `subject` (Optional[str], NULL/4 môn/"Khác") thống nhất ở model, request, manifest, editor; `_regrade_exam_submissions(db, exam) -> int` dùng nhất quán; `examExiting` nhất quán giữa state/overlay/exit.
- **Review Focus:** 5 dòng đầu plan đều có task sở hữu — scope luyện tập (Task 1), answers rỗng/hỏng JSON (Task 1: parse lỗi → dict rỗng, đã nêu chuẩn hóa), đổi Khác↔thường (Tasks 2–3), import Khác thiếu sách (Tasks 2, 6), offline lưu nháp (Task 4 bước 3).
- **Proportion:** plan dài hơn spec nhưng mỗi task là một bề mặt độc lập (backend chấm lại / cột subject / editor / exit / CSS / skill) — đúng các subsystem của spec.
