# Favicon trong suốt

Thời điểm: 2026-10-16 23:21 (UTC+7).

## Yêu cầu và mục tiêu

Bỏ ô trắng quanh favicon theo yêu cầu người dùng.

## Hành vi trước và sau

ICO nền trắng được đổi thành trong suốt ở 7 kích thước từ 16 đến 256 pixel. Ba trang dùng URL favicon có phiên bản mới.

## File/module đã thay đổi

`src/web/static/images/favicon.ico` và các khai báo favicon trong `index.html`, `landing.html`, `dashboard.html`. `tests/test_public_ui.py` tách query trước khi so đường dẫn Caddy.

## Quyết định kỹ thuật và lý do

Khôi phục alpha từ kênh đỏ của nét xanh #16a34a đã ghép nền trắng. Giữ hình, màu và path asset hiện có. Không thêm dependency runtime.

## Kiểm thử

Đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/favicon-transparent/bookings.sqlite3 và ADMISSION_DB_PATH=.tmp/favicon-transparent/admission.sqlite3 trước import.

`.venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/favicon-transparent/pytest --junitxml=reports/favicon-transparent-20261016.xml`: 4 đạt, 0 lỗi. Pillow xác nhận cả 7 frame có góc alpha 0 và dải alpha 0..255. Đã xem preview nền xám trong `.tmp/favicon-transparent/preview.png`. Diff check không có lỗi khoảng trắng. Không chạy toàn suite vì chỉ sửa asset và HTML.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, DB, schema, provider hay lệnh chạy. Query không đổi path Caddy. Bảo toàn thay đổi có sẵn. Chưa commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu website live; cần phát hành asset cùng HTML. Hoàn tác riêng ICO, query favicon và phần test tách query; giữ thay đổi có sẵn và báo cáo lịch sử.
