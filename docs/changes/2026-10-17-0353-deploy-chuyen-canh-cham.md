# Deploy chuyển cảnh chậm hơn

Thời điểm: 17/10/2026 03:53, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy hiệu ứng chuyển từ biểu mẫu sang đang gọi chậm hơn đã chuẩn bị ở tác vụ trước.

## Hành vi trước và sau

Biểu mẫu mờ/thu 420 ms với ease-in-out; màn hình gọi hiện 480 ms với cubic-bezier(.22,.61,.36,1), thay 280/320 ms. Kết nối chạy song song, reduced motion giữ nguyên. Production Web hiện dùng `parrotgo:smooth-call-20261017-0355`, ID `sha256:f55b634f8a4a8632c2e10248ebe75d7da8f5fc9b5f95e48fba23e65edba453bb`, healthy.

## File/module đã thay đổi

Image overlay chỉ COPY `src/web/static/js/app.js` và `src/web/static/index.html`. Đối chiếu app.js với release quick-call xác nhận chỉ đổi duration/easing; HTML lấy chính bản compact đã phát hành, chỉ đổi query app.js sang 20261017_smooth_call. Không đưa định dạng HTML local của người dùng vào release. Gói `.tmp/smooth-call-deploy/`; release `/home/nvuoc/parrotgo-smooth-call-20261017-0355`. Local thêm báo cáo, cập nhật bàn giao VPS và lưu `reports/smooth-call-deploy-result.json`.

## Quyết định kỹ thuật và lý do

Kế thừa chính xác image compact-notes-20261017-0345 để giữ toàn bộ trạng thái UI đã phát hành. Preflight đối chiếu base/source và không có runtime source thay ngoài image; build không mạng, backup private env/Caddy/static. Maintenance chặn tạo cuộc gọi, admission 0 rồi recreate riêng Web. Health và runtime hash đạt trước gỡ maintenance; script có nhánh rollback Web nếu lỗi.

## Kiểm thử

- `node --check src/web/static/js/app.js`: đạt.
- `node tests/test_call_start.cjs`: đạt nhóm submit/lỗi/micro/nhập chữ.
- `node tests/test_booking_result.cjs`: đạt kiểm tra kết quả commit/disconnect.
- `node tests/test_page_transition.cjs`: 7 routing và 4 geometry/arrival checks đạt.
- Script deploy compile đạt; manifest đối chiếu source và runtime đạt. Build thành công, maintenance HTTP 503, admission 0 trước recreate. Web healthy; HTML và app.js public HTTP 200/hash khớp; dashboard HTTP 200. Bằng chứng [result](../../reports/smooth-call-deploy-result.json).
- Sau deploy `cmp` Caddy với backup exit 0; token unauth HTTP 401 chứng minh không còn maintenance. Docker ps xác nhận agent/RAG/Redis và ứng dụng khác giữ uptime. Account/dashboard JS đối chiếu không đổi.

Không chạy lại Python suite vì không đổi Python/API hoặc logic gọi; không gọi provider live. Chưa nghiệm thu độ mượt bằng browser/thiết bị thật, không xem HTTP/hash là bằng chứng độ mượt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ PARROTGO_IMAGE trong env host cập nhật. Caddy cuối nguyên bản; không đổi DB/schema, provider, worker, account hoặc admission. Không migration, không commit/push/pull GitHub. Autodeploy tiếp tục inactive.

## Hạn chế còn lại và cách hoàn tác

Cần tải lại trang để nhận query asset mới và kiểm tra chuyển động thực tế. Backup `/home/nvuoc/parrotgo-backups/smooth-call-20261017-0355`. Rollback riêng Web về `parrotgo:compact-notes-20261017-0345` sau maintenance/drain 0, đợi healthy rồi mở lại. Không restore DB hoặc ghi đè thay đổi local của người dùng; giữ báo cáo và bằng chứng.
