# V-ACT V10 – Luyện theo phần & Coop

## Những thay đổi chính

### 1. Trang luyện tập theo từng phần

- Thêm tab **Luyện theo phần** riêng trong thanh điều hướng.
- Chọn một đề rồi luyện riêng một trong bốn phần:
  - Tiếng Việt (câu 1–30)
  - Tiếng Anh (câu 31–60)
  - Toán học (câu 61–90)
  - Tư duy khoa học (câu 91–120)
- Phần Tư duy khoa học vẫn là một section thống nhất. Không thay đổi schema ZIP hay yêu cầu nhập lại đề.
- Luyện từng phần dùng chế độ đếm lên, lưu thành lượt riêng trong lịch sử. Điểm luyện từng phần không làm tăng số lần thi đủ đề hoặc điểm trung bình bảng xếp hạng.
- Dashboard vẫn có thể tổng hợp độ chính xác theo phân môn từ cả lượt thi đủ đề và lượt luyện riêng.

### 2. Coop – phòng làm đề chung

- Thêm tab **Coop** riêng.
- Người dùng và Admin đều có thể tạo phòng hoặc tham gia bằng mã 6 ký tự.
- Chủ phòng chọn đề và giới hạn thành viên từ 2 đến 10 (tính cả chủ phòng).
- Chủ phòng bắt đầu/kết thúc buổi làm bài. Thời gian dùng đồng hồ máy chủ, không phụ thuộc đồng hồ trên từng trình duyệt.
- Mọi thành viên dùng chung phiếu trả lời. Khi một người đổi đáp án, lựa chọn mới được lưu vào database và các thành viên khác thấy qua đồng bộ.
- Phòng có chat chung. Tin nhắn và phản hồi AI được lưu để tất cả thành viên trong phòng cùng xem.
- Khi hỏi một câu cụ thể, backend tra nội dung, đáp án và lời giải chính thức từ đề trong database rồi gửi cho AI. API tải đề vào trình duyệt vẫn loại `correct_answer` và `explanation`.
- Khi chủ phòng kết thúc hoặc hết giờ, backend chấm phiếu chung và ghi một kết quả vào lịch sử của từng tài khoản đã tham gia; sổ tay lỗi sai được cập nhật riêng theo từng người.
- Nếu chủ phòng rời phòng hoặc mất kết nối quá thời gian heartbeat, quyền chủ phòng được chuyển cho một thành viên đang hoạt động.

### 3. Phiếu trả lời chia nhóm

Phiếu trả lời 120 câu được chia theo bốn nhóm: Tiếng Việt, Tiếng Anh, Toán học và Tư duy khoa học. Cách chia nhóm được áp dụng trong phòng thi cá nhân và Coop. Không thay đổi số câu hoặc số thứ tự.

## Kiến trúc đồng bộ Coop

V10 dùng trạng thái lưu trong PostgreSQL (Supabase) và polling mỗi 3 giây, không yêu cầu WebSocket hay dịch vụ realtime bên ngoài. Cách này phù hợp với triển khai Render hiện tại, nhưng số request database tăng theo số phòng và số thành viên. Mỗi phòng có tối đa 10 thành viên; chat AI được tuần tự hóa theo phòng và có giới hạn gửi để tránh nhiều thành viên đồng thời gọi AI.

Đây là đồng bộ gần thời gian thực, không phải truyền tức thời từng mili giây. Khi mạng chập chờn, trình duyệt sẽ lấy lại trạng thái mới nhất ở lượt polling tiếp theo.

## Database và khả năng tương thích

- Không yêu cầu thay đổi `DATABASE_URL`, `SECRET_KEY`, API key hay các biến môi trường hiện tại.
- Không cần tạo Supabase project mới.
- Migration cộng thêm cột `submissions.scope_name` (mặc định `full` cho dữ liệu cũ) nếu chưa có.
- Tạo thêm các bảng `coop_rooms`, `coop_room_members`, `coop_room_answers`, `coop_room_messages`.
- Không thay đổi cấu trúc `questions.json`, `manifest.json` hoặc định dạng ZIP nhập đề.
- Dữ liệu đề, nguồn đề, bài làm, sổ tay và tài khoản cũ được giữ nguyên.

## Cập nhật từ V9

1. Sao lưu Supabase trước khi deploy.
2. Giải nén ZIP V10 và copy nội dung thư mục `vact-web` vào repository local hiện có, cho phép ghi đè.
3. Giữ nguyên `.git/`, `.env`, `.venv/` và các file bí mật/cấu hình local.
4. Tại PowerShell trong thư mục repository:

```powershell
git status
git add .
git commit -m "Add section practice and collaborative Coop rooms"
git push origin main
```

5. Render Auto-Deploy hoặc chọn **Manual Deploy → Deploy latest commit**.
6. Sau deploy, kiểm tra `/healthz`, tab Luyện theo phần, rồi tạo một phòng Coop thử với 2 tài khoản.

## Kiểm thử đã chạy

- Python compile và JavaScript syntax check.
- Migration từ schema V9: dữ liệu submission/đề/lỗi sai cũ còn nguyên; `scope_name` mặc định `full`; các bảng Coop được tạo.
- Luyện một phần: ghi đúng scope, số câu và điểm; Dashboard không cộng lượt luyện riêng vào số lần thi đủ đề/bảng xếp hạng.
- Coop: tạo phòng, tham gia, giới hạn 10 người, từ chối người thứ 11, kiểm soát thành viên, không lộ đáp án qua API đề, đồng bộ đáp án, chat AI dùng chung, chuyển quyền chủ phòng và ghi lịch sử cho thành viên.

Kiểm thử cục bộ không thay thế kiểm thử trực quan trên Render/mobile hoặc kiểm thử với API AI thật.
