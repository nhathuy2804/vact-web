# Graph Report - vact-web  (2026-12-16)

## Corpus Check
- 30 files · ~195,992 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 79 file(s) not represented in the graph (top: .woff 23, .pyd 22, .exe 13)
- WARNING: 79 of 124 files seen (64%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 2524 nodes · 5200 edges · 167 communities (85 shown, 82 thin omitted)
- Extraction: 93% EXTRACTED · 6% INFERRED · 0% AMBIGUOUS · INFERRED: 338 edges (avg confidence: 0.9)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `b2413c06`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- MathJax Layout Engine
- MathJax Speech Navigation
- FastAPI Exam Services
- python-3.14.10-embed-amd64/get-pip.py
- VACT PDF Image Workflow
- Quy trình ảnh bắt buộc
- MathJax Output Tree
- Cloud Deployment Sync
- Administrative API Endpoints
- MathJax Condition Parsing
- MathJax Rendering Internals
- MathJax XML Tree
- Coop Room Management
- i
- LaTeX Validation Repair
- VACT Design System
- Authentication Settings Security
- LaTeX Exam Prompts
- Apache License Terms
- MathJax Expression Proofs
- MathJax Speech Rules
- MathJax Fenced Math
- AI Router Services
- Bundled Python Licenses
- MathJax Rule Parsing
- MathJax Table Factories
- _converted_score_300
- Coop Frontend Flows
- Authentication Realtime Gate
- PDF Crop Tests
- MathJax Speech Prosody
- Bundled Pip Bootstrap
- pdf_normalizer.py
- ai_router.py
- Bundled Legacy Licenses
- LaTeX Guard Tests
- Launcher
- MathJax Property Trees
- Admin Feedback Dashboard
- Exam Room Design
- CloudLoginTests
- Practice Dashboard Features
- Exam Package Validation
- Application Runtime Setup
- Exam Draft Synchronization
- Review Regression Tests
- RcloneTests
- Mistakes Exam Features
- VACT_Launcher_Linux.py
- MathJax XML Output
- Bundled Windows Binary License
- PDF Import Review
- Offline Exam Package
- SqliteCloudPullTests
- Visual Crop Requirements
- Exam Package Schema
- test_vact_launcher_linux.py
- Path
- Coop Exam Room
- Rich Math Rendering
- Exam Draft Tests
- Đáp án chính thức cho AI tutor
- scrub_diagnostic
- Exam Library Features
- LauncherGuiTests
- vact-exam-package.zip
- start_cloud_login
- Exam Answer Policy
- api_generate_ai_study_note
- Yêu cầu từng câu V-ACT
- AI Study Notes
- Exam Draft Resume
- _FakeRoot
- MathJax Highlight Controls
- _FakeWidget
- Body Typography
- Diagnostic PowerShell Helpers
- terminate_process_tree
- ServerLifecycleTests
- Document Processing Dependencies
- vact-auto-random.user.js
- FastAPI Application Framework
- MathJax TeX Internals
- MathJax Rule Definitions
- Study Note Selection
- Cron Liveness Check
- Combined PDF Regions
- .build_ui
- test_zip_import_and_ranking.py
- _StreamingScrubber
- set_env_file
- MathJax Priority Rules
- MathJax XML Formatting
- MathJax Rule Additions
- MathJax Collator Copy
- MathJax Annotation Parsing
- MathJax Tree Navigation
- InstallTests
- _HeadlessWidget
- Chuẩn hóa công thức và chống lỗi hiển thị V3
- RemoteDataDialog
- ProcessResult
- PasswordDialog
- DriveClientDialog
- MathJax Enumeration
- MathJax Uncolorize
- MathJax Population
- MathJax Retrieval
- Muted Ink Color
- KaTeX MathJax Rendering
- Markdown Tables
- Handoff Reporting
- Bundled Pip Script
- ActiveState Licensing
- Apple Licensing
- Attribution Notices
- Contribution Licensing
- Contribution Submission
- Contributor Licensing
- Copyright License Grant
- Derivative Works License
- Government Restricted Rights
- Indemnification Terms
- Legal Entity Definition
- Licensor Definition
- Modified Files License
- Notice File Requirements
- Patent License Grant
- Patent Litigation Termination
- Redistribution Conditions
- Scriptics Licensing
- Sun Microsystems Licensing
- University California Licensing
- Work Definition
- You Definitions
- Render Free
- Supabase Free
- ZipImportAndRankingTests
- fake_run
- .test_install_from_downloaded_cancellation_after_pip_stops_rclone_shortcut_and_cleans_temps
- .test_rclone_release_selection
- ExamDraftSyncTests
- ._repo_zip
- Task 1 (BLOCKER): Fix circular import introduced by moving pdf_normalizer import to `app.py:139`
- ReviewFixesTests
- VACT_Launcher_Linux.sh
- Region type
- DocumentationTests
- .test_download_cancellation_and_progress
- _process_group_exists
- .test_start_install_downloads_installs_progress_and_cancel
- RepoSafetyTests

## God Nodes (most connected - your core abstractions)
1. `c()` - 142 edges
2. `i()` - 101 edges
3. `a()` - 94 edges
4. `s()` - 87 edges
5. `l()` - 87 edges
6. `User` - 71 edges
7. `S` - 64 edges
8. `o` - 64 edges
9. `Launcher` - 58 edges
10. `start_cloud_login()` - 47 edges

## Surprising Connections (you probably didn't know these)
- `Task 5: Cloud OAuth for Dropbox, OneDrive, Google Drive` --references--> `confirm()`  [INFERRED]
  docs/superpowers/plans/2026-12-09-linux-portable-launcher.md → test_vact_launcher_linux.py
- `Review Focus + Spec Coverage Check` --references--> `StorageProfile`  [INFERRED]
  docs/superpowers/plans/2026-12-09-linux-portable-launcher.md → VACT_Launcher_Linux.py
- `Review Focus + Spec Coverage Check` --references--> `Paths`  [INFERRED]
  docs/superpowers/plans/2026-12-09-linux-portable-launcher.md → VACT_Launcher_Linux.py
- `Task 2: Rclone argv, remote discovery, remote checks, cloud readiness` --references--> `Paths`  [INFERRED]
  docs/superpowers/plans/2026-12-09-linux-portable-launcher.md → VACT_Launcher_Linux.py
- `Task 5: Cloud OAuth for Dropbox, OneDrive, Google Drive` --references--> `Paths`  [INFERRED]
  docs/superpowers/plans/2026-12-09-linux-portable-launcher.md → VACT_Launcher_Linux.py

## Import Cycles
- 2-file cycle: `app.py -> services/ai_router.py -> app.py`

## Hyperedges (group relationships)
- **Coop realtime flow** — templates_index_entercooproom, templates_index_connectcoopsocket, templates_index_pollcooproom, templates_index_coopselectanswer, templates_index_appendcoopmessage, templates_index_togglecoopflag [EXTRACTED 1.00]
- **Exam attempt lifecycle** — templates_index_startexam, templates_index_saveexamdraft, templates_index_flushexamdrafttoserver, templates_index_submitexam, templates_index_loadmistakes, templates_index_loadsubmissions [EXTRACTED 1.00]
- **Exam Room Components** — design_exam_room, design_question_list, design_omr_answer_sheet, design_countdown_timer, design_submit_scoring_button [EXTRACTED 1.00]
- **Four-Layer KaTeX Error Protection** — readme_katex_guard_layers, readme_cdn_sri, readme_tex_placeholders, readme_latex_guard, readme_validate_latex [EXTRACTED 1.00]
- **Rich text math rendering pipeline** — templates_index_renderrichtext, templates_index_queuemathrender, templates_index_renderallmath, templates_index_autofixlatex, templates_index_initmathobserver [EXTRACTED 1.00]
- **V-ACT 120-Question Four-Section Structure** — readme_exam_120, readme_tieng_viet, readme_tieng_anh, readme_toan_hoc, readme_tu_duy_khoa_hoc [EXTRACTED 1.00]
- **Các thành phần vact-exam-package.zip** — docs_vact_zip_ai_prompt_v2_vi_zip_package, docs_vact_zip_ai_prompt_v2_vi_manifest_json, docs_vact_zip_ai_prompt_v2_vi_questions_json, docs_vact_zip_ai_prompt_v2_vi_images_webp, docs_vact_zip_ai_prompt_v2_vi_image_audit, docs_vact_zip_ai_prompt_v2_vi_quality_report [EXTRACTED 1.00]
- **Hai PDF nguồn tách đề, lời giải, đáp án và hình** — docs_vact_two_pdf_workflow_and_prompt_vi_v2_de_vact_pdf, docs_vact_two_pdf_workflow_and_prompt_vi_v2_giai_vact_pdf, docs_vact_two_pdf_workflow_and_prompt_vi_v2_stem_passage_options, docs_vact_two_pdf_workflow_and_prompt_vi_v2_image_file, docs_vact_two_pdf_workflow_and_prompt_vi_v2_correct_answer, docs_vact_two_pdf_workflow_and_prompt_vi_v2_explanation, docs_vact_two_pdf_workflow_and_prompt_vi_v2_solution_images [EXTRACTED 1.00]
- **Chuẩn hóa công thức và kiểm tra hiển thị V3** — docs_vact_zip_ai_prompt_v3_vi_strict_math_delimiters_all_fields, docs_vact_zip_ai_prompt_v3_vi_html_entity_normalization, docs_vact_zip_ai_prompt_v3_vi_preserve_bold, docs_vact_zip_ai_prompt_v3_vi_preserve_underline, docs_vact_zip_ai_prompt_v3_vi_render_validation, docs_vact_zip_ai_prompt_v3_vi_validate_vact_package [INFERRED 0.85]

## Communities (167 total, 82 thin omitted)

### Community 2 - "FastAPI Exam Services"
Cohesion: 0.04
Nodes (37): AdminSettingsRequest, AIStudyNoteUpdateRequest, api_admin_parse_pdf_chunk(), api_admin_save_settings(), api_batch_delete_mistakes(), api_create_exam_source(), api_create_feedback(), api_upsert_exam_draft() (+29 more)

### Community 3 - "python-3.14.10-embed-amd64/get-pip.py"
Cohesion: 0.15
Nodes (6): main(), bootstrap(), determine_pip_install_arguments(), include_setuptools(), include_wheel(), main()

### Community 5 - "Quy trình ảnh bắt buộc"
Cohesion: 0.12
Nodes (22): Bounding box x0, y0, x1, y1, image_contact_sheet.jpg, Crop từ ảnh trang đã render, Crop đủ trục, chú giải, đơn vị, nhãn, caption, crop_manifest.json, crop_pdf_regions.py, Dựng lại công thức bị vỡ bằng LaTeX, IMAGE_AUDIT.csv (+14 more)

### Community 7 - "Cloud Deployment Sync"
Cohesion: 0.05
Nodes (44): ADMIN_PASSWORD, Two-Way SQLite Cloud Sync, /cron/ping /ping, DATABASE_URL, Dropbox, .env, Fernet Encryption, GEMINI_API_KEY (+36 more)

### Community 8 - "Administrative API Endpoints"
Cohesion: 0.05
Nodes (19): applyConstraint(), applyCustomQuery(), applyQuery(), applySelector(), createNode_(), generateSpeech(), getRule(), makeBranchNode() (+11 more)

### Community 10 - "MathJax Rendering Internals"
Cohesion: 0.10
Nodes (36): api_admin_delete_exam(), api_admin_delete_feedback(), api_admin_delete_user(), api_admin_get_exam(), api_admin_get_feedbacks(), api_admin_get_settings(), api_admin_list_users(), api_admin_reset_user_data() (+28 more)

### Community 12 - "Coop Room Management"
Cohesion: 0.14
Nodes (28): _active_room_member(), api_coop_create_room(), api_coop_finish_room(), api_coop_join_room(), api_coop_leave_room(), api_coop_room_chat(), api_coop_room_exam(), api_coop_room_state() (+20 more)

### Community 14 - "LaTeX Validation Repair"
Cohesion: 0.10
Nodes (14): b(), constructor(), d(), e(), e(), f(), m(), n() (+6 more)

### Community 15 - "VACT Design System"
Cohesion: 0.08
Nodes (23): Gia sư AI V-ACT Floating Button, border #E5E0D5, border-strong #D0C8B8, Đỏ Chu Sa / cinnabar #C83228, cinnabar-hover #A8261E, cinnabar-tint #FDF2F1, Đen Sơn Mài / lacquer #18181B, lacquer-elevated #27272A (+15 more)

### Community 16 - "Authentication Settings Security"
Cohesion: 0.15
Nodes (13): Tái dựng lời giải Toán bằng LaTeX, Checklist công thức, JSON phải escape backslash thành double backslash, Công thức display LaTeX, Ví dụ LaTeX Viète và áp suất, Công thức inline LaTeX, NEEDS_REVIEW / needs_review, Không đặt công thức trong backtick/code block (+5 more)

### Community 17 - "LaTeX Exam Prompts"
Cohesion: 0.23
Nodes (25): Accepting Warranty or Additional Liability, Apache License Version 2.0, http://www.apache.org/licenses/, http://www.apache.org/licenses/LICENSE-2.0, Appendix, Contribution, Contributor, Control (+17 more)

### Community 18 - "Apache License Terms"
Cohesion: 0.10
Nodes (3): constructString(), j(), r()

### Community 21 - "MathJax Fenced Math"
Cohesion: 0.14
Nodes (21): ACCEPT button, Automatic termination, BeOpen Python logos, BeOpen Python Open Source License Agreement Version 1, California law, Corporation for National Research Initiatives (CNRI), Copyright (c) 1995-2001 Corporation for National Research Initiatives; All Rights Reserved, CNRI License Agreement for Python 1.6.1 (+13 more)

### Community 23 - "AI Router Services"
Cohesion: 0.12
Nodes (17): api_verify_gate(), _authenticate_coop_ws_sync(), create_gate_token(), create_token(), _current_gate_secret_fingerprint(), decode_token(), _gate_cache_key(), GateCheckRequest (+9 more)

### Community 26 - "MathJax Table Factories"
Cohesion: 0.15
Nodes (20): API endpoints, connectCoopSocket, coopSelectAnswer, createCoopRoom, enterCoopRoom, finishCoopRoom, joinCoopRoom, leaveCoopRoom (+12 more)

### Community 27 - "_converted_score_300"
Cohesion: 0.07
Nodes (29): api_admin_save_exam(), api_submit_exam(), _build_submission_response(), _check_balanced_latex_delimiters(), _converted_score_300(), _is_ignored_archive_member(), is_standard_vact_exam(), parse_vact_exam_package() (+21 more)

### Community 28 - "Coop Frontend Flows"
Cohesion: 0.12
Nodes (18): Admin Review Before Save, answer_conflict, vact-exam-package-builder-chinh-thuc.zip, manifest.json, OCR / LaTeX Quality Controls, Two-Page Overlapping PDF Batches, PDF Import, PDF Normalization (+10 more)

### Community 29 - "Authentication Realtime Gate"
Cohesion: 0.13
Nodes (10): AICachedResponse, AIRouter, compatible_call(), gemini_call(), provider_chunk(), on_chunk(), on_reset(), run() (+2 more)

### Community 30 - "PDF Crop Tests"
Cohesion: 0.20
Nodes (13): api_change_password(), api_login(), api_register(), AuthRequest, ChangePasswordRequest, create_user_token(), Exam, hash_password() (+5 more)

### Community 31 - "MathJax Speech Prosody"
Cohesion: 0.14
Nodes (16): Altered source versions, Binary form, bzip2, bzip2 license, Python documentation, Endorsement or promotion restriction, Facebook, Julian R Seward (+8 more)

### Community 32 - "Bundled Pip Bootstrap"
Cohesion: 0.14
Nodes (16): Auto-Submit on Time Expiry, 150-Minute Countdown, Cross-Device Resume, Draft API /api/exams/{exam_id}/draft, Draft Cleanup on Submission, Exam Drafts, Exam Clock Pauses Outside Exam Room, Personal Exam Room (+8 more)

### Community 33 - "pdf_normalizer.py"
Cohesion: 0.14
Nodes (11): section_for_question(), audit_question_quality(), _check_underline_and_bold(), clean_field_text(), _decode_safe_entities(), normalize_and_audit_pdf_questions(), normalize_section_name(), _replace_outside_math() (+3 more)

### Community 34 - "ai_router.py"
Cohesion: 0.12
Nodes (9): _check_env_balance(), _check_frac_args(), _count_braces(), _count_left_right(), _fix_tex_body(), sanitize_latex(), _replace_block(), validate_latex() (+1 more)

### Community 35 - "Bundled Legacy Licenses"
Cohesion: 0.13
Nodes (15): ABC, http://www.apache.org/licenses/, Apache License Version 2.0, BeOpen.com, Digital Creations, GNU General Public License (GPL), Guido van Rossum, Open Source (+7 more)

### Community 36 - "LaTeX Guard Tests"
Cohesion: 0.15
Nodes (13): Up to 4 Question Images, AI Question Lookup, Contextual AI Tutor, AI Vision, Coop AI Chat Streaming, OpenAI-Compatible Streaming, Đã làm Tag, 120-Question V-ACT Exam (+5 more)

### Community 37 - "Launcher"
Cohesion: 0.06
Nodes (24): 1. Intent and why, 2. Goals, 3. Non-goals, 4. Constraints, 5. Components and interfaces, 6. Approaches considered, 7. Build/test verification, 8. What is left to builder (+16 more)

### Community 39 - "Admin Feedback Dashboard"
Cohesion: 0.17
Nodes (12): KaTeX CDN + SRI with unpkg Fallback, HTML / Alpine.js, KaTeX, services/latex_guard.py, LaTeX Guard Sanitization, Markdown, MathJax, MathJax Fallback (+4 more)

### Community 40 - "Exam Room Design"
Cohesion: 0.19
Nodes (13): Coop Shared Exam Rooms, Host Transfer on Heartbeat Timeout, 2–10 Members, Polling Fallback, services/coop_realtime.py, Six-Character Room Code, Full or Partial Exam Scope, Coop Scoring & History (+5 more)

### Community 41 - "CloudLoginTests"
Cohesion: 0.05
Nodes (9): CloudLoginTests, fake_popen(), confirm(), _FakeRcloneProcess, fake_popen(), fake_popen(), fake_popen(), fake_popen() (+1 more)

### Community 42 - "Practice Dashboard Features"
Cohesion: 0.22
Nodes (13): Feedback administration, filteredExams, initApp, loadAdminFeedbacks, loadDashboard, loadLibrary, loadMistakes, loadStudyNotes (+5 more)

### Community 43 - "Exam Package Validation"
Cohesion: 0.27
Nodes (8): add_security_and_cache_headers(), api_admin_preview_exam_package(), get_public_base_url(), get_spa_html(), robots_txt(), serve_spa(), serve_spa_catch_all(), sitemap_xml()

### Community 44 - "Application Runtime Setup"
Cohesion: 0.17
Nodes (11): 150-Minute Countdown Timer, Exam Room, Xanh Ngọc Tiêu Chuẩn / jade #1F7A5C, jade-tint #EDF7F2, OMR Answer Sheet, Phần 1A Tiếng Việt, Phần 1B Tiếng Anh, Phần 2 Toán học (+3 more)

### Community 45 - "Exam Draft Synchronization"
Cohesion: 0.18
Nodes (12): Design System: V-ACT Private Practice, Sơn Mài & Triện Chu Sa, V-ACT Private Practice, FastAPI, MIT License, Question Editor Bold & Underline, Two-PDF Workflow & Prompt V2, Đánh giá năng lực ĐHQG TP.HCM (+4 more)

### Community 46 - "Review Regression Tests"
Cohesion: 0.21
Nodes (12): Advertising and publicity name restriction, Anthony Green, Copyright notice, CWI License Agreement for Python 0.9.0 through 1.2, libffi, libffi license, Limitation of liability, Permission notice (+4 more)

### Community 47 - "RcloneTests"
Cohesion: 0.09
Nodes (38): Execution Handoff, Global Constraints, Linux Portable Launcher Implementation Plan, Review Focus + Spec Coverage Check, Task 2: Rclone argv, remote discovery, remote checks, cloud readiness, Task 3: SQLite checkpoint + pull/replace + backup + WAL + cancellation, Task 6: Uvicorn lifecycle + process tree + cloud push on stop, Task 7: Tkinter GUI + async + cloud-start orchestration + cancel + close (+30 more)

### Community 48 - "Mistakes Exam Features"
Cohesion: 0.21
Nodes (12): Count-Up Practice Timer, Dashboard, Normalized Leaderboard / 1200 Score, Practice by Section, Question Fields, questions.json, Four-Section Accuracy Radar, Separate Practice History (+4 more)

### Community 49 - "VACT_Launcher_Linux.py"
Cohesion: 0.06
Nodes (29): _close_quietly(), _could_start_sensitive_key(), create_desktop_shortcut(), _desktop_field(), _exec_double_quoted(), _fallback_lan_ips(), _first_lan_url(), _format_dotenv_value() (+21 more)

### Community 50 - "MathJax XML Output"
Cohesion: 0.18
Nodes (11): app.py, CORS_ALLOWED_ORIGINS, GZip Middleware, GET /livez, Rate Limiting, GET /readyz, Question Counts by Section, Security Headers (+3 more)

### Community 51 - "Bundled Windows Binary License"
Cohesion: 0.19
Nodes (3): getSeparator(), merge(), pauseValue()

### Community 52 - "PDF Import Review"
Cohesion: 0.22
Nodes (11): applyStoredHighlights, buildDraftPayload, Exam drafts, highlightSelection, saveExamDraft, selectAnswer, Server draft synchronization, startExam (+3 more)

### Community 53 - "Offline Exam Package"
Cohesion: 0.13
Nodes (18): correct_answer A/B/C/D có căn cứ, DE_VACT.pdf – nguồn đề, phương án, đoạn dẫn, bảng, đồ thị, sơ đồ, ảnh, GIAI_VACT.pdf – đáp án chính thức và lời giải chi tiết, V-ACT MASTER PROMPT V2 tạo ZIP chất lượng cao từ PDF, Không dùng OCR/text parser làm bản cuối nếu trang có công thức, bảng, hình, ký hiệu toán, number 1–120, duy nhất, Schema câu hỏi V-ACT, Section theo số câu (+10 more)

### Community 54 - "SqliteCloudPullTests"
Cohesion: 0.07
Nodes (10): SqliteCloudPullTests, replace_and_cancel(), check(), failed_rclone(), backup(), cleanup(), fake_rclone(), replace() (+2 more)

### Community 55 - "Visual Crop Requirements"
Cohesion: 0.25
Nodes (9): Additional Conditions for this Windows binary build, Malicious, deceptive, or unlawful programs, Microsoft Corporation, Microsoft Distributable Code, Microsoft documentation, Microsoft operating systems, run-time technologies, or application platforms, Microsoft trademarks, Python interpreter (+1 more)

### Community 56 - "Exam Package Schema"
Cohesion: 0.25
Nodes (8): Contact sheet kiểm duyệt trực quan, Crop giữ trục, đơn vị, chú giải, mốc, nhãn, đỉnh, mũi tên, dữ liệu, Phân biệt ảnh đề và ảnh lời giải, Chỉ crop ảnh từ DE_VACT.pdf hoặc vùng chắc chắn là đề, Không chỉ tìm bitmap nhúng; render trang để giữ nhãn/hình vector, Render trang PDF 240–300 DPI trước khi crop, Hình dùng chung nhiều câu, Hình chỉ trong lời giải không được gắn image_file

### Community 57 - "test_vact_launcher_linux.py"
Cohesion: 0.08
Nodes (25): Task 1: Portable layout, storage, `.env`, diagnostic safety, shell entrypoint, AppRootAndPathsTests, ShellEntrypointTests, StorageProfileTests, _clamp_int(), _default_paths(), _download_percent(), _emit_download_progress() (+17 more)

### Community 58 - "Path"
Cohesion: 0.12
Nodes (34): Task 4: Portable Python + repo + Linux Rclone + shortcut installation, _app_py_is_safe(), _archive_relative_path(), _check_cancelled(), _check_destination(), _copy_file_safe(), copy_folder_clean(), recurse() (+26 more)

### Community 59 - "Coop Exam Room"
Cohesion: 0.29
Nodes (8): Admin importer, finishManualCrop, handlePdfUpload, mergeExtractedPdfQuestion, openManualCropper, openNewExamImporter, PDF AI Vision extraction, runAiPdfExtraction

### Community 60 - "Rich Math Rendering"
Cohesion: 0.25
Nodes (8): appendCoopMessage, Phòng thi Coop, Exam room, Four exam sections, 120 questions in 150 minutes, Realtime synchronization, 1200-point scoring, toggleCoopFlag

### Community 61 - "Exam Draft Tests"
Cohesion: 0.32
Nodes (8): autoFixLatex, handlePackageUpload, initMathObserver, queueMathRender, renderAllMath, renderChatRichText, renderRichText, Rich text and math rendering

### Community 62 - "Đáp án chính thức cho AI tutor"
Cohesion: 0.11
Nodes (18): Key và explanation mâu thuẫn phải cảnh báo, không tự sửa, Đáp án/lời giải không trả trực tiếp cho trình duyệt, PHỤ LỤC V2 – KIỂM SOÁT LỜI GIẢI OCR VÀ XÁC MINH DỮ LIỆU, correct_answer là mốc; ưu tiên explanation nguồn, Yêu cầu math delimiter cho phần Toán, Chặn lời giải chứa đoạn dẫn câu kế tiếp, Kiểm soát lời giải OCR, Đáp án chính thức cho AI tutor (+10 more)

### Community 64 - "scrub_diagnostic"
Cohesion: 0.09
Nodes (16): DiagnosticScrubbingTests, _append_nested_sensitive_values(), _is_sensitive_key(), _json_escaped_forms(), _replace_value_with_redaction(), _scrub_bearer_basic(), scrub_diagnostic(), _scrub_escaped_json_double() (+8 more)

### Community 65 - "Exam Library Features"
Cohesion: 0.29
Nodes (7): applyRouteFromUrl, clearExamDraftStorageAndServer, flushExamDraftToServer, Browser local storage, logout, submitAuth, unlockGate

### Community 66 - "LauncherGuiTests"
Cohesion: 0.16
Nodes (3): LauncherGuiTests, raise_cancelled(), cancelling_pull()

### Community 67 - "vact-exam-package.zip"
Cohesion: 0.17
Nodes (12): crop_manifest.json, IMAGE_AUDIT.csv, Cột IMAGE_AUDIT.csv, Image audit status KEEP / REVIEW, images/question_XXX.webp, Cách báo cáo khi không làm đủ, manifest.json, Không tự bịa câu, đáp án, dữ kiện, đơn vị, lời giải hoặc ảnh (+4 more)

### Community 68 - "start_cloud_login"
Cohesion: 0.10
Nodes (18): Task 5: Cloud OAuth for Dropbox, OneDrive, Google Drive, _chmod_private(), clear_saved_oauth_client(), _cloud_failure(), get_config_remote_type(), get_saved_oauth_client(), oauth_command(), _oauth_detail() (+10 more)

### Community 69 - "Exam Answer Policy"
Cohesion: 0.33
Nodes (6): AI Notes Batch Delete, AI Notes Rate Limits, ai_study_notes, expression / meaning_vi / usage / example, AI Study Notes, SlowAPI

### Community 70 - "api_generate_ai_study_note"
Cohesion: 0.12
Nodes (14): AIStudyNote, AIStudyNoteCreateRequest, AIStudyNoteGenerateRequest, AIStudyNotePreviewRequest, api_ai_chat(), api_create_ai_study_note(), api_generate_ai_study_note(), api_preview_ai_study_note() (+6 more)

### Community 71 - "Yêu cầu từng câu V-ACT"
Cohesion: 0.12
Nodes (20): correct_answer, correct_answer A/B/C/D, DE_VACT.pdf, explanation, GIAI_VACT.pdf, Quy tắc gán ảnh cho nhóm câu, image_file, images/ (+12 more)

### Community 72 - "AI Study Notes"
Cohesion: 0.40
Nodes (5): Be Vietnam Pro, Body Typography, Display Typography, Headline Typography, Title Typography

### Community 75 - "MathJax Highlight Controls"
Cohesion: 0.50
Nodes (5): Admin Feedback Aggregation, Feedback & Evaluation, Five-Star Ratings, Feedback API Endpoints, Feedback Groups

### Community 77 - "Body Typography"
Cohesion: 0.50
Nodes (4): Pillow, PyMuPDF, Python/code interpreter runtime, zipfile

### Community 78 - "Diagnostic PowerShell Helpers"
Cohesion: 0.50
Nodes (4): AI Concurrency Limiter, services/ai_router.py, Sequential Provider Failover, HTTPX

### Community 80 - "terminate_process_tree"
Cohesion: 0.23
Nodes (16): _bounded_wait(), _close_after_kill(), _fallback_kill(), _fallback_terminate(), _finite_timeout(), _kill_process_group(), _kill_process_tree(), _leader_running() (+8 more)

### Community 82 - "Document Processing Dependencies"
Cohesion: 0.50
Nodes (4): captureStudyTextSelection, generateStudyNoteFromSelection, Sổ tay lỗi sai, Sổ tay AI

### Community 83 - "vact-auto-random.user.js"
Cohesion: 0.26
Nodes (18): authHeaders(), el(), examIdFromUrl(), fetchExam(), getLocal(), getState(), hideIndicator(), injectStyle() (+10 more)

### Community 84 - "FastAPI Application Framework"
Cohesion: 0.67
Nodes (3): Một PDF ghép đề + lời giải, QUESTION_REGION, SOLUTION_REGION

### Community 85 - "MathJax TeX Internals"
Cohesion: 0.67
Nodes (3): Kiểm kê và lập bản đồ PDF, Câu kéo dài qua trang, Nhóm câu dùng chung passage

### Community 86 - "MathJax Rule Definitions"
Cohesion: 0.67
Nodes (3): Gemini, gemini-3.6-flash, gemini-3.8-flash

### Community 87 - "Study Note Selection"
Cohesion: 0.67
Nodes (3): Groq, qwen/qwen3.8-27b, openai/gpt-oss-120b

### Community 88 - "Cron Liveness Check"
Cohesion: 0.67
Nodes (3): History, Delete All Submissions, Delete Single Submission

### Community 89 - "Combined PDF Regions"
Cohesion: 0.67
Nodes (3): OpenRouter, openai/gpt-oss-120b, google/gemini-3.8-flash

### Community 92 - ".build_ui"
Cohesion: 0.13
Nodes (5): _dialog_add(), _entry_set_text(), make(), _make_tk_widget(), _pack_widget()

### Community 93 - "test_zip_import_and_ranking.py"
Cohesion: 0.30
Nodes (3): Automated Tests, _build_full_exam_questions(), _sample_questions()

### Community 95 - "set_env_file"
Cohesion: 0.21
Nodes (5): EnvFileTests, _value_for(), _generate_secret_key(), _line_starts_key(), set_env_file()

### Community 96 - "MathJax Priority Rules"
Cohesion: 0.67
Nodes (3): Gatekeeper authentication, V-ACT Private Practice, vactApp

### Community 104 - "Chuẩn hóa công thức và chống lỗi hiển thị V3"
Cohesion: 0.17
Nodes (12): Mẫu câu tìm lỗi sai Tiếng Anh chuẩn V-ACT, Chuẩn hóa HTML entity trước khi đóng gói, NEEDS_REVIEW, Không đặt ** bên trong math delimiter, Không dùng __...__ cho gạch chân, Không đặt ký hiệu math trong code fence/backticks, Không tự sửa biểu thức khi chưa đối chiếu ảnh trang, Giữ nguyên in đậm bằng **...** (+4 more)

### Community 106 - "ProcessResult"
Cohesion: 0.27
Nodes (8): fake_run(), fake_run_uv(), pip_probe(), fake_capture(), fake_error_capture(), fake_capture(), fake_capture(), ProcessResult

### Community 107 - "PasswordDialog"
Cohesion: 0.26
Nodes (3): _entry_get_text(), _password_is_valid(), PasswordDialog

### Community 143 - "ZipImportAndRankingTests"
Cohesion: 0.33
Nodes (4): _make_question(), _make_standard_120(), _make_zip_bytes(), ZipImportAndRankingTests

### Community 144 - "fake_run"
Cohesion: 0.20
Nodes (4): fake_download(), fake_run(), fake_run(), fake_run()

### Community 145 - ".test_install_from_downloaded_cancellation_after_pip_stops_rclone_shortcut_and_cleans_temps"
Cohesion: 0.22
Nodes (3): python_check(), fake_run(), fake_run()

### Community 146 - ".test_rclone_release_selection"
Cohesion: 0.31
Nodes (5): close(), __exit__(), rclone_asset_name(), rclone_download_url(), _rclone_fallback_url()

### Community 149 - "Task 1 (BLOCKER): Fix circular import introduced by moving pdf_normalizer import to `app.py:139`"
Cohesion: 0.29
Nodes (3): migrate_schema(), Task 1 (BLOCKER): Fix circular import introduced by moving pdf_normalizer import to `app.py:139`, __getattr__()

### Community 153 - "VACT_Launcher_Linux.sh"
Cohesion: 0.48
Nodes (5): check_tar_archive(), check_tar_names(), check_tar_types(), download_to(), VACT_Launcher_Linux.sh script

### Community 154 - "Region type"
Cohesion: 0.33
Nodes (6): question_chart, question_figure, question_table, Region type, solution_figure, solution_working

## Ambiguous Edges - Review These
- `Quy trình ảnh bắt buộc` → `REVIEW`  [AMBIGUOUS]
  docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md · relation: conceptually_related_to

## Knowledge Gaps
- **295 isolated node(s):** `Một PDF có cả đề và lời giải`, `Ranh giới QUESTION_REGION / SOLUTION_REGION`, `xKiro`, `google/gemini-3.8-flash`, `ink #18181B` (+290 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 932 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **82 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `w()` connect `RcloneTests` to `Administrative API Endpoints`, `LaTeX Validation Repair`?**
  _High betweenness centrality (0.270) - this node is a cross-community bridge._
- **What connects `Một PDF có cả đề và lời giải`, `Ranh giới QUESTION_REGION / SOLUTION_REGION`, `xKiro` to the rest of the system?**
  _295 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `MathJax Layout Engine` be split into smaller, more focused modules?**
  _Cohesion score 0.018018018018018018 - nodes in this community are weakly interconnected._
- **Why does `Global Constraints` connect `RcloneTests` to `terminate_process_tree`, `test_vact_launcher_linux.py`, `Path`, `start_cloud_login`?**
  _High betweenness centrality (0.130) - this node is a cross-community bridge._
- **Should `MathJax Speech Navigation` be split into smaller, more focused modules?**
  _Cohesion score 0.07191780821917808 - nodes in this community are weakly interconnected._
- **Why does `Required automated tests (write failing tests before production implementation)` connect `RcloneTests` to `test_vact_launcher_linux.py`, `Launcher`, `VACT_Launcher_Linux.py`?**
  _High betweenness centrality (0.108) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Quy trình ảnh bắt buộc` and `REVIEW`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._