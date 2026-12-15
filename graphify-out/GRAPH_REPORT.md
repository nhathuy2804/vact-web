# Graph Report - vact-web  (2026-12-15)

## Corpus Check
- 36 files · ~139,072 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 80 file(s) not represented in the graph (top: .woff 23, .pyd 22, .exe 13)
- WARNING: 80 of 116 files seen (69%) have no supported extractor and are missing from this graph entirely. It may look complete while representing only part of the codebase.

## Summary
- 1681 nodes · 3079 edges · 143 communities (66 shown, 77 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 75 edges (avg confidence: 0.87)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- MathJax Layout Engine
- MathJax Speech Navigation
- FastAPI Exam Services
- MathJax Conditions Engine
- VACT PDF Image Workflow
- MathJax Speech Rendering
- MathJax Output Tree
- Cloud Deployment Sync
- Administrative API Endpoints
- MathJax Condition Parsing
- MathJax Rendering Internals
- MathJax XML Tree
- Coop Room Management
- MathJax Fencing Helpers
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
- MathJax Node Assembly
- Coop Frontend Flows
- Authentication Realtime Gate
- PDF Crop Tests
- MathJax Speech Prosody
- Bundled Pip Bootstrap
- Bundled Dependency Licenses
- Bundled Legacy Licenses
- LaTeX Guard Tests
- Realtime WebSocket Broadcasting
- MathJax Property Trees
- Admin Feedback Dashboard
- Exam Room Design
- Bundled Python Licenses
- Practice Dashboard Features
- Exam Package Validation
- Application Runtime Setup
- Exam Draft Synchronization
- Review Regression Tests
- VACT Exam Prompts
- Mistakes Exam Features
- Coop Shared Rooms
- MathJax XML Output
- Bundled Windows Binary License
- PDF Import Review
- Offline Exam Package
- Visual Crop Requirements
- Exam Package Schema
- PDF Question Normalization
- Admin PDF Importer
- Coop Exam Room
- Rich Math Rendering
- Exam Draft Tests
- OCR Solution Quality
- Exam Library Features
- MathJax Character Evaluation
- MathJax Highlighting
- Browser Draft Routing
- Exam Answer Policy
- Exam Package Checks
- AI Study Notes
- Exam Draft Resume
- MathJax Frontend Stack
- MathJax Highlight Controls
- Body Typography
- Diagnostic PowerShell Helpers
- Document Processing Dependencies
- AI Provider Failover
- FastAPI Application Framework
- MathJax TeX Internals
- MathJax Rule Definitions
- Study Note Selection
- Cron Liveness Check
- Combined PDF Regions
- MathJax Priority Rules
- MathJax XML Formatting
- MathJax Rule Additions
- MathJax Collator Copy
- MathJax Annotation Parsing
- MathJax Tree Navigation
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

## God Nodes (most connected - your core abstractions)
1. `c()` - 142 edges
2. `i()` - 101 edges
3. `a()` - 94 edges
4. `s()` - 87 edges
5. `l()` - 87 edges
6. `User` - 70 edges
7. `S` - 64 edges
8. `o` - 64 edges
9. `r()` - 42 edges
10. `g()` - 40 edges

## Surprising Connections (you probably didn't know these)
- `LatexGuardTests` --uses--> `AIRouter`  [INFERRED]
  test_latex_guard.py → services/ai_router.py
- `AIRouter` --uses--> `AICachedResponse`  [INFERRED]
  services/ai_router.py → app.py
- `provider_chunk()` --calls--> `on_chunk()`  [INFERRED]
  services/ai_router.py → test_latex_guard.py
- `Dựng lại công thức bị vỡ bằng LaTeX` --semantically_similar_to--> `Tái dựng lời giải Toán bằng LaTeX`  [INFERRED] [semantically similar]
  docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md → docs/VACT_ZIP_AI_PROMPT_V2_VI.txt
- `Quy trình ảnh bắt buộc` --semantically_similar_to--> `Phân biệt ảnh đề và ảnh lời giải`  [INFERRED] [semantically similar]
  docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md → docs/VACT_ZIP_AI_PROMPT_V2_VI.txt

## Import Cycles
- None detected.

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

## Communities (143 total, 77 thin omitted)

### Community 1 - "MathJax Speech Navigation"
Cohesion: 0.06
Nodes (3): generateSpeech(), S, setRebuilt()

### Community 2 - "FastAPI Exam Services"
Cohesion: 0.05
Nodes (39): AdminSettingsRequest, AIStudyNote, AIStudyNoteCreateRequest, AIStudyNoteGenerateRequest, AIStudyNotePreviewRequest, AIStudyNoteUpdateRequest, api_admin_parse_pdf_chunk(), api_admin_update_feedback() (+31 more)

### Community 3 - "MathJax Conditions Engine"
Cohesion: 0.05
Nodes (13): _gate_cache_key(), main(), bootstrap(), determine_pip_install_arguments(), include_setuptools(), include_wheel(), main(), Automated Tests (+5 more)

### Community 5 - "MathJax Speech Rendering"
Cohesion: 0.05
Nodes (48): Bounding box x0, y0, x1, y1, image_contact_sheet.jpg, correct_answer, correct_answer A/B/C/D, Crop từ ảnh trang đã render, Crop đủ trục, chú giải, đơn vị, nhãn, caption, crop_manifest.json, crop_pdf_regions.py (+40 more)

### Community 7 - "Cloud Deployment Sync"
Cohesion: 0.05
Nodes (44): ADMIN_PASSWORD, Two-Way SQLite Cloud Sync, /cron/ping /ping, DATABASE_URL, Dropbox, .env, Fernet Encryption, GEMINI_API_KEY (+36 more)

### Community 8 - "Administrative API Endpoints"
Cohesion: 0.06
Nodes (19): applyConstraint(), applyCustomQuery(), applyQuery(), applySelector(), createNode_(), getRule(), makeBranchNode(), makeContentNode() (+11 more)

### Community 10 - "MathJax Rendering Internals"
Cohesion: 0.08
Nodes (32): api_admin_delete_exam(), api_admin_delete_feedback(), api_admin_delete_user(), api_admin_get_exam(), api_admin_get_feedbacks(), api_admin_list_users(), api_admin_reset_user_data(), api_coop_delete_room() (+24 more)

### Community 12 - "Coop Room Management"
Cohesion: 0.15
Nodes (24): api_coop_create_room(), api_coop_finish_room(), api_coop_join_room(), api_coop_leave_room(), api_coop_my_rooms(), api_coop_room_chat(), api_coop_room_exam(), api_coop_room_state() (+16 more)

### Community 14 - "LaTeX Validation Repair"
Cohesion: 0.15
Nodes (12): b(), constructor(), d(), e(), e(), f(), m(), O() (+4 more)

### Community 15 - "VACT Design System"
Cohesion: 0.08
Nodes (23): Gia sư AI V-ACT Floating Button, border #E5E0D5, border-strong #D0C8B8, Đỏ Chu Sa / cinnabar #C83228, cinnabar-hover #A8261E, cinnabar-tint #FDF2F1, Đen Sơn Mài / lacquer #18181B, lacquer-elevated #27272A (+15 more)

### Community 16 - "Authentication Settings Security"
Cohesion: 0.08
Nodes (25): Tái dựng lời giải Toán bằng LaTeX, Checklist công thức, JSON phải escape backslash thành double backslash, Công thức display LaTeX, Ví dụ LaTeX Viète và áp suất, Công thức inline LaTeX, NEEDS_REVIEW / needs_review, Không đặt công thức trong backtick/code block (+17 more)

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
Cohesion: 0.21
Nodes (19): _active_room_member(), api_admin_get_settings(), api_admin_save_settings(), api_coop_toggle_flag(), api_verify_gate(), _authenticate_coop_ws_sync(), create_gate_token(), _current_gate_secret_fingerprint() (+11 more)

### Community 26 - "MathJax Table Factories"
Cohesion: 0.15
Nodes (20): API endpoints, connectCoopSocket, coopSelectAnswer, createCoopRoom, enterCoopRoom, finishCoopRoom, joinCoopRoom, leaveCoopRoom (+12 more)

### Community 27 - "MathJax Node Assembly"
Cohesion: 0.13
Nodes (14): api_admin_preview_exam_package(), api_admin_save_exam(), api_get_exam_draft(), api_upsert_exam_draft(), _draft_to_dict(), ExamDraft, ExamDraftUpsertRequest, _normalize_draft_scope() (+6 more)

### Community 28 - "Coop Frontend Flows"
Cohesion: 0.12
Nodes (18): Admin Review Before Save, answer_conflict, vact-exam-package-builder-chinh-thuc.zip, manifest.json, OCR / LaTeX Quality Controls, Two-Page Overlapping PDF Batches, PDF Import, PDF Normalization (+10 more)

### Community 29 - "Authentication Realtime Gate"
Cohesion: 0.20
Nodes (4): AICachedResponse, AIRouter, compatible_call(), gemini_call()

### Community 30 - "PDF Crop Tests"
Cohesion: 0.25
Nodes (11): api_change_password(), api_login(), api_register(), AuthRequest, create_token(), create_user_token(), Exam, hash_password() (+3 more)

### Community 31 - "MathJax Speech Prosody"
Cohesion: 0.14
Nodes (16): Altered source versions, Binary form, bzip2, bzip2 license, Python documentation, Endorsement or promotion restriction, Facebook, Julian R Seward (+8 more)

### Community 32 - "Bundled Pip Bootstrap"
Cohesion: 0.14
Nodes (16): Auto-Submit on Time Expiry, 150-Minute Countdown, Cross-Device Resume, Draft API /api/exams/{exam_id}/draft, Draft Cleanup on Submission, Exam Drafts, Exam Clock Pauses Outside Exam Room, Personal Exam Room (+8 more)

### Community 33 - "Bundled Dependency Licenses"
Cohesion: 0.18
Nodes (9): sanitize_latex(), _replace_block(), audit_question_quality(), _check_underline_and_bold(), clean_field_text(), _decode_safe_entities(), _replace_outside_math(), section_for_number() (+1 more)

### Community 35 - "Bundled Legacy Licenses"
Cohesion: 0.13
Nodes (15): ABC, http://www.apache.org/licenses/, Apache License Version 2.0, BeOpen.com, Digital Creations, GNU General Public License (GPL), Guido van Rossum, Open Source (+7 more)

### Community 36 - "LaTeX Guard Tests"
Cohesion: 0.15
Nodes (13): Up to 4 Question Images, AI Question Lookup, Contextual AI Tutor, AI Vision, Coop AI Chat Streaming, OpenAI-Compatible Streaming, Đã làm Tag, 120-Question V-ACT Exam (+5 more)

### Community 37 - "Realtime WebSocket Broadcasting"
Cohesion: 0.19
Nodes (7): provider_chunk(), LatexGuardTests, on_chunk(), on_reset(), run(), fake_retry(), run()

### Community 39 - "Admin Feedback Dashboard"
Cohesion: 0.17
Nodes (12): KaTeX CDN + SRI with unpkg Fallback, HTML / Alpine.js, KaTeX, services/latex_guard.py, LaTeX Guard Sanitization, Markdown, MathJax, MathJax Fallback (+4 more)

### Community 40 - "Exam Room Design"
Cohesion: 0.19
Nodes (13): Coop Shared Exam Rooms, Host Transfer on Heartbeat Timeout, 2–10 Members, Polling Fallback, services/coop_realtime.py, Six-Character Room Code, Full or Partial Exam Scope, Coop Scoring & History (+5 more)

### Community 42 - "Practice Dashboard Features"
Cohesion: 0.22
Nodes (13): Feedback administration, filteredExams, initApp, loadAdminFeedbacks, loadDashboard, loadLibrary, loadMistakes, loadStudyNotes (+5 more)

### Community 43 - "Exam Package Validation"
Cohesion: 0.24
Nodes (10): add_security_and_cache_headers(), api_create_feedback(), CreateFeedbackRequest, Feedback, get_public_base_url(), get_spa_html(), robots_txt(), serve_spa() (+2 more)

### Community 44 - "Application Runtime Setup"
Cohesion: 0.17
Nodes (11): 150-Minute Countdown Timer, Exam Room, Xanh Ngọc Tiêu Chuẩn / jade #1F7A5C, jade-tint #EDF7F2, OMR Answer Sheet, Phần 1A Tiếng Việt, Phần 1B Tiếng Anh, Phần 2 Toán học (+3 more)

### Community 45 - "Exam Draft Synchronization"
Cohesion: 0.18
Nodes (12): Design System: V-ACT Private Practice, Sơn Mài & Triện Chu Sa, V-ACT Private Practice, FastAPI, MIT License, Question Editor Bold & Underline, Two-PDF Workflow & Prompt V2, Đánh giá năng lực ĐHQG TP.HCM (+4 more)

### Community 46 - "Review Regression Tests"
Cohesion: 0.21
Nodes (12): Advertising and publicity name restriction, Anthony Green, Copyright notice, CWI License Agreement for Python 0.9.0 through 1.2, libffi, libffi license, Limitation of liability, Permission notice (+4 more)

### Community 47 - "VACT Exam Prompts"
Cohesion: 0.33
Nodes (6): _check_env_balance(), _check_frac_args(), _count_braces(), _count_left_right(), _fix_tex_body(), validate_latex()

### Community 48 - "Mistakes Exam Features"
Cohesion: 0.21
Nodes (12): Count-Up Practice Timer, Dashboard, Normalized Leaderboard / 1200 Score, Practice by Section, Question Fields, questions.json, Four-Section Accuracy Radar, Separate Practice History (+4 more)

### Community 49 - "Coop Shared Rooms"
Cohesion: 0.22
Nodes (10): api_coop_update_answer(), api_submit_exam(), _build_submission_response(), CoopAnswerRequest, CoopRoomAnswer, CoopRoomMember, Mistake, Submission (+2 more)

### Community 50 - "MathJax XML Output"
Cohesion: 0.18
Nodes (11): app.py, CORS_ALLOWED_ORIGINS, GZip Middleware, GET /livez, Rate Limiting, GET /readyz, Question Counts by Section, Security Headers (+3 more)

### Community 51 - "Bundled Windows Binary License"
Cohesion: 0.22
Nodes (3): getSeparator(), merge(), pauseValue()

### Community 52 - "PDF Import Review"
Cohesion: 0.22
Nodes (11): applyStoredHighlights, buildDraftPayload, Exam drafts, highlightSelection, saveExamDraft, selectAnswer, Server draft synchronization, startExam (+3 more)

### Community 53 - "Offline Exam Package"
Cohesion: 0.22
Nodes (10): V-ACT MASTER PROMPT V2 tạo ZIP chất lượng cao từ PDF, Không dùng OCR/text parser làm bản cuối nếu trang có công thức, bảng, hình, ký hiệu toán, Chuyên viên số hóa đề thi V-ACT, Kiểm tra trang PDF đã render; text layer chỉ để tìm vị trí, V-ACT ZIP AI Prompt V3, Khi không có runtime: xuất manifest, questions, crop_manifest, list ảnh, script; không tuyên bố ZIP hoàn chỉnh, Đầu ra cuối, Bổ sung V3 (+2 more)

### Community 55 - "Visual Crop Requirements"
Cohesion: 0.25
Nodes (9): Additional Conditions for this Windows binary build, Malicious, deceptive, or unlawful programs, Microsoft Corporation, Microsoft Distributable Code, Microsoft documentation, Microsoft operating systems, run-time technologies, or application platforms, Microsoft trademarks, Python interpreter (+1 more)

### Community 56 - "Exam Package Schema"
Cohesion: 0.25
Nodes (8): Contact sheet kiểm duyệt trực quan, Crop giữ trục, đơn vị, chú giải, mốc, nhãn, đỉnh, mũi tên, dữ liệu, Phân biệt ảnh đề và ảnh lời giải, Chỉ crop ảnh từ DE_VACT.pdf hoặc vùng chắc chắn là đề, Không chỉ tìm bitmap nhúng; render trang để giữ nhãn/hình vector, Render trang PDF 240–300 DPI trước khi crop, Hình dùng chung nhiều câu, Hình chỉ trong lời giải không được gắn image_file

### Community 57 - "PDF Question Normalization"
Cohesion: 0.29
Nodes (8): correct_answer A/B/C/D có căn cứ, DE_VACT.pdf – nguồn đề, phương án, đoạn dẫn, bảng, đồ thị, sơ đồ, ảnh, GIAI_VACT.pdf – đáp án chính thức và lời giải chi tiết, number 1–120, duy nhất, Schema câu hỏi V-ACT, Section theo số câu, Phân biệt nguồn PDF ĐỀ, PDF ĐÁP ÁN-LỜI GIẢI, suy luận biên soạn, Khi có hai PDF, ảnh từ PDF ĐỀ; đáp án/lời giải từ PDF GIẢI

### Community 59 - "Coop Exam Room"
Cohesion: 0.29
Nodes (8): Admin importer, finishManualCrop, handlePdfUpload, mergeExtractedPdfQuestion, openManualCropper, openNewExamImporter, PDF AI Vision extraction, runAiPdfExtraction

### Community 60 - "Rich Math Rendering"
Cohesion: 0.25
Nodes (8): appendCoopMessage, Phòng thi Coop, Exam room, Four exam sections, 120 questions in 150 minutes, Realtime synchronization, 1200-point scoring, toggleCoopFlag

### Community 61 - "Exam Draft Tests"
Cohesion: 0.32
Nodes (8): autoFixLatex, handlePackageUpload, initMathObserver, queueMathRender, renderAllMath, renderChatRichText, renderRichText, Rich text and math rendering

### Community 62 - "OCR Solution Quality"
Cohesion: 0.29
Nodes (7): PHỤ LỤC V2 – KIỂM SOÁT LỜI GIẢI OCR VÀ XÁC MINH DỮ LIỆU, Yêu cầu math delimiter cho phần Toán, Chặn lời giải chứa đoạn dẫn câu kế tiếp, Kiểm soát lời giải OCR, Chặn options bị dính lời giải/đáp án/đoạn dẫn, Chặn Unicode Private Use Area U+E000–U+F8FF, Cổng chất lượng server-side V-ACT V6

### Community 65 - "Exam Library Features"
Cohesion: 0.29
Nodes (7): applyRouteFromUrl, clearExamDraftStorageAndServer, flushExamDraftToServer, Browser local storage, logout, submitAuth, unlockGate

### Community 66 - "MathJax Character Evaluation"
Cohesion: 0.33
Nodes (6): Key và explanation mâu thuẫn phải cảnh báo, không tự sửa, Đáp án/lời giải không trả trực tiếp cho trình duyệt, correct_answer là mốc; ưu tiên explanation nguồn, Đáp án chính thức cho AI tutor, PostgreSQL, Lời giải tự dựng phải ghi rõ, không gọi là lời giải gốc

### Community 67 - "MathJax Highlighting"
Cohesion: 0.33
Nodes (6): crop_manifest.json, IMAGE_AUDIT.csv, Cột IMAGE_AUDIT.csv, Image audit status KEEP / REVIEW, Cách báo cáo khi không làm đủ, Không tự bịa câu, đáp án, dữ kiện, đơn vị, lời giải hoặc ảnh

### Community 68 - "Browser Draft Routing"
Cohesion: 0.33
Nodes (6): images/question_XXX.webp, manifest.json, Kiểm tra bắt buộc trước khi xuất, QUALITY_REPORT.txt, questions.json, vact-exam-package.zip

### Community 69 - "Exam Answer Policy"
Cohesion: 0.33
Nodes (6): AI Notes Batch Delete, AI Notes Rate Limits, ai_study_notes, expression / meaning_vi / usage / example, AI Study Notes, SlowAPI

### Community 71 - "Exam Package Checks"
Cohesion: 0.40
Nodes (3): api_batch_delete_ai_study_notes(), api_batch_delete_mistakes(), BatchDeleteIdsRequest

### Community 72 - "AI Study Notes"
Cohesion: 0.40
Nodes (5): Be Vietnam Pro, Body Typography, Display Typography, Headline Typography, Title Typography

### Community 74 - "MathJax Frontend Stack"
Cohesion: 0.40
Nodes (5): Options không chứa lời giải/đáp án/đoạn dẫn dính nhầm, Không để đoạn dẫn câu tiếp theo/footer/số trang lọt vào explanation, Quét OCR và ranh giới trước khi đóng ZIP, Cấm ký tự U+E000–U+F8FF, Ký tự lỗi/công thức không rõ phải quay lại ảnh trang gốc

### Community 75 - "MathJax Highlight Controls"
Cohesion: 0.50
Nodes (5): Admin Feedback Aggregation, Feedback & Evaluation, Five-Star Ratings, Feedback API Endpoints, Feedback Groups

### Community 77 - "Body Typography"
Cohesion: 0.50
Nodes (4): Pillow, PyMuPDF, Python/code interpreter runtime, zipfile

### Community 78 - "Diagnostic PowerShell Helpers"
Cohesion: 0.50
Nodes (4): AI Concurrency Limiter, services/ai_router.py, Sequential Provider Failover, HTTPX

### Community 82 - "Document Processing Dependencies"
Cohesion: 0.50
Nodes (4): captureStudyTextSelection, generateStudyNoteFromSelection, Sổ tay lỗi sai, Sổ tay AI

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

### Community 96 - "MathJax Priority Rules"
Cohesion: 0.67
Nodes (3): Gatekeeper authentication, V-ACT Private Practice, vactApp

## Ambiguous Edges - Review These
- `Quy trình ảnh bắt buộc` → `REVIEW`  [AMBIGUOUS]
  docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md · relation: conceptually_related_to

## Knowledge Gaps
- **295 isolated node(s):** `Gatekeeper authentication`, `V-ACT Private Practice`, `Vàng Kim Học Thuật / gold #B48327`, `gold-tint #FBF6E9`, `JetBrains Mono` (+290 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 712 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **77 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `c()` connect `MathJax Layout Engine` to `VACT PDF Image Workflow`, `Gatekeeper Authentication`, `MathJax Output Tree`, `Administrative API Endpoints`, `MathJax Condition Parsing`, `MathJax XML Tree`, `MathJax Fencing Helpers`, `LaTeX Validation Repair`, `Apache License Terms`, `MathJax Expression Proofs`, `MathJax Speech Rules`, `MathJax Rule Parsing`, `PDF Passage Inventory`, `Realtime Redis Scaling`?**
  _High betweenness centrality (0.067) - this node is a cross-community bridge._
- **What connects `Gatekeeper authentication`, `V-ACT Private Practice`, `Vàng Kim Học Thuật / gold #B48327` to the rest of the system?**
  _295 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `MathJax Layout Engine` be split into smaller, more focused modules?**
  _Cohesion score 0.018018018018018018 - nodes in this community are weakly interconnected._
- **Why does `l()` connect `MathJax Condition Parsing` to `MathJax Layout Engine`, `MathJax Speech Navigation`, `VACT PDF Image Workflow`, `Image Audit Workflow`, `MathJax Output Tree`, `Administrative API Endpoints`, `MathJax XML Tree`, `MathJax Fencing Helpers`, `LaTeX Validation Repair`, `Apache License Terms`, `MathJax Speech Rules`, `AI Study Notes`, `Bundled Python Licenses`, `Groq Model Configuration`, `AI Tutor Features`?**
  _High betweenness centrality (0.046) - this node is a cross-community bridge._
- **Should `MathJax Speech Navigation` be split into smaller, more focused modules?**
  _Cohesion score 0.05906553041434029 - nodes in this community are weakly interconnected._
- **Why does `i()` connect `MathJax Fencing Helpers` to `MathJax Layout Engine`, `MathJax Speech Navigation`, `VACT PDF Image Workflow`, `MathJax Output Tree`, `Administrative API Endpoints`, `MathJax Condition Parsing`, `MathJax XML Tree`, `LaTeX Validation Repair`, `Apache License Terms`, `MathJax Speech Rules`, `MathJax Rule Parsing`, `Bundled Python Licenses`, `Bundled Windows Binary License`, `AI Tutor Features`, `KaTeX Protection`, `Image Audit Workflow`, `Feedback Administration`, `MathJax Child Nodes`, `Gemini Model Configuration`, `Academic Gold Color`, `Monospace Label Typography`, `Readable Prose Measure`, `PDF Region Boundaries`, `Configured Gemini Model`?**
  _High betweenness centrality (0.037) - this node is a cross-community bridge._

### Low-confidence Hints
_AMBIGUOUS edges — the extractor was unsure. Verify before acting on these._

- **What is the exact relationship between `Quy trình ảnh bắt buộc` and `REVIEW`?**
  _Edge tagged AMBIGUOUS (relation: conceptually_related_to) - confidence is low._