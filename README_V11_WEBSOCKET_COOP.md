# V-ACT V11 – Coop WebSocket, AI streaming, lọc nhãn & luyện theo phần

## Thay đổi trong V11

### 1. Đồng bộ đáp án qua WebSocket

- Khi vào phòng, trình duyệt mở kết nối WebSocket `ws://` hoặc `wss://` tới `/ws/coop/{room_id}`.
- Token đăng nhập và mật khẩu cổng web được gửi trong frame xác thực đầu tiên, không đặt trên URL.
- Khi đáp án đã commit vào database, server phát sự kiện `answer_updated` tới các thành viên đang kết nối.
- Frontend cập nhật phiếu đáp án ngay khi nhận sự kiện, không phải đợi chu kỳ polling.
- Polling 5 giây chỉ còn là phương án dự phòng khi WebSocket mất kết nối; trình duyệt tự kết nối lại theo backoff và tải trạng thái mới nhất.
- Heartbeat WebSocket mỗi 25 giây duy trì presence. TTL thành viên vẫn là 180 giây để tránh đánh dấu nhầm người dùng đang chuyển tab hoặc dùng điện thoại.

### 2. Giảm nghẽn khi lưu đáp án

- Endpoint lưu đáp án không còn khóa toàn bộ bản ghi phòng.
- PostgreSQL và SQLite dùng atomic upsert trên khóa `(room_id, question_number)`.
- Hai thành viên cập nhật hai câu khác nhau không phải chờ cùng một khóa cấp phòng.
- Server chỉ phát sự kiện sau khi transaction đã commit.

### 3. Chat AI nhanh hơn và truyền nội dung dần

- Tin nhắn người dùng được lưu và phát tới cả phòng ngay; API chat trả trạng thái đã xếp tác vụ thay vì chờ AI hoàn tất.
- AI chạy bằng FastAPI BackgroundTasks, không giữ request chat mở trong lúc gọi nhà cung cấp.
- Với nhà cung cấp tương thích OpenAI streaming (Groq, xKiro, OpenRouter), server phát từng đoạn `ai_delta` để mọi thành viên thấy câu trả lời đang hình thành.
- Gemini vẫn được hỗ trợ theo chế độ phản hồi đầy đủ (không streaming trong phiên bản này).
- Chế độ Coop ưu tiên nhà cung cấp có streaming, giới hạn output khoảng 900 token, timeout mỗi nhà cung cấp và tổng ngân sách thời gian; chỉ thử tuần tự, không gọi song song để tránh phát sinh gấp đôi lượt API.
- Ngữ cảnh AI được rút gọn: phiếu chung, tối đa 6 tin nhắn gần nhất và dữ kiện chính thức của câu được hỏi. Đáp án/lời giải chính thức vẫn chỉ được lấy ở backend, không lộ qua API tải đề.
- Một phòng chỉ xử lý một câu hỏi AI tại một thời điểm; khi AI đang trả lời, yêu cầu tiếp theo nhận thông báo chờ/thử lại. Chủ phòng không thể kết thúc và chấm điểm giữa lúc AI vẫn đang xử lý.

### 4. Lọc đề theo nhãn thư viện và luyện riêng theo phần

Trong form tạo phòng:

- Chọn **Tất cả nhãn**, **Chưa gắn nhãn**, hoặc một nhãn/nguồn đã tạo trong Thư viện đề.
- Dropdown đề thi chỉ hiện các đề thuộc nhãn đang chọn.
- Chọn **Toàn bộ đề thi**, hoặc riêng Tiếng Việt, Tiếng Anh, Toán học, Tư duy khoa học.
- Khi chọn một phần, phòng chỉ tải câu hỏi trong phần đó, chỉ chấp nhận đáp án thuộc phần đó và chỉ chấm/lưu lịch sử các câu đã chọn.
- Thời gian được tính theo tỷ lệ số câu của phần so với tổng số câu của đề; toàn bộ đề vẫn giữ nguyên thời lượng cũ.
- Thành viên xem được phạm vi luyện và thời lượng ngay trên phần đầu phòng.

## Kiến trúc và chi phí

- WebSocket dùng trực tiếp FastAPI/Starlette và Uvicorn hiện có; không cần extension trình duyệt, dịch vụ realtime bên ngoài, Redis hoặc API trả phí.
- Không thêm dependency và không yêu cầu biến môi trường mới.
- Bộ quản lý WebSocket chạy trong bộ nhớ của một tiến trình web. Cấu hình Render hiện có trong README dùng `--workers 1`, phù hợp với cơ chế này. Nếu sau này chạy nhiều worker/instance, cần thêm bus dùng chung (ví dụ Redis pub/sub hoặc dịch vụ realtime) để broadcast chéo tiến trình.
- Dữ liệu chính thức vẫn nằm trong PostgreSQL/Supabase; WebSocket chỉ truyền sự kiện, không thay thế database.

## Database migration

- Migration cộng thêm `coop_rooms.scope_name VARCHAR(80) NOT NULL DEFAULT 'full'` cho database V10 cũ.
- Phòng cũ được giữ nguyên phạm vi `full`; các bảng/đề/tài khoản/lịch sử cũ không bị xóa.
- Không thay đổi định dạng ZIP đề, `manifest.json`, `questions.json` hoặc quy trình import.
- Không cần đổi `DATABASE_URL`, `SECRET_KEY`, mật khẩu cổng web hoặc API keys.

## Cập nhật từ V10

1. Sao lưu database Supabase/PostgreSQL trước khi deploy.
2. Giải nén ZIP V11 và copy nội dung thư mục `vact-web` vào repository local hiện tại, cho phép ghi đè.
3. Giữ nguyên `.git/`, `.env`, `.venv/` và file cấu hình riêng của bạn.
4. Trong PowerShell tại thư mục repository:

```powershell
git status
git add .
git commit -m "Add realtime WebSocket Coop and faster AI streaming"
git push origin main
```

5. Render Auto-Deploy hoặc **Manual Deploy → Deploy latest commit**.
6. Không cần thay đổi Start Command nếu đang dùng một worker như cấu hình hiện tại.
7. Kiểm tra: tạo phòng bằng hai tài khoản, chọn đáp án ở máy A và xác nhận máy B cập nhật; thử hỏi AI và quan sát nội dung stream; tạo phòng với một nhãn và từng phạm vi luyện.

## Phạm vi kiểm thử và giới hạn xác minh

- Python compile: kiểm tra cú pháp backend.
- JavaScript `node --check`: kiểm tra cú pháp các script inline.
- FastAPI TestClient với SQLite cô lập: tạo phòng theo phần/toàn đề, thời lượng theo tỷ lệ, giới hạn câu ngoài phạm vi, xác thực WebSocket, phát đáp án, chat AI nền, phát chunk/assistant message/status, chặn kết thúc khi AI bận, chấm điểm/lịch sử, giới hạn 10 thành viên và từ chối người ngoài.
- Migration test: database phòng Coop kiểu V10 được giữ nguyên và tự thêm `scope_name='full'`.
- SSE parser test: dữ liệu streaming kiểu OpenAI-compatible được tách thành các chunk và ghép lại đúng.

Các bài kiểm thử AI dùng mock/SSE giả lập; chưa thực hiện gọi API thật với các key của deployment. Chưa deploy trực tiếp lên Render/Supabase và chưa có kiểm thử trực quan browser/mobile trên production. Streaming phụ thuộc nhà cung cấp/model/key thực tế; Gemini trong bản này vẫn trả lời theo kiểu non-streaming. Với một Render process/worker, broadcast trong bộ nhớ hoạt động; mở rộng nhiều worker cần thêm shared pub/sub.
