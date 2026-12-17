# Chia tab Thư viện đề / Luyện tập theo sách — Design

## Intent
Thư viện đề có 2 tab con: Luyện full đề + Luyện từng phần. Đề riêng rời Thư viện đề sang tab riêng "Luyện tập", tổ chức theo Sách (ảnh bìa admin tải thủ công) → Mục lục (3 cấp) → danh sách đề/bài luyện riêng (không gắn BXH trong tab này).

## Quyết định đã chốt trong yêu cầu
- Sidebar: bỏ mục "Luyện theo phần" độc lập; thêm mục "Luyện tập".
- Nhập đề tách 2 tab: "Nhập đề chuẩn" (mặc định tick Tính BXH) và "Nhập đề luyện riêng" (mặc định không tick). Giữ cờ `counts_for_ranking`; bỏ cơ chế tự nhận diện chuẩn/riêng (preview ZIP, PDF, thêm câu không tự đổi cờ). Đề chuẩn nhập ở tab chuẩn mà không chuẩn (≠120 câu/30 mỗi phần) khi đã tick vẫn cảnh báo để admin tự quyết định tiếp tục lưu hay không.
- Sách: tên bắt buộc, mô tả, ảnh bìa (tải thủ công, lưu data URI như ảnh câu hỏi). Tạo sách được ở cả tab Luyện tập và trong tab nhập luyện riêng (popup).
- Mục lục: trong sách, nút tạo mục lục; 3 cấp — cấp 1 số La mã, cấp 2 số thường, cấp 3 chữ cái thường. Cấp của mục suy từ mục cha (không cha = cấp 1), tối đa cấp 3.
- Nhập luyện riêng: chọn sách → chọn mục lục thuộc sách đó (bắt buộc). Đề có `book_id` thì không hiện ở Thư viện đề; hiện ở Luyện tập dưới sách/mục lục. Chưa có đề riêng nào đã tải nên không cần chuyển dữ liệu cũ.
- BXH/điểm TB/1200 giữ nguyên logic theo `counts_for_ranking` + scope `full`.

## Non-goals
Kéo-thả sắp xếp mục lục, sửa/xóa sách nâng cao ngoài sửa tên/mô tả/ảnh bìa và xóa sách (gỡ gắn đề), chuyển đề cũ vào sách.

## Approach
Thêm bảng `practice_books`, `practice_toc_entries`; `exams.book_id/toc_id` (nullable, additive migration). API sách/mục lục + mở rộng SaveExam/list/get exam. Frontend Alpine trong `templates/index.html`: `librarySubTab`, tab `practice_books`, modal sách/mục lục, `importKind` trong importer.
