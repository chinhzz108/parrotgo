# Xuất thumbnail Full HD

Thời điểm: 18/10/2026 10:01, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Xuất thumbnail ParrotGo đã tạo thành ảnh Full HD 1080p, kích thước 1920 × 1080 px.

## Hành vi trước và sau

Trước tác vụ có HTML và PNG 1600 × 900 px. Sau tác vụ có thêm PNG Full HD, giữ nguyên thiết kế, nội dung và tỷ lệ 16:9 của HTML.

## File/module đã thay đổi

- [outputs/parrotgo-thumbnail/parrotgo-thumbnail-1920x1080.png](../../outputs/parrotgo-thumbnail/parrotgo-thumbnail-1920x1080.png): ảnh bàn giao Full HD.
- [outputs/parrotgo-thumbnail/README.md](../../outputs/parrotgo-thumbnail/README.md): bổ sung liên kết ảnh Full HD.
- [reports/parrotgo-thumbnail/export-1080p.json](../../reports/parrotgo-thumbnail/export-1080p.json): kết quả xuất và kiểm tra kích thước.
- Báo cáo mới này ghi nhận tác vụ.

## Quyết định kỹ thuật và lý do

Render lại HTML bằng Edge headless ở viewport 1600 × 900 CSS px, deviceScaleFactor 1,2 và chụp riêng phần tử `.thumbnail`. Cách này raster hóa chữ và SVG trực tiếp ở độ phân giải 1920 × 1080; không phóng ảnh PNG cũ.

## Kiểm thử

- `node .tmp/parrotgo-thumbnail/export-1080p.cjs`: xuất thành công, đọc header PNG xác nhận đúng 1920 × 1080 px, không có lỗi JavaScript trình duyệt.
- Đã mở ảnh cuối rà trực quan: đủ khung, chữ và nội dung hành trình, không có thanh xem trước trong ảnh.
- Kiểm tra trực tiếp `validate_report` bằng Python `.venv`, các liên kết file của báo cáo và `git diff --check` trước bàn giao.
- Không chạy suite backend vì chỉ xuất artifact từ HTML có sẵn; không sửa ứng dụng hoặc gọi provider.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Giữ HTML và PNG 1600 × 900 cũ. Không đổi API, database, provider hoặc cấu hình triển khai. Bảo toàn các thay đổi khác trong working tree. Không commit hoặc push.

## Hạn chế còn lại và cách hoàn tác

Ảnh xuất tĩnh, cần render lại nếu chỉnh HTML. Hoàn tác riêng tác vụ bằng cách bỏ ảnh PNG Full HD, dòng liên kết mới trong README, bằng chứng `export-1080p.json` và báo cáo này.
