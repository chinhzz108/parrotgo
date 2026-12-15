# Thu gọn thông tin dưới nút gọi

Thời điểm: 17/10/2026 03:45, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng phản hồi ảnh có quá nhiều thông tin dưới nút gọi: hướng dẫn micro, thông báo nghe hỗ trợ/không ghi âm và trạng thái cuộc gọi cũ. Thu gọn phần này để biểu mẫu dễ nhìn.

## Hành vi trước và sau

Bỏ dòng hướng dẫn micro hiển thị thường trực sau khi kiểm tra cấu hình; lỗi kết nối vẫn hiển thị ở call-error. Gộp hướng dẫn micro và thông báo quyền riêng tư vào details mặc định đóng, nhãn Thông tin cuộc gọi. Không còn đường kẻ ngăn riêng cho đoạn thông báo.

Panel cuộc gọi ended không còn lời mời hoặc yêu cầu hỗ trợ chờ xử lý được ẩn; lời mời gọi lại, callback đang chờ và nút hỗ trợ cuộc gọi đang hoạt động vẫn hiển thị. Cập nhật query version asset để làm mới cache khi phát hành.

## File/module đã thay đổi

- `src/web/static/index.html`: disclosure và version asset.
- `src/web/static/css/ui-refresh.css`: thông báo gọn, bỏ border ngăn đoạn.
- `src/web/static/js/customer_account.js`: ẩn setup-status sau kiểm tra; giữ call-error.
- `src/web/static/js/dashboard_customer.js`: ẩn panel ended không còn hành động.
- `tests/test_dashboard_customer.cjs`: kiểm tra ẩn ended và giữ callback/active support.
- `reports/compact-notes-tests.xml`: bằng chứng test public UI; gói release riêng ở `.tmp/compact-notes-deploy/`.

## Quyết định kỹ thuật và lý do

Giữ nội dung thông báo có thể đọc khi mở thay vì xóa thông tin hỗ trợ. Quyết định ẩn panel dựa lifecycle và hành động còn chờ; không ẩn mọi cuộc gọi ended vì có thể còn lời mời callback. Không đổi backend, API hoặc vòng đời gọi.

## Kiểm thử

- `node tests/test_dashboard_customer.cjs`: 14 kiểm tra đạt, gồm ẩn ended không còn hành động, callback vẫn hiện và active support vẫn hiện.
- `node tests/test_customer_account.cjs`: các nhóm nhận diện, validate, offline, guard, lỗi và text lifecycle đạt.
- `node tests/test_call_start.cjs`: các nhóm single submit, lỗi, micro và chuyển nhập chữ đạt.
- `.venv\Scripts\python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/quick-call/compact-pytest --junitxml=reports/compact-notes-tests.xml`: 4 passed, 0 lỗi, 2.06 giây. Trước import đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false; SQLite riêng compact-bookings/compact-admission trong `.tmp/quick-call/`.
- `git diff --check`: đạt, chỉ cảnh báo chuẩn hóa LF/CRLF.

Không chạy toàn suite vì sửa trình bày frontend và điều kiện hiện panel. Chưa có nghiệm thu browser/mobile. Không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, DB/schema, provider, worker hoặc cấu hình production. Đã tải source/manifest/script vào `/home/nvuoc/parrotgo-compact-notes-20261017-0345` qua SCP, nhưng chưa chạy script triển khai. Web tiếp tục chạy quick-call-20261017-0345.

## Hạn chế còn lại và cách hoàn tác

Automatic approval review từ chối lệnh chạy deploy production do người dùng mới phản hồi giao diện, chưa cho phép rõ ràng phát hành bản sửa tiếp theo. Không thử lách hoặc chạy gián tiếp; đã hỏi người dùng xác nhận deploy. Chưa thay container, env hoặc Caddy cho bản này. Khi được phép, dùng release đã chuẩn bị, backup và drain trước thay Web. Hoàn tác local riêng các đoạn thay đổi nêu trên, không reset thay đổi tác vụ trước; giữ báo cáo/bằng chứng. Không commit/push.
