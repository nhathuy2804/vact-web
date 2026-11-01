# V-ACT V9 – tối ưu điện thoại và nguồn đề

## Thay đổi chính

### 1. Giao diện điện thoại
- Header chuyển thành bố cục nhiều hàng trên màn hình nhỏ; thanh điều hướng cuộn ngang, không ép các tab co lại.
- Rút gọn thương hiệu trên điện thoại.
- Giảm padding ở thư viện, dashboard, lịch sử, sổ tay và trình nhập đề.
- Tăng vùng chạm, đặt font input tối thiểu 16px để tránh iOS tự phóng to khi focus.
- Bảng dữ liệu và vùng công thức có thể cuộn ngang thay vì làm tràn toàn trang.
- Phòng thi: bộ lọc phân môn cuộn ngang; phiếu trả lời được đưa lên trước danh sách câu hỏi trên điện thoại và có nút mở/thu gọn.

### 2. Nguồn đề dạng thẻ do Admin tự tạo
- Không tạo bất kỳ nguồn mặc định nào. Database mới bắt đầu với danh sách nguồn rỗng.
- Admin tạo thẻ trong Quản trị → Nhập / Chỉnh sửa đề, ví dụ `Empire`.
- Khi tạo đề, Admin chọn nguồn trong dropdown.
- Khi sửa đề cũ, Admin có thể gắn nguồn thủ công; nếu chưa chọn thì giữ trạng thái chưa gắn nguồn.
- Thẻ nguồn hiện trên từng card đề trong Thư viện.
- Bộ lọc thư viện hỗ trợ: tất cả nguồn, từng nguồn, và đề chưa gắn nguồn.
- Admin có thể đổi tên hoặc xóa thẻ. Xóa thẻ chỉ bỏ liên kết khỏi đề; không xóa đề, lịch sử hoặc dữ liệu người dùng.
- Tên nguồn được chuẩn hóa khoảng trắng và kiểm tra trùng không phân biệt hoa/thường.

## Database migration

Ứng dụng tự động tạo bảng `exam_sources` và thêm cột nullable `exams.source_id` khi khởi động. Các đề đã tồn tại được giữ nguyên với `source_id = NULL`; không có dữ liệu đề, lịch sử hay sổ tay nào bị xóa.

Không cần chạy SQL thủ công. Giữ nguyên `DATABASE_URL`, `SECRET_KEY`, API keys và các biến môi trường hiện tại.

## Cách cập nhật

1. Giải nén ZIP V9.
2. Copy nội dung thư mục `vact-web` vào repository local hiện tại, cho phép ghi đè. Giữ nguyên `.git/`, `.env`, `.venv/`.
3. Chạy:

```powershell
git add .
git commit -m "Improve mobile layout and add admin-managed exam sources"
git push origin main
```

4. Render Auto-Deploy sẽ triển khai commit mới; nếu không, chọn Manual Deploy → Deploy latest commit.
5. Sau deploy, đăng nhập Admin → Nhập / Chỉnh sửa đề. Tạo thẻ nguồn trước, sau đó chọn thẻ khi tạo đề hoặc mở Sửa đề để gắn cho đề cũ.

## Endpoint mới

- `GET /api/exam-sources` – user đã đăng nhập đọc danh sách nguồn.
- `POST /api/admin/exam-sources` – Admin tạo nguồn.
- `PATCH /api/admin/exam-sources/{source_id}` – Admin đổi tên nguồn.
- `DELETE /api/admin/exam-sources/{source_id}` – Admin xóa nguồn; đề liên quan trở thành chưa gắn nguồn.
- `POST /api/admin/exams` – nhận thêm trường `source_id` (nullable).

## Kiểm thử đã thực hiện

- Python compile.
- JavaScript inline syntax check bằng Node.
- SQLite fresh database.
- SQLite legacy schema migration, giữ nguyên đề cũ và thêm `source_id = NULL`.
- API tạo nguồn, chặn nguồn trùng không phân biệt hoa/thường, gắn nguồn vào đề, trả source label cho thư viện, cập nhật đề cũ, xóa nguồn mà giữ nguyên đề.

Chưa thực hiện kiểm thử trực tiếp trên Supabase production hoặc trình duyệt điện thoại thật; cần xác nhận sau khi deploy.
