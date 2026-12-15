# Deploy biểu mẫu bắt đầu cuộc gọi

Thời điểm: 17/10/2026 03:38, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy giao diện bắt đầu gọi đã triển khai và kiểm thử. Phát hành trên VPS ai20k bằng SSH/SCP theo cơ chế overlay hiện có, không commit/push GitHub.

## Hành vi trước và sau

Website trước dùng nút đăng nhập riêng và vùng chọn cách trao đổi. Sau phát hành, hai ô tên/số và nút Bắt đầu cuộc gọi tự nhận diện rồi kết nối; kiểm tra đủ 10 chữ số, chuyển cảnh ngắn, micro mặc định và có nút chuyển sang nhập chữ nếu micro lỗi. Chi tiết triển khai tại báo cáo `2026-10-17-0328-lam-gon-bat-dau-cuoc-goi.md`.

Web chạy `parrotgo:quick-call-20261017-0345`, ID `sha256:0004a008104c6a1ddaa6ee6960868a2f6a71fe2ecdee5cce1bd86c4fe5fa54d1`, health healthy. Maintenance đã gỡ; landing, call và dashboard hoạt động.

## File/module đã thay đổi

Image kế thừa chính xác `parrotgo:favicon-transparent-20261016-2325`, chỉ COPY `src/web/static/index.html`, `css/ui-refresh.css`, `js/app.js`, `js/customer_account.js`. Không mang toàn bộ checkout local lên VPS.

Local thêm báo cáo này, cập nhật `docs/VPS_AI20K_HANDOVER.md`, lưu `reports/quick-call-deploy-result.json`. Gói triển khai trong `.tmp/quick-call-deploy/`; release trên VPS `/home/nvuoc/parrotgo-quick-call-20261017-0345` chứa Dockerfile, source, manifest, previous-manifest và script/result.

## Quyết định kỹ thuật và lý do

Đối chiếu image runtime và nội dung bốn file trước sửa với Git HEAD sau chuẩn hóa xuống dòng; preflight đạt, không có source runtime bị thay ngoài image. Build không mạng từ image hiện hành, backup private env/Caddy/static trên host. Tạm chặn POST cấp token/tạo session/answer, xác minh maintenance trả 503, chờ admission 0 rồi recreate riêng Web. Health và hash runtime đạt mới mở lại; script có nhánh rollback Web về base nếu lỗi. Không in hoặc tải env/secret về repo.

## Kiểm thử

- `node tests/test_customer_account.cjs`: đạt HTTP errors, contact create/reuse/edit, validation, offline, production guard, blocked, network/timeout và text lifecycle.
- `node tests/test_call_start.cjs`: đạt single submit, preparation errors, invalid form, microphone allowed/denied/missing, late permission cleanup và chuyển sang nhập chữ.
- `node tests/test_booking_result.cjs`: đạt kết quả đã commit và giữ sau disconnect.
- `node tests/test_page_transition.cjs`: 7 routing checks và 4 mobile geometry/arrival checks đạt.
- Python tác vụ triển khai trước: 27 passed ở `reports/quick-call-tests.xml`; không chạy lại Python vì deploy chỉ đóng gói đúng bốn file đã kiểm thử, không đổi backend.
- Script deploy compile đạt. VPS build đạt, maintenance 503, admission 0 trước recreate; Web healthy. Runtime và public HTTPS bốn file hash khớp manifest, đều HTTP 200; dashboard HTTP 200. Bằng chứng [result](../../reports/quick-call-deploy-result.json).
- Kiểm tra sau deploy: `docker ps` xác nhận Web image mới healthy; agent/RAG/Redis và app khác giữ uptime. `sudo cmp` Caddyfile với backup exit 0. Landing HTTP 200, call `/dashboard` HTTP 404, POST token không đăng nhập HTTP 401, xác nhận bảo vệ API và không còn maintenance.

SSH lần đầu bị sandbox chặn quyền đọc key/kết nối; chạy lại với escalation đã được duyệt và thành công. Một lệnh thử hash qua SSH lỗi quoting Python trước triển khai; đã đưa logic so sánh vào script preflight thay vì lệnh lồng quote. Không sửa cấu hình để né lỗi.

Chưa nghiệm thu browser/mobile, chuyển cảnh trực quan hoặc micro/STT/TTS live; công cụ browser ở tác vụ trước không khả dụng. HTTP/hash/health không chứng minh chất lượng âm thanh hay độ mượt trên thiết bị thật. Không gọi provider live để tạo booking thử.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ PARROTGO_IMAGE trong env host đổi sang image mới. Caddy cuối nguyên bản, worker không recreate; dashboard JS được đối chiếu không đổi. Không thay DB/schema/seed, không migration, không đổi provider/model hay admission. Autodeploy tiếp tục inactive vì GHCR chưa chứa overlay này. Không commit/push/pull GitHub, không ghi đè thay đổi local có trước.

## Hạn chế còn lại và cách hoàn tác

Người dùng cần tải lại trang để lấy HTML/asset version mới; nghiệm thu thiết bị thật còn pending. Backup private trên host `/home/nvuoc/parrotgo-backups/quick-call-20261017-0345` có env/Caddy/static/before.json. Nếu cần rollback, bật maintenance và drain 0 theo quy trình hiện có, đổi riêng Web về `parrotgo:favicon-transparent-20261016-2325`, chờ healthy rồi mở lại; không restore database cũ đè dữ liệu phát sinh. Giữ release, báo cáo và bằng chứng.
