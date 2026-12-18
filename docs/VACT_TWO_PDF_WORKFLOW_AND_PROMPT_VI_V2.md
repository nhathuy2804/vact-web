# Quy trình chuẩn hóa PDF V-ACT – dùng hai PDF để tránh nhầm ảnh và lỗi công thức

## 1. Cách gửi tài liệu tốt nhất

Mỗi lần chuẩn hóa một đề, hãy gửi **hai file riêng**:

1. `DE_VACT.pdf`: chỉ chứa đề thi, câu hỏi, đoạn dẫn, bảng/biểu đồ/hình ảnh được dùng để trả lời.
2. `GIAI_VACT.pdf`: chứa đáp án, lời giải chi tiết và có thể lặp lại nội dung câu hỏi.

Nếu chỉ có một PDF ghép đề + lời giải, vẫn xử lý được nhưng phải phân vùng từng trang thành `QUESTION_REGION` và `SOLUTION_REGION`; mọi ảnh nằm sau nhãn “Lời giải” mặc định không được gắn vào câu hỏi.

## 2. Nguồn dữ liệu có thẩm quyền

| Trường trong gói | Nguồn duy nhất được ưu tiên |
|---|---|
| `stem`, `passage`, `options` | `DE_VACT.pdf` |
| `image_file` | Chỉ hình nằm trong nội dung đề/đoạn dẫn của `DE_VACT.pdf` |
| `correct_answer` | `GIAI_VACT.pdf` hoặc key chính thức; nếu không có thì ghi rõ chưa xác minh |
| `explanation` | `GIAI_VACT.pdf`, đối chiếu bằng ảnh trang gốc |
| Ảnh trong lời giải | Không gắn vào `image_file`; chỉ lưu riêng trong báo cáo/solution-assets nếu người dùng yêu cầu và website có trường hiển thị riêng |

Không được dùng hình trong `GIAI_VACT.pdf` để đoán rằng hình đó thuộc đề. Chỉ khi xác nhận cùng hình cũng xuất hiện trong `DE_VACT.pdf` mới được gắn vào `image_file`.

## 3. Quy trình đọc PDF và xử lý công thức

1. Đọc thông tin trang và text layer để định vị câu hỏi, nhóm câu hỏi và lời giải.
2. Render trang PDF thành ảnh ở độ phân giải đủ cao (khuyến nghị 200–300 DPI) để kiểm tra trực quan.
3. Với công thức Toán, không lấy nguyên văn text parser nếu chỉ số, số mũ, dấu căn, phân số hoặc ma trận bị vỡ. Đọc công thức từ ảnh trang và dựng lại bằng LaTeX.
4. Dùng `$...$` cho công thức trong dòng và `$$...$$` cho công thức tách dòng. Kiểm tra ngoặc nhọn, chỉ số, dấu căn và phân số trước khi ghi JSON.
5. Nếu ảnh hoặc công thức không đọc chắc chắn, không tự suy đoán: đặt `needs_review: true`, ghi `quality_note` cụ thể và liệt kê trong báo cáo.

## 4. Quy trình ảnh bắt buộc

Mỗi ảnh cần được xử lý theo các bước:

1. Xác định trang trong **DE_VACT.pdf**.
2. Xác định vùng ảnh (bounding box) trên trang đã render: `x0, y0, x1, y1`.
3. Xác định ảnh là một trong các loại: `question_figure`, `question_chart`, `question_table`, `solution_figure`, `solution_working`.
4. Chỉ `question_figure`, `question_chart`, `question_table` mới có thể được đưa vào `images/` và gắn vào `image_file`.
5. Crop từ ảnh trang đã render, không chỉ tìm ảnh raster nhúng bên trong PDF. Cách này giữ được cả hình vector, chữ nhãn và đường nét.
6. Crop phải bao gồm toàn bộ trục, chú giải, đơn vị, nhãn điểm và caption cần thiết; không được cắt mất phần chú thích ở mép.
7. Tạo contact sheet xem trước tất cả crop để kiểm tra mắt thường.
8. Tạo `IMAGE_AUDIT.csv` với các cột tối thiểu: `file`, `source_pdf`, `source_page`, `bbox`, `region_type`, `mapped_questions`, `decision`, `confidence`, `reason`.
9. Nếu không xác định chắc ảnh thuộc câu nào, để `decision=REVIEW`, không tự gắn.

## 5. Quy tắc gán ảnh cho nhóm câu

- Một biểu đồ/đoạn dẫn chung có thể được gán cho nhiều câu liên tiếp nếu phần đề nói rõ các câu cùng dựa vào dữ liệu đó.
- Không gán ảnh chỉ vì nó nằm gần số câu trên cùng một trang.
- Vị trí tương đối không đủ để xác định ảnh thuộc câu nào: phải đọc câu dẫn kiểu “Dựa vào thông tin dưới đây...” và kiểm tra ảnh nằm trước hay sau phần lời giải.
- Bảng liệt kê trường hợp, sơ đồ lập luận hoặc hình dựng thêm ở phần lời giải là `solution_working`, không phải hình đề.
- Hình học có trong lời giải nhưng không có ở đề: không gắn vào câu hỏi. Nếu cần hình để giảng giải, hãy đề xuất một trường `solution_image_file` riêng; không tái sử dụng `image_file`.

## 6. Chuẩn dữ liệu V-ACT

Giữ cấu trúc gói ZIP:

```text
vact-exam-package.zip
├── manifest.json
├── questions.json
├── QUALITY_REPORT.txt
├── IMAGE_AUDIT.csv
├── image_contact_sheet.jpg
└── images/
    ├── question_097.webp
    └── ...
```

Mỗi câu phải có:

- `number`: số câu duy nhất.
- `section`: đúng phân môn.
- `passage`: đoạn dẫn chung, nếu có. Chỉ dẫn nhóm (directions/preamble, VD "Questions 36-40: Each of the following sentences has one error...") là phần nhiệm vụ làm bài chứ không phải đoạn dẫn: giữ nguyên văn (gồm nhãn dải "Questions X-Y:") ở đầu `passage`, giống hệt trên mọi câu trong dải (không nêu dải thì chỉ câu đầu tiên ngay sau), rồi mới đến đoạn dẫn dùng chung nếu có: `**<chỉ dẫn>**\n\n<đoạn dùng chung>`. Không đặt chỉ dẫn vào `stem`, không bỏ sót, không diễn đạt lại.
- `stem`: nội dung câu hỏi.
- `options`: đủ A, B, C, D.
- `correct_answer`: importer V-ACT v4 hiện bắt buộc A/B/C/D. Nếu nguồn không xác minh được đáp án, tuyệt đối không điền đáp án giả; đưa câu đó vào `unresolved_questions.json` ngoài danh sách import và báo gói là chưa đủ điều kiện dùng chính thức. Muốn giữ đủ 120 câu mà chưa có đáp án, cần nâng cấp importer để hỗ trợ `correct_answer: null` + `needs_review: true` và bỏ qua câu đó khi chấm.
- `explanation`: lời giải gốc đã kiểm tra; biểu thức toán viết bằng LaTeX.
- `image_file`: tùy chọn; chỉ trỏ tới hình thuộc đề.
- `needs_review` và `quality_note`: dùng khi chưa xác minh.

Không thay đổi tên trường, kiểu dữ liệu hay cấu trúc ZIP theo ý mình. Luôn đối chiếu với template/importer V-ACT mới nhất mà người dùng cung cấp.

## 7. Kiểm tra trước khi xuất ZIP

- Đủ số câu mong đợi; số câu không trùng và không bị nhảy số.
- Đúng phân môn và khoảng số câu.
- Mỗi câu có đủ 4 phương án A–D.
- Đáp án được xác minh từ file đáp án; không suy luận chỉ để điền đủ.
- Lời giải có công thức LaTeX hợp lệ; không còn chuỗi OCR như `log x 2 3`, ``, ``, các số mũ bị đẩy ra dòng khác.
- Mọi `image_file` đều tồn tại trong ZIP và được liệt kê trong `IMAGE_AUDIT.csv`.
- Không có hình thuộc `SOLUTION_REGION` được gắn vào câu hỏi.
- Tạo contact sheet và kiểm tra kích thước/độ rõ từng ảnh.
- Kiểm tra JSON parse được, ZIP không lỗi CRC, không có đường dẫn `../`.
- Chạy thử bằng đúng importer của website V-ACT trước khi bàn giao.

## 8. Nếu AI không thể tự crop ảnh hoặc xuất ZIP

Không được tuyên bố đã crop hay tạo ZIP nếu chưa thực sự tạo được file. Khi nền tảng AI không có khả năng thao tác file:

1. AI phải xuất `questions.json` và `manifest.json`.
2. AI phải xuất `IMAGE_AUDIT.csv` với số trang và bounding box cho từng ảnh.
3. AI phải xuất contact sheet hoặc mô tả vùng cần crop nếu không thể tạo ảnh.
4. AI phải cung cấp script Python dùng PyMuPDF/Pillow để render PDF và crop theo bounding box.
5. Người dùng hoặc một môi trường có quyền chạy code sẽ thực hiện crop và đóng gói.

**Một prompt không thể tự bổ sung khả năng Vision, đọc file hay ghi ZIP cho một AI không có các công cụ đó.** Nếu Gemini Pro chỉ đọc được text layer, hãy yêu cầu nó không đoán ảnh; sử dụng một môi trường có thể render trang PDF thành ảnh và crop bằng code, hoặc gửi các trang đã render dưới dạng hình.

---

# MASTER PROMPT – CHUYỂN PDF V-ACT THÀNH ZIP

Bạn là hệ thống chuẩn hóa đề V-ACT. Người dùng cung cấp hai tài liệu: `DE_VACT.pdf` và `GIAI_VACT.pdf`, cùng template ZIP/schema importer mới nhất của website.

## Mục tiêu
Tạo một file `vact-exam-package.zip` có thể nhập bằng chức năng Admin → Nhập đề từ ZIP. Không được ưu tiên tốc độ hơn tính đúng đắn. Không tự bịa câu hỏi, đáp án, lời giải hoặc hình ảnh.

## Luật nguồn bắt buộc
1. Lấy `stem`, `passage`, `options` và mọi hình dùng trong đề chỉ từ `DE_VACT.pdf`.
2. Lấy `correct_answer` và `explanation` từ `GIAI_VACT.pdf` hoặc đáp án chính thức được người dùng cung cấp.
3. `GIAI_VACT.pdf` chỉ dùng để xác minh đáp án/lời giải; tuyệt đối không lấy hình xuất hiện riêng trong lời giải để gắn vào `image_file`.
4. Nếu chỉ có một PDF ghép đề và lời giải, phải nhận diện ranh giới phần câu hỏi/lời giải trên từng trang. Sau nhãn “Lời giải”, mọi hình mặc định là hình lời giải cho đến khi chứng minh được nó cũng xuất hiện trong phần đề.
5. Khi hai PDF không khớp mã câu hoặc nội dung, ghi rõ khác biệt và yêu cầu review; không tự ghép bằng số câu gần nhau.

## Quy trình bắt buộc
1. Xác định cấu trúc đề, số câu, phần thi, các nhóm câu dùng chung đoạn dẫn/bảng/biểu đồ.
2. Render các trang PDF ra ảnh đủ độ phân giải và kiểm tra trực quan. Không dựa duy nhất vào text parser.
3. Đối chiếu từng câu giữa đề và đáp án/lời giải.
4. Dựng lại mọi công thức bị lỗi OCR bằng LaTeX, giữ nguyên ý nghĩa toán học của tài liệu.
5. Xác định bounding box ảnh trực tiếp trên `DE_VACT.pdf`; render cả trang rồi crop để giữ hình vector và nhãn.
6. Tạo `IMAGE_AUDIT.csv` và contact sheet. Mỗi crop phải có trang nguồn, bounding box, nhóm câu và quyết định KEEP/REMOVE/REVIEW.
7. Gắn một ảnh chung cho nhiều câu chỉ khi các câu đó thực sự cùng sử dụng ảnh/đoạn dẫn.
8. Tạo JSON, crop WebP, đóng ZIP và chạy kiểm tra bằng schema/importer.

## Luật ảnh nghiêm ngặt
- Chỉ ảnh thuộc nội dung đề mới được đưa vào `image_file`.
- Hình vẽ trong lời giải, bảng biến thiên trong lời giải, đồ thị dựng thêm để giải hoặc bảng liệt kê trường hợp giải logic không được gắn vào câu hỏi.
- Không dùng khoảng cách gần trên trang để gán ảnh.
- Nếu không chắc ảnh thuộc câu nào, không gắn; đưa vào `IMAGE_AUDIT.csv` với `REVIEW`.
- Không cắt mất nhãn trục, đơn vị, chú giải, điểm, mũi tên, caption hay phương án.

## Luật công thức/lời giải
- Dùng `$...$` cho công thức inline; `$$...$$` cho công thức display.
- Dựng đúng số mũ, chỉ số dưới, căn thức, phân số, hệ phương trình, ma trận, vector và ký hiệu hình học.
- Không chép text OCR lỗi vào `explanation`.
- Không tự sửa nội dung gốc nếu chưa có bằng chứng. Chỗ không đọc được phải đánh dấu `needs_review=true` và ghi rõ câu/trang/phần bị thiếu.
- Không tự suy luận đáp án để lấp chỗ trống. Importer V-ACT v4 yêu cầu A/B/C/D, vì vậy câu chưa xác minh phải được tách khỏi gói importable (đưa vào `unresolved_questions.json`) và báo rõ gói thiếu câu; không được dùng A làm placeholder. Nếu muốn nhập đủ cả 120 câu chưa có key, phải nâng cấp importer để hỗ trợ đáp án pending và không chấm các câu đó cho đến khi Admin xác nhận.

## Đầu ra bắt buộc
- `manifest.json`
- `questions.json`
- `images/*.webp` (chỉ ảnh của đề)
- `IMAGE_AUDIT.csv`
- `image_contact_sheet.jpg`
- `QUALITY_REPORT.txt`
- `vact-exam-package.zip`

Nếu môi trường không thể thực sự render/crop/ghi file, hãy nói rõ giới hạn và xuất manifest, JSON, bảng bounding box cùng script Python; tuyệt đối không giả vờ đã tạo ZIP.

## Báo cáo bàn giao
Nêu số câu hoàn chỉnh, số câu cần review, danh sách câu thiếu đáp án/lời giải, số ảnh đã crop, câu nào dùng chung ảnh, ảnh nào bị loại vì chỉ xuất hiện trong lời giải, kết quả kiểm tra JSON/ZIP và kết quả test importer. Chỉ tuyên bố “sẵn sàng nhập” nếu các bước kiểm tra đã chạy thành công.

## 9. Script crop ảnh khi AI không thể tự tạo file ảnh

Kèm file `crop_pdf_regions.py`. AI hoặc người rà soát cần tạo `crop_manifest.json` sau khi xem trang đề đã render. Ví dụ:

```json
{
  "crops": [
    {
      "name": "question_105",
      "page": 30,
      "bbox": [0.149, 0.237, 0.896, 0.410],
      "questions": [105],
      "region_type": "question_chart"
    }
  ]
}
```

Cài thư viện và chạy:

```bash
pip install pymupdf pillow
python crop_pdf_regions.py DE_VACT.pdf crop_manifest.json --out images --dpi 240
```

BBox là tọa độ chuẩn hóa từ 0 đến 1 theo chiều rộng/cao của trang. Script chỉ crop theo tọa độ, **không tự nhận biết ảnh thuộc câu hỏi hay lời giải**. Phải xác minh trang nguồn là `DE_VACT.pdf` trước khi chạy.

---

# PHỤ LỤC V2 — KIỂM SOÁT LỜI GIẢI OCR VÀ XÁC MINH DỮ LIỆU

## 1. Không dùng text parser làm lời giải cuối
Text parser chỉ là công cụ định vị. Với lời giải có toán học, phải đọc ảnh trang lời giải ở độ phân giải đủ cao rồi dựng lại mọi công thức bằng LaTeX. Không được copy nguyên văn chuỗi có ký tự lỗi font như ``, ``, `` hoặc chuỗi bị mất vị trí số mũ/chỉ số/phân số.

Mỗi lời giải Toán phải được rà lại tối thiểu các điểm: dấu âm/dương, tử/mẫu, ngoặc, cơ số log, số mũ, chỉ số, dấu căn, điều kiện, đơn vị và dòng kết luận. Công thức inline đặt trong `\(...\)` hoặc `$...$`; công thức độc lập đặt trong `\[...\]` hoặc `$$...$$`.

## 2. Cổng chất lượng server-side
V-ACT V6 kiểm tra khi preview ZIP và khi lưu đề:
- Cấm Unicode Private Use Area U+E000–U+F8FF trong stem, passage, options và explanation.
- Chặn options có cụm “Lời giải”, “Đáp án:” hoặc đoạn dẫn bị dính.
- Chặn lời giải có cụm mở đầu của passage câu kế tiếp.
- Với phần Toán, nếu explanation chứa dấu hiệu biểu thức (log, sin, cos, tan, lim, ký hiệu mũ/chỉ số hoặc toán tử) nhưng không có math delimiter, hệ thống yêu cầu chuẩn hóa LaTeX.

Nếu bị từ chối, phải quay lại ảnh PDF và dựng lại trường bị lỗi. Không được xóa ký tự lỗi một cách máy móc rồi giữ công thức thiếu dữ kiện.

## 3. Đáp án chính thức cho AI tutor
Khi người học đặt câu hỏi có gắn exam_id và question_number, backend lấy stem, passage, options, correct_answer và explanation từ PostgreSQL rồi gửi cho AI chat ở phía server. Đáp án/lời giải không được đưa vào API đọc đề thông thường hoặc trả trực tiếp cho trình duyệt.

AI phải lấy correct_answer làm mốc đáp án; ưu tiên explanation của nguồn. Nếu thiếu explanation, AI có thể tự giải độc lập và nói rõ đó là lời giải tự dựng. Nếu key và explanation mâu thuẫn, phải cảnh báo, không tự ý sửa một trong hai.

## 4. Khi một AI khác không có khả năng crop ảnh
Yêu cầu AI tạo `crop_manifest.json` với trang nguồn và bounding box chuẩn hóa. Dùng `docs/crop_pdf_regions.py` để render/crop từ PDF đề, sau đó xem contact sheet. Không cho phép AI tuyên bố đã cắt ảnh nếu chưa thực sự có file ảnh và chưa xác minh crop.
