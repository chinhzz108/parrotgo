# Thumbnail ParrotGo

- Mở [index.html](index.html) trực tiếp trong trình duyệt. Khung tự thu nhỏ theo chiều rộng màn hình, giữ tỷ lệ **16:9**.
- [Ảnh PNG](parrotgo-thumbnail.png): **1600 × 900 px**, dùng ngay làm thumbnail dự án hoặc ảnh bìa trình bày.
- [Ảnh PNG Full HD](parrotgo-thumbnail-1920x1080.png): **1920 × 1080 px**, xuất trực tiếp từ HTML với mật độ render 1,2×.
- Chọn **Xem kích thước gốc** để hiển thị khung đúng 1600 × 900 px; nút **Tải ảnh PNG** tải bản ảnh đi kèm.

HTML tự chứa CSS, logo SVG và hình minh họa, dùng font hệ thống, mở offline không cần backend hoặc thư viện. Bảng màu lấy từ landing page Garden: xanh `#16834b`, chữ `#203b30`, mint `#edf6ef`, chữ phụ `#56675f`; logo lấy từ `src/web/static/images/parrotgo-logo.svg`.

Sửa nội dung trực tiếp trong HTML: tiêu đề ở `#headline`, mô tả ở `.subtitle`, lời nói ở `.request`, thông tin chuyến ở `.trip`. Màu chính ở `:root`. Ảnh PNG là bản xuất tĩnh; sau khi sửa HTML, cần chụp/xuất lại khung `.thumbnail` ở kích thước gốc để cập nhật ảnh.

Hội thoại và hành trình là minh họa, trạng thái **Chờ xác nhận**. File không tạo yêu cầu đặt xe hoặc khởi tạo cuộc gọi. Artifact này độc lập với landing page và metadata chia sẻ đang có của ứng dụng.

Kiểm tra hiển thị: [kết quả](../../reports/parrotgo-thumbnail/checks.json), [desktop 1280 px](../../reports/parrotgo-thumbnail/preview-1280.png), [mobile 390 px](../../reports/parrotgo-thumbnail/preview-390.png). Báo cáo tác vụ: [tạo thumbnail HTML](../../docs/changes/2026-10-18-0955-tao-thumbnail-html-parrotgo.md).
