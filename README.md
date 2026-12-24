# V-ACT Private Practice

Website luyện đề V-ACT riêng tư (Đánh giá năng lực ĐHQG TP.HCM — 120 câu / 150 phút): **FastAPI + HTML/Alpine.js**, hỗ trợ chạy **1-Click trên Windows** với dữ liệu **Local hoặc đồng bộ Cloud (Dropbox / OneDrive / Google Drive)**, hoặc deploy cloud (**Supabase PostgreSQL + Render**).

---

## 📥 Dành cho người dùng phổ thông (Tải về & Chạy ngay trên Windows)

Bạn **không cần cài đặt Python, Rclone hay bất kỳ công cụ lập trình nào**. Chỉ cần tải đúng **1 file duy nhất** dưới đây:

> 👉 **[TẢI XUỐNG VACT_Launcher.bat (Windows 10/11)](https://github.com/nhathuy2804/vact-web/releases/download/v1.0.0/VACT_Launcher.bat)**

### Hướng dẫn từng bước

1. **Mở file vừa tải (`VACT_Launcher.bat`)**
   - Bấm đúp để mở giao diện điều khiển (**không cần gõ lệnh terminal**).
   - *(Lưu ý: Nếu Windows hiện cảnh báo SmartScreen `"Windows protected your PC"`, hãy bấm **More info** → **Run anyway**.)*

## 🐧 Dành cho người dùng Linux

Bạn **không cần cài đặt Python hay Rclone thủ công**. Chỉ cần tải 2 file dưới đây về cùng thư mục:

> 👉 **[TẢI VACT_Launcher_Linux.sh](https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.sh)**
> 👉 **[TẢI VACT_Launcher_Linux.py](https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.py)**

Sau đó chạy:

```bash
chmod +x VACT_Launcher_Linux.sh
./VACT_Launcher_Linux.sh
```

Launcher sẽ tự cung cấp Python 3.12 portable, tải web + Rclone và tạo shortcut `V-ACT Web.desktop`.

### Hoặc tải bằng terminal

**Windows (PowerShell):**

```powershell
Invoke-WebRequest -Uri "https://github.com/nhathuy2804/vact-web/releases/download/v1.0.0/VACT_Launcher.bat" -OutFile "VACT_Launcher.bat"
```

**Linux (bash):**

```bash
curl -L -o VACT_Launcher_Linux.sh "https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.sh"
curl -L -o VACT_Launcher_Linux.py "https://github.com/nhathuy2804/vact-web/releases/download/Linux-1.0.0/VACT_Launcher_Linux.py"
chmod +x VACT_Launcher_Linux.sh
```

---

2. **Thiết lập lần đầu (chỉ cần làm 1 lần duy nhất)**
   Trong cửa sổ **V-ACT Portable Launcher**:
   - **Chọn `Nơi lưu dữ liệu`:** `Local` (chỉ lưu trên máy), `Dropbox` (mặc định, dễ dùng), `OneDrive` hoặc `Google Drive` (cần tự tạo Client ID, cấu hình phức tạp hơn).
   - **Bước 1 — `1. Tải Python, Web & Rclone`:** Hệ thống tự động tải mã nguồn web, bộ Python chạy sẵn và công cụ đồng bộ về thư mục `VACT-Portable`, đồng thời tạo biểu tượng **`V-ACT Web`** ngoài màn hình Desktop để lần sau mở nhanh.
   - **Bước 2 — `2. Đăng nhập Cloud`:** Trình duyệt web sẽ tự động bật lên để bạn đăng nhập tài khoản Cloud đã chọn và bấm **Cho phép (Allow)**. Nếu chọn `Local`, bỏ qua bước này.
     - *Bảo mật:* Với Google Drive, ứng dụng chỉ xin quyền `drive.file` — chỉ đọc/ghi dữ liệu do chính ứng dụng tạo trong thư mục `VACT-Data/vact.db`, không xem được các file cá nhân khác.
   - **Bước 3 — `3. Đặt mật khẩu Web (.env)`:** Nhập mật khẩu cổng vào Web và mật khẩu tài khoản Quản trị (`admin`), mỗi mật khẩu tối thiểu **5 ký tự**.

3. **Sử dụng hằng ngày**
   - Mở **`V-ACT Web`** trên Desktop → bấm **`Bật Web`** (Local) hoặc **`Bật Web & Kéo dữ liệu`** (Cloud).
   - Với Cloud, dữ liệu làm bài mới nhất (`vact.db`) tự động được kéo về máy, trình duyệt tự mở trang web. Bạn cũng có thể copy link **LAN** hiện trên màn hình để mở trên điện thoại/máy tính bảng chung mạng Wi-Fi.
   - Dùng nút **`Đẩy vact.db lên Cloud`** khi cần đưa file database từ máy lên Cloud thủ công.
   - **Khi dùng xong:** Bấm **`Tắt Web`** (Local) hoặc **`Tắt Web & Lưu lên Cloud`** (hoặc đóng cửa sổ Launcher) để tắt server an toàn và tự động lưu dữ liệu mới nhất lên Cloud.
   - Trong lúc tải/cài đặt hoặc đăng nhập, bấm **`Ngắt (Esc)`** để hủy thao tác đang chạy.

---

> 💡 **Các phần bên dưới dành cho người dùng nâng cao / lập trình viên** muốn tìm hiểu tính năng chi tiết, cơ chế đồng bộ, chạy local thủ công hoặc deploy lên Render.

- Giao diện và design system: xem [`DESIGN.md`](DESIGN.md).
- Quy trình chuẩn hóa đề từ PDF: xem [`docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md`](docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md).

---

## 1. Tính năng

### Làm đề và luyện tập
- **Thư viện đề**: hai tab con **Luyện full đề** và **Luyện từng phần**; đề 120 câu hoặc đề test ngắn; mỗi câu đúng 10 điểm (đề 120 câu tối đa 1.200 điểm). Đề luyện riêng trong sách không nằm ở Thư viện đề.
- **Luyện tập theo sách**: tab riêng **Luyện tập** gồm các cuốn sách (ảnh bìa admin tải thủ công) → mục lục 3 cấp (La mã → số → chữ cái thường) → danh sách bài luyện riêng trong mục. Đề luyện riêng mặc định gắn nhãn nguồn **Đề luyện tập** để lọc nhanh khi tạo Phòng Coop (Coop lọc đề theo nhãn nguồn).
- **Phòng thi cá nhân**: đồng hồ đếm ngược 150 phút, phiếu trả lời OMR chia bốn nhóm, đánh dấu câu phân vân, tự động nộp khi hết giờ.
- **Tiếp tục bài làm**: bản nháp tự lưu `localStorage` và đồng bộ lên server theo từng user + đề + phạm vi (`GET/PUT/DELETE /api/exams/{exam_id}/draft`), gồm đáp án, câu phân vân, highlight và nét bảng trắng. Card đề và tab Luyện theo phần hiện tag **Đang làm dở · x/y câu**; mở trên máy khác vẫn làm tiếp được. Rời phòng thi thì đồng hồ tạm dừng, thời gian ngoài phòng không bị trừ.
- **Luyện từng phần** (tab con của Thư viện đề): chọn một đề rồi luyện riêng Tiếng Việt (1–30), Tiếng Anh (31–60), Toán học (61–90) hoặc Tư duy khoa học (91–120). Chế độ đếm lên, lưu thành lượt riêng, không cộng vào số lần thi đủ đề hay điểm trung bình bảng xếp hạng.
- **Nguồn/nhãn đề**: Admin tự tạo thẻ nguồn (ví dụ `Empire`); thẻ hiển thị trên card đề, hỗ trợ lọc theo từng nguồn hoặc đề chưa gắn nguồn.
- **Báo lỗi câu hỏi**: nút **Báo sai** ngay trên từng câu gửi kèm tên đề và số câu về trang Quản trị.

### Coop – phòng làm đề chung
- Tạo/tham gia phòng bằng mã 6 ký tự; chủ phòng giới hạn 2–10 thành viên, chọn đề, chọn nhãn và phạm vi luyện (toàn đề hoặc một phần).
- Đồng bộ đáp án qua **WebSocket** (`/ws/coop/{room_id}`); polling chỉ là phương án dự phòng khi mất kết nối.
- Chat chung có AI streaming; khi chủ phòng kết thúc hoặc hết giờ, backend chấm phiếu chung và ghi lịch sử cho từng thành viên; sổ tay lỗi sai cập nhật riêng theo từng người.
- Nếu chủ phòng rời/mất kết nối quá thời gian heartbeat, quyền chủ phòng chuyển cho thành viên đang hoạt động.

### AI
- **Gia sư AI theo ngữ cảnh câu hỏi**: gõ “Giải câu 61”, backend tra câu từ database và gửi văn bản/đoạn dẫn/phương án cho model chat. Mặc định chỉ gửi văn bản; khi người dùng tick **Kèm ảnh câu hỏi**, tối đa 4 ảnh (đề bài, lời giải, phương án) được gửi sang model thị giác. API tải đề về trình duyệt luôn loại `correct_answer` và `explanation`; đáp án/lời giải chính thức chỉ được lấy ở backend.
- **Sổ tay AI**: bôi chọn văn bản trong câu hỏi/phương án (tối đa 800 ký tự) → AI tạo bốn trường `expression`, `meaning_vi`, `usage`, `example`; hoặc mở tab **Lưu ghi chú AI** trong bong bóng gia sư để nhập từ khóa/thuật ngữ và để AI điền sẵn. Lưu vào bảng `ai_study_notes`, sửa/xóa từng mục, lọc theo phần, chọn nhiều và **xóa hàng loạt** (`POST /api/ai-notes/batch-delete`).
- **Sổ tay lỗi sai**: câu sai, bỏ trống hoặc đánh dấu phân vân được đưa vào danh sách ôn tập; làm lại đúng và bỏ đánh dấu thì mục cũ được gỡ. Lọc theo phần và trạng thái ôn tập; đánh dấu **Đã nắm vững**, ghi chú cá nhân, chọn nhiều và **xóa hàng loạt** (`POST /api/mistakes/batch-delete`).
- **Dashboard**: biểu đồ radar độ chính xác theo bốn phần, bảng xếp hạng trung bình chuẩn hóa % giữa các lần nộp (kèm quy đổi thang 1.200 điểm). Bảng xếp hạng và Điểm TB /1.200 chỉ tính từ các đề gắn cờ **Tính bảng xếp hạng**. Nhập đề tách 2 tab: **Nhập đề chuẩn** mặc định tick sẵn, **Nhập đề luyện riêng** mặc định không tick (gắn vào sách/mục lục); hệ thống không tự nhận diện chuẩn/riêng theo cấu trúc đề — nhập ở tab chuẩn mà đề không chuẩn (≠120 câu/30 mỗi phần) vẫn tick thì sẽ bị cảnh báo để admin tự quyết định có lưu hay không. Đề luyện riêng từng phần/chuyên đề (tối đa 300 câu, vẫn 10đ/câu) không tính BXH và /1.200, nhưng vẫn tính vào biểu đồ radar, độ chính xác từng phần, lịch sử và sổ tay lỗi sai; điểm của đề riêng hiển thị thêm kết quả quy đổi tam suất thang 300.

### Lịch sử, góp ý và dữ liệu cá nhân
- Tab Lịch sử: xóa từng lượt làm bài (`DELETE /api/submissions/{id}`) hoặc xóa toàn bộ (`DELETE /api/submissions`); chỉ tác động tài khoản hiện tại.
- Tab **Góp ý & Đánh giá**: chấm 5 sao, chọn nhóm (lỗi đề, lỗi trải nghiệm, góp ý tính năng, đánh giá chung), xem lịch sử góp ý và phản hồi của Admin. Admin có tab **Tổng hợp Góp ý** với KPI, lọc theo nhóm/trạng thái, đổi trạng thái, trả lời và xóa.
- Xóa đề hoặc xóa một lượt làm bài không làm mất ghi chú AI.

---

## 2. Cấu trúc dự án

```text
vact-web/
├── app.py                      # FastAPI app, SQLAlchemy models, routes, migration, import đề
├── VACT_Launcher.bat           # Launcher GUI Windows (PowerShell/WinForms)
├── requirements.txt
├── render.yaml                 # Blueprint Render
├── .python-version
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── DESIGN.md                   # Design system "Sơn Mài & Triện Chu Sa"
├── test_exam_drafts.py
├── test_latex_guard.py
├── test_pdf_normalizer.py
├── test_review_fixes.py
├── services/
│   ├── ai_router.py            # Hàng chờ, failover provider, streaming, Vision
│   ├── coop_realtime.py        # WebSocket Coop + Redis Pub/Sub tùy chọn
│   ├── latex_guard.py          # Sanitize/validate LaTeX trước khi render KaTeX
│   └── pdf_normalizer.py       # Chuẩn hóa + audit câu hỏi sau khi AI đọc PDF
├── templates/
│   └── index.html              # SPA Alpine.js (HTML + JavaScript inline)
├── static/
│   ├── favicon.*, apple-touch-icon.png, og-image.png, site.webmanifest
│   ├── mathjax/                # Bundle MathJax dự phòng khi CDN KaTeX lỗi
│   └── vact-logo-1024.png
└── docs/
    ├── VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md
    ├── VACT_ZIP_AI_PROMPT_V2_VI.txt
    ├── VACT_ZIP_AI_PROMPT_V3_VI.txt
    └── crop_pdf_regions.py
```

### Cơ chế bản Portable và đồng bộ Cloud (`VACT_Launcher.bat`)

- **Bốn chế độ lưu dữ liệu:** `Local`, `Dropbox` (mặc định), `OneDrive`, `Google Drive`. Lựa chọn được ghi tại `VACT-Portable/storage_mode.txt`; chế độ `Local` không cần đăng nhập Cloud.
- **Không cần cài Python:** `VACT_Launcher.bat` (giao diện WinForms chạy qua PowerShell tích hợp sẵn trên Windows) tải gói repo (`main.zip`), tách phần web vào `VACT-Portable/vact-web/` và dùng bộ **Python Embeddable** đi kèm repo (`python/python-3.14.10-embed-amd64/`) đã cài sẵn toàn bộ `requirements.txt`.
- **Không cần cài Rclone thủ công:** Launcher tự tải bản `rclone` mới nhất từ GitHub Releases (fallback `v1.76.0`) vào `VACT-Portable/rclone/`.
- **Đăng nhập Cloud:** Dropbox/OneDrive dùng remote chung tên `vactcloud`; Google Drive dùng remote `gdrive` với `scope=drive.file` và cần Client ID/Secret do người dùng tự tạo. Với Google Drive, ứng dụng chỉ đọc/ghi file do chính nó tạo trong `VACT-Data/vact.db`, không thấy dữ liệu cá nhân khác.
- **Đồng bộ 2 chiều SQLite (`vact.db`):**
  1. **Bật Web:** với Cloud, Launcher kéo `vact.db` mới nhất từ `<remote>:VACT-Data/vact.db` về máy rồi chạy `python.exe -m uvicorn app:app --host 0.0.0.0 --port 8000` (ẩn terminal) và hiển thị URL nội bộ `127.0.0.1:8000` cùng IPv4 LAN cho thiết bị khác trong cùng Wi-Fi. Với Local, chạy trực tiếp không qua bước kéo dữ liệu.
  2. **Tắt Web:** dừng `uvicorn` an toàn rồi đẩy `vact.db` lên `<remote>:VACT-Data/` (Cloud) hoặc giữ nguyên trên máy (Local).
  3. **Thủ công:** nút **Đẩy vact.db lên Cloud** (hoặc **Nộp vact.db vào local**) khi cần thay file database.
- **Hủy thao tác dài:** nút **Ngắt (Esc)** hủy tải/cài đặt/đăng nhập đang chạy giữa chừng.
- **Tệp sinh ra khi chạy:** `VACT-Portable/vact-web/vact.db`, `VACT-Portable/rclone/rclone.conf` và log Launcher; không commit các tệp này.

---

## 3. Chạy local trên Windows (Thủ công)

Yêu cầu Python 3.12.x. Mở PowerShell tại thư mục dự án:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Mở `.env`, thay `SECRET_KEY`, `SITE_PASSWORD`, `ADMIN_PASSWORD` bằng giá trị riêng. Tạo `SECRET_KEY` bằng:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Chạy ứng dụng:

```powershell
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000`. Với local, `DATABASE_URL=sqlite:///./vact.db` sẽ tạo file SQLite trong thư mục dự án.

---

## 4. Database: Supabase PostgreSQL

1. Tạo project PostgreSQL trên Supabase.
2. Mở **Connect** trong Supabase Dashboard.
3. Chọn **Session pooler** và sao chép nguyên connection string do Supabase cung cấp. Không tự đoán pooler host hoặc username.
4. Thay `[YOUR-PASSWORD]` bằng mật khẩu database. Nếu mật khẩu có ký tự đặc biệt như `@`, `#`, `?`, `&` hoặc dấu cách, phải URL-encode các ký tự đó.
5. Dùng URL này làm biến môi trường `DATABASE_URL` trên Render. Không dùng Supabase `anon key`, `service_role key` hoặc Project URL thay cho PostgreSQL connection string.

Ví dụ hình thức URL (chỉ minh họa, không phải host thật):

```text
postgresql://postgres.PROJECT_REF:DB_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
```

Ứng dụng tự chuyển `postgresql://` thành `postgresql+psycopg://` để dùng psycopg 3. Session pooler phù hợp với host IPv4-only; Supabase Direct connection dùng IPv6 trừ khi có IPv4 add-on.

---

## 5. Deploy lên Render Free

### A. Đưa code lên GitHub

1. Tạo một repository riêng tư trên GitHub.
2. Upload toàn bộ nội dung thư mục dự án lên **root** của repository (đặc biệt phải để `render.yaml` ở root).
3. Không upload file `.env`, file database `.db`, API key hoặc mật khẩu thật.

### B. Tạo dịch vụ Render

1. Mở Render Dashboard → **New → Blueprint**.
2. Kết nối repository và chọn branch cần deploy.
3. Render đọc `render.yaml`, tạo một Web Service Free và yêu cầu nhập các biến bí mật được đánh dấu `sync: false`.
4. Nhập tối thiểu:
   - `DATABASE_URL`: Supabase Session Pooler connection string.
   - `SITE_PASSWORD`: mật khẩu chung của cổng website, tối thiểu 5 ký tự.
   - `ADMIN_PASSWORD`: mật khẩu ban đầu cho tài khoản admin, tối thiểu 5 ký tự.
   - `GEMINI_API_KEY` hoặc một API key AI khác nếu muốn bật chức năng AI.
5. `SECRET_KEY` được Render tự sinh. Không tự thay đổi giá trị này sau khi deploy.
6. Deploy và chờ Build/Deploy hoàn tất.

Nếu không dùng Blueprint, tạo **New → Web Service**, chọn runtime Python, nhập:

- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT --workers 1 --proxy-headers --forwarded-allow-ips="*"`
- Health Check Path: `/healthz`

Sau đó tự khai báo các biến môi trường tương tự danh sách trong `render.yaml`.

### C. Đăng nhập lần đầu

- Mở URL `*.onrender.com` được Render cấp.
- Nhập `SITE_PASSWORD` tại cổng nội bộ.
- Đăng nhập bằng username `admin` (hoặc `ADMIN_USERNAME` nếu đã đổi) và `ADMIN_PASSWORD` vừa thiết lập.
- Tạo tài khoản user cho bạn bè từ màn hình đăng nhập/đăng ký.
- Vào trang Quản trị để kiểm tra trạng thái API key, đổi mật khẩu cổng web và nhập đề.

Lần khởi động đầu, ứng dụng tự tạo bảng và tài khoản admin; migration bổ sung cột/bảng mới cũng chạy tự động. Không cần chạy lệnh SQL thủ công.

### D. Dùng tiếp database từ bản ZIP cũ

- Dùng lại đúng Supabase project chứa dữ liệu cũ và cập nhật `DATABASE_URL` sang **Session pooler**.
- Đặt `ADMIN_USERNAME` đúng với tài khoản admin hiện có nếu muốn giữ tài khoản đó. Nếu tài khoản cũ dùng mật khẩu mặc định `admin123`, cần khai báo `ADMIN_PASSWORD` mới (tối thiểu 5 ký tự); ứng dụng sẽ thay mật khẩu cũ lúc khởi động.
- Nếu cổng web cũ dùng `vact2026` hoặc mật khẩu dưới 5 ký tự, bắt buộc đặt `SITE_PASSWORD` mới (tối thiểu 5 ký tự). Ứng dụng sẽ chuyển hash cũ sang hash mới và xóa giá trị plaintext cũ.
- Lần đăng nhập đầu sau khi nâng cấp, người dùng nên đăng nhập lại vì định dạng token mới có thể làm token cũ mất hiệu lực.
- API key dạng plaintext do bản cũ lưu trong database sẽ được mã hóa lại khi backend đọc cấu hình lần đầu. Giữ cố định `SECRET_KEY` kể từ bản nâng cấp này.

### E. Cập nhật phiên bản đang deploy

Không tạo service Render hoặc Supabase mới. Ghi đè code mới trong repository local, giữ nguyên `.git/`, `.env` và cấu hình Render; sau đó:

```powershell
git status
git add .
git commit -m "Mô tả thay đổi"
git push origin main
```

Render Auto-Deploy sẽ triển khai commit mới (hoặc chọn **Manual Deploy → Deploy latest commit**). Giữ nguyên `DATABASE_URL`, `SECRET_KEY`, `SITE_PASSWORD`, `ADMIN_PASSWORD` và các API key hiện có.

> **Quan trọng:** giữ cấu hình `--workers 1`. WebSocket Coop dùng bộ quản lý trong bộ nhớ của một tiến trình; nếu chạy nhiều worker/instance phải khai báo `REDIS_URL` (Upstash / Redis Cloud / self-hosted) để bật Redis Pub/Sub, nếu không sự kiện sẽ không broadcast chéo tiến trình.

---

## 6. SEO, favicon và Google Search Console

Ứng dụng có sẵn favicon nhiều kích thước, ảnh Open Graph 1200×630, metadata chia sẻ, `robots.txt`, `sitemap.xml` và `site.webmanifest`.

Để xác minh website trên Google Search Console:

1. Mở https://search.google.com/search-console/ và chọn **Add property → URL prefix**.
2. Nhập URL chính xác, ví dụ `https://vact-private-practice.onrender.com/`.
3. Chọn phương thức **HTML tag** và sao chép riêng giá trị `content` trong thẻ `google-site-verification` do Google cấp.
4. Trên Render, mở **Environment** và tạo biến `GOOGLE_SITE_VERIFICATION` với đúng token đó (chỉ token, không dán cả thẻ meta).
5. Lưu thay đổi để Render deploy lại, kiểm tra View Page Source có `google-site-verification` đúng token; sau đó nhấn **Verify** trong Search Console.
6. Sau khi xác minh, gửi sitemap tại `https://TEN-MIEN/sitemap.xml` trong mục **Sitemaps**.

Với domain `onrender.com`, dùng **URL-prefix property**. Chỉ dùng Domain property khi bạn sở hữu và có thể sửa DNS của tên miền gốc. Search Console chỉ xác minh quyền sở hữu và cung cấp báo cáo; không đảm bảo website sẽ xuất hiện ngay trên Google.

Website vẫn có cổng mật khẩu ở giao diện và các API yêu cầu thông tin truy cập. Google có thể nhìn thấy metadata/trang giới thiệu công khai, nhưng không thể đăng nhập để đọc đề thi, điểm số hay dữ liệu cá nhân. Không đặt nội dung riêng tư vào metadata hoặc sitemap.

---

## 7. Cấu hình AI

Có thể khai báo key qua Render Environment hoặc vào **Quản trị → Cấu hình hệ thống**. Các key được mã hóa Fernet trước khi lưu trong bảng `system_settings`; API quản trị chỉ trả về trạng thái đã/chưa cấu hình, không trả key gốc về trình duyệt.

Model mặc định trong cấu hình hiện tại:

| Provider | Tác vụ | Model |
|---|---|---|
| Gemini | Chat / Vision chính | `gemini-3.8-flash` |
| Gemini | Chat / Vision dự phòng | `gemini-3.6-flash` |
| Groq | Chat chính | `openai/gpt-oss-120b` |
| Groq | Chat dự phòng | `qwen/qwen3.8-27b` |
| OpenRouter | Chat | `openai/gpt-oss-120b` |
| OpenRouter | Vision | `google/gemini-3.8-flash` |
| xKiro | Chat / Vision nếu key và endpoint có quyền | `google/gemini-3.8-flash` |

Tên model và quota có thể thay đổi theo nhà cung cấp. Có thể ghi đè bằng biến môi trường trong `render.yaml` hoặc Render Dashboard. Hàng chờ AI chuyển provider tuần tự và có giới hạn thời gian tổng; không có cam kết chuyển model trong 0,5 giây. Bộ giới hạn đồng thời trong một tiến trình mặc định cho phép tối đa 3 lượt chat và 1 lượt quét PDF Vision cùng lúc; request tiếp theo chờ tối đa 12 giây (chat) hoặc 15 giây (PDF), sau đó trả lỗi 503 để người dùng thử lại. Đây là hàng chờ trong một tiến trình Render, không phải queue phân tán bền vững. Chức năng Vision chỉ được định tuyến đến provider nhận ảnh, không chuyển ảnh sang model chỉ hỗ trợ văn bản.

**Streaming (Coop):** với nhà cung cấp tương thích OpenAI streaming (Groq, xKiro, OpenRouter), server phát từng đoạn `ai_delta` qua WebSocket để cả phòng thấy câu trả lời đang hình thành. Gemini trong bản này vẫn trả lời theo chế độ đầy đủ (non-streaming). Chế độ Coop giới hạn output khoảng 900 token, timeout mỗi provider và tổng ngân sách thời gian; chỉ thử tuần tự, không gọi song song để tránh phát sinh gấp đôi lượt API. Một phòng chỉ xử lý một câu hỏi AI tại một thời điểm.

**Ghi chú AI trực tiếp:** tab **Lưu ghi chú AI** trong bong bóng gia sư cho phép nhập từ khóa/thuật ngữ kèm ngữ cảnh; `POST /api/ai-notes/preview` để AI điền sẵn bốn trường rồi người dùng lưu. Mỗi tài khoản (trừ Admin) có hạn mức **150 lượt AI/ngày** (`AI_DAILY_USER_LIMIT`); endpoint tạo ghi chú giới hạn 20 request/phút, cổng đăng nhập và đăng nhập bị rate-limit theo IP.

**Chống lỗi KaTeX (4 lớp):** (1) KaTeX tải từ jsDelivr kèm SRI, tự chuyển sang unpkg cùng phiên bản khi lỗi, MathJax local (`static/mathjax/`) là fallback cuối; (2) TeX được tách thành placeholder trước khi parse Markdown; (3) `services/latex_guard.py` tự sửa lỗi phổ biến (cân `{}`, `\left`/`\right`, `align` → `aligned`, `\mathscr` → `\mathcal`, bỏ backtick bọc công thức); (4) `validate_latex` kiểm tra lỗi và gửi tối đa một lượt nhắc model xuất lại, chỉ thay thế nếu bản sửa ít lỗi hơn.

**Quan trọng:** `SECRET_KEY` vừa ký token đăng nhập vừa là gốc sinh khóa mã hóa API key. Giữ nguyên nó. Nếu thay hoặc mất `SECRET_KEY`, token cũ mất hiệu lực và các API key đã mã hóa không thể giải mã; khi đó phải nhập lại API key trong trang Quản trị.

---

## 8. Nhập đề

### 8.1. Nhập PDF bằng AI Vision

- Đăng nhập Admin, mở **Quản trị → Nhập / Chỉnh sửa đề** và nhập PDF.
- Trình nhập chia PDF thành batch tối đa 2 trang/lượt, gửi ảnh trang + text layer tới AI Vision.
- Batch dùng **cửa sổ hai trang chồng lấn một trang** (1–2, 2–3, 3–4...), giúp câu hỏi/đoạn dẫn/phương án vắt qua hai trang có đủ ngữ cảnh. Các câu trùng số do overlap được hợp nhất theo độ đầy đủ và giữ ảnh đã cắt.
- **Đánh đổi:** file N trang cần tối đa N−1 lượt Vision (thay vì khoảng N/2), nên số lượt gọi và chi phí token có thể tăng gần gấp đôi. Nếu ngân sách API hạn chế, nên quét theo từng khoảng nhỏ hoặc dùng nhập ZIP offline.
- Nếu hai batch trả về đáp án khác nhau cho cùng một câu, hệ thống gắn cảnh báo `answer_conflict`; câu đó được tính vào số câu cần Admin rà soát và **không** được xem là đáp án đã xác thực.
- **Chọn nguồn PDF:** `combined` (đề + lời giải trong cùng file), `question` (chỉ đề) hoặc `solution` (chỉ lời giải). Chế độ này quyết định trường nào bị bỏ qua khi audit, tránh báo thiếu đáp án/lời giải không có trong file nguồn.
- **Chuẩn hóa sau khi AI đọc:** `services/pdf_normalizer.py` làm sạch tiền tố câu, HTML entity, `__gạch chân__`/`**in đậm**` ngoài công thức, chuyển underline thành LaTeX và gắn `quality_issues` + `needs_review`. Trình nhập có bộ lọc **Chỉ câu cần sửa** để rà nhanh các câu `NEEDS_REVIEW`.
- **Xử lý lỗi batch:** nếu một batch lỗi, quá trình dừng tại batch đó (không âm thầm tiếp tục, không để trạng thái “Đang gọi AI” treo); các batch đã thành công vẫn được giữ. Khối lỗi hiển thị provider/status và có nút **Thử lại từ trang X–Y**.
- **Ngân sách Vision:** mặc định 300 giây mỗi batch, timeout từng provider 60 giây; hết một vòng model mà còn thời gian thì lặp vòng tiếp theo. Lỗi cấu hình/credit/model vĩnh viễn (400/401/402/403/404/413/422) loại provider đó khỏi các vòng còn lại; timeout, lỗi mạng, 429, 5xx và output không hợp lệ được thử lại.
- Vision request giới hạn output token mặc định 8.192 (`VISION_MAX_OUTPUT_TOKENS`) bằng `max_completion_tokens` trên OpenRouter để tránh yêu cầu mặc định 65.536 token gây HTTP 402. Khi OpenRouter báo số token có thể chi trả thấp hơn, backend tự thử lại một lần với 90% ngân sách được báo (nếu tối thiểu 1.024 token). Hạn mức thấp hơn 1.024 hoặc credit thực sự bằng 0 vẫn cần nạp credit/đổi nhà cung cấp.

> AI có thể đọc nhầm chữ/đáp án hoặc xác định vùng ảnh chưa chính xác. Luôn rà lại số câu, đáp án, lời giải, đoạn dẫn và ảnh cắt trước khi lưu.

### 8.2. Nhập đề từ ZIP không cần AI API

Trong **Quản trị → Nhập / Chỉnh sửa đề**, khu vực “Nhập đề từ ZIP — không gọi AI API” nhận một gói ZIP đã chuẩn hóa. Website chỉ kiểm tra và nạp **bản xem trước** vào trình biên tập; không lưu database cho đến khi Admin rà soát và nhấn **Lưu Đề Thi Vào Thư Viện**. Bộ công cụ tạo gói (plugin agent, prompt V3 và script đóng ZIP) nằm ở repo GitHub [nhathuy2804/vact-exam-package](https://github.com/nhathuy2804/vact-exam-package) — tải ZIP tại `https://github.com/nhathuy2804/vact-exam-package/archive/refs/heads/master.zip` (web không còn tự lưu bản ZIP).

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

`questions.json` có thể là mảng trực tiếp hoặc object `{"questions": [...]}`. Mỗi câu gồm `number`, `section`, `passage`, `stem`, `options` (đủ A/B/C/D), `correct_answer`, `explanation`; ảnh tùy chọn tham chiếu bằng `image_file`, ví dụ `images/question_061.webp`. Không cần chuyển ảnh sang Base64 trước: backend gắn ảnh thành data URI sau khi kiểm tra signature file.

Section bắt buộc theo dải số: 1–30 `Tiếng Việt`; 31–60 `Tiếng Anh`; 61–90 `Toán học`; 91–120 `Tư duy khoa học`. Câu phải có số duy nhất từ 1 đến 120, đủ bốn lựa chọn, đáp án A/B/C/D và stem không rỗng.

Giới hạn bảo vệ server: ZIP tải lên tối đa 25 MB; tổng giải nén tối đa 35 MB; tối đa 300 file; tối đa 120 câu; mỗi ảnh tối đa 1,05 MB; tổng ảnh tối đa 16 MB; dữ liệu đề sau khi gắn ảnh tối đa 25 MB. Ảnh hỗ trợ WebP, PNG, JPEG; backend kiểm tra signature file. ZIP chứa symbolic link, file mã hóa mật khẩu hoặc tỷ lệ nén bất thường bị từ chối. Repo không kèm đề mẫu; dùng bộ builder ở trên để tạo gói từ PDF.

Ảnh cắt được lưu Base64 WebP trong JSON của đề (không phải file Storage riêng). Mỗi ảnh bị giới hạn kích thước dữ liệu và toàn đề có giới hạn 25 MB; kích thước ảnh thực tế phụ thuộc độ phân giải/nội dung.

### 8.3. Kiểm soát chất lượng OCR/LaTeX

Mọi luồng nhập ZIP và lưu/chỉnh đề trong Admin đều chạy qua `validate_exam_questions`. Backend từ chối:

- Ký tự Private Use Area (thường là lỗi font/OCR).
- Phương án có dấu hiệu bị dính lời giải/đoạn dẫn.
- Lời giải dính nội dung câu kế tiếp.
- Lời giải Toán có biểu thức nhưng thiếu delimiter LaTeX.

Các lỗi này bị chặn trước khi ghi vào PostgreSQL.

Prompt hỗ trợ tạo gói ZIP:

- [`docs/VACT_ZIP_AI_PROMPT_V2_VI.txt`](docs/VACT_ZIP_AI_PROMPT_V2_VI.txt) — bắt AI dựng lại lời giải Toán từ ảnh trang PDF, tách riêng nguồn PDF đề và PDF đáp án, tạo `IMAGE_AUDIT.csv`, contact sheet và kiểm tra OCR trước khi đóng gói.
- [`docs/VACT_ZIP_AI_PROMPT_V3_VI.txt`](docs/VACT_ZIP_AI_PROMPT_V3_VI.txt) — phiên bản mới hơn, cũng có trong repo [nhathuy2804/vact-exam-package](https://github.com/nhathuy2804/vact-exam-package).

### 8.4. Quy trình chuẩn hóa từ PDF

Hướng dẫn đầy đủ (tách hai PDF đề/lời giải, quy tắc gán ảnh, dựng LaTeX từ ảnh, `IMAGE_AUDIT.csv`, contact sheet): xem [`docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md`](docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md).

**Quy trình khuyến nghị:** gửi PDF cho AI để phân tích và chuẩn hóa; yêu cầu xuất đúng `manifest.json`, `questions.json` và ảnh; đóng thành ZIP; vào Admin tải ZIP; rà soát đáp án/ảnh/LaTeX/nguồn; cuối cùng mới lưu vào thư viện. Không nên coi bản trích xuất từ AI là chính xác tuyệt đối.

---

## 9. Kiểm tra sau deploy

1. Mở `https://TEN-DICH-VU.onrender.com/healthz` — kết quả thành công có `ok: true` và `database: connected`.
2. Đăng nhập Admin, mở trang Thư viện, kiểm tra đề mẫu.
3. Làm thử đề mẫu, nộp một câu đúng và kiểm tra điểm 10/50.
4. Đánh dấu một câu, nộp bài và kiểm tra Sổ tay lỗi sai có nhãn phân vân.
5. Thử đổi mật khẩu tài khoản, đăng xuất rồi đăng nhập lại.
6. Nhập API key và kiểm tra trang Quản trị chỉ hiển thị trạng thái đã cấu hình.
7. Tạo thẻ nguồn trong Quản trị, gắn vào đề và thử bộ lọc thư viện.
8. Thử tab **Luyện theo phần**: chọn một phần, làm vài câu, kiểm tra lịch sử ghi đúng scope và Dashboard không cộng vào bảng xếp hạng thi đủ đề.
9. Thử **Coop** với hai tài khoản: tạo phòng, chọn đáp án ở máy A và xác nhận máy B cập nhật qua WebSocket; thử hỏi AI và quan sát nội dung stream.
10. Thử **Sổ tay AI**: bôi chọn văn bản trong câu hỏi, lưu ghi chú, mở tab **Lưu ghi chú AI** để tạo từ khóa, lọc theo phần, chọn nhiều và xóa hàng loạt.
11. Thử **Sổ tay lỗi sai**: lọc theo phần và trạng thái, đánh dấu **Đã nắm vững**, chọn nhiều và xóa hàng loạt.
12. Thử **Góp ý & Đánh giá**: gửi 5 sao kèm nhóm góp ý; đăng nhập Admin, đổi trạng thái/trả lời rồi xác nhận phía người dùng thấy phản hồi.
13. Làm dở một đề, tải lại trang và mở trên thiết bị khác: xác nhận nháp được khôi phục và tag **Đang làm dở · x/y câu** hiển thị đúng.
14. Thử xóa một lượt trong Lịch sử và xác nhận các lượt khác/ghi chú AI còn nguyên.
15. Nhập một PDF ngắn để kiểm chứng AI Vision trước khi import đề lớn.

**Cron monitor:** dùng `GET https://<service>.onrender.com/cron/ping` (hoặc `/ping`) cho monitor chỉ cần body `ok` rất nhỏ (2 bytes, không query PostgreSQL). Dùng `/healthz` khi cần kiểm tra luôn kết nối database. Không dùng homepage `/` vì endpoint này trả HTML giao diện lớn.

---

## 10. Vận hành, giới hạn và bảo mật

### Giới hạn gói miễn phí
- **Render Free** tự spin down sau 15 phút không có traffic; lần truy cập kế tiếp có thể mất khoảng một phút để thức dậy. Filesystem của Render là ephemeral, nên **không được dùng SQLite để lưu dữ liệu trên Render**; phải cấu hình `DATABASE_URL` trỏ đến Supabase.
- **Supabase Free** có thể pause project khi hoạt động database thấp trong khoảng một tuần. Khi project bị pause, dữ liệu vẫn được giữ và có thể resume trong thời hạn theo chính sách của Supabase; đây không phải cam kết uptime liên tục.
- Supabase Free **không có automatic daily backups**. Hãy chủ động export database định kỳ và lưu bản backup ngoài Supabase/GitHub. Với dữ liệu quan trọng hoặc nhóm dùng thường xuyên, nên cân nhắc gói có backup tự động.
- Render Free và Supabase Free có giới hạn tài nguyên/quota; nhiều request AI/PDF hoặc nhiều người dùng đồng thời có thể chậm, lỗi giới hạn nhà cung cấp hoặc chạm quota.
- Đồng hồ và tự động nộp bài chạy ở trình duyệt; đây là công cụ luyện tập, không phải hệ thống thi có giám sát. Người dùng có quyền kiểm soát trình duyệt vẫn có thể can thiệp thời gian bằng Developer Tools.

### Bảo mật vận hành
- Đặt repository GitHub ở chế độ **Private**.
- Không commit `.env`, API key, connection string hoặc file database.
- Không chia sẻ `SITE_PASSWORD` công khai. Người có mật khẩu cổng và tự đăng ký vẫn có thể tạo tài khoản user; đây là cổng hạn chế truy cập, không thay thế tài khoản.
- Không gửi `DATABASE_URL` hoặc `SECRET_KEY` cho người dùng khác.
- Kiểm tra log Render sau lần deploy đầu và sau khi thay cấu hình AI.
- Giữ bản backup trước khi xóa đề, xóa user hoặc nâng cấp schema lớn.

---

## 11. Kiểm thử

Các file kiểm thử trong repo (chạy bằng `pytest` hoặc trực tiếp):

- `test_exam_drafts.py` — nháp lưu server, tag "Đang làm dở", cô lập theo user/scope.
- `test_latex_guard.py` — sanitize/validate LaTeX và retry của AI tutor.
- `test_pdf_normalizer.py` — chuẩn hóa câu hỏi sau khi AI đọc PDF.
- `test_review_fixes.py` — cổng mật khẩu, idempotent submit, Coop, feedback, kiểm tra route async/frontend.

Quy trình kiểm thử đã áp dụng qua các phiên bản:

- `python -m py_compile app.py` (và các module trong `services/`).
- Kiểm tra cú pháp JavaScript inline bằng `node --check`.
- FastAPI `TestClient` với SQLite cô lập và AI mock: import ZIP, migration schema cũ, tạo phòng Coop theo phần, xác thực WebSocket, phát đáp án, chat AI nền, chấm điểm/lịch sử, giới hạn 10 thành viên, phân quyền ghi chú AI.
- Migration test: database phiên bản cũ được giữ nguyên và tự thêm cột/bảng mới.

**Giới hạn xác minh:** các bài kiểm thử AI dùng mock/SSE giả lập, chưa gọi API thật với key của deployment; chưa deploy trực tiếp lên Render/Supabase và chưa có kiểm thử trực quan browser/mobile trên production. Streaming phụ thuộc nhà cung cấp/model/key thực tế; Gemini vẫn non-streaming. Chức năng bôi chọn văn bản để lưu ghi chú AI nên được xác nhận lại trên desktop và điện thoại sau deploy.

---

## 12. Lịch sử phiên bản

### V6 — Kiểm soát chất lượng OCR/LaTeX và đáp án cho AI tutor
- `validate_exam_questions` chặn ký tự Private Use Area, phương án dính lời giải/đoạn dẫn, lời giải dính câu kế tiếp, lời giải Toán thiếu delimiter.
- AI tutor nhận đáp án chính thức và lời giải gốc từ database (server-side) ngay cả trước lần nộp đầu; API tải đề vẫn không trả đáp án.
- Prompt ZIP V2 buộc dựng lại lời giải Toán từ ảnh, tách PDF đề/đáp án, tạo `IMAGE_AUDIT.csv` và contact sheet.

### V7–V8 — Render công thức ổn định
- V7: bundle MathJax local dưới `static/mathjax/`; KaTeX CDN vẫn ưu tiên, fallback MathJax khi CDN lỗi; Markdown fallback an toàn cho bold/italic; chuẩn hóa HTML entity; hỗ trợ `$...$`, `$$...$$`, `\(...\)`, `\[...\]`; chống vòng lặp MutationObserver.
- V8: trích TeX thành placeholder trung tính **trước** khi parse Markdown, sau đó render KaTeX `renderToString()` (hoặc MathJax `tex2chtmlPromise()` khi CDN lỗi); hết lỗi delimiter bị Markdown ăn mất.
- Đây là bản frontend-only, không đổi database hay biến môi trường.
- Lưu ý: không thể dựng lại công thức đã bị OCR làm hỏng từ nguồn; phải sửa trong gói đề.

### V9 — Mobile layout và nguồn đề
- Header nhiều hàng trên mobile, nav cuộn ngang, giảm padding, vùng chạm lớn hơn, input ≥16px tránh iOS zoom.
- Bảng/công thức cuộn ngang thay vì tràn trang; phiếu trả lời đưa lên trước danh sách câu hỏi trên điện thoại.
- Nguồn đề dạng thẻ do Admin tự tạo, không có nguồn mặc định; lọc theo nguồn/chưa gắn nguồn; xóa nguồn chỉ bỏ liên kết.
- Endpoint: `GET /api/exam-sources`, `POST /api/admin/exam-sources`, `PATCH/DELETE /api/admin/exam-sources/{id}`; `POST /api/admin/exams` nhận thêm `source_id`.
- Migration: tạo bảng `exam_sources`, thêm cột nullable `exams.source_id`.

### V10 — Luyện theo phần và Coop
- Tab **Luyện theo phần**, chế độ đếm lên, lưu lượt riêng, không ảnh hưởng bảng xếp hạng thi đủ đề.
- Tab **Coop**: phòng mã 6 ký tự, 2–10 thành viên, đồng hồ máy chủ, phiếu trả lời chung, chat chung có AI, chấm và ghi lịch sử từng thành viên, chuyển quyền chủ phòng khi mất heartbeat.
- Phiếu trả lời chia bốn nhóm ở cả phòng thi cá nhân và Coop.
- Đồng bộ ban đầu bằng polling 3 giây; migration thêm `submissions.scope_name` (mặc định `full`) và các bảng `coop_rooms`, `coop_room_members`, `coop_room_answers`, `coop_room_messages`.

### V11 — Coop WebSocket, AI streaming
- Đồng bộ đáp án qua WebSocket `/ws/coop/{room_id}`; token và mật khẩu cổng gửi trong frame xác thực đầu tiên (không đặt trên URL); polling 5 giây chỉ là fallback; heartbeat 25 giây, TTL thành viên 180 giây.
- Lưu đáp án dùng atomic upsert theo `(room_id, question_number)`, không khóa toàn bộ phòng; chỉ phát sự kiện sau khi commit.
- Chat AI chạy `BackgroundTasks`, streaming `ai_delta` cho provider tương thích OpenAI; ngữ cảnh rút gọn (tối đa 6 tin nhắn gần nhất + dữ kiện câu hỏi); một phòng một câu hỏi AI tại một thời điểm; chặn kết thúc phòng khi AI đang bận.
- Form tạo phòng lọc theo nhãn và chọn phạm vi toàn đề/một phần; thời gian tính theo tỷ lệ số câu.
- Migration: thêm `coop_rooms.scope_name` (mặc định `full`). Hỗ trợ `REDIS_URL` khi muốn scale nhiều worker.

### V12 — Sổ tay AI và xóa từng lịch sử
- Bôi chọn văn bản trong câu hỏi/phương án (tối đa 800 ký tự) → nút nổi `Lưu ghi chú AI`; AI tạo `expression`, `meaning_vi`, `usage`, `example`.
- Tab **Sổ tay AI** hiển thị dòng ngắn + `Xem thêm`; sửa thủ công và xóa từng mục; dữ liệu tách riêng bảng `ai_study_notes` và kiểm tra `user_id` ở backend.
- Endpoint: `GET /api/ai-notes`, `POST /api/ai-notes/generate`, `PATCH /api/ai-notes/{id}`, `DELETE /api/ai-notes/{id}`.
- Thêm nút `Xóa` từng lượt trong tab Lịch sử; `DELETE /api/submissions/{id}` trả 404 nếu không thuộc tài khoản hiện tại.
- Bảng `ai_study_notes` tự tạo khi khởi động; dữ liệu V11 giữ nguyên.

### V13–V14 — Góp ý, bảo mật, backend module và giao diện mới
- Tab **Góp ý & Đánh giá** cho người dùng (5 sao, nhóm góp ý, lịch sử phản hồi) và tab **Tổng hợp Góp ý** cho Admin (KPI, lọc trạng thái, trả lời, xóa): `POST /api/feedback`, `GET /api/feedback/my`, `GET/PATCH/DELETE /api/admin/feedbacks...`.
- Tách backend thành `app.py` + `services/ai_router.py` + `services/coop_realtime.py`; thêm GZip, cache HTML SPA và số câu theo phần, endpoint `GET /livez` và `GET /readyz`.
- Gia cố bảo mật: CSP/HSTS/`X-Frame-Options`/`nosniff`/Referrer-Policy/Permissions-Policy, CORS qua `CORS_ALLOWED_ORIGINS`, rate-limit cổng 10/phút và đăng nhập 8/phút, cache mật khẩu cổng bằng SHA-256 thay vì giữ plaintext trong RAM.
- Thiết kế lại giao diện theo design system **Sơn Mài & Triện Chu Sa** (`DESIGN.md`), menu dạng cột và nút cảnh báo mới.
- Bảng trắng có highlight và lưu nét vẽ; trình soạn đề có nút **in đậm** và **gạch chân**; vòng xoay khi bắt đầu Coop; lưu bài lẻ và tag **Đã làm**.
- Sửa lỗi khởi tạo Redis, lỗi Supabase pooler bị giới hạn và các lỗi hiển thị trước 9/11; ổn định quy tắc chọn model AI.

### V15 — Nháp đồng bộ server và sổ tay nâng cao
- Nháp bài làm lưu `localStorage` + đồng bộ server theo user/đề/scope; card đề hiện **Đang làm dở · x/y câu**; mở trên thiết bị khác vẫn làm tiếp được; nộp bài xóa nháp tương ứng.
- **Sổ tay AI** và **Sổ tay lỗi sai** có bộ lọc theo phần (sổ tay lỗi sai lọc thêm trạng thái), chọn nhiều và xóa hàng loạt (`POST /api/ai-notes/batch-delete`, `POST /api/mistakes/batch-delete`).
- Thêm tab **Lưu ghi chú AI** trong bong bóng gia sư: nhập từ khóa/thuật ngữ, gọi `POST /api/ai-notes/preview` để AI điền bốn trường rồi lưu.
- Nút **Báo sai** trên từng câu gửi kèm tên đề/số câu về Quản trị.
- Test: `test_exam_drafts.py`.

### V16 — Trợ lý AI chống lỗi KaTeX bằng 4 lớp
- KaTeX tải từ jsDelivr kèm SRI → tự chuyển unpkg cùng phiên bản → MathJax local `static/mathjax/` khi CDN lỗi.
- Trích TeX thành placeholder trước khi parse Markdown; `services/latex_guard.py` sửa lỗi phổ biến; `validate_latex` kiểm tra và gửi tối đa một lượt nhắc model xuất lại.
- Test: `test_latex_guard.py`.
- Không đổi database hay biến môi trường bắt buộc.

### V17 — Nhập PDF chuẩn hóa và Launcher Portable
- `services/pdf_normalizer.py` + `test_pdf_normalizer.py`: làm sạch tiền tố câu, HTML entity, underline → LaTeX, gắn `quality_issues`/`needs_review`; trình nhập có bộ lọc **Chỉ câu cần sửa**.
- Chọn nguồn PDF `combined` / `question` / `solution` để audit đúng trường có trong file.
- Bộ builder ZIP chính thức ở repo [nhathuy2804/vact-exam-package](https://github.com/nhathuy2804/vact-exam-package) kèm prompt V3.
- `VACT_Launcher.bat`: bốn chế độ lưu `Local` / `Dropbox` / `OneDrive` / `Google Drive`, tự tải Python Embeddable + rclone, kéo/đẩy `vact.db`, tạo shortcut Desktop và nút **Ngắt (Esc)**.
- Dọn `models/` và `routes/`, đưa model/route về `app.py`; thêm `LICENSE`.

---

## 13. Chạy trên Linux (VACT Portable Launcher)

Bản Linux là launcher riêng `VACT_Launcher_Linux.sh` + `VACT_Launcher_Linux.py` (Python/Tkinter), **không thay đổi** `VACT_Launcher.bat` hay ứng dụng web.

### Tải về & chạy lần đầu

Tải `VACT_Launcher_Linux.sh` cùng kho lưu trữ, rồi chạy:

```bash
chmod +x VACT_Launcher_Linux.sh
./VACT_Launcher_Linux.sh
```

Lần đầu cần mạng để `curl`/`wget` tải `uv`, sau đó launcher tự động:
- Cung cấp **Python nhúng/portable CPython 3.12.x** bên trong thư mục `VACT-Portable` (qua `uv` + `python-build-standalone`), **không yêu cầu Python hệ thống**.
- Tải mã web, tạo `venv`, cài `requirements.txt`.
- Tải **Rclone** Linux (`linux-amd64` hoặc `linux-arm64`) vào `VACT-Portable/rclone/`.
- Tạo biểu tượng `V-ACT Web.desktop` để mở nhanh lần sau.

### Yêu cầu hệ thống

- Linux amd64 hoặc Linux arm64 (`amd64 + arm64`; kiến trúc khác báo lỗi rõ ràng).
- Không dùng `sudo`/`apt`, không cài gói hệ thống, **không cần cài Python hệ thống** và không thay thế `python3` hệ thống.
- Thứ tự chọn Python: `python3.12` ưu tiên; `python3` chỉ chấp nhận nếu `python3.12 -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)'` thành công; nếu không có, launcher tự cài CPython 3.12.x vào `VACT-Portable/python` qua `uv` + `python-build-standalone`.
- Tk/Tcl dùng thư viện chia sẻ hệ thống (`python3-tk` trên Debian/Ubuntu, hoặc `tk`/`tcl` tương đương trên distro khác), `xdg-open` để mở trình duyệt, và một màn hình hiển thị (X11/Wayland). Đây là điều kiện tiên quyết của hệ điều hành, không phải yêu cầu cài Python.
- Gói Python Embedded Windows (`python-3.14.10-embed-amd64`) không được dùng trên Linux; Linux dùng CPython 3.12 riêng biệt trong `VACT-Portable/python`, không tận dụng gói nhúng Windows.

### Các chế độ lưu dữ liệu

`Local`, `Dropbox` (mặc định), `OneDrive`, `Google Drive`. Lựa chọn lưu tại `VACT-Portable/storage_mode.txt`; chế độ `Local` không cần đăng nhập Cloud.

- **Cloud:** Dropbox/OneDrive dùng remote `vactcloud`; Google Drive dùng remote `gdrive` với quyền `scope=drive.file` (chỉ đọc/ghi file ứng dụng tạo trong `VACT-Data/vact.db`, không xem dữ liệu cá nhân khác).
- Người dùng tự tạo Client ID/Secret cho Google Drive nếu muốn.

### Sử dụng hằng ngày

1. Bấm **`1. Tải Python, Web & Rclone`** (nút duy nhất) để cài Python, web, Rclone.
2. (Cloud) Bấm **`2. Đăng nhập Cloud`**, trình duyệt bật để chọn tài khoản và bấm **Cho phép (Allow)**.
3. Bấm **`3. Đặt mật khẩu Web (.env)`** — mật khẩu cổng và mật khẩu admin, tối thiểu 5 ký tự.
4. Bấm **`Bật Web`** (Local) hoặc **`Bật Web & Kéo dữ liệu`** (Cloud): launcher kéo `vact.db` mới nhất từ `<remote>:VACT-Data/vact.db`, rồi mở trình duyệt `http://127.0.0.1:8000` và hiển thị link LAN.
5. Khi dùng xong: bấm **`Tắt Web & Lưu lên Cloud`** (Cloud) hoặc **`Tắt Web`** (Local), hoặc đóng cửa sổ launcher — server tắt an toàn và đẩy `vact.db` mới nhất lên Cloud.
6. Trong lúc tải/cài đặt/đăng nhập, bấm **`Ngắt (Esc)`** để hủy.

### Tệp sinh ra & giữ nguyên dữ liệu

- `VACT-Portable/vact-web/vact.db` (dữ liệu làm bài), `VACT-Portable/rclone/rclone.conf`, `oauth_client.json`, `storage_mode.txt`, log launcher.
- Không commit `.env`, `vact.db`, `vact.db.prev`, `vact.db.pull`, `vact.db-wal`, `vact.db-shm`, `rclone.conf`, `oauth_client.json`.
- `.env` chỉ chỉnh sửa khi server đã dừng. `DATABASE_URL` giữ nguyên `sqlite:///./vact.db`.
- Khi dừng/đóng, launcher gộp WAL (`vact.db-wal`, `vact.db-shm`), kiểm tra, sao lưu `.prev` trước khi thay thế, và giữ `vact.db.pull`/`vact.db.prev` an toàn nếu thao tác không thành công. Không khôi phục `.prev` tự động.

### Tài liệu liên quan

- [`DESIGN.md`](DESIGN.md) — design system, màu sắc, typography, component.
- [`docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md`](docs/VACT_TWO_PDF_WORKFLOW_AND_PROMPT_VI_V2.md) — quy trình chuẩn hóa PDF và prompt.
- [`docs/VACT_ZIP_AI_PROMPT_V2_VI.txt`](docs/VACT_ZIP_AI_PROMPT_V2_VI.txt) — prompt tạo gói ZIP từ PDF đề/lời giải.
- [`docs/VACT_ZIP_AI_PROMPT_V3_VI.txt`](docs/VACT_ZIP_AI_PROMPT_V3_VI.txt) — prompt ZIP mới hơn.
- [Bộ builder ZIP chính thức](https://github.com/nhathuy2804/vact-exam-package) — repo GitHub `nhathuy2804/vact-exam-package` (plugin agent, prompt V3 và script đóng gói); tải ZIP: https://github.com/nhathuy2804/vact-exam-package/archive/refs/heads/master.zip
- [`LICENSE`](LICENSE) — MIT License.
