---
name: V-ACT Private Practice — Sơn Mài & Triện Chu Sa
description: Không gian luyện đề ĐGNL ĐHQG TP.HCM chuẩn 2026 lấy cảm hứng từ sơn mài đen trầm, giấy dó ấm và triện đỏ chu sa.
colors:
  cinnabar: "#C83228"
  cinnabar-hover: "#A8261E"
  cinnabar-tint: "#FDF2F1"
  lacquer: "#18181B"
  lacquer-elevated: "#27272A"
  gold: "#B48327"
  gold-tint: "#FBF6E9"
  jade: "#1F7A5C"
  jade-tint: "#EDF7F2"
  paper: "#FBF9F5"
  paper-soft: "#F3EFE6"
  surface: "#FFFFFF"
  border: "#E5E0D5"
  border-strong: "#D0C8B8"
  ink: "#18181B"
  ink-muted: "#52525B"
typography:
  display:
    fontFamily: "\"Be Vietnam Pro\", system-ui, -apple-system, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  headline:
    fontFamily: "\"Be Vietnam Pro\", system-ui, -apple-system, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: 1.35
    letterSpacing: "-0.015em"
  title:
    fontFamily: "\"Be Vietnam Pro\", system-ui, -apple-system, sans-serif"
    fontSize: "1.0625rem"
    fontWeight: 700
    lineHeight: 1.4
  body:
    fontFamily: "\"Be Vietnam Pro\", system-ui, -apple-system, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.72
  label:
    fontFamily: "\"JetBrains Mono\", ui-monospace, SFMono-Regular, monospace"
    fontSize: "0.75rem"
    fontWeight: 600
    letterSpacing: "0.06em"
rounded:
  sm: "4px"
  md: "10px"
  lg: "12px"
  pill: "9999px"
spacing:
  xs: "6px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-primary:
    backgroundColor: "{colors.cinnabar}"
    textColor: "{colors.paper}"
    rounded: "{rounded.md}"
    padding: "10px 18px"
  button-primary-hover:
    backgroundColor: "{colors.cinnabar-hover}"
  button-lacquer:
    backgroundColor: "{colors.lacquer}"
    textColor: "{colors.paper}"
    rounded: "{rounded.md}"
    padding: "10px 16px"
  button-lacquer-hover:
    backgroundColor: "{colors.lacquer-elevated}"
  button-ghost:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "6px 12px"
  card-surface:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.lg}"
    padding: "20px"
  input-field:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
---

# Design System: V-ACT Private Practice

## Overview

**Creative North Star: "Sơn Mài & Triện Chu Sa"**

V-ACT Private Practice phục vụ nhóm học sinh ôn thi Đánh giá năng lực ĐHQG TP.HCM trong các phiên làm bài kéo dài tới 150 phút. Hệ thống thị giác đặt nền trên độ tương phản điềm tĩnh giữa thanh điều hướng sơn mài đen trầm và trang làm bài giấy dó ấm, tránh hoàn toàn các dải gradient SaaS hay bảng màu xám-tím gây mỏi mắt khi đọc văn bản dài và công thức Toán/Khoa học.

Bố cục chia tách rành mạch: thanh công cụ điều hướng mang sắc tối cố định ở bên trái giữ vai trò khung kỷ luật, còn toàn bộ không gian đọc đề, chọn đáp án OMR, bảng biểu Markdown và công thức KaTeX/MathJax nằm trên mặt giấy sạch sáng với đường phân cách mảnh. Mọi dấu hiệu trang trí thừa hoặc icon emoji nhiều màu được loại bỏ để nhường chỗ cho bộ biểu tượng SVG nét mảnh đồng nhất và số học bảng biểu chính xác.

**Key Characteristics:**
- Độ tương phản học thuật cao: chữ mực đen sâu trên mặt giấy trắng ấm, giảm lóa xanh khi thi thử ban đêm.
- Kỷ luật phân bổ 60:30:30 thể hiện trực tiếp qua dải ba màu Ngôn ngữ — Toán học — Tư duy Khoa học trên thẻ đề và thanh sidebar.
- Ngôn ngữ bấm gọn gàng: viền mảnh 1px tách lớp bề mặt thay vì đổ bóng mờ chồng chéo.
- Hệ thống ký hiệu số cố định chiều rộng (`tabular-nums`) cho đồng hồ đếm ngược 150 phút, số câu hỏi và bảng điểm quy đổi thang 1200.

## Colors

Bảng màu kết hợp giữa sắc mực sơn mài trung tính, nền giấy ấm và ba sắc nhấn có kỷ luật rõ ràng cho hành động chính, học thuật và trạng thái đạt chuẩn.

### Primary
- **Đỏ Chu Sa (`cinnabar`)** (`#C83228`): Dùng cho hành động quyết định như "Thi Đếm Ngược", nút "Nhập đề mới từ PDF", dấu chỉ mục đang chọn trên sidebar, nút đánh dấu cờ câu hỏi và đường viền focus (vòng sáng dịu `#FDF2F1`). Khi rê chuột chuyển sang sắc trầm hơn (`#A8261E`).
- **Đen Sơn Mài (`lacquer`)** (`#18181B`): Nền thanh điều hướng trái, hộp đồng hồ đếm ngược phòng thi, nút nổi "Gia sư AI V-ACT" và các nút hành động thứ cấp có trọng lượng cao (`#27272A` khi hover).

### Secondary
- **Vàng Kim Học Thuật (`gold`)** (`#B48327`): Điểm nhấn danh hiệu nguồn đề, nhãn thông tin / đoạn văn dùng chung, phần Tư duy Khoa học trong dải 60:30:30 và huy hiệu thông báo quản trị (nền dịu `#FBF6E9`).

### Tertiary
- **Xanh Ngọc Tiêu Chuẩn (`jade`)** (`#1F7A5C`): Dành riêng cho nút "Nộp bài & Chấm điểm", trạng thái đáp án đúng và các chỉ báo hoàn thành (nền dịu `#EDF7F2`).

### Neutral
- **Giấy Dó Ấm (`paper`)** (`#FBF9F5`): Nền tổng thể toàn ứng dụng, giữ ấm nhẹ cho trang thi kéo dài.
- **Giấy Phủ Dịu (`paper-soft`)** (`#F3EFE6`): Nền phụ cho ô bộ lọc, thanh trạng thái phụ, header bảng và thẻ đoạn văn bản dùng chung.
- **Mặt Giấy Sáng (`surface`)** (`#FFFFFF`): Nền thẻ đề thi, thẻ câu hỏi OMR và ô nhập liệu.
- **Viền Mảnh (`border` / `border-strong`)** (`#E5E0D5` / `#D0C8B8`): Đường viền 1px tạo ranh giới rõ ràng giữa thẻ, ô đáp án và thanh header.
- **Mực Đậm & Mực Phụ (`ink` / `ink-muted`)** (`#18181B` / `#52525B`): Chữ nội dung chính và nhãn mô tả thứ cấp.

### Named Rules
**The Seal Accent Rule.** Đỏ chu sa chỉ xuất hiện tối đa cho 1–2 điểm neo chính trên mỗi màn hình (nút CTA chính hoặc dấu chọn hiện hành); tuyệt đối không tô đỏ toàn mảng lớn hay trộn lẫn với màu tím/xanh dương ngoài bảng màu.
**The Trio Structure Rule.** Mọi biểu diễn cấu trúc 120 câu V-ACT tuân theo đúng tỷ lệ lưới `60fr 30fr 30fr` với thứ tự cố định: Ngôn ngữ (Đen Sơn Mài) → Toán học (Đỏ Chu Sa) → Tư duy Khoa học (Vàng Kim).

## Typography

**Display Font:** `Be Vietnam Pro`, fallback `system-ui, -apple-system, sans-serif`
**Body Font:** `Be Vietnam Pro`, fallback `system-ui, -apple-system, sans-serif`
**Label/Mono Font:** `JetBrains Mono`, fallback `ui-monospace, SFMono-Regular, monospace`

**Character:** Bộ đôi `Be Vietnam Pro` tối ưu dấu thanh tiếng Việt kết hợp với `JetBrains Mono` tạo vẻ nghiêm túc của phiếu bài thi và sổ tay nghiên cứu, bảo đảm các con số thời gian và câu hỏi không bị giật ngang khi đếm từng giây.

### Hierarchy
- **Display** (`700`, `1.875rem` / `30px` trên desktop, `line-height: 1.2`, `letter-spacing: -0.02em`): Tiêu đề trang chính như "Thư viện Đề thi V-ACT", "Dashboard Thống kê".
- **Headline** (`700`, `1.25rem` / `20px`, `line-height: 1.35`, `letter-spacing: -0.015em`): Tên đề thi nổi bật, tiêu đề khu vực trong Quản trị và Coop.
- **Title** (`700`, `1.0625rem` / `17px`, `line-height: 1.4`): Tiêu đề thẻ đề, khối đoạn văn dùng chung và tiêu đề panel phụ.
- **Body** (`400`, `0.9375rem` / `15px`, `line-height: 1.72`, `max-width: 75ch`): Nội dung đề thi, đoạn đọc hiểu và giải thích đáp án AI.
- **Label** (`600`, `0.75rem` / `12px`, `letter-spacing: 0.06em`, `JetBrains Mono`): Nhãn chuyên mục sidebar, breadcrumb trên topbar, số thứ tự câu hỏi và đồng hồ đếm ngược.

### Named Rules
**The Tabular Digits Rule.** Toàn bộ đồng hồ đếm ngược, số câu đã chọn, tỷ lệ phần trăm và điểm số 1200 bắt buộc áp dụng `font-variant-numeric: tabular-nums` với `JetBrains Mono` để các chữ số thẳng hàng tuyệt đối.
**The Readable Measure Rule.** Đoạn văn đọc hiểu và lời giải `.prose-content` giữ độ rộng tối đa `75ch` và `line-height: 1.72`, bảo vệ dấu gạch chân `<u>` bằng `text-underline-offset: 3px`.

## Layout

Giao diện vận hành theo mô hình hai cột trên màn hình `md` (`>=768px`) trở lên: thanh sidebar sơn mài cố định rộng `264px` ở bên trái (vừa khít tên thương hiệu `V-ACT Private Practice` trên một dòng) và khung làm việc chính chiếm phần còn lại (`flex-1`, nội dung căn trong `max-w-7xl` với lề ngang `px-4 sm:px-6 lg:px-8`).

Khi bước vào Phòng thi (`exam_room`), sidebar đóng vai trò tối giản được thay bằng bố cục tập trung 100%: thanh điều khiển dính đỉnh `h-16` chứa nút Thoát, đồng hồ đếm ngược, bộ lọc 3 phần và nút "Nộp bài & Chấm điểm" (`whitespace-nowrap shrink-0`), bên dưới chia hai cột (danh sách câu hỏi bên trái, phiếu trả lời OMR dính bên phải ở desktop). Trên màn hình nhỏ (`<768px`, kiểm thử thực tế tại `390px`), sidebar chuyển thành ngăn kéo trượt, topbar thu gọn nhãn thương hiệu thành `V-ACT` và nút tài khoản thành `Mật khẩu`, không phát sinh cuộn ngang (`scrollWidth === innerWidth`).

## Elevation & Depth

Hệ thống theo triết lý **bề mặt phẳng phân tầng bằng tông màu và viền mảnh 1px**, không sử dụng đổ bóng lớn làm nhòe ranh giới thẻ. Chiều sâu thị giác đến từ sự chênh lệch sắc độ giữa nền Giấy Dó (`#FBF9F5`), thẻ phụ (`#F3EFE6`) và thẻ trắng (`#FFFFFF`) kết hợp đường viền `#E5E0D5`. Bóng đổ chỉ xuất hiện rất hạn chế dưới dạng vòng focus bàn phím (`box-shadow: 0 0 0 3px rgba(200, 50, 40, 0.14)`) hoặc cho nút nổi Gia sư AI neo góc màn hình.

### Named Rules
**The Hairline Boundary Rule.** Mọi thẻ nội dung `.vact-card` và khối phụ `.vact-card-soft` phân tách bằng viền 1px (`#E5E0D5`); không xếp nhiều lớp bóng `shadow-lg` chồng nhau giữa thẻ và nền.

## Shapes

Toàn bộ các khối chứa lớn sử dụng góc bo vừa phải (`12px` / `0.75rem` cho thẻ `.vact-card`), các nút bấm và ô nhập liệu giữ độ bo đồng nhất (`10px` / `0.625rem` cho `.vact-btn-*` và `.vact-input`), còn huy hiệu trạng thái hoặc thẻ chỉ mục OMR nhỏ dùng `4px–8px`. Duy nhất nút nổi Gia sư AI và thanh tiến trình 60:30:30 mang hình viên thuốc (`9999px`) để tách biệt khỏi cấu trúc lưới ô bài thi.

## Components

Thành phần được thiết kế gọn nhẹ, không phụ thuộc hoạt ảnh nặng để bảo đảm tốc độ mở đề 120 câu và render công thức KaTeX/MathJax tức thời.

### Buttons
- **Shape:** Bo góc vừa phải (`10px`).
- **Primary (`.vact-btn-primary`):** Nền đỏ chu sa (`#C83228`), chữ giấy ấm (`#FBF9F5`), `font-weight: 600`, padding chuẩn `10px 18px` (`whitespace-nowrap` khi ở thanh topbar).
- **Hover / Focus:** Hover chuyển `#A8261E` trong `150ms ease`; focus hiện vòng viền `2px solid #C83228` (`outline-offset: 2px`).
- **Lacquer & Ghost (`.vact-btn-lacquer` / `.vact-btn-ghost`):** Nút sơn mài nền `#18181B` cho tác vụ nổi bật thứ hai; nút phụ nền trắng `#FFFFFF`, viền `#D0C8B8`, hover chuyển nền `#F3EFE6`.

### Cards / Containers
- **Corner Style:** Bo góc đồng bộ (`12px`).
- **Background:** `#FFFFFF` cho thẻ chính `.vact-card`; `#F3EFE6` cho khối phụ `.vact-card-soft`.
- **Shadow Strategy:** Phẳng hoàn toàn, tách lớp bằng viền `1px solid #E5E0D5`.
- **Internal Padding:** `20px–24px` cho thẻ đề và thẻ câu hỏi trên desktop; tối thiểu `16px` trên mobile.

### Inputs / Fields
- **Style:** Nền `#FFFFFF`, viền `1px solid #D0C8B8`, bo góc `10px`, con trỏ nhập liệu màu đỏ chu sa (`caret-color: #C83228`).
- **Focus:** Đổi viền sang `#C83228` kèm vòng sáng nhẹ `0 0 0 3px rgba(200, 50, 40, 0.14)`.

### Navigation
- **Sidebar Desktop:** Rộng `264px`, nền `#18181B`, chữ `#E4E4E7`, mục đang chọn nhấn bằng nền `#27272A` và chấm triện đỏ chu sa `#C83228`; cuối sidebar đặt dải cấu trúc 60:30:30 và ghi chú `V-ACT • Chuẩn 2026`.
- **Mobile Topbar:** Nút mở menu drawer bên trái, tiêu đề rút gọn `V-ACT`, nút `Mật khẩu` và `Đăng xuất` xếp gọn bên phải.

### Exam Room OMR & Structure Ribbon
- Dải 3 đoạn `.vact-ribbon-60` (`grid-template-columns: 60fr 30fr 30fr`, cao `4px`) tổng kết trực quan 3 phần V-ACT trên thẻ đề.
- Phiếu trả lời OMR bên phải phòng thi chia rõ 4 nhóm câu hỏi (Phần 1A Tiếng Việt, Phần 1B Tiếng Anh, Phần 2 Toán học, Phần 3 Tư duy Khoa học) với ô số `tabular-nums`.

## Do's and Don'ts

### Do:
- **Do** dùng cặp màu Giấy Dó (`#FBF9F5`) + Thẻ Trắng (`#FFFFFF`) + Viền Mảnh (`#E5E0D5`) cho toàn bộ bề mặt đọc đề và thống kê.
- **Do** giữ nguyên độ rộng nét SVG `1.5px–2px` đồng nhất cho mọi biểu tượng điều hướng và nút công cụ.
- **Do** bảo toàn thuộc tính `tabular-nums` (`JetBrains Mono`) trên mọi đồng hồ, bộ đếm câu hỏi và điểm số.
- **Do** sử dụng `<u>` cho phần gạch chân câu tìm lỗi sai và giữ nguyên công thức KaTeX/MathJax trong `.prose-content`.

### Don't:
- **Don't** dùng emoji màu làm icon giao diện hoặc nút bấm trong thanh điều hướng và thẻ chức năng.
- **Don't** thêm thanh nhấn dọc `border-l-4` tím/xanh hay gradient trang trí trên thẻ câu hỏi hoặc tiêu đề.
- **Don't** dùng lớp bóng mờ lớn (`shadow-lg`, `shadow-xl`) xếp chồng lên thẻ nội dung đã có viền 1px.
- **Don't** bỏ qua `whitespace-nowrap shrink-0` cho các nút CTA chính trên thanh điều khiển phòng thi hẹp.
