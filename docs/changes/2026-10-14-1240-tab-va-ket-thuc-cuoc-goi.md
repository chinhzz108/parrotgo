# Nổi bật tab và thu gọn cuộc gọi đã kết thúc

Thời điểm: 14/10/2026 12:40, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Làm rõ tab đang chọn và tránh giữ toàn bộ form/transcript sau kết thúc cuộc gọi, để tiếp tục xử lý danh sách nhiều cuộc gọi.

## Hành vi trước và sau

Tab chọn trước chỉ có gradient đậm hơn một ít. Nay dùng nền xanh đậm #14532d, viền sáng và chấm trắng, aria-pressed cập nhật khi chuyển tab. Hàng cuộc gọi đang xem có nền nhạt và viền trái.

Sau finish thành công, đóng chi tiết, xóa selection/token UI, hủy timer autosave, ngắt room thuộc cuộc gọi đó, cập nhật danh sách/presence và cuộn về hàng đợi. Refresh realtime phát hiện chuyển sang ended sẽ tự đóng nếu không có nháp chưa lưu hoặc đang lưu; nếu có, giữ form để bảo toàn nội dung. Có nút Đóng chi tiết với xác nhận nếu nháp chưa lưu. Mở thủ công cuộc đã kết thúc từ Lịch sử vẫn hiển thị được. Mỗi lúc chỉ có một panel chi tiết; danh sách giữ phân trang 20 cuộc hiện có. Version guard bỏ response mở chi tiết đã cũ sau khi đóng/chuyển lựa chọn.

## File/module đã thay đổi

- `src/web/static/dashboard.html`: nút đóng chi tiết và aria-pressed ban đầu.
- `src/web/static/css/dashboard.css`: tab chọn, hàng đang xem và nút đóng.
- `src/web/static/js/dashboard.js`: đóng panel sau finish/realtime, quản lý selection version, đánh dấu hàng và gắn room với call ID.
- `tests/test_dashboard_events.cjs`: thêm kiểm tra reset trạng thái/timer và ẩn panel.

## Quyết định kỹ thuật và lý do

Thu gọn panel UI không xóa hồ sơ DB. Giữ chi tiết khi còn dữ liệu chưa lưu, giữ khả năng xem lại lịch sử. Room gắn call ID để đóng cuộc được xem không ngắt audio của cuộc khác. Không đổi logic claim, admission hoặc commit booking.

## Kiểm thử

`node --check src/web/static/js/dashboard.js`: đạt. `node tests/test_dashboard_events.cjs`: 5 kiểm tra đạt, bao gồm event forwarding và dọn trạng thái panel.

Đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/dashboard-close-20261014/booking.sqlite3, ADMISSION_DB_PATH=.tmp/dashboard-close-20261014/admission.sqlite3 trước import. Chạy `.\.venv\Scripts\python.exe -m pytest tests/test_dashboard_api.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/dashboard-close-20261014/pytest --junitxml=reports/dashboard-close-20261014/targeted.xml`: 30 đạt, 0 lỗi, 7,68 giây. [JUnit](../../reports/dashboard-close-20261014/targeted.xml). Bổ sung room call ID sau pytest chỉ trong frontend, sau đó chạy lại node syntax và regression thành công.

Rà soát diff và git diff --check. Không chạy toàn suite vì chỉ đổi frontend. Chưa nghiệm thu trực quan/click hoặc âm thanh thật vì chưa có browser kết nối trong phiên. Test Node kiểm tra logic riêng, không thay thế browser integration.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API, schema, seed, provider và lệnh chạy không đổi. Không xóa cuộc gọi; xem lại trong Lịch sử hoặc Gọi lại tùy outcome. Bảo toàn thay đổi sẵn có, không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Cần kiểm tra browser desktop/mobile và audio LiveKit thật. Đóng chi tiết thủ công chỉ đóng UI, không kết thúc cuộc gọi đang hoạt động. Hoàn tác riêng CSS/HTML/logic đóng chi tiết, selection guard và bổ sung kiểm tra của tác vụ, giữ các thay đổi thương hiệu/SSE có trước.
