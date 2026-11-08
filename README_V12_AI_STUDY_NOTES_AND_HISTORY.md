# V-ACT V12 – AI Study Notes & Individual History Deletion

## Tóm tắt

V12 được xây dựng trực tiếp trên V11 WebSocket Coop. Toàn bộ tính năng V11 được giữ lại; thay đổi mới tập trung vào Sổ tay ghi chú AI và xóa từng lịch sử làm bài.

## 1. Sổ tay ghi chú AI

- Trong lúc làm đề cá nhân hoặc đang ở phòng Coop, người học bôi chọn văn bản bên trong nội dung câu hỏi/đoạn dẫn/phương án của câu hiện tại.
- Một nút nổi `🤖 Lưu ghi chú AI` xuất hiện gần vùng được chọn. Không cần rời khỏi phòng thi/phòng Coop nên đồng hồ và bài làm không bị gián đoạn.
- Văn bản trong nội dung câu hỏi và phương án cho phép bôi chọn; thao tác kéo chọn chữ trên phương án không vô tình chọn đáp án. Giới hạn nội dung chọn: 800 ký tự. Phần ngữ cảnh gửi kèm chỉ gồm đoạn dẫn, câu hỏi và các phương án được API đề thi công khai trả về; không gửi đáp án đúng hoặc lời giải ẩn.
- Backend gọi AIRouter hiện có ở chế độ fast, ưu tiên các nhà cung cấp đang được cấu hình theo hàng chờ hiện tại. AI tạo bốn trường:
  - `expression`: từ/cụm từ/vế/cấu trúc/thuật ngữ cần ghi nhớ.
  - `meaning_vi`: nghĩa hoặc giải thích tiếng Việt.
  - `usage`: cấu trúc/cách dùng, kết hợp từ, điều kiện áp dụng hoặc lưu ý.
  - `example`: ví dụ ngắn; với tiếng Anh có kèm bản dịch.
- Nội dung được lưu vào bảng `ai_study_notes`, tách riêng khỏi `mistakes`.
- Tab mới `🧠 Sổ tay AI` hiển thị mỗi mục thành một dòng ngắn: expression + bản xem trước nghĩa (tối đa 150 ký tự, có dấu `…` nếu cắt) + nút `Xem thêm`.
- `Xem thêm` mở phần chi tiết gồm nội dung đã chọn và bốn trường có thể sửa thủ công. `Lưu chỉnh sửa` cập nhật trực tiếp vào database; mỗi ghi chú có thao tác xóa riêng.
- Ghi chú thuộc về user tạo ra; GET/PATCH/DELETE đều kiểm tra `user_id` ở backend.
- Ghi chú độc lập với đề và lịch sử: xóa một lần làm bài hoặc xóa đề không làm mất ghi chú. Admin reset dữ liệu người dùng hoặc xóa tài khoản sẽ xóa cả ghi chú AI của người đó.

### API mới

- `GET /api/ai-notes` – danh sách ghi chú của tài khoản hiện tại.
- `POST /api/ai-notes/generate` – gọi AI, kiểm tra JSON, lưu ghi chú và trả lại mục mới.
- `PATCH /api/ai-notes/{note_id}` – chỉnh sửa expression, meaning, usage, example.
- `DELETE /api/ai-notes/{note_id}` – xóa một ghi chú của tài khoản hiện tại.

## 2. Xóa từng lịch sử làm bài

- Mỗi thẻ trong tab `Lịch sử` có nút `🗑 Xóa` riêng.
- Frontend hỏi xác nhận trước khi gọi API.
- Endpoint `DELETE /api/submissions/{submission_id}` chỉ xóa nếu bản ghi thuộc về tài khoản hiện tại; truy cập ID của người khác trả về 404.
- Không xóa các ghi chú AI, sổ tay lỗi sai hoặc bài làm khác.
- Nút `Xóa toàn bộ lịch sử` hiện có vẫn hoạt động như trước.

## 3. Database và triển khai

- Không thêm Python dependency hoặc biến môi trường.
- `AIStudyNote` được khai báo trong SQLAlchemy model; `Base.metadata.create_all()` tự tạo bảng `ai_study_notes` khi ứng dụng khởi động trên database V11 cũ. Không cần chạy SQL thủ công.
- Dữ liệu V11 (tài khoản, thư viện đề, submissions, mistakes, Coop rooms, answers, messages) không bị thay đổi bởi tính năng này.
- Giữ nguyên `.env`, `.git/`, `.venv/`, database và cấu hình Render hiện có.
- Giữ Start Command một worker như V11 để WebSocket Coop tiếp tục broadcast trong cùng tiến trình.

## 4. Cập nhật từ V11

1. Sao lưu PostgreSQL/Supabase trước khi deploy.
2. Giải nén ZIP V12; chép nội dung thư mục `vact-web` vào repository hiện tại và cho phép ghi đè.
3. Giữ lại `.env`, `.git/`, `.venv/` và các file cấu hình riêng.
4. Chạy:

```powershell
git status
git add .
git commit -m "Add AI study notes and individual history deletion"
git push origin main
```

5. Đợi Render deploy commit hoặc chọn **Manual Deploy → Deploy latest commit**.
6. Không cần đổi API keys, `DATABASE_URL`, `SECRET_KEY`, hay Start Command.

## 5. Kiểm thử V12

- `python -m py_compile app.py`.
- Kiểm tra cú pháp các script JavaScript inline bằng `node --check`.
- FastAPI TestClient với SQLite cô lập và AI mock: sinh ghi chú, parse JSON có/không code fence, lưu metadata câu hỏi, liệt kê riêng theo user, chỉnh sửa thủ công, cấm user khác truy cập, xóa ghi chú, xóa lịch sử từng bản ghi và xác nhận bảng mới được tạo.
- Kiểm tra HTML parse và đóng gói ZIP.
- Giao diện bôi chọn được tích hợp cho cả thẻ câu hỏi trong bài thi cá nhân và câu hiện tại trong Coop; thao tác chuột/nhấn giữ thực tế vẫn cần xác nhận trên trình duyệt sau deploy.

## 6. Giới hạn xác minh

- AI được mock trong kiểm thử; chưa gọi API thật với các key trên Render. Nội dung và thời gian tạo ghi chú phụ thuộc model/provider thực tế; frontend có trạng thái chờ và hiển thị lỗi nếu AI không trả về đủ bốn trường.
- Chưa deploy lên Render/Supabase thật.
- Chưa chạy kiểm thử hình ảnh trình duyệt/mobile trên production. Chức năng bôi chọn đã được kiểm tra tĩnh qua markup và JavaScript syntax; thao tác chọn văn bản thực tế nên được xác nhận sau deploy trên desktop và điện thoại.
