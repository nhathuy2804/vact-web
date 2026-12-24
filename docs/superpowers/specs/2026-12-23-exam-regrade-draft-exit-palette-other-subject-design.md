# Thiết kế: chấm lại điểm khi sửa/xóa đề, lưu nháp rời đi, phiếu trả lời, môn "Khác"

Ngày: 2026-12-23. Trạng thái: chờ duyệt (grilling vòng 1–2 đã chốt mọi quyết định).

## Bối cảnh đã xác minh

- Đề + đáp án nằm trong `Exam.questions_json` (`app.py:227`); điểm là snapshot lúc nộp trong `Submission` (`app.py:3436-3454`). Sửa đáp án/phân loại/xóa câu hiện **không** chấm lại bài cũ; trang xem lại bài dùng đáp án hiện tại nhưng vẫn hiện tổng điểm snapshot cũ → lệch.
- Dashboard/BXH/best-score đều đọc snapshot đã lưu (`app.py:2716-2737`, `app.py:2745-2785`, `app.py:2103-2106`).
- Xóa toàn bộ đề xóa luôn submissions/mistakes/drafts của mọi user (`app.py:5058-5068`) — giữ nguyên.
- Lỗi lưu nháp: `exitExamRoom()` đặt `examStarted=false` trước khi điều hướng async xong (`templates/index.html:6197`), mà overlay hiện khi `!examStarted` (`index.html:5707-5709`) → popup tạm dừng/bắt đầu hiện lại và có thể kẹt.
- Phiếu trả lời: chỉ vùng cuộn bị cap `38vh` mobile / `65vh` desktop (`index.html:1946`); legend nằm ngoài vùng cuộn nên tổng chiều cao tràn đáy màn hình thấp.
- Môn hiện chỉ có 4 section hợp lệ (`services/pdf_normalizer.py:16-21`, validator `app.py:987-992`); "Khác" mới chỉ có ở ghi chú học tập. `Exam` chưa có cột môn, chỉ có `counts_for_ranking` (`app.py:232`) với mẫu migration sẵn (`app.py:521-540`).
- Skill đóng gói đề (canonical, chỉ sửa ở đây): `C:\Users\HuyNhat\Documents\V-ACT\web\vact-web-kết nối github\vact-exam-package-builder-chinh-thuc\vact-exam-package-builder\skills\vact-exam-package\SKILL.md` (GitHub: https://github.com/nhathuy2804/vact-exam-package).

## Quyết định đã chốt

1. **Chấm lại toàn bộ** khi sửa đáp án đúng, đổi section của câu, hoặc xóa câu: tính lại mọi `Submission` của đề đó (điểm, số câu đúng, tổng số câu, điểm theo section) theo `questions_json` hiện tại. Câu bị xóa rời khỏi mẫu số. Áp cho lịch sử, dashboard, BXH, best-score. Chấm lại cả `Mistake` (cập nhật đáp án đúng/section mới; nếu đáp án cũ của học viên giờ đúng thì bỏ mistake đó).
2. **Xóa toàn bộ đề**: giữ hành vi hiện tại (xóa luôn lịch sử; dashboard/BXH tự cập nhật do bài nộp không còn).
3. **Lưu nháp rời đi**: lưu localStorage trước, đặt cờ exiting để overlay không hiện, chuyển **thẳng về thư viện**, không hỏi xác nhận ở nút này. Nút Thoát trên topbar vẫn hỏi xác nhận. Kể cả mạng chậm/offline vẫn rời đi ngay (localStorage là bản chính trước mắt, sync server chạy nền/best-effort như draft hiện tại).
4. **Phiếu trả lời**: cap **tổng** chiều cao phiếu ở desktop (lg) = `75dvh`, nội dung (gồm legend) cuộn bên trong; mobile giữ nguyên 38vh hiện tại.
5. **Môn "Khác" theo cả đề**: thêm cột `subject` cho `Exam` (cách A — nhãn trên bìa đề; câu vẫn giữ section 4 môn cũ):
   - Giá trị hợp lệ của `subject`: để trống/None (đề thường như hiện tại) hoặc một trong 4 môn + `"Khác"`. Mặc định dữ liệu cũ = không đổi hành vi.
   - Bài nộp trên đề Khác: **loại hoàn toàn khỏi dashboard** (mọi con số tổng, radar/theo môn, ranked/practice), **không vào BXH**. Vẫn hiện ở lịch sử làm bài và thư viện (best/last score).
   - Server ép `counts_for_ranking=false` cho đề Khác bất kể checkbox/input.
   - Sửa được khi sửa đề (chọn lại môn trong editor); đổi môn áp dụng ngay cho mọi bài đã nộp (phù hợp cơ chế toggle `counts_for_ranking` hiện tại). Chấm lại điểm (quyết định 1) chạy kèm khi lưu sửa đề.
   - Thêm lựa chọn này vào skill `vact-exam-package`: cho phép package khai subject "Khác" cho đề luyện ngoài 4 môn; package Khác phải khai `counts_for_ranking=false` (validator hiện có của skill báo lỗi nếu khai true).
   - Đề "Khác" **chỉ nằm trong Sách luyện tập, không ở Thư viện đề** (đề Khác chủ yếu là đề Toán/Lý/Hóa thi tốt nghiệp THPT tự nhập, không phải V-ACT): bắt buộc kèm `book_id` — tạo/sửa đề Khác thiếu sách thì server trả 400. Thư viện đề loại mọi đề Khác theo cả `subject` lẫn `book_id` (phòng dữ liệu cũ). Đề thường trong sách giữ nguyên hành vi cũ (vẫn hiện ở Luyện tập, không vào Thư viện khi đã có `book_id` như hiện tại).
6. Migration cột `subject` theo đúng mẫu `counts_for_ranking` (`app.py:521-540`): `ALTER TABLE exams ADD COLUMN ...` khi thiếu, idempotent, dữ liệu cũ giữ nguyên (NULL = đề thường). Rollback = bỏ cột/không dùng (không xóa dữ liệu).

## Ngoài phạm vi

- Không snapshot đáp án tại thời điểm nộp (chấm lại theo đáp án hiện tại là chủ ý).
- Không sửa cơ chế xóa đề, không thêm pause-on-tab-hide (`visibilitychange` hiện không pause — giữ nguyên).
- Không đổi Coop/leaderboard ngoài việc loại đề Khác qua `counts_for_ranking` sẵn có và bộ lọc dashboard theo subject.

## Kiểm chứng dự kiến

- Script/assert kiểm tra hàm chấm lại: sửa đáp án → submission cũ đổi điểm + section_scores; xóa câu → mẫu số giảm; đổi section → điểm theo môn chuyển; mistake được cập nhật/bỏ đúng.
- Đề Khác: submit → dashboard không đổi, BXH không có, lịch sử có; `counts_for_ranking` bị ép false kể cả khi gửi true.
- Chạy test suite hiện có của repo (nếu có) sau thay đổi.
- Kiểm tra bằng mắt ở desktop: lưu nháp rời về thư viện không hiện overlay; phiếu trả lời không tràn đáy màn hình thấp (75dvh, cuộn bên trong). Theo Modern Web Guidance (đã retrieve responsive-design/dialog/css-layout/form-factor-adaptation): dùng `dvh` cho chiều cao theo viewport.
