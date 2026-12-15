# ParrotGo — Web slide và PDF

Nội dung được biên tập từ [đề cương](../../parrotgo_slide.md), gồm 13 slide. Bảng màu dùng lại hướng Garden của landing: xanh `#16834b`, trắng, xám nhạt và nền mint `#edf6ef`.

## Mở và trình chiếu

Mở trực tiếp [index.html](index.html) bằng Edge hoặc Chrome. File chứa sẵn CSS, JavaScript và logo SVG; không cần cài thư viện, backend hoặc kết nối mạng.

- Phím `←` / `→`, `PageUp` / `PageDown`: chuyển slide; `Home` / `End`: đầu / cuối.
- **Mục lục**: chọn nhanh một trong 13 slide. URL `#slide-4` mở thẳng slide demo.
- **Xem toàn bộ**: đọc liên tục; trên điện thoại, nội dung xếp dọc để giữ chữ dễ đọc.
- **Toàn màn hình**: dùng nút trên thanh công cụ hoặc `F11` trên máy tính.
- Slide 4: **Chạy mô phỏng**, **Tạm dừng**, **Từng bước** để theo dõi hội thoại và trạng thái chuyến. Khi mở lần đầu, toàn bộ ví dụ đã hiện để đọc ngay.

Đây là minh họa trên trình duyệt: không truy cập microphone, API, provider, database hoặc tạo booking thật. Mã `PG-DEMO`, lời thoại và đồ thị nhu cầu đều là dữ liệu minh họa. Khi chuyển khỏi slide demo hoặc ẩn tab, phát tự động dừng. Thiết lập giảm chuyển động của hệ điều hành được tôn trọng.

## PDF

[Tải bản PDF đã xuất](parrotgo-slides.pdf): 13 trang ngang tỷ lệ gần 16:9, chữ có thể chọn và tìm kiếm, sơ đồ SVG sắc nét.

Để xuất lại sau khi chỉnh HTML:

1. Mở `index.html` trên Edge / Chrome và chọn **In / Xuất PDF** hoặc `Ctrl+P`.
2. Chọn **Save as PDF / Lưu dưới dạng PDF**, bật **Background graphics / Đồ họa nền** và tắt đầu trang / chân trang do trình duyệt thêm.
3. Dùng khổ trang theo CSS, tỷ lệ 100%, lề không. Bản kiểm chứng được xuất bằng Edge headless với `preferCSSPageSize: true` và `printBackground: true`.
4. Lưu đè `parrotgo-slides.pdf` nếu muốn nút **Tải PDF** mở bản mới. Nút tải luôn mở bản PDF đã lưu, không tự tái tạo từ HTML.

Bản in luôn hiện đủ 13 slide, toàn bộ hội thoại, các thông tin chuyến và kết quả cuối; không phụ thuộc bước mô phỏng đang xem. Điều khiển trình chiếu được ẩn trong PDF.

## Chỉnh sửa và phạm vi

Sửa nội dung trong các phần tử `<section class="slide">`, bố cục trong `<style>` và hành vi trong `<script>` của `index.html`. Giữ số slide, mục lục, chỉ số điều hướng và tổng số trang đồng bộ khi thêm hoặc xóa slide. Sửa đề cương Markdown không tự cập nhật HTML.

Hàng chờ duyệt, chuyển tiếp nhân viên, SIP / VoIP và dispatch được trình bày là quy trình hướng tới; không được mô tả là tích hợp tổng đài production đã hoàn tất. Phần địa chỉ nêu giới hạn độ chính xác số nhà / ngách / hẻm và yêu cầu làm rõ, không khẳng định đã định vị chính xác.

Artifact này độc lập với ứng dụng ParrotGo hiện tại. Không thay route, cấu hình triển khai hoặc landing đang chạy. Chưa xuất bản lên hosting. Bằng chứng kiểm tra nằm trong [reports/parrotgo-slides](../../reports/parrotgo-slides/).
