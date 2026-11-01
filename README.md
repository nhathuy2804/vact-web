# V-ACT Private Practice

Website luyện đề V-ACT riêng tư: FastAPI + HTML/Alpine.js + Supabase PostgreSQL, có thể chạy local bằng SQLite.

## Cập nhật hiển thị công thức (Math Render Fix)

Bản này sửa việc công thức đôi khi còn hiện nguyên `$...$` trong câu hỏi/lời giải hoặc tin nhắn AI:

- Bảo vệ công thức trước Markdown với bốn dạng delimiter: `$...$`, `$$...$$`, `\(...\)`, `\[...\]`.
- Dùng `MutationObserver` để tự render lại sau khi Alpine cập nhật `x-html`/danh sách câu hỏi/chat; không còn phụ thuộc vào một số lần gọi `$nextTick()` thủ công.
- Có fallback renderer trực tiếp qua `katex.renderToString` nếu Auto-render extension không hoạt động.
- Có CDN dự phòng unpkg cùng SRI integrity pin nếu jsDelivr không tải được.
- Prompt gia sư AI nhắc rõ định dạng LaTeX, không đặt công thức trong code block và không HTML-escape delimiter.

Sau khi deploy, hard refresh trình duyệt bằng `Ctrl + F5` rồi kiểm tra công thức trong câu hỏi Toán, lời giải và chat AI.

## 1. Cấu trúc

```text
vact-web/
├── app.py
├── requirements.txt
├── render.yaml
├── .python-version
├── .env.example
├── .gitignore
├── static/
│   ├── favicon.ico
│   ├── favicon-32x32.png
│   ├── apple-touch-icon.png
│   ├── og-image.png
│   ├── site.webmanifest
│   ├── vact-exam-package-template.zip
│   └── vact-zip-ai-prompt-vi.txt
├── VACT_ZIP_AI_PROMPT_VI.txt
└── templates/
    └── index.html
```

## 2. Chạy local trên Windows

Yêu cầu Python 3.12.x.

Mở PowerShell tại thư mục dự án:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Mở `.env`, thay `SECRET_KEY`, `SITE_PASSWORD`, `ADMIN_PASSWORD` bằng giá trị riêng. Có thể tạo `SECRET_KEY` bằng:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Sau đó chạy:

```powershell
uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Mở `http://127.0.0.1:8000`. Khi dùng local, `DATABASE_URL=sqlite:///./vact.db` sẽ tạo file SQLite trong thư mục dự án.

## 3. Tạo PostgreSQL trên Supabase

1. Tạo project PostgreSQL trên Supabase.
2. Mở **Connect** trong Supabase Dashboard.
3. Chọn **Session pooler** và sao chép nguyên connection string do Supabase cung cấp. Không tự đoán pooler host hoặc username.
4. Thay `[YOUR-PASSWORD]` bằng mật khẩu database. Nếu mật khẩu có ký tự đặc biệt như `@`, `#`, `?`, `&` hoặc dấu cách, phải URL-encode các ký tự đó.
5. Dùng URL này làm biến môi trường `DATABASE_URL` trên Render. Không dùng Supabase `anon key`, `service_role key` hoặc Project URL thay cho PostgreSQL connection string.

Ví dụ hình thức URL (chỉ minh họa, không phải host thật):

```text
postgresql://postgres.PROJECT_REF:DB_PASSWORD@POOLER_HOST:5432/postgres?sslmode=require
```

Ứng dụng tự chuyển `postgresql://` thành `postgresql+psycopg://` để dùng psycopg 3 đã được cài trong `requirements.txt`. Session pooler phù hợp với host IPv4-only như một số môi trường triển khai; Supabase Direct connection dùng IPv6 trừ khi có IPv4 add-on.

## 4. Deploy lên Render Free bằng Blueprint

### A. Đưa code lên GitHub

1. Tạo một repository riêng tư trên GitHub.
2. Upload toàn bộ nội dung thư mục dự án lên **root** của repository (đặc biệt phải để `render.yaml` ở root).
3. Không upload file `.env`, file database `.db`, API key hoặc mật khẩu thật.

### B. Tạo dịch vụ Render

1. Mở Render Dashboard.
2. Chọn **New → Blueprint**.
3. Kết nối repository vừa tạo và chọn branch cần deploy.
4. Render đọc `render.yaml`, tạo một Web Service Free và yêu cầu nhập các biến bí mật được đánh dấu `sync: false`.
5. Nhập tối thiểu:
   - `DATABASE_URL`: Supabase Session Pooler connection string.
   - `SITE_PASSWORD`: mật khẩu chung của cổng website, tối thiểu 5 ký tự.
   - `ADMIN_PASSWORD`: mật khẩu ban đầu cho tài khoản admin, tối thiểu 5 ký tự.
   - `GEMINI_API_KEY` hoặc một API key AI khác nếu muốn bật chức năng AI.
6. `SECRET_KEY` được Render tự sinh. Không tự thay đổi giá trị này sau khi deploy.
7. Deploy và chờ Build/Deploy hoàn tất.

Nếu không dùng Blueprint, tạo **New → Web Service**, chọn runtime Python, nhập:

- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app:app --host 0.0.0.0 --port $PORT --workers 1`
- Health Check Path: `/healthz`

Sau đó tự khai báo các biến môi trường tương tự danh sách trong `render.yaml`.

### C. Đăng nhập lần đầu

- Mở URL `*.onrender.com` được Render cấp.
- Nhập `SITE_PASSWORD` tại cổng nội bộ.
- Đăng nhập bằng username `admin` (hoặc `ADMIN_USERNAME` nếu bạn đã đổi) và `ADMIN_PASSWORD` vừa thiết lập.
- Tạo tài khoản user cho bạn bè từ màn hình đăng nhập/đăng ký.
- Vào trang Quản trị để kiểm tra trạng thái API key, đổi mật khẩu cổng web và nhập đề.

Lần khởi động đầu, ứng dụng tự tạo bảng và tài khoản admin trong database; migration bổ sung cột `is_bookmarked` cũng chạy tự động. Không cần chạy lệnh SQL thủ công.

### Dùng tiếp database từ bản ZIP cũ

- Dùng lại đúng Supabase project chứa dữ liệu cũ và cập nhật `DATABASE_URL` sang **Session pooler**.
- Đặt `ADMIN_USERNAME` đúng với tài khoản admin hiện có nếu muốn giữ tài khoản đó. Nếu tài khoản cũ dùng mật khẩu mặc định `admin123`, cần khai báo `ADMIN_PASSWORD` mới (tối thiểu 5 ký tự); ứng dụng sẽ thay mật khẩu cũ lúc khởi động.
- Nếu cổng web cũ dùng `vact2026` hoặc mật khẩu dưới 5 ký tự, bắt buộc đặt `SITE_PASSWORD` mới (tối thiểu 5 ký tự). Ứng dụng sẽ chuyển hash cũ sang hash mới và xóa giá trị plaintext cũ.
- Lần đăng nhập đầu sau khi nâng cấp, tất cả người dùng nên đăng nhập lại vì định dạng token mới có thể làm token cũ mất hiệu lực. Dữ liệu đề thi, lịch sử và sổ tay hiện có được giữ lại; migration bổ sung cột bookmark tự động.
- API key dạng plaintext do bản cũ lưu trong database sẽ được mã hóa lại khi backend đọc cấu hình lần đầu. Giữ cố định `SECRET_KEY` kể từ bản nâng cấp này.

## 5. Google Search Console, favicon và SEO cơ bản

Ứng dụng có sẵn favicon nhiều kích thước, ảnh Open Graph 1200×630, metadata chia sẻ, `robots.txt`, `sitemap.xml` và `site.webmanifest`.

Để xác minh website trên Google Search Console:

1. Mở https://search.google.com/search-console/ và chọn **Add property → URL prefix**.
2. Nhập URL chính xác, ví dụ `https://vact-private-practice.onrender.com/`.
3. Chọn phương thức **HTML tag** và sao chép riêng giá trị `content` trong thẻ `google-site-verification` do Google cấp.
4. Trên Render, mở **Environment** của Web Service và tạo biến `GOOGLE_SITE_VERIFICATION` với đúng token đó (chỉ token, không dán cả thẻ meta).
5. Lưu thay đổi để Render deploy lại, mở trang chủ và kiểm tra View Page Source có `google-site-verification` đúng token; sau đó nhấn **Verify** trong Search Console.
6. Sau khi xác minh, gửi sitemap tại `https://TEN-MIEN/sitemap.xml` trong mục **Sitemaps**.

Với domain `onrender.com`, dùng **URL-prefix property**. Chỉ dùng Domain property khi bạn sở hữu và có thể sửa DNS của tên miền gốc. Search Console chỉ xác minh quyền sở hữu và cung cấp báo cáo; không đảm bảo website sẽ xuất hiện ngay trên Google.

Website vẫn có cổng mật khẩu ở giao diện và các API yêu cầu thông tin truy cập. Google có thể nhìn thấy metadata/trang giới thiệu công khai, nhưng không thể đăng nhập để đọc đề thi, điểm số hay dữ liệu cá nhân. Không đặt nội dung riêng tư vào metadata hoặc sitemap.

## 6. Cấu hình AI

Có thể khai báo key qua Render Environment hoặc vào **Quản trị → Cấu hình hệ thống** để nhập key. Các key được mã hóa Fernet trước khi lưu trong bảng `system_settings`; API quản trị chỉ trả về trạng thái đã/chưa cấu hình, không trả key gốc về trình duyệt.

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

**Quan trọng:** `SECRET_KEY` vừa ký token đăng nhập vừa là gốc sinh khóa mã hóa API key. Giữ nguyên nó. Nếu thay hoặc mất `SECRET_KEY`, token cũ mất hiệu lực và các API key đã mã hóa không thể giải mã; khi đó phải nhập lại API key trong trang Quản trị.

## 7. Nhập đề và quy tắc điểm

- ZIP ban đầu chỉ có một đề mẫu 5 câu để kiểm tra luồng làm bài; đây không phải đề V-ACT đủ 120 câu.
- Muốn có đề thật, đăng nhập Admin và nhập PDF từ trang Quản trị.
- Trình nhập chia PDF thành batch tối đa 2 trang/lượt, gửi ảnh trang + text layer tới AI Vision. Sau khi quét, cần rà lại số câu, đáp án, lời giải, đoạn dẫn và ảnh cắt trước khi lưu. AI có thể đọc nhầm chữ/đáp án hoặc xác định vùng ảnh chưa chính xác.
- Mỗi câu đúng được 10 điểm. Đề 120 câu đạt tối đa 1.200 điểm; đề test 5 câu chỉ đạt tối đa 50 điểm.
- Câu sai, bỏ trống và câu được đánh dấu phân vân được đưa vào Sổ tay lỗi sai. Khi làm lại đúng một câu và không còn đánh dấu, mục cũ của câu đó được gỡ khỏi danh sách ôn tập.
- Ảnh cắt được lưu Base64 WebP trong JSON của đề, không phải file Storage riêng. Mỗi ảnh bị giới hạn kích thước dữ liệu và toàn đề có giới hạn 25 MB; kích thước ảnh thực tế phụ thuộc độ phân giải/nội dung, không thể cam kết mọi ảnh đều 10–25 KB.


## 7.1. Nhập đề từ ZIP không cần AI API (version 1)

Trong **Quản trị → Nhập / Chỉnh sửa đề**, khu vực “Nhập đề từ ZIP — không gọi AI API” nhận một gói ZIP đã chuẩn hóa. Website chỉ kiểm tra và nạp **bản xem trước** vào trình biên tập; không lưu database cho đến khi Admin rà soát và nhấn **Lưu Đề Thi Vào Thư Viện**. Có thể tải gói mẫu tại `/static/vact-exam-package-template.zip`.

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

Giới hạn bảo vệ server: ZIP tải lên tối đa 25 MB; tổng giải nén tối đa 35 MB; tối đa 300 file; tối đa 120 câu; mỗi ảnh tối đa 1,05 MB; tổng ảnh tối đa 16 MB; dữ liệu đề sau khi gắn ảnh tối đa 25 MB. Ảnh hỗ trợ WebP, PNG, JPEG. Không dùng ZIP mã hóa mật khẩu. Gói mẫu trong `static/vact-exam-package-template.zip` chỉ có 3 câu minh họa, không phải đề dùng để thi.

**Quy trình khuyến nghị:** gửi PDF cho ChatGPT để phân tích và chuẩn hóa; yêu cầu xuất đúng `manifest.json`, `questions.json` và ảnh; đóng thành ZIP; vào Admin tải ZIP; rà soát đáp án/ảnh/LaTeX/nguồn; cuối cùng mới lưu vào thư viện. Không nên coi bản trích xuất từ AI là chính xác tuyệt đối.

## 7.2. Xử lý lỗi và thử lại batch PDF

Nếu batch AI Vision lỗi, quá trình dừng tại batch đó (không âm thầm tiếp tục và không để trạng thái “Đang gọi AI” treo). Những batch đã thành công vẫn được giữ lại. Khối lỗi hiển thị chi tiết provider/status và có nút **Thử lại từ trang X–Y**; nút này thử lại batch lỗi rồi tiếp tục các trang còn lại trong khoảng ban đầu.

Vision request giới hạn output token mặc định 8.192 (`VISION_MAX_OUTPUT_TOKENS`) bằng `max_completion_tokens` trên OpenRouter (tham số hiện được tài liệu OpenRouter khuyến nghị thay cho `max_tokens`) để tránh yêu cầu mặc định 65.536 token gây HTTP 402 khi tài khoản không đủ credit. Khi OpenRouter báo số token có thể chi trả thấp hơn, backend tự thử lại một lần với 90% ngân sách được báo (nếu tối thiểu 1.024 token). Hạn mức thấp hơn 1.024 hoặc credit thực sự bằng 0 vẫn cần nạp credit/đổi nhà cung cấp. HTTP 503 từ nhà cung cấp vẫn có thể xảy ra; dùng nút retry hoặc nhập ZIP offline.

## 8. Kiểm tra sau deploy

1. Mở `https://TEN-DICH-VU.onrender.com/healthz`. Kết quả thành công có `ok: true` và `database: connected`.
2. Đăng nhập Admin, mở trang Thư viện, kiểm tra đề mẫu.
3. Làm thử đề mẫu, nộp một câu đúng và kiểm tra điểm 10/50.
4. Đánh dấu một câu, nộp bài và kiểm tra Sổ tay lỗi sai có nhãn phân vân.
5. Thử đổi mật khẩu tài khoản, đăng xuất rồi đăng nhập lại.
6. Nhập API key và kiểm tra trang Quản trị chỉ hiển thị trạng thái đã cấu hình.
7. Nhập một PDF ngắn để kiểm chứng AI Vision trước khi import đề lớn.

## 9. Giới hạn của gói miễn phí và sao lưu

- Render Free tự spin down sau 15 phút không có traffic; lần truy cập kế tiếp có thể mất khoảng một phút để thức dậy. Filesystem của Render là ephemeral, nên **không được dùng SQLite để lưu dữ liệu trên Render**. Phải cấu hình `DATABASE_URL` trỏ đến Supabase.
- Supabase Free có thể pause project khi hoạt động database thấp trong khoảng một tuần. Khi project bị pause, dữ liệu vẫn được giữ và có thể resume trong thời hạn theo chính sách của Supabase; đây không phải là cam kết uptime liên tục.
- Supabase Free không có automatic daily backups. Hãy chủ động export database định kỳ và lưu bản backup ngoài Supabase/GitHub. Với dữ liệu quan trọng hoặc nhóm sử dụng thường xuyên, nên cân nhắc gói có backup tự động.
- Render Free và Supabase Free có giới hạn tài nguyên/quota; nhiều request AI/PDF hoặc nhiều người dùng đồng thời có thể chậm, lỗi giới hạn nhà cung cấp hoặc chạm quota.
- Đồng hồ và tự động nộp bài chạy ở trình duyệt; đây là công cụ luyện tập, không phải hệ thống thi có giám sát. Người dùng có quyền kiểm soát trình duyệt vẫn có thể can thiệp thời gian bằng Developer Tools.

## 10. Bảo mật vận hành

- Đặt repository GitHub ở chế độ Private.
- Không commit `.env`, API key, connection string hoặc file database.
- Không chia sẻ `SITE_PASSWORD` công khai. Người có mật khẩu cổng và tự đăng ký vẫn có thể tạo tài khoản user; đây là cổng hạn chế truy cập, không thay thế tài khoản.
- Không gửi `DATABASE_URL` hoặc `SECRET_KEY` cho người dùng khác.
- Kiểm tra log Render sau lần deploy đầu và sau khi thay cấu hình AI.
- Giữ bản backup trước khi xóa đề, xóa user hoặc nâng cấp schema lớn.


## 11. Cập nhật phiên bản đang deploy

Không tạo service Render hoặc Supabase mới. Ghi đè code mới trong repository local, giữ nguyên `.git/`, `.env` và cấu hình Render; sau đó chạy:

```powershell
git add app.py templates/index.html README.md render.yaml .env.example static/
git commit -m "Add offline ZIP exam import and resumable PDF batches"
git push origin main
```

Render Auto-Deploy sẽ deploy commit mới. Biến `VISION_MAX_OUTPUT_TOKENS` trong code mặc định là 8192 nên không cần tự tạo biến môi trường thủ công; Blueprint có khai báo giá trị này để đồng bộ rõ ràng. Giữ nguyên `DATABASE_URL`, `SECRET_KEY`, `SITE_PASSWORD`, `ADMIN_PASSWORD` và các API key hiện có.


## Update 2026-11-01 v3

- Cron monitor: dùng `GET https://<service>.onrender.com/cron/ping` (hoặc `/ping`) để nhận body `ok` rất nhỏ; `/healthz` vẫn dùng khi cần kiểm tra kết nối database. Không dùng homepage `/` cho cron monitor vì endpoint này trả HTML giao diện lớn.
- PDF Vision: ngân sách mặc định 300 giây mỗi batch; timeout từng provider 60 giây; nếu hết một vòng model mà còn thời gian, hệ thống lặp lại vòng tiếp theo. Lỗi cấu hình/credit/model vĩnh viễn (400/401/402/403/404/413/422) sẽ loại provider đó khỏi các vòng còn lại; timeout, lỗi mạng, 429, 5xx và output không hợp lệ được thử lại.
- Dashboard: `/api/dashboard` trả radar accuracy theo Tiếng Việt, Tiếng Anh, Toán học, Tư duy khoa học và bảng xếp hạng trung bình chuẩn hóa theo % của các lần nộp.
- AI tutor: khi đang làm một đề, nhập “giải câu 61”; frontend gửi exam ID + question number, backend tra câu từ PostgreSQL và chỉ gửi văn bản/đoạn dẫn/phương án cho model chat. Không gửi ảnh và không dùng Vision.
- Prompt tạo ZIP offline: `VACT_ZIP_AI_PROMPT_VI.txt` và `/static/vact-zip-ai-prompt-vi.txt`.


### Cron monitor endpoint

Use `GET https://<your-render-service>.onrender.com/cron/ping` (or `/ping`) for an external monitor that only needs a small response. It returns plain text `ok` (2 bytes) and does not query PostgreSQL. Use `/healthz` instead when the monitor should also verify the database connection. Do not configure a body-heavy route such as `/` as a cron health probe.

### Dashboard and tutor context

- The Dashboard tab is available to authenticated members. The spider chart aggregates correct/total counts for each of the four V-ACT sections across all their submitted attempts.
- The common leaderboard averages each user's normalized attempt percentages, so short sample exams and full 120-question exams are comparable; the score equivalent is also shown on a 1,200-point scale. It returns display names and aggregates only, not account identifiers or per-attempt answers.
- While a user is in the exam room, entering a message such as `Giải câu 61` lets the backend load that question's text, passage, and A/B/C/D options from PostgreSQL. The tutor request is text-only and does not include the question's image or call Vision. If a figure is essential, the tutor must say so rather than guess.


## 9. Cập nhật v4 — xóa dữ liệu cá nhân, tiếp tục bài làm và quét PDF chồng lấn

- **Lịch sử:** tab Lịch sử có nút Xóa toàn bộ lịch sử. API `DELETE /api/submissions` chỉ xóa các lần nộp thuộc tài khoản đang đăng nhập.
- **Sổ tay:** tab Sổ tay có nút Xóa tất cả. API `DELETE /api/mistakes` chỉ xóa các mục thuộc tài khoản đang đăng nhập.
- **Tiếp tục bài làm:** bản nháp được lưu tại localStorage theo user và exam. Khi rời phòng thi, hệ thống lưu trạng thái và tạm dừng đồng hồ. Khi mở lại, người dùng chọn tiếp tục bản nháp hoặc xác nhận xóa bản nháp để bắt đầu lượt mới. Thời gian ở ngoài phòng thi không bị trừ; bài chỉ tự nộp khi đồng hồ đếm ngược thực sự về 0 trong lúc phòng thi đang chạy.
- **PDF cross-page:** batch Vision dùng cửa sổ hai trang chồng lấn một trang (1–2, 2–3, 3–4...). Mỗi ranh giới trang được gửi cùng nhau ít nhất một lần, giúp câu hỏi/đoạn dẫn/phương án vắt qua hai trang có đủ ngữ cảnh. Các câu trùng số do trang overlap được hợp nhất theo độ đầy đủ và giữ ảnh đã cắt.

**Đánh đổi của chế độ PDF chồng lấn:** một file N trang sẽ cần tối đa N−1 lượt Vision cho khoảng N trang liên tiếp (thay vì khoảng N/2 lượt trước đây), nên số lượt gọi và chi phí token có thể tăng gần gấp đôi. Đổi lại, giảm nguy cơ bỏ sót câu hỏi bị chia giữa hai trang. Nếu ngân sách API hạn chế, nên quét theo từng khoảng nhỏ hoặc dùng phương án nhập ZIP offline.

Bản quét chồng lấn cũng đánh dấu cảnh báo `answer_conflict` nếu hai batch trả về đáp án khác nhau cho cùng một số câu. Câu đó được tính vào số câu cần Admin rà soát và hiển thị nhãn cảnh báo trong trình biên tập; không được xem là đáp án đã xác thực.


## Update V6 — kiểm soát chất lượng OCR/LaTeX và đáp án cho AI tutor

- Mọi luồng nhập ZIP và lưu/chỉnh đề trong Admin đều chạy qua `validate_exam_questions`. Backend từ chối ký tự Private Use Area (thường là lỗi font/OCR), phương án có dấu hiệu bị dính lời giải/đoạn dẫn, lời giải dính nội dung câu kế tiếp và lời giải Toán có biểu thức nhưng thiếu delimiter LaTeX. Các lỗi này bị chặn trước khi ghi vào PostgreSQL.
- Dùng `/static/VACT_ZIP_AI_PROMPT_V2_VI.txt` để yêu cầu AI tạo gói ZIP. Prompt V2 buộc AI dựng lại lời giải Toán từ ảnh trang PDF, tách riêng nguồn PDF đề và PDF đáp án, tạo `IMAGE_AUDIT.csv`, contact sheet và kiểm tra OCR trước khi đóng gói.
- Khi học sinh hỏi một câu trong đề đang mở (ví dụ “Giải câu 64”), backend tra đáp án chính thức và lời giải gốc từ database rồi gửi vào ngữ cảnh chat server-side, kể cả trước lần nộp đầu tiên. API đọc đề thông thường vẫn không trả đáp án/lời giải cho trình duyệt.
- Trợ lý được chỉ dẫn xem đáp án chính thức làm mốc, ưu tiên lời giải nguồn; nếu hai nguồn mâu thuẫn thì phải nêu rõ, không tự ý đổi đáp án. Nếu lời giải nguồn trống thì AI tự giải nhưng phải nói rõ đó là lời giải tự dựng.

---

## V9 – Mobile layout & nguồn đề

V9 cải thiện bố cục điện thoại và bổ sung nguồn đề dạng thẻ do Admin tự tạo. Không có thẻ nguồn mặc định. Đề cũ được giữ nguyên và có thể gắn nguồn thủ công qua chức năng Sửa đề. Hướng dẫn chi tiết: `README_V9_MOBILE_SOURCE_TAGS.md`.
