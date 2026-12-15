# Deploy chuyển cảnh logo landing sang call

Thời điểm: 16/10/2026 22:45, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy chuyển cảnh vừa triển khai lên landing và trang gọi. Phạm vi frontend, không commit/push.

## Hành vi trước và sau

Trước CTA điều hướng trực tiếp. Sau hai HTML tải asset chuyển cảnh, xe phóng ra giữa trên nền trắng rồi thu về góc trang gọi; thương hiệu dùng CSS chung. Hai domain vẫn điều hướng document, chưa phải SPA không reload.

## File/module đã thay đổi

VPS image kế thừa bản accounts-admin-20261016-2223, chỉ COPY landing.html, index.html, css/page-transition.css và js/page-transition.js. Caddy host thêm allowlist hai asset; env chỉ đổi PARROTGO_IMAGE. Local bổ sung báo cáo, cập nhật bàn giao và bằng chứng reports/logo-transition-deploy-*.

## Quyết định kỹ thuật và lý do

Không phát hành toàn checkout có nhiều thay đổi khác. Trước build xác nhận source runtime không có chỉnh sửa ngoài image; hai HTML sau bỏ hai dòng tích hợp mới phải khớp production. Manifest SHA256 cho bốn file. Build không dùng mạng; giữ auth/backend/provider/DB/worker. Backup env/Caddy/static tại /home/nvuoc/parrotgo-backups/transition-ui-20261016-2245, không tải secret về local. Tạm chặn tạo phiên mới tại call, validate/reload, xác nhận 503, đọc admission mode=ro và chờ về 0 trước recreate riêng Web. Có hoàn tác image/env/Caddy khi lỗi.

## Kiểm thử

- node --check src/web/static/js/page-transition.js: đạt.
- .venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/logo-transition/deploy-pytest --junitxml=reports/logo-transition-deploy-tests.xml: 4 passed, 1,44 giây. LLM/maps mock, RAG tắt, APP_ENV=local, SQLite riêng dưới .tmp/logo-transition trước import.
- Script deploy được py_compile trước upload. Preflight HTML/base/runtime đạt; build thành công. Maintenance 503; admission 0 trước thay Web.

Chưa chạy lại toàn suite vì chỉ overlay frontend. Chưa kiểm tra trực quan browser/mobile, micro/STT/TTS live hoặc booking thực; HTTP/hash không thay thế kiểm chứng hoạt ảnh.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không migration hoặc thay provider. Worker giữ image accounts-admin-20261016-2223; Web image transition-ui-20261016-2245 dùng cùng backend. Autodeploy tiếp tục inactive để tránh image cũ ghi đè. Giữ cookie/auth và domain. Caddy giữ domain/rule hiện tại, chỉ thêm hai asset landing.

## Hạn chế còn lại và cách hoàn tác

Cần nghiệm thu độ mượt trên thiết bị thật. Để rollback: maintenance chặn phiên mới, drain 0, đổi riêng PARROTGO_IMAGE về parrotgo:accounts-admin-20261016-2223, recreate Web, chờ healthy rồi bỏ maintenance. Nếu sửa Caddy sau rollout, bảo toàn thay đổi độc lập khi gỡ allowlist. Không restore DB, không down -v hoặc reset workspace. Giữ backup/image/bằng chứng.

Kết quả phát hành: ready; Web healthy trên image `parrotgo:transition-ui-20261016-2245`, ID `sha256:14adfe74380687fa0715e11fe98731c7211d2fd3f053b89c9699b6174e24b6de`. Hai HTML và hai asset trên landing trả 200/hash khớp; hai asset trên call cũng trả 200/hash khớp. Dashboard 200. JavaScript nghiệp vụ không đổi. Bằng chứng: [result](../../reports/logo-transition-deploy-result.json), [test XML](../../reports/logo-transition-deploy-tests.xml). Kiểm tra cuối call /dashboard 404, landing /api/health 404; POST token không đăng nhập trả 401 xác nhận maintenance đã gỡ. Web healthy, worker/RAG/Redis và Caddy/app khác không restart; autodeploy timer inactive. Lệnh kiểm tra cuối exit 1 do systemctl is-active trả inactive theo thiết kế, không phải lỗi rollout.
