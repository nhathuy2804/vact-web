# ZIP Standalone Exams + Ranking — Completion Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish and verify the Antigravity working-tree changes for standalone/partial ZIP exams (≤300 questions, `counts_for_ranking`, warning-before-import, `/300` rule-of-three display), fixing the blockers that stopped at "Run tests and update Graphify graph".

**Architecture:** Keep the implemented design — `Exam.counts_for_ranking` gates leaderboard + personal `/1200` average only; all attempts still feed section radar/accuracy, history, mistakes. Score stays 10/question; `converted_score_300 = correct/total × 300` is display-only extra info for non-ranked (and section-practice) attempts.

**Tech Stack:** Python/FastAPI/SQLAlchemy (`app.py`, `services/pdf_normalizer.py`, `services/ai_router.py`), Alpine template (`templates/index.html`), unittest + FastAPI TestClient, Graphify.

**Spec:** User conversation in task prompt (2026-12-16): standalone exams up to 300q, keep original question numbers, section from declaration, auto-tick ranking only for standard 120q/4-section, manifest opt-in override, admin tick/untick, ribbon stamp, preview warnings ask admin before loading into editor, hard-block only unsafe/corrupt ZIP, **plus final clarification: standalone exam still 10đ/câu, additionally display rule-of-three conversion to /300 (e.g. 134q).**

## Global Constraints

- Max 300 questions/exam; max questions must stay in sync: `services/pdf_normalizer.py:MAX_QUESTIONS_PER_EXAM`, plugin validator, frontend save guard (`templates/index.html:8033`).
- Keep original `number` from input; never renumber silently. Disordered numbers → warning (web) / STOP-and-ask (skill).
- `section` always one of the 4 canonical names, taken from declaration, not number range (range only fallback in `services/pdf_normalizer.py:normalize_and_audit_pdf_questions`).
- Non-ranked attempts: excluded from leaderboard and personal `/1200`, included in section radar/accuracy, history, mistake notebook.
- Existing standard exams in DB must keep ranking after migration (`app.py:429-446` backfill).
- Compat: Coop, Draft exams, AI Tutor question-number bounds already switched to `MAX_QUESTIONS_PER_EXAM` — do not regress.
- Out of scope: sub-splitting the 4 sections; changing 10đ/question.

## Audit evidence (2026-12-16, this session)

Working tree is **uncommitted** (`git status`): `app.py`, `services/ai_router.py`, `services/pdf_normalizer.py`, `static/vact-exam-package-builder-chinh-thuc.zip`, `templates/index.html`, `test_pdf_normalizer.py` modified; `test_zip_import_and_ranking.py` new. Untracked `vact-auto-random.user.js` is unrelated — exclude from commits for this feature.

| Requirement | Status in working tree | Evidence |
|---|---|---|
| Trần 300 câu, ZIP ≤800 files, bỏ `__MACOSX/.DS_Store/._*` | Done | `app.py:147`, `app.py:858-865`, `pdf_normalizer.py:14` |
| False-positive regex (tan/A4/15-03-2026/→/"lời giải" prose) | Done | `pdf_normalizer.py` diff, `test_pdf_normalizer.py:test_toan_hoc_prose_false_positives_allowed` |
| Preview: lỗi nhẹ → `requires_confirmation` + dialog hỏi admin; chỉ chặn ZIP hỏng | Done (code) | `app.py:1080-1146`, `index.html:7486-7490` |
| `counts_for_ranking`: auto 120 đủ 4 phần, manifest `counts_for_ranking`/`is_ranked` override, admin tick/bỏ | Done (code) | `app.py:1117-1121,4385`, `index.html:2217-2227,7884,8025` |
| Migration backfill đề chuẩn cũ | Done (code) | `app.py:429-446` |
| Dashboard tách ranked/practice, radar vẫn tính đề riêng | Done (code) | `app.py:2289-2376`, test kỳ vọng ở `test_zip_import_and_ranking.py:160-172` |
| Tem ruy-băng gập mép | Done (code, chưa QA hình) | `index.html:182-209,692` |
| Plugin skill: 300 câu, giữ số gốc, loạn số → STOP hỏi, `counts_for_ranking` | Done | `.gemini/.../SKILL.md:32,141,161`; static ZIP khớp 100% file với bản `.gemini` (hash check hôm nay: mismatch `[]`) |
| `/300` tam suất cho đề riêng (10đ/câu giữ nguyên) | Done (code) | `app.py:720-724`, dùng ở submit/history/library (`app.py:1925,2419,2806,2858,3049`), UI `index.html:704,736,1377,1513` |
| Chạy tests | **Chưa xong — đang FAIL** | Xem Task 1: `import app` lỗi circular import |
| Graphify | **Stale** | `graphify-out/graph.json` 2026-12-15 19:12, trước mọi sửa đổi 2026-12-16 22:xx |

## Review Focus

- ZIP có 1 câu thiếu `correct_answer`/thiếu phương án: preview phải nạp được sau xác nhận, lưu (`POST /api/admin/exams`) vẫn chặn — admin sửa trong editor trước khi lưu.
- Đề 134 câu, đúng 67: hiển thị `670/1340đ` **và** `150/300`; điểm TB /1200 và BXH không đổi.
- Đề 120 câu nhưng phân bổ lệch (vd 119 Toán + 1 mỗi phần còn lại): hiện auto-tick theo "có mặt cả 4 phần" (`index.html:7391`, `app.py:712-717`) — cần chốt ở Task 2, đây là chỗ dễ sai nhất.
- Giá trị quy đổi `.5` (vd đúng 67/200 → 100.5): Python `round()` cho 100 (banker's), quy tắc tam suất ở trường học kỳ vọng 101 — chốt ở Task 3.
- Tem `.vact-rank-stamp` (`margin-right:-26/-30px`, `::after` tam giác gập -6px) không che tag khác / không tràn card ở mobile.

---

### Task 1 (BLOCKER): Fix circular import introduced by moving pdf_normalizer import to `app.py:139`

**Files:**
- Modify: `app.py:139-145` (preferred fix may be `services/__init__.py` instead — see Step 3)
- Test: fresh-interpreter smoke (new step, no new test file needed)

**Interfaces:**
- Consumes: `from services.pdf_normalizer import MAX_QUESTIONS_PER_EXAM, VALID_SECTIONS, audit_question_quality, normalize_section_name, section_for_number`
- Produces: `import app` succeeds from a clean interpreter; all existing tests importable.

Root cause (verified): `app.py:139` imports `services.pdf_normalizer` → `services/__init__.py:2` eagerly imports `services.ai_router` → `ai_router.py:19` imports `get_secret_setting` from partially-initialized `app` (defined only at `app.py:669`). HEAD worked because the import sat near `app.py:1330`, after `get_secret_setting`. Fresh run evidence:

```
$ venv\Scripts\python.exe -c "import app"
ImportError: cannot import name 'get_secret_setting' from 'app' (partially initialized)
Ran 8 tests ... FAILED (errors=1)   # test_zip_import_and_ranking + test_pdf_normalizer
```

- [ ] **Step 1: Reproduce** — run the command above; confirm the ImportError verbatim.
- [ ] **Step 2: Choose fix (preferred first):** make `services/__init__.py` lazy via PEP 562 `__getattr__` for `AIRouter`/`CoopWebSocketManager`/`coop_ws_manager`, so `from services.pdf_normalizer import ...` no longer drags `ai_router`. Fallback if any consumer breaks: move the `pdf_normalizer` import in `app.py` down to just before `from services.ai_router import AIRouter` (~line 1330), move `_VALID_SECTION_SET` (line 701) with it, and add a local import inside `migrate_schema()` (called at line 449, uses `normalize_section_name`/`VALID_SECTIONS`).
- [ ] **Step 3: Verify fresh import in a clean subprocess** (not same process):

```
venv\Scripts\python.exe -c "import app; print('app ok')"
```
Expected: `app ok`, exit 0. Also `from services import AIRouter` still works.

- [ ] **Step 4: Run targeted tests:**
```
venv\Scripts\python.exe -m unittest test_zip_import_and_ranking test_pdf_normalizer -v
```
Expected: all pass (note: suite is unittest, `pytest` is not installed in venv).

- [ ] **Step 5: Commit** only the fix files, e.g. `fix: resolve circular import from early pdf_normalizer import` (do not stage `vact-auto-random.user.js`).

### Task 2: Pin the "standard exam" definition used for auto-tick (30/section vs any-presence)

**Files:**
- Modify: `app.py:712-717` (`is_standard_vact_exam`), frontend mirror `templates/index.html:7388-7392`, backfill `app.py:442`
- Test: `test_zip_import_and_ranking.py` (extend)

**Interfaces:**
- Produces: one definition everywhere: standard ⇔ 120 questions **and exactly 30 per canonical section**. (Recommended; if user prefers loose any-presence, keep code and just add a pinning test instead — see Step 1.)

- [ ] **Step 1: Decision check with user** (one question): auto-tick requires 30/30/30/30, or merely ≥1 per section? Default proposal: strict 30/section.
- [ ] **Step 2: Failing test** — 120q with 119 Toán + 1/1/1 other sections → `counts_for_ranking == False` in preview and on save-without-flag; existing strict 30/30/30/30 fixture stays `True`.
- [ ] **Step 3: Run test, confirm fail** with current any-presence logic.
- [ ] **Step 4: Implement** strict count in `is_standard_vact_exam` + frontend `isStandardVactExam` (count per section, not `some`). Note migration consequence: DBs already backfilled loose at `app.py:429-446` keep the column; add a one-time re-evaluation only if user approves unticking loose exams (no provenance flag exists to distinguish manual ticks — state this explicitly).
- [ ] **Step 5: Run** `venv\Scripts\python.exe -m unittest test_zip_import_and_ranking -v` → PASS.
- [ ] **Step 6: Commit** `feat: require 30 questions per section for auto ranking tick`.

### Task 3: Pin `/300` conversion rounding + display matrix

**Files:**
- Modify: `app.py:720-724` (`_converted_score_300`), `app.py:1925-1926` (same `round()` pattern for `best/last_score_300`)
- Test: `test_zip_import_and_ranking.py` (extend; existing case 67/134 → 150 at line 146-157 already pins the 134q scenario)

**Interfaces:**
- Consumes/produces: `_converted_score_300(correct:int, total:int) -> int`; UI fields `converted_score_300`, `best_score_300`, `last_score_300`.

- [ ] **Step 1: Decision:** half-up (school rule-of-three) vs Python banker's rounding. Default proposal: half-up via `math.floor(x + 0.5)` for non-negative values; apply identically at `app.py:720` and `1925`.
- [ ] **Step 2: Failing tests:** 67/200 → 101 (half-up); 45/134 → 101 (100.74); 0/134 → 0; ranked full 120q attempt → `/300` extra field present in API but UI shows it only when `!counts_for_ranking || practiceScope !== 'full'` (`index.html:1505-1513`) — pin API behavior, keep UI condition.
- [ ] **Step 3: Run, confirm fail** on the .5 case under current `round()`.
- [ ] **Step 4: Implement** shared helper used by both call sites.
- [ ] **Step 5: Run** targeted suite → PASS.
- [ ] **Step 6: Commit** `feat: half-up rounding for /300 converted score`.

### Task 4: Make plugin-validator test portable

**Files:**
- Modify: `test_zip_import_and_ranking.py:254-294` (`test_plugin_validator_accepts_standalone_section_zip`)

Currently hardcodes `C:\Users\HuyNhat\.gemini\config\plugins\...\validate_vact_package.py` — passes only on this machine.

- [ ] **Step 1:** Resolve validator path from env `VACT_PLUGIN_VALIDATOR` first, else the `.gemini` default; `skipTest` with clear reason when missing (keeps local Antigravity coverage, unbreaks CI/other machines).
- [ ] **Step 2:** Run suite with env unset on this machine → test still runs (path exists); rename temporarily → skipped, suite green.
- [ ] **Step 3: Commit** `test: make plugin validator path configurable`.

### Task 5: Full relevant test run + fresh-import gate (completes "Run tests")

**Files:** none (verification only)

- [ ] **Step 1:** `venv\Scripts\python.exe -m unittest test_zip_import_and_ranking test_pdf_normalizer test_exam_drafts test_latex_guard test_review_fixes test_study_notes_markdown -v` — Expected: 0 failures/errors. (`test_vact_launcher_linux.py` is unrelated to this feature and very large; run separately only if touching launcher code.)
- [ ] **Step 2:** Fresh `import app` (Task 1 Step 3) — server entrypoint `app:app` must import cleanly.
- [ ] **Step 3:** Zip-sync check (repeat of today's hash check): every file in `static/vact-exam-package-builder-chinh-thuc.zip` matches `.gemini` plugin copy → mismatch `[]`. If Task 2/3 changed plugin validator, rebuild ZIP and re-hash.
- [ ] **Step 4:** Tally results verbatim into the completion report (no "all pass" without the unittest summary line).

### Task 6: Frontend visual QA — stamp, `/300`, warning dialog, filter

**Files:** none expected; fix only if QA fails (`templates/index.html:182-209,688-736,7486-7514`)

- [ ] **Step 1:** Load library at desktop + mobile widths: ranked exam shows red ribbon stamp; verify it does not cover title/tags/other cards (negative-margin fold is the risk area) and non-ranked exams show no stamp but do show `(~x/300)` next to best/last score.
- [ ] **Step 2:** Import a ZIP with a light error (missing `correct_answer` on one question): preview dialog lists the warning text, **Cancel** returns without loading, **Confirm** loads into editor flagged; saving still blocks until fixed.
- [ ] **Step 3:** Submit standalone 134q exam (or reuse test fixture): result screen shows `670/1340đ` + `Quy đổi thang 300: 150/300`; history row shows same; Dashboard radar includes Toán 67/134 while BXH/`average_score_1200` unchanged.
- [ ] **Step 4:** Editor: manifest-declared non-standard-but-ticked exam keeps tick after adding a question (`countsForRankingTouched`, `index.html:7884,8025`); unticked standard edits auto-tick only per Task 2 definition.
- [ ] **Step 5:** Record pass/fail per item with screenshots; fix-and-recheck any overlap before proceeding.

### Task 7: Graphify update (completes "update Graphify graph")

**Files:** `graphify-out/*` (tracked: 49 files incl. `.graphify_chunk_*.json` leftovers)

- [ ] **Step 1:** Run incremental update per graphify skill (`--update` flow in `references/update.md`), using interpreter recorded in `graphify-out/.graphify_python`. Do **not** full-rebuild.
- [ ] **Step 2:** Verify: mtime of `graphify-out/graph.json` newer than `app.py`; graph contains `counts_for_ranking`, `_converted_score_300`, `is_standard_vact_exam` nodes.
- [ ] **Step 3:** Surface (don't silently accept) the diff size — tracked chunk files may churn; ask user whether to commit updated graph or add `graphify-out/` temp files to `.gitignore` in a separate chore commit.
- [ ] **Step 4: Commit** graph update separately from feature code.

### Task 8: Docs touch-up + final commit hygiene

**Files:**
- Modify: `README.md:97` (dashboard bullet still describes only ranked normalization)

- [ ] **Step 1:** Update README bullet: BXH + `/1200` only from ticked exams; standalone exams still count for section accuracy/radar/history; display extra `/300` rule-of-three conversion (10đ/câu unchanged).
- [ ] **Step 2:** Stage explicitly by path — feature files only. Exclude `vact-auto-random.user.js` (unrelated untracked) and `*.bak*` launcher backups.
- [ ] **Step 3:** Suggested commit split: `fix:` circular import (Task 1) → `feat:` standard-definition + `/300` pinning (Tasks 2-3) → `test:` portable validator (Task 4) → `docs:` README (Task 8) → graphify chore (Task 7). APPLY existing Antigravity working-tree changes in the matching `feat:` commit(s) rather than one mega-commit, if user wants history split.

---

## Self-Review

- Spec coverage: 300q/800-file/junk-file rules → done, no task. Regex false positives → done. Preview-confirm flow → Task 6 QA. Auto-tick+manifest+admin toggle → Tasks 2/6. BXH exclusion, radar inclusion → code done, pinned by existing test + Task 6. Stamp → Task 6. Plugin skill + static ZIP sync → done today (hash `[]`), re-verify Task 5. `/300` for 134q standalone at 10đ/câu → code done, Tasks 3+6 pin rounding/display. Tests → Tasks 1,4,5. Graphify → Task 7.
- Type consistency: all tasks reference existing names (`counts_for_ranking`, `_converted_score_300`, `is_standard_vact_exam`, `MAX_QUESTIONS_PER_EXAM`) — no invented APIs.
- Open decisions for user (default proposed in-line): (a) strict 30/section for auto-tick; (b) half-up `/300` rounding; (c) commit split vs single commit; (d) graphify-out commit policy.

## Execution record (2026-12-16)

- User confirmed (a) strict 30/section and (b) half-up `/300`.
- Ruling: executed inline in the existing worktree (holds Antigravity's uncommitted changes); no commits made (user did not ask to commit).
- Task 1: DONE — `services/__init__.py` lazy PEP 562 exports; fresh `import app` OK, exit 0. (`from services import AIRouter` as very first import remains unsupported pre-existing behavior; `import app` first works.)
- Task 2: DONE — `is_standard_vact_exam` strict 30/section (backend preview/save/migration backfill + frontend `isStandardVactExam`); RED→GREEN `test_standard_definition_requires_30_per_section` (skewed 117/1/1/1 fixture).
- Task 3: DONE — `_scale_score_half_up` integer half-up used by `_converted_score_300` and library `best/last_score_300`; RED→GREEN `test_converted_score_300_half_up_rounding` (67/200→101, 45/134→101, 67/134→150).
- Task 4: DONE — validator path via `VACT_PLUGIN_VALIDATOR` env, `skipTest` when missing.
- Task 5: DONE — per-file unittest runs (files share env DB, must run separately): zip_import 5 OK, pdf_normalizer 7 OK, exam_drafts 5 OK, latex_guard 6 OK, review_fixes 5 OK, study_notes 4 OK (32 total). Combined single-process run fails on shared DATABASE_URL — pre-existing test isolation issue, not fixed here.
- Task 6: PARTIAL — static markup/CSS review only (stamp in own flex row, fold extends into 10px gap); no live-browser screenshot QA performed. Deferred minor.
- Task 7: DONE — `graphify update .` rebuilt: 2524 nodes / 5200 edges / 167 communities, mtime 2026-12-16 23:23; new nodes `_scale_score_half_up`, `is_standard_vact_exam` present. (AST graph has no node labelled `counts_for_ranking`.)
- Task 8: DONE (docs) — README dashboard bullet updated. Commits: none (see ruling above).
- Follow-up (user request): skewed non-standard exam declaring `counts_for_ranking=true` is now marked KHÔNG tính BXH with a warning on web preview (manifest may only opt in for strict-standard exams; admin manual tick in editor still works). Plugin validator warns (PASS, exportable/importable) for that case — `--require-full` still FAILs it; SKILL/prompt updated; static plugin ZIP rebuilt (version 1.1.0, hash-verified). Clarified: validator PASS means "package valid to import", not auto-ticked — ticking is decided by the website rules above. Tests: new `test_skewed_manifest_true_is_marked_not_ranked_with_warning` RED→GREEN; zip/pdf suites green run separately.
