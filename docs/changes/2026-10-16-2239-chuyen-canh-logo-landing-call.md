# Chuyển cảnh logo landing sang call

Thời điểm: 16/10/2026 22:39, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Logo phóng ra giữa trên nền trắng, xe chạy rồi thu về góc trang gọi; căn thương hiệu đồng nhất.

## Hành vi trước và sau

Trước CTA điều hướng ngay. Sau CTA phóng xe 650ms, phủ trắng rồi điều hướng với fragment #parrotgo-arrive. Trang đến chờ DOM/font tối đa 1,2 giây, thu xe và tan nền. Có reduced motion, giữ mở tab mới, dọn overlay khi quay lại bfcache và timeout 6 giây. Localhost dùng trang / cùng cổng.

## File/module đã thay đổi

Hai asset mới: src/web/static/js/page-transition.js và css/page-transition.css. Tích hợp trong landing.html/index.html; mở allowlist deploy/Caddyfile và Caddyfile.production. Cập nhật tests/test_public_ui.py, docs/REPO_GUIDE.md và reports/logo-transition-public.xml.

## Quyết định kỹ thuật và lý do

Dùng Web Animations API và tọa độ logo thực tế, CSS thương hiệu chung. Giữ domain và quyền micro hiện hữu; không nhúng iframe, không tạo session từ chuyển cảnh. Giữ hành vi link nếu thiếu animate.

## Kiểm thử

Offline đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, SQLite riêng trong .tmp/logo-transition trước import.

- node --check src/web/static/js/page-transition.js: đạt.
- .venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/logo-transition/pytest --junitxml=reports/logo-transition-public.xml: 4 passed.
- node tests/test_customer_account.cjs: 10 groups passed.
- node tests/test_booking_result.cjs: đạt.
- git diff --check: đạt, cảnh báo LF/CRLF ở autodeploy có trước.

Chưa chạy toàn suite vì chỉ sửa frontend/allowlist; chưa nghiệm thu browser/mobile, mạng chậm, back/forward hoặc micro live. DOM test không chứng minh độ mượt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Giữ API, DB, reducer, auth và controller gọi. Hai domain vẫn cần điều hướng document: chuyển cảnh che tải trang, chưa phải SPA không reload. Cần phát hành đồng bộ asset và validate/reload Caddy allowlist. Chưa deploy.

## Hạn chế còn lại và cách hoàn tác

Cần nghiệm thu trực quan. Điều hướng khác origin có thể chèn frame trắng tùy trình duyệt; muốn tuyệt đối không tải document cần thống nhất origin và routing. Hoàn tác riêng hai asset và các đoạn tích hợp tác vụ, bảo toàn thay đổi trước đó; không reset workspace hoặc DB.
