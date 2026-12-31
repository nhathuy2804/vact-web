# V-ACT Private Practice

[![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)](.python-version)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](requirements.txt)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20Render-18181B)](#chay-nhanh-danh-cho-nguoi-dung-pho-thong)
[![License: MIT](https://img.shields.io/badge/License-MIT-C83228.svg)](LICENSE)

Website luyện đề **V-ACT riêng tư** (Đánh giá năng lực ĐHQG TP.HCM — 120 câu / 150 phút) xây dựng trên **FastAPI + Alpine.js**, hỗ trợ chạy **1-Click Portable trên Windows & Linux** với dữ liệu **Local hoặc đồng bộ Cloud (Dropbox / OneDrive / Google Drive)**, hoặc triển khai cloud (**Supabase PostgreSQL + Render**).

---

<a id="chay-nhanh-danh-cho-nguoi-dung-pho-thong"></a>

## 📥 Dành cho người dùng phổ thông (Tải về & Chạy ngay)

Bạn **không cần cài đặt Python, Rclone hay bất kỳ công cụ lập trình nào**. Chỉ cần chọn đúng hệ điều hành bên dưới và làm theo từng bước.

### Windows 10/11 (Tải 1 file duy nhất)

> 👉 **[TẢI XUỐNG VACT_Launcher.bat (Windows 10/11)](https://github.com/nhathuy2804/vact-web/releases/download/v1.0.0/VACT_Launcher.bat)**

Hoặc tải bằng PowerShell:

```powershell
Invoke-WebRequest -Uri "https://github.com/nhathuy2804/vact-web/releases/download/v1.0.0/VACT_Launcher.bat" -OutFile "VACT_Launcher.bat"
```

1. **Mở file vừa tải (`VACT_Launcher.bat`)**
   - Bấm đúp để mở giao diện điều khiển (**không cần gõ lệnh terminal**).
   - *(Lưu ý: Nếu Windows hiện cảnh báo SmartScreen `"Windows protected your PC"`, hãy bấm **More info** → **Run anyway**.)*
2. **Thiết lập lần đầu (chỉ làm 1 lần duy nhất)**
   Trong cửa sổ **V-ACT Portable Launcher**:
   - **Chọn `Nơi lưu dữ liệu`:** `Local` (chỉ lưu trên máy), `Dropbox` (mặc định, dễ dùng), `OneDrive` hoặc `Google Drive` (cần tự tạo Client ID, cấu hình phức tạp hơn).
   - **Bước 1 — `1. Tải Python, Web & Rclone`:** Hệ thống tự tải mã nguồn web, bộ Python chạy sẵn và công cụ đồng bộ về thư mục `VACT-Portable`, đồng thời tạo biểu tượng **`V-ACT Web`** ngoài màn hình Desktop để lần sau mở nhanh.
   - **Bước 2 — `2. Đăng nhập Cloud`:** Trình duyệt tự bật lên để bạn đăng nhập tài khoản Cloud đã chọn và bấm **Cho phép (Allow)**. Nếu chọn `Local`, bỏ qua bước này.
     - *Bảo mật:* Với Google Drive, ứng dụng chỉ xin quyền `drive.file` — chỉ đọc/ghi dữ liệu do chính ứng dụng tạo trong thư mục `VACT-Data/vact.db`, không xem được các file cá nhân khác.
   - **Bước 3 — `3. Đặt mật khẩu Web (.env)`:** Nhập mật khẩu cổng vào Web và mật khẩu tài khoản Quản trị (`admin`), mỗi mật khẩu tối thiểu **5 ký tự**.
3. **Sử dụng hằng ngày**
   - Mở **`V-ACT Web`** trên Desktop → bấm **`Bật Web`** (Local) hoặc **`Bật Web & Kéo dữ liệu`** (Cloud).
   - Với Cloud, dữ liệu làm bài mới nhất (`vact.db`) tự động được kéo về máy và trình duyệt tự mở trang web. Bạn cũng có thể copy link **LAN** hiện trên màn hình để mở trên điện thoại/máy tính bảng chung mạng Wi-Fi.
   - Dùng nút **`Đẩy vact.db lên Cloud`** khi cần đưa file database từ máy lên Cloud thủ công.
   - **Khi dùng xong:** Bấm **`Tắt Web`** (Local) hoặc **`Tắt Web & Lưu lên Cloud`** (hoặc đóng cửa sổ Launcher) để tắt server an toàn và tự động lưu dữ liệu mới nhất lên Cloud.
   - Trong lúc tải/cài đặt hoặc đăng nhập, bấm **`Ngắt (Esc)`** để hủy thao tác đang chạy.

### Linux (Portable Launcher — amd64 + arm64)

Bạn **không cần cài đặt Python hay Rclone thủ công**. Chỉ cần tải 2 file dưới đây về cùng thư mục:

> 👉 **[TẢI VACT_Launcher_Linux.sh](https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.sh)**
> 👉 **[TẢI VACT_Launcher_Linux.py](https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.py)**

Hoặc tải bằng bash:

```bash
curl -L -o VACT_Launcher_Linux.sh "https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.sh"
curl -L -o VACT_Launcher_Linux.py "https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.py"
chmod +x VACT_Launcher_Linux.sh
./VACT_Launcher_Linux.sh
```

Sau đó thao tác giống hệt 3 bước trên Windows (`1. Tải Python, Web & Rclone` → `2. Đăng nhập Cloud` nếu dùng Cloud → `3. Đặt mật khẩu Web (.env)` → `Bật Web` / `Tắt Web & Lưu lên Cloud`). Launcher tự cung cấp Python 3.12 portable vào `VACT-Portable`, tải web + Rclone và tạo shortcut `V-ACT Web.desktop`. Chi tiết kỹ thuật xem mục [Linux Portable Launcher](#linux-portable-launcher).

---

> 💡 **Các phần bên dưới dành cho người dùng nâng cao / lập trình viên** muốn tìm hiểu kiến trúc, stack công nghệ, quy trình phát triển, kiểm thử, nhập đề và deploy cloud.

## Mục lục

- [1. Tính năng nổi bật](#1-tính-năng-nổi-bật)
- [2. Công nghệ sử dụng (Technology Stack)](#2-công-nghệ-sử-dụng-technology-stack)
- [3. Kiến trúc hệ thống (Project Architecture)](#3-kiến-trúc-hệ-thống-project-architecture)
- [4. Cấu trúc thư mục (Project Structure)](#4-cấu-trúc-thư-mục-project-structure)
- [5. Bắt đầu nhanh cho lập trình viên (Getting Started)](#5-bắt-đầu-nhanh-cho-lập-trình-viên-getting-started)
- [6. Cơ chế Portable Launcher (Windows & Linux)](#6-cơ-chế-portable-launcher-windows--linux)
- [7. Deploy Cloud (Supabase + Render Free) & SEO](#7-deploy-cloud-supabase--render-free--seo)
- [8. Cấu hình AI & Chống lỗi KaTeX](#8-cấu-hình-ai--chống-lỗi-katex)
- [9. Nhập đề (PDF Vision & ZIP Offline)](#9-nhập-đề-pdf-vision--zip-offline)
- [10. Quy trình phát triển (Development Workflow)](#10-quy-trình-phát-triển-development-workflow)
- [11. Tiêu chuẩn code & thiết kế (Coding Standards)](#11-tiêu-chuẩn-code--thiết-kế-coding-standards)
- [12. Kiểm thử (Testing) & Kiểm tra sau deploy](#12-kiểm-thử-testing--kiểm-tra-sau-deploy)
- [13. Vận hành, giới hạn gói miễn phí & Bảo mật](#13-vận-hành-giới-hạn-gói-miễn-phí--bảo-mật)
- [14. Đóng góp (Contributing) & Tài liệu liên quan](#14-đóng-góp-contributing--tài-liệu-liên-quan)
- [15. Lịch sử phiên bản (Changelog)](#15-lịch-sử-phiên-bản-changelog)
- [16. Giấy phép (License)](#16-giấy-phép-license)

---

## 1. Tính năng nổi bật

### Làm đề, luyện tập theo sách và môn "Khác"
- **Thư viện đề**: gồm 2 tab con **Luyện full đề** và **Luyện từng phần** (Tiếng Việt 1–30, Tiếng Anh 31–60, Toán học 61–90, Tư duy khoa học 91–120). Mỗi câu đúng 10 điểm (đề chuẩn 120 câu tối đa 1.200 điểm). Đề luyện riêng trong sách không nằm ở Thư viện đề.
- **Luyện tập theo sách**: tab riêng **Luyện tập** tổ chức theo Sách (ảnh bìa tải thủ công) → Mục lục 3 cấp (số La mã → số thường → chữ cái thường) → danh sách bài luyện riêng trong mục. Đề luyện riêng mặc định gắn nhãn nguồn **Đề luyện tập** để lọc nhanh khi tạo phòng Coop.
- **Hỗ trợ môn "Khác" (`subject="Khác"`)**: cho phép lưu đề luyện ngoài 4 môn V-ACT (ví dụ Toán/Lý/Hóa thi THPT) với **nhãn/phân môn tự do** và **bắt buộc gắn vào Sách luyện tập** (`book_id`). Server tự ép `counts_for_ranking=false`, loại hoàn toàn khỏi Dashboard và Bảng xếp hạng (vẫn hiện ở Lịch sử và thẻ đề), và hiển thị thêm kết quả quy đổi tam suất **thang 10 điểm** (thay vì thang 300 như đề luyện riêng 4 môn).
- **Phòng thi cá nhân**: giao diện bố cục **9/3** có thanh tiến độ, đồng hồ đếm ngược 150 phút, màn hình bắt đầu/tạm dừng, phiếu trả lời OMR chia 4 nhóm (giới hạn chiều cao `75dvh` trên desktop, cuộn nội bộ gồm cả chú thích), đánh dấu & lọc câu phân vân, bảng trắng kèm highlight, tự động nộp khi hết giờ.
- **Lưu nháp & đồng bộ đa thiết bị**: tự lưu `localStorage` và đồng bộ server (`GET/PUT/DELETE /api/exams/{exam_id}/draft`) theo từng user + đề + phạm vi (gồm đáp án, câu phân vân, highlight, nét vẽ bảng trắng). Card đề hiện tag **Đang làm dở · x/y câu**. Nút **Lưu nháp rời đi** lưu localStorage trước và chuyển thẳng về thư viện (không bị kẹt popup tạm dừng).
- **Tự động chấm lại khi sửa/xóa đề**: khi Admin sửa đáp án đúng, đổi section hoặc xóa câu hỏi, backend tự động chạy `_regrade_exam_submissions` và `_regrade_exam_mistakes` để cập nhật điểm, mẫu số, `section_scores`, Dashboard, BXH và Sổ tay lỗi sai cho mọi bài nộp (kể cả bài Coop có lưu scoped question numbers).
- **Nguồn/nhãn đề & Báo lỗi**: Admin tự tạo thẻ nguồn (ví dụ `Empire`) để lọc đề; nút **Báo sai** trên từng câu gửi kèm tên đề và số câu về trang Quản trị.

### Coop – phòng làm đề chung thời gian thực
- Tạo/tham gia phòng bằng mã 6 ký tự; chủ phòng giới hạn 2–10 thành viên, chọn đề theo nhãn nguồn và phạm vi luyện (toàn đề hoặc từng phần).
- Đồng bộ đáp án qua **WebSocket** (`/ws/coop/{room_id}`) với heartbeat 25 giây, TTL 180 giây; polling 5 giây chỉ là phương án dự phòng. Hỗ trợ chuyển quyền chủ phòng tự động khi chủ phòng mất kết nối.
- Chat chung có AI streaming (`ai_delta`); khi kết thúc hoặc hết giờ, backend chấm phiếu chung (lưu scoped question numbers để tương thích regrade), ghi lịch sử và cập nhật sổ tay lỗi sai riêng từng người.

### Trợ lý AI, Sổ tay & Dashboard
- **Gia sư AI theo ngữ cảnh câu hỏi**: gõ "Giải câu 61", backend tra câu hỏi, đáp án chính thức và lời giải gốc từ DB (API tải đề về trình duyệt luôn loại bỏ `correct_answer` và `explanation`). Mặc định chỉ gửi văn bản; tick **Kèm ảnh câu hỏi** để gửi tối đa 4 ảnh sang model thị giác.
- **Sổ tay AI**: bôi chọn văn bản trong câu hỏi/phương án (tối đa 800 ký tự) hoặc mở tab **Lưu ghi chú AI** (`POST /api/ai-notes/preview`) để AI tạo 4 trường `expression`, `meaning_vi`, `usage`, `example`. Lưu bảng `ai_study_notes`, hỗ trợ lọc theo phần, sửa/xóa từng mục và xóa hàng loạt (`POST /api/ai-notes/batch-delete`).
- **Sổ tay lỗi sai**: gom câu sai, bỏ trống hoặc đánh dấu phân vân; làm đúng và bỏ đánh dấu thì tự gỡ. Lọc theo phần/trạng thái, đánh dấu **Đã nắm vững**, ghi chú cá nhân và xóa hàng loạt (`POST /api/mistakes/batch-delete`).
- **Dashboard & Bảng xếp hạng**: biểu đồ radar độ chính xác 4 phần và BXH trung bình chuẩn hóa % (quy đổi thang 1.200 điểm). Nhập đề tách 2 tab **Nhập đề chuẩn** (mặc định tick `counts_for_ranking`) và **Nhập đề luyện riêng** (mặc định không tick). Chỉ đề gắn cờ **Tính bảng xếp hạng** (và scope `full`) mới tính vào BXH và Điểm TB `/1.200`.

### Lịch sử & Góp ý
- Xóa từng lượt làm bài (`DELETE /api/submissions/{id}`) hoặc xóa toàn bộ (`DELETE /api/submissions`) chỉ trong phạm vi tài khoản hiện tại; không làm mất ghi chú AI.
- Tab **Góp ý & Đánh giá** (chấm 5 sao, phân nhóm, theo dõi phản hồi Admin) và tab **Tổng hợp Góp ý** cho Admin (KPI, lọc nhóm/trạng thái, đổi trạng thái, trả lời, xóa).

---

## 2. Công nghệ sử dụng (Technology Stack)

| Lớp | Công nghệ | Phiên bản / Ghi chú |
|---|---|---|
| **Backend** | Python | `3.12.8` (`.python-version` / Render); Windows portable dùng `python-3.14.10-embed-amd64` |
| **Web Framework** | FastAPI + Uvicorn | `fastapi>=0.115.0,<1.0`, `uvicorn[standard]>=0.30.6,<1.0` |
| **Database & ORM** | SQLAlchemy + psycopg 3 | `sqlalchemy>=2.0.35,<3.0`, `psycopg[binary]>=3.2.0,<4.0` (SQLite local / Supabase PostgreSQL prod) |
| **Validation & Security** | Pydantic, Cryptography, SlowAPI, python-dotenv | `pydantic>=2.9.0`, `cryptography>=42.0.0` (Fernet), `slowapi>=0.1.9`, `python-dotenv>=1.0.1` |
| **HTTP Client** | httpx | `httpx>=0.27.2,<1.0` (gọi API LLM đa nhà cung cấp) |
| **Realtime Scaling** | WebSocket + Redis Pub/Sub (tùy chọn) | Tích hợp trong `services/coop_realtime.py`, kích hoạt khi có `REDIS_URL` |
| **Frontend SPA** | HTML + Alpine.js + Tailwind CSS | `alpinejs@3.14.1`, Tailwind CSS (CDN), thiết kế *Sơn Mài & Triện Chu Sa* (`DESIGN.md`) |
| **Toán & Markdown** | KaTeX, MathJax, Marked.js, DOMPurify | `katex@0.19.1` (jsDelivr → unpkg → local `static/mathjax/`), `marked@18.1.2`, `dompurify@3.4.17` |
| **Typography** | Google Fonts | `Be Vietnam Pro` & `JetBrains Mono` (`tabular-nums`) |
| **AI Providers** | Gemini, Groq, OpenRouter, xKiro | Điều phối qua `services/ai_router.py` (queue, failover, streaming, Vision) |
| **Portable & Sync** | PowerShell/WinForms, Python/Tkinter, `uv`, Rclone | `VACT_Launcher.bat` (Windows), `VACT_Launcher_Linux.sh`/`.py` (Linux), Rclone (fallback `v1.76.0`) |
| **Deploy** | Render Blueprint (`render.yaml`) + Supabase | Web Service Free (`--workers 1`, health check `/healthz`) |

---

## 3. Kiến trúc hệ thống (Project Architecture)

Ứng dụng sử dụng kiến trúc **monolith mô-đun hóa gọn nhẹ**: một tiến trình FastAPI phục vụ cả SPA tĩnh (`templates/index.html`) lẫn REST API / WebSocket, kết hợp 4 dịch vụ chuyên trách trong `services/`.

```mermaid
flowchart LR
    subgraph Client["Trình duyệt (Desktop / Mobile)"]
        SPA["SPA Alpine.js + Tailwind\nKaTeX / MathJax fallback\nMarked + DOMPurify"]
        LS["localStorage\n(Nháp tức thời)"]
    end

    subgraph Server["FastAPI Backend (--workers 1)"]
        APP["app.py\nRoutes, Auth, ORM (16 models),\nMigration, ZIP Import, Regrade"]
        AIR["services/ai_router.py\nQueue, Failover, Streaming, Vision"]
        COOP["services/coop_realtime.py\nWebSocket Manager"]
        LG["services/latex_guard.py\nSanitize & Validate LaTeX"]
        PDFN["services/pdf_normalizer.py\nAudit PDF Vision chunks"]
    end

    subgraph Data["Lưu trữ & Realtime"]
        DB[("SQLite (local / Portable)\nhoặc Supabase PostgreSQL")]
        REDIS[("Redis Pub/Sub\n(Tùy chọn multi-worker)")]
    end

    subgraph External["Dịch vụ ngoài & Đồng bộ"]
        LLM["Gemini / Groq /\nOpenRouter / xKiro"]
        RCLONE["Launcher + Rclone\n(Dropbox / OneDrive / GDrive)"]
    end

    SPA <-->|"REST API + WebSocket"| APP
    SPA <--> LS
    APP --> AIR
    APP --> COOP
    AIR --> LG
    AIR --> PDFN
    APP <--> DB
    COOP <-->|"khi có REDIS_URL"| REDIS
    AIR <--> LLM
    RCLONE <-->|"Pull / Push VACT-Data/vact.db"| DB
```

### Các model SQLAlchemy chính (16 bảng trong `app.py`)
- **Hệ thống & tài khoản:** `SystemSetting`, `User`, `Feedback`.
- **Đề thi & sách luyện tập:** `ExamSource`, `PracticeBook`, `PracticeTocEntry`, `Exam` (gồm `counts_for_ranking`, `subject`, `book_id`, `toc_id`).
- **Làm bài & học tập:** `Submission` (kèm `scope_name`), `ExamDraft`, `Mistake`, `AIStudyNote`, `AICachedResponse`.
- **Coop realtime:** `CoopRoom`, `CoopRoomMember`, `CoopRoomAnswer`, `CoopRoomMessage`.

> Toàn bộ bảng và cột bổ sung được tạo/migrate **idempotent** ngay khi app khởi động — không cần chạy lệnh SQL thủ công.

---

## 4. Cấu trúc thư mục (Project Structure)

```text
vact-web/
├── app.py                              # FastAPI app, 16 SQLAlchemy models, routes, migration, import đề, regrade
├── services/
│   ├── __init__.py                     # Lazy exports (PEP 562) tránh circular import với app.py
│   ├── ai_router.py                    # Hàng chờ, failover provider, streaming, Vision
│   ├── coop_realtime.py                # WebSocket Coop + Redis Pub/Sub tùy chọn
│   ├── latex_guard.py                  # Sanitize/validate LaTeX trước khi render KaTeX
│   └── pdf_normalizer.py               # Chuẩn hóa + audit câu hỏi sau khi AI đọc PDF
├── templates/
│   └── index.html                      # SPA Alpine.js (HTML + CSS + JS inline)
├── static/
│   ├── mathjax/                        # Bundle MathJax local dự phòng khi CDN KaTeX lỗi
│   ├── favicon.*, apple-touch-icon.png, android-chrome-*.png, og-image.png, site.webmanifest
│   └── vact-logo-1024.png
├── python/
│   └── python-3.14.10-embed-amd64/     # Python Embeddable cho Windows Portable (không dùng trên Linux)
├── VACT_Launcher.bat                   # Launcher GUI Windows (PowerShell/WinForms)
├── VACT_Launcher_Linux.sh              # Entrypoint tải uv / kiểm tra môi trường Linux
├── VACT_Launcher_Linux.py              # Launcher GUI Linux (Python/Tkinter)
├── vact-exam-package/                  # Git submodule → nhathuy2804/vact-exam-package
├── docs/
│   └── superpowers/
│       ├── specs/                      # Spec thiết kế (Linux launcher, practice books, regrade & môn Khác)
│       └── plans/                      # Kế hoạch triển khai chi tiết
├── test_exam_drafts.py                 # Kiểm thử nháp đồng bộ server & cô lập user/scope
├── test_exam_regrade.py                # Kiểm thử chấm lại submission/mistake & môn Khác
├── test_latex_guard.py                 # Kiểm thử sanitize/validate LaTeX & retry AI tutor
├── test_pdf_normalizer.py              # Kiểm thử chuẩn hóa câu hỏi PDF Vision
├── test_practice_books.py              # Kiểm thử sách luyện tập & mục lục 3 cấp
├── test_review_fixes.py                # Kiểm thử gate, idempotent submit, Coop, feedback, route checks
├── test_study_notes_markdown.py        # Kiểm thử ghi chú AI Markdown
├── test_zip_import_and_ranking.py      # Kiểm thử nhập ZIP & logic tính bảng xếp hạng
├── test_vact_launcher_linux.py         # Kiểm thử Linux launcher + kiểm chứng tài liệu README
├── requirements.txt
├── render.yaml                         # Render Blueprint
├── .python-version                     # 3.12.8
├── .env.example                        # Mẫu biến môi trường (không commit .env thật)
├── .gitmodules
├── .gitignore
├── DESIGN.md                           # Design system "Sơn Mài & Triện Chu Sa"
├── LICENSE                             # MIT License
└── README.md
```

---

## 5. Bắt đầu nhanh cho lập trình viên (Getting Started)

### Yêu cầu tiên quyết
- **Python 3.12.x** (khuyến nghị khớp với `.python-version` là `3.12.8`).
- `git` (tùy chọn `--recurse-submodules` nếu muốn kéo luôn `vact-exam-package`).
- `node` (tùy chọn, dùng khi kiểm tra cú pháp JS inline trong `templates/index.html`).

### Cài đặt & chạy local trên Windows (PowerShell)

```powershell
git clone --recurse-submodules https://github.com/nhathuy2804/vact-web.git
cd vact-web

py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Tạo `SECRET_KEY` ngẫu nhiên rồi điền vào `.env` cùng `SITE_PASSWORD` và `ADMIN_PASSWORD` (mỗi mật khẩu tối thiểu 5 ký tự):

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Khởi động server:

```powershell
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000`. Với mặc định `DATABASE_URL=sqlite:///./vact.db`, file SQLite sẽ được tự tạo trong thư mục dự án.

### Cài đặt & chạy local trên Linux / macOS

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

---

## 6. Cơ chế Portable Launcher (Windows & Linux)

### Windows (`VACT_Launcher.bat`)
- **Bốn chế độ lưu dữ liệu:** `Local`, `Dropbox` (mặc định), `OneDrive`, `Google Drive`. Lựa chọn lưu tại `VACT-Portable/storage_mode.txt`; chế độ `Local` không cần đăng nhập Cloud.
- **Không cần cài Python:** `VACT_Launcher.bat` (WinForms chạy qua PowerShell tích hợp trên Windows) tải repo (`main.zip`), tách phần web vào `VACT-Portable/vact-web/` và dùng bộ **Python Embeddable** đi kèm repo (`python-3.14.10-embed-amd64/`) đã cài sẵn `requirements.txt`.
- **Không cần cài Rclone thủ công:** tự tải bản `rclone` mới nhất từ GitHub Releases (fallback `v1.76.0`) vào `VACT-Portable/rclone/`.
- **Đăng nhập Cloud:** Dropbox/OneDrive dùng remote chung `vactcloud`; Google Drive dùng remote `gdrive` với `scope=drive.file` (chỉ đọc/ghi file do chính ứng dụng tạo trong `VACT-Data/vact.db`, cần Client ID/Secret do người dùng tự tạo).
- **Đồng bộ 2 chiều SQLite (`vact.db`):**
  1. **Bật Web:** với Cloud, kéo `vact.db` từ `<remote>:VACT-Data/vact.db` về máy rồi chạy `uvicorn app:app --host 0.0.0.0 --port 8000` (ẩn terminal), hiển thị URL `127.0.0.1:8000` và IPv4 LAN.
  2. **Tắt Web:** dừng `uvicorn` an toàn rồi đẩy `vact.db` lên `<remote>:VACT-Data/` (Cloud) hoặc giữ nguyên trên máy (Local).
  3. **Thủ công:** nút **Đẩy vact.db lên Cloud** (hoặc **Nộp vact.db vào local**) khi cần thay file database.
- **Hủy thao tác dài:** nút **Ngắt (Esc)** hủy tải/cài đặt/đăng nhập giữa chừng.

<a id="linux-portable-launcher"></a>

### Linux (`VACT_Launcher_Linux.sh` + `VACT_Launcher_Linux.py`)
Bản Linux là launcher riêng (Python/Tkinter), **không thay đổi** `VACT_Launcher.bat` hay ứng dụng web.

- **Yêu cầu hệ thống:**
  - Linux amd64 hoặc Linux arm64 (`amd64 + arm64`; kiến trúc khác báo lỗi rõ ràng).
  - Không dùng `sudo`/`apt`, không cài gói hệ thống, **không cần cài Python hệ thống** và không thay thế `python3` hệ thống.
  - Thứ tự chọn Python: `python3.12` ưu tiên; `python3` chỉ chấp nhận nếu `python3.12 -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)'` thành công; nếu không có, launcher tự cài CPython 3.12.x portable vào `VACT-Portable/python` qua `uv` (`curl`/`wget`) + `python-build-standalone`.
  - Tk/Tcl dùng thư viện chia sẻ hệ thống (`python3-tk` trên Debian/Ubuntu, hoặc `tk`/`tcl` tương đương), `xdg-open` để mở trình duyệt, và màn hình hiển thị (X11/Wayland).
  - Gói Python Embedded Windows (`python-3.14.10-embed-amd64`) **không được dùng trên Linux**; Linux dùng CPython 3.12 riêng biệt trong `VACT-Portable/python`.
- **Tải về & vận hành:**
  - Tải `VACT_Launcher_Linux.sh` và `VACT_Launcher_Linux.py` cùng thư mục, chạy `chmod +x VACT_Launcher_Linux.sh && ./VACT_Launcher_Linux.sh`.
  - Nút **`1. Tải Python, Web & Rclone`** cung cấp Python 3.12 portable, tải web, tạo `venv`, cài `requirements.txt`, tải **Rclone** (`linux-amd64` / `linux-arm64`) vào `VACT-Portable/rclone/` và tạo shortcut `V-ACT Web.desktop`.
  - Hỗ trợ cùng 4 chế độ `Local`, `Dropbox` (mặc định), `OneDrive`, `Google Drive` (`scope=drive.file`, đồng bộ `VACT-Data/vact.db`), nút **`Ngắt (Esc)`**, **`Tắt Web & Lưu lên Cloud`**.
- **An toàn dữ liệu SQLite:**
  - Khi dừng/đóng, launcher gộp **WAL** (`vact.db-wal`, `vact.db-shm`), kiểm tra toàn vẹn, sao lưu **`.prev`** trước khi thay thế, và giữ **`.pull`** (`vact.db.pull`) / `vact.db.prev` an toàn nếu thao tác lỗi (không tự khôi phục `.prev`).
  - `.env` chỉ chỉnh sửa khi server đã dừng. `DATABASE_URL` giữ nguyên `sqlite:///./vact.db`.
  - Không commit `.env`, `vact.db`, `vact.db.prev`, `vact.db.pull`, `vact.db-wal`, `vact.db-shm`, `rclone.conf`, `oauth_client.json`, `*.desktop`.

---

## 7. Deploy Cloud (Supabase + Render Free) & SEO

### A. Database: Supabase PostgreSQL
1. Tạo project PostgreSQL trên Supabase → **Connect** → chọn **Session pooler** và sao chép nguyên connection string.
2. Thay `[YOUR-PASSWORD]` bằng mật khẩu database (URL-encode các ký tự đặc biệt `@`, `#`, `?`, `&`, dấu cách).
3. Đặt chuỗi đó làm `DATABASE_URL` trên Render (không dùng `anon key`, `service_role key` hay Project URL).

```text
postgresql://postgres.PROJECT_REF:DB_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
```

Ứng dụng tự chuyển `postgresql://` thành `postgresql+psycopg://` (psycopg 3). Session pooler tương thích host IPv4-only.

### B. Tạo dịch vụ Render (Blueprint)
1. Push mã nguồn lên **private GitHub repository** (đặt `render.yaml` ở root; không commit `.env`, `*.db`, API key).
2. Render Dashboard → **New → Blueprint** → kết nối repository và branch.
3. Nhập các biến môi trường bắt buộc (`sync: false`):
   - `DATABASE_URL`: Supabase Session Pooler URL.
   - `SITE_PASSWORD`: mật khẩu cổng web (tối thiểu 5 ký tự).
   - `ADMIN_PASSWORD`: mật khẩu admin ban đầu (tối thiểu 5 ký tự).
   - `GEMINI_API_KEY` (hoặc provider AI khác nếu muốn bật AI).
4. Giữ cố định `SECRET_KEY` do Render tự sinh.
5. Nếu tạo **Web Service** thủ công thay vì Blueprint:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips="*"`
   - Health Check Path: `/healthz`

> **Quan trọng:** giữ `--workers 1`. Nếu chạy nhiều worker/instance phải cấu hình `REDIS_URL` (Upstash / Redis Cloud / self-hosted) để bật Redis Pub/Sub cho Coop WebSocket.

### C. Đăng nhập lần đầu & Nâng cấp từ bản ZIP cũ
- Mở URL `*.onrender.com`, nhập `SITE_PASSWORD`, đăng nhập `admin` (hoặc `ADMIN_USERNAME`) / `ADMIN_PASSWORD`.
- Khi nâng cấp từ bản cũ: giữ nguyên Supabase project và `DATABASE_URL` Session pooler; nếu mật khẩu cũ là mặc định (`admin123` / `vact2026`) hoặc dưới 5 ký tự thì bắt buộc đặt mới qua env; giữ nguyên `SECRET_KEY` để giải mã API key đã mã hóa Fernet.

### D. SEO, Favicon & Google Search Console
Website tích hợp sẵn favicon đa kích thước, Open Graph 1200×630, `robots.txt`, `sitemap.xml` và `site.webmanifest`.
1. Mở Google Search Console → **Add property → URL prefix** → nhập URL `https://TEN-DICH-VU.onrender.com/`.
2. Chọn **HTML tag**, sao chép riêng giá trị `content` của `google-site-verification` → khai báo biến `GOOGLE_SITE_VERIFICATION` trên Render.
3. Sau khi deploy lại và nhấn **Verify**, gửi sitemap `https://TEN-MIEN/sitemap.xml`.

---

## 8. Cấu hình AI & Chống lỗi KaTeX

Có thể khai báo API key qua `.env` / Render Environment hoặc **Quản trị → Cấu hình hệ thống**. Key được mã hóa **Fernet** trong bảng `system_settings` (API chỉ trả trạng thái đã/chưa cấu hình).

| Provider | Tác vụ | Model mặc định |
|---|---|---|
| Gemini | Chat / Vision chính | `gemini-3.8-flash` |
| Gemini | Chat / Vision dự phòng | `gemini-3.6-flash` |
| Groq | Chat chính | `openai/gpt-oss-120b` |
| Groq | Chat dự phòng | `qwen/qwen3.8-27b` |
| OpenRouter | Chat | `openai/gpt-oss-120b` |
| OpenRouter | Vision | `google/gemini-3.8-flash` |
| xKiro | Chat / Vision (nếu key có quyền) | `google/gemini-3.8-flash` |

- **Hàng chờ & giới hạn:** mặc định tối đa `AI_CHAT_CONCURRENCY=3` và `AI_VISION_CONCURRENCY=1` (chờ tối đa 12s chat / 15s PDF trước khi trả 503). Mỗi tài khoản (trừ Admin) có hạn mức **150 lượt AI/ngày** (`AI_DAILY_USER_LIMIT`); endpoint ghi chú AI giới hạn 20 req/phút; Vision chỉ route đến provider hỗ trợ ảnh.
- **Streaming Coop:** provider tương thích OpenAI (Groq, xKiro, OpenRouter) phát từng đoạn `ai_delta` qua WebSocket; Gemini hiện trả non-streaming.
- **Chống lỗi KaTeX (4 lớp):**
  1. KaTeX tải từ jsDelivr kèm SRI → tự chuyển unpkg cùng phiên bản → fallback MathJax local (`static/mathjax/`).
  2. Tách TeX thành placeholder trung tính **trước** khi parse Markdown.
  3. `services/latex_guard.py` tự sửa lỗi phổ biến (cân `{}`, `\left`/`\right`, `align` → `aligned`, `\mathscr` → `\mathcal`, gỡ backtick bọc công thức).
  4. `validate_latex` kiểm tra lỗi và nhắc model xuất lại tối đa 1 lần (chỉ thay thế nếu ít lỗi hơn).
- **Quan trọng:** `SECRET_KEY` vừa ký token đăng nhập vừa sinh khóa Fernet mã hóa API key — mất/đổi sẽ phải nhập lại API key.

---

## 9. Nhập đề (PDF Vision & ZIP Offline)

### 9.1. Nhập PDF bằng AI Vision
- Mở **Quản trị → Nhập / Chỉnh sửa đề**, chọn nguồn PDF: `combined` (đề + lời giải), `question` (chỉ đề), `solution` (chỉ lời giải).
- Quét theo cửa sổ **2 trang chồng lấn 1 trang** (1–2, 2–3, 3–4...) để giữ trọn câu hỏi vắt trang (đánh đổi: N trang tốn tối đa N−1 lượt Vision). Nếu hai batch lệch đáp án sẽ gắn cờ `answer_conflict`.
- `services/pdf_normalizer.py` làm sạch tiền tố câu, HTML entity, chuyển gạch chân sang LaTeX và gắn `quality_issues` / `needs_review` (lọc nhanh bằng **Chỉ câu cần sửa**).
- Ngân sách mặc định `VISION_TOTAL_BUDGET_SECONDS=300`, timeout mỗi provider `60s`, giới hạn output `VISION_MAX_OUTPUT_TOKENS=8192` (tự retry 90% ngân sách nếu OpenRouter báo credit thấp hơn, tối thiểu 1.024 token). Lỗi vĩnh viễn (400/401/402/403/404/413/422) loại provider khỏi các vòng sau; có nút **Thử lại từ trang X–Y**.

### 9.2. Nhập đề từ ZIP không cần AI API
Bộ công cụ tạo gói (plugin agent, prompt V3 và script đóng ZIP) nằm tại repo chính thức [nhathuy2804/vact-exam-package](https://github.com/nhathuy2804/vact-exam-package) — tải ZIP trực tiếp tại [`master.zip`](https://github.com/nhathuy2804/vact-exam-package/archive/refs/heads/master.zip) (web không còn tự lưu bản ZIP nội bộ).

Cấu trúc tối thiểu:

```text
vact-exam-package.zip
├── manifest.json
├── questions.json
└── images/
    ├── question_061.webp
    └── question_093.png
```

Ví dụ `manifest.json`:

```json
{
  "format": "vact-exam-package",
  "version": 1,
  "title": "Đề V-ACT số 1",
  "description": "Mô tả đề",
  "duration_minutes": 150,
  "total_questions": 120,
  "questions_file": "questions.json",
  "source": "Tên nguồn/tài liệu tham khảo"
}
```

- **Quy tắc dữ liệu:** đề chuẩn 120 câu chia 1–30 `Tiếng Việt`, 31–60 `Tiếng Anh`, 61–90 `Toán học`, 91–120 `Tư duy khoa học`. Đề luyện riêng tối đa 300 câu. Gói khai `subject: "Khác"` phải đặt `counts_for_ranking: false` và gắn vào Sách luyện tập khi lưu.
- **Giới hạn bảo vệ server:** ZIP ≤ 25 MB, giải nén ≤ 35 MB, ≤ 300 file, mỗi ảnh ≤ 1,05 MB (tổng ảnh ≤ 16 MB), dữ liệu đề sau khi gắn Base64 ≤ 25 MB. Hỗ trợ WebP/PNG/JPEG (kiểm tra signature file); từ chối symlink, file mã hóa mật khẩu, tỷ lệ nén bất thường.
- **Kiểm soát chất lượng OCR/LaTeX (`validate_exam_questions`):** từ chối ký tự Private Use Area, phương án dính lời giải/đoạn dẫn, lời giải dính câu sau, lời giải Toán thiếu delimiter LaTeX.
- Prompt tham khảo (bản chuẩn trong submodule): [`VACT_ZIP_AI_PROMPT_V3_VI.txt`](vact-exam-package/skills/vact-exam-package/prompts/VACT_ZIP_AI_PROMPT_V3_VI.txt) và [`VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md`](vact-exam-package/skills/vact-exam-package/references/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md).

---

## 10. Quy trình phát triển (Development Workflow)

- **Nhánh & commit:** nhánh chính là `main` (các tính năng lớn phát triển trên nhánh riêng rồi merge, ví dụ `linux-portable-launcher`). Commit theo tiền tố Conventional Commits (`feat:`, `fix:`, `chore:`, `docs:`).
- **Tài liệu thiết kế trước khi code:** các thay đổi lớn được ghi spec và kế hoạch trong `docs/superpowers/specs/` và `docs/superpowers/plans/`.
- **Submodule `vact-exam-package`:** mọi cập nhật skill/rule/script đóng gói đề phải sửa tại repo chính [`nhathuy2804/vact-exam-package`](https://github.com/nhathuy2804/vact-exam-package), không sửa lệch trong web.
- **Cập nhật bản đang deploy (Render):** không tạo service mới; giữ nguyên `.env`, `DATABASE_URL`, `SECRET_KEY` và các API key:

```powershell
git status
git add .
git commit -m "feat: mô tả thay đổi"
git push origin main
```

---

## 11. Tiêu chuẩn code & thiết kế (Coding Standards)

- **Bảo mật dữ liệu & bí mật:**
  - Không bao giờ commit `.env`, `*.db`, `rclone.conf`, `oauth_client.json`, `*.desktop`, `VACT-Portable/` hoặc API key (đã chặn trong `.gitignore`).
  - API tải đề về trình duyệt **không được** trả `correct_answer` và `explanation`.
  - Mật khẩu cổng lưu hash SHA-256 trong RAM; API key lưu mã hóa Fernet; CSP/HSTS/`X-Frame-Options`/`nosniff`/Referrer-Policy/Permissions-Policy và rate-limit cổng (10/phút) & đăng nhập (8/phút) luôn bật.
- **Kiến trúc backend:**
  - Giữ các module trong `services/` lazy-export qua `services/__init__.py` (PEP 562) để tránh circular import khi `app.py` nạp module lá.
  - Mọi thay đổi schema dùng migration cộng thêm (additive) & **idempotent** ngay trong luồng khởi động `app.py` (`ALTER TABLE ... ADD COLUMN` khi thiếu), giữ nguyên dữ liệu cũ.
  - Mọi luồng lưu/sửa/import đề phải chạy qua `validate_exam_questions` và chấm lại (`_regrade_exam_submissions` / `_regrade_exam_mistakes`).
- **Thiết kế giao diện (`DESIGN.md` — *Sơn Mài & Triện Chu Sa*):**
  - Bảng màu chuẩn: Đỏ Chu Sa `#C83228`, Đen Sơn Mài `#18181B`, Vàng Kim `#B48327`, Xanh Ngọc `#1F7A5C`, Giấy Dó `#FBF9F5`.
  - Dùng `Be Vietnam Pro` cho nội dung và `JetBrains Mono` (`tabular-nums`) cho đồng hồ, số câu và bảng điểm.
  - Chiều cao theo viewport ưu tiên đơn vị `dvh` (tránh tràn trên màn hình thấp/mobile); input trên mobile tối thiểu `16px` tránh iOS tự zoom.

---

## 12. Kiểm thử (Testing) & Kiểm tra sau deploy

### Chạy unit test & kiểm tra cú pháp

```powershell
# Kiểm tra cú pháp Python
python -m py_compile app.py services\ai_router.py services\coop_realtime.py services\latex_guard.py services\pdf_normalizer.py

# Chạy toàn bộ test suite (unittest)
python -m unittest discover -p "test_*.py" -v
```

### Danh sách bộ kiểm thử

| File kiểm thử | Phạm vi bao phủ |
|---|---|
| `test_exam_drafts.py` | Nháp lưu server, tag *Đang làm dở*, cô lập theo user/scope |
| `test_exam_regrade.py` | Chấm lại `Submission` & `Mistake` khi sửa/xóa đề, môn "Khác" |
| `test_latex_guard.py` | Sanitize/validate LaTeX & retry nhắc AI tutor |
| `test_pdf_normalizer.py` | Chuẩn hóa & audit câu hỏi sau khi AI đọc PDF |
| `test_practice_books.py` | Sách luyện tập, mục lục 3 cấp & tách khỏi Thư viện đề |
| `test_review_fixes.py` | Gate mật khẩu, idempotent submit, Coop, feedback, route async |
| `test_study_notes_markdown.py` | Ghi chú AI định dạng Markdown |
| `test_zip_import_and_ranking.py` | Nhập gói ZIP & quy tắc tính bảng xếp hạng |
| `test_vact_launcher_linux.py` | Linux Portable Launcher, SQLite WAL/pull/prev & kiểm tra `README.md` |

> **Giới hạn kiểm thử:** các bài test AI dùng mock/SSE giả lập (chưa gọi API key thật trên production); kiểm thử cú pháp JS inline nên chạy thêm bằng `node --check` sau khi sửa `templates/index.html`.

### Checklist kiểm tra nhanh sau deploy
1. `GET /healthz` trả `ok: true` và `database: connected` (dùng `GET /cron/ping` hoặc `/ping` trả `ok` 2 bytes cho uptime monitor; `/livez` và `/readyz` cho probe).
2. Đăng nhập Admin, kiểm tra Thư viện đề, tab **Luyện tập theo sách** và thẻ nguồn đề.
3. Làm thử đề, kiểm tra nháp **Đang làm dở · x/y câu**, nộp bài, kiểm tra Sổ tay lỗi sai & Sổ tay AI (gồm xóa hàng loạt).
4. Thử phòng **Coop** với 2 tài khoản (WebSocket đồng bộ + AI streaming) và thử **Góp ý & Đánh giá**.
5. Thử sửa đáp án một đề mẫu để xác nhận điểm lịch sử tự chấm lại.
6. Thử nhập 1 PDF ngắn hoặc 1 gói ZIP trước khi nhập đề lớn.

---

## 13. Vận hành, giới hạn gói miễn phí & Bảo mật

- **Render Free:** tự spin down sau 15 phút không traffic (~1 phút wake-up); filesystem ephemeral nên **bắt buộc** dùng Supabase PostgreSQL qua `DATABASE_URL` (không dùng SQLite trên Render).
- **Supabase Free:** có thể pause sau ~1 tuần ít hoạt động và **không có daily backup tự động** — hãy chủ động backup định kỳ.
- **Bảo mật vận hành:** đặt repo GitHub ở chế độ **Private**; không chia sẻ `SITE_PASSWORD` công khai; không gửi `DATABASE_URL` hay `SECRET_KEY` cho người khác; backup trước khi xóa đề/user hoặc đổi schema lớn.
- **Phạm vi công cụ:** đồng hồ và tự động nộp chạy trên trình duyệt — phục vụ luyện tập cá nhân, không thay thế hệ thống thi có giám sát.

---

## 14. Đóng góp (Contributing) & Tài liệu liên quan

1. Đọc kỹ [`DESIGN.md`](DESIGN.md) trước khi chỉnh giao diện và các file spec trong `docs/superpowers/specs/` trước khi mở rộng tính năng.
2. Tham chiếu các module hiện có làm mẫu chuẩn: `services/latex_guard.py` (xử lý LaTeX), `services/pdf_normalizer.py` (audit dữ liệu), `test_review_fixes.py` (mẫu test với SQLite cô lập).
3. Viết thêm unit test trong `test_*.py` tương ứng và đảm bảo `python -m unittest discover -p "test_*.py"` xanh (bao gồm `DocumentationTests` trong `test_vact_launcher_linux.py` nếu chỉnh `README.md`).
4. Với thay đổi quy trình/script đóng gói ZIP, đóng góp trực tiếp vào repo [`nhathuy2804/vact-exam-package`](https://github.com/nhathuy2804/vact-exam-package).

**Tài liệu liên quan:**
- [`DESIGN.md`](DESIGN.md) — Design system *Sơn Mài & Triện Chu Sa*.
- [`vact-exam-package/skills/vact-exam-package/references/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md`](vact-exam-package/skills/vact-exam-package/references/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md) — Quy trình chuẩn hóa đề từ 2 PDF (bản chuẩn trong submodule).
- [`vact-exam-package/skills/vact-exam-package/prompts/VACT_ZIP_AI_PROMPT_V3_VI.txt`](vact-exam-package/skills/vact-exam-package/prompts/VACT_ZIP_AI_PROMPT_V3_VI.txt) — Prompt tạo gói ZIP từ PDF V3 (bản chuẩn trong submodule).
- [`docs/superpowers/specs/2026-12-09-linux-portable-launcher-design.md`](docs/superpowers/specs/2026-12-09-linux-portable-launcher-design.md) — Spec Linux Portable Launcher.
- [`docs/superpowers/specs/2026-12-17-practice-books-design.md`](docs/superpowers/specs/2026-12-17-practice-books-design.md) — Spec Sách luyện tập & mục lục 3 cấp.
- [`docs/superpowers/specs/2026-12-23-exam-regrade-draft-exit-palette-other-subject-design.md`](docs/superpowers/specs/2026-12-23-exam-regrade-draft-exit-palette-other-subject-design.md) — Spec Chấm lại bài, Lưu nháp rời đi, Phiếu trả lời `75dvh` & Môn "Khác".
- [Bộ builder ZIP chính thức (`nhathuy2804/vact-exam-package`)](https://github.com/nhathuy2804/vact-exam-package)

---

## 15. Lịch sử phiên bản (Changelog)

- **V18+ (Tháng 12/2026):**
  - Thêm tab **Luyện tập theo sách** (mục lục 3 cấp, ảnh bìa) và tách **Nhập đề chuẩn / Nhập đề luyện riêng**.
  - Thêm **môn "Khác"** (`subject="Khác"`): chỉ nằm trong Sách luyện tập, section tự do, ép `counts_for_ranking=false`, quy đổi thang 10 điểm, loại khỏi dashboard/BXH.
  - Tự động **chấm lại `Submission` & `Mistake`** khi sửa/xóa câu trong đề (bao gồm Coop scoped question numbers).
  - Cải tiến phòng thi: tỉ lệ **9/3**, thanh tiến độ, lọc phân vân, màn bắt đầu/tạm dừng, phiếu trả lời `75dvh` trên desktop, lưu nháp rời đi không bị kẹt overlay.
  - Ra mắt **Linux Portable Launcher** (`VACT_Launcher_Linux.sh` / `.py`) kèm test suite riêng; trỏ nút tải ZIP builder về repo GitHub `nhathuy2804/vact-exam-package` và bỏ ZIP tự lưu.
- **V17:** `services/pdf_normalizer.py`, chọn nguồn PDF `combined`/`question`/`solution`, `VACT_Launcher.bat` (Local/Dropbox/OneDrive/GDrive + Python Embeddable + Rclone + Ngắt Esc), gộp model/route về `app.py`, thêm `LICENSE`.
- **V16:** Trợ lý AI chống lỗi KaTeX 4 lớp (`services/latex_guard.py`, jsDelivr → unpkg → MathJax local).
- **V15:** Nháp bài đồng bộ server đa thiết bị, lọc & xóa hàng loạt Sổ tay AI / Sổ tay lỗi sai, tab **Lưu ghi chú AI**, nút **Báo sai**.
- **V14:** Tab **Góp ý & Đánh giá**, tách `services/ai_router.py` & `services/coop_realtime.py`, gia cố bảo mật/rate-limit/GZip, redesign *Sơn Mài & Triện Chu Sa*, bảng trắng highlight.
- **V12–V13:** Sổ tay AI (`ai_study_notes`), xóa từng lượt lịch sử.
- **V11:** Coop WebSocket (`/ws/coop/{room_id}`), AI streaming `ai_delta`, hỗ trợ `REDIS_URL`.
- **V10:** Luyện theo phần và phòng Coop ban đầu (2–10 thành viên).
- **V9:** Mobile layout, nguồn đề dạng thẻ (`exam_sources`).
- **V7–V8:** Render công thức ổn định (MathJax local fallback, tách TeX trước Markdown).
- **V6:** `validate_exam_questions` chặn lỗi OCR/LaTeX, AI tutor nhận đáp án server-side.

---

## 16. Giấy phép (License)

Dự án phát hành theo giấy phép **MIT License** — xem chi tiết trong [`LICENSE`](LICENSE). © 2026 `nhathuy2804`.
