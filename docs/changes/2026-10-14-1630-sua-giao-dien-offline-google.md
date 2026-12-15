# Giao diện local theo cấu hình xác thực

Thời điểm: 2026-10-14 16:30, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Khắc phục giao diện vẫn yêu cầu Google sau khi launcher đã có -Offline.

## Hành vi trước và sau

Frontend luôn gọi session tài khoản và khóa nút gọi; startCall cũng luôn yêu cầu tài khoản hoàn tất. Nay đọc /api/health, chỉ cho khách local khi production và customer_auth_enabled đều là false rõ ràng. Ẩn khối tài khoản Google, hiện ô nhập tên/số điện thoại, cho gọi với thông tin nhập. Production hoặc thiếu cấu hình vẫn yêu cầu tài khoản.

## File/module đã thay đổi

- src/web/static/js/customer_account.js: chọn giao diện theo health trước khi gọi session.
- src/web/static/js/app.js: lấy tên/số từ form local khi server xác nhận tắt auth; kiểm tra dữ liệu local.
- src/web/static/index.html: form local, mô tả động và cache version v3.
- tests/test_customer_account.cjs: bổ sung offline, guard production/thiếu cấu hình và đầu vào startCall.

## Quyết định kỹ thuật và lý do

Dùng health API hiện có, không suy luận auth tắt từ lỗi session 401/503. Không tạo tài khoản Google giả hoặc sửa backend auth. Giữ các hunk có trước của tác vụ giao diện; cache version mới giúp nhận JS mới.

## Kiểm thử

`node tests/test_customer_account.cjs`: 10 nhóm đạt, gồm giao diện offline và startCall local. `node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt. `node --check` cho app.js/customer_account.js đạt.

Đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false và SQLite riêng .tmp/livekit-ui trước import. Lần pytest đầu dùng basetemp khi thư mục cha chưa có: 6 đạt, 16 lỗi setup FileNotFoundError; đã tạo thư mục và chạy lại với basetemp mới. Lệnh chạy lại: `.venv/Scripts/python.exe -m pytest tests/test_production_features.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/livekit-ui/pytest-fixed --junitxml=reports/livekit-offline-ui-fixed.xml`.

Lần chạy lại: 22 đạt, 0 lỗi, 14,41 giây. Không gọi Google/provider live hoặc thực hiện cuộc gọi micro. Không chạy toàn suite do chỉ đổi frontend, đã kiểm tra JS và hợp đồng/auth Python liên quan. Kiểm tra diff và validate_report trước bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, .env hoặc quy tắc auth backend. Chạy `./run_livekit.ps1 -Offline`, tải lại trang local sau khi restart server; server cũ chiếm port phải được dừng. Giao diện local dùng tên/số tự nhập, không lưu hồ sơ Google.

## Hạn chế còn lại và cách hoàn tác

Chưa kiểm chứng browser/micro thực. STT/TTS vẫn cần dịch vụ giọng nói. Hoàn tác riêng các hunk giao diện/test trong tác vụ này để quay về giao diện yêu cầu tài khoản; bảo toàn thay đổi có trước. Không commit/push/deploy.
