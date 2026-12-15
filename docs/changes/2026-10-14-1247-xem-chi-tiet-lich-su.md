# Đưa chi tiết lịch sử cuộc gọi vào vùng nhìn thấy

Thời điểm: 14/10/2026 12:47, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng hỏi lịch sử có phải demo và phản ánh bấm mũi tên không xem được. Kiểm tra nguồn dữ liệu demo và sửa điều hướng đến panel chi tiết.

## Hành vi trước và sau

Hàng danh sách đã gọi API và mở panel ở dưới toàn bộ danh sách nhưng không cuộn đến panel; ảnh có hàng được chọn. Nay bấm hàng hoặc mũi tên sẽ cuộn đến chi tiết và focus tiêu đề sau khi tải/render thành công. Realtime refresh không tự cuộn để tránh gián đoạn đọc. Response cũ không điều hướng nếu selectionVersion đã thay đổi.

Launcher dashboard_demo dùng SQLite riêng .tmp/dashboard-demo/booking.sqlite3; các cuộc demo được lưu bền vững qua lần chạy, không phải dòng HTML cố định. Dashboard live đọc DB cấu hình tương ứng. Không truy vấn dữ liệu khách riêng trong tác vụ này.

## File/module đã thay đổi

- `src/web/static/js/dashboard.js`: tooltip xem chi tiết, helper revealDetail và điều hướng sau open.
- `src/web/static/dashboard.html`: tabindex âm cho tiêu đề để focus lập trình.
- `src/web/static/css/dashboard.css`: khoảng cách cuộn panel.
- `tests/test_dashboard_events.cjs`: kiểm tra cuộn/focus khi mở thủ công và không cuộn realtime.

## Quyết định kỹ thuật và lý do

Giữ một panel hiện có, sửa khả năng tìm thấy thay vì tạo thêm bản sao hoặc modal. Focus tiêu đề giúp bàn phím và screen reader nhận biết nội dung vừa mở. Chỉ điều hướng khi thao tác thủ công.

## Kiểm thử

`node --check src/web/static/js/dashboard.js`: đạt. `node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt, gồm manual navigation và no scrolling on realtime. `git diff --check`: đạt. Rà soát handler click và vị trí panel HTML.

Không chạy pytest vì không đổi backend/API và đã kiểm tra logic frontend liên quan bằng Node. Chưa xác minh browser trực tiếp do không có browser kết nối trong phiên; không kiểm tra audio/provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API, DB, seed, provider, lệnh chạy không đổi. Lịch sử demo giữ nguyên. Bảo toàn thay đổi có sẵn. Không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Cần xác minh layout/click trên browser desktop/mobile khi kết nối. Nếu API lỗi, vẫn hiển thị lỗi qua guard hiện có; không coi cuộn là bằng chứng request thành công. Hoàn tác helper/call revealDetail, tooltip, tabindex và scroll margin riêng tác vụ này; giữ logic kết thúc và selection guard có trước.
