# Deploy tổng quan tổng đài viên

Thời điểm: 17/10/2026 04:44, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy phần tổng quan dashboard thu gọn đã triển khai. Giữ bản sửa hủy cuộc gọi và các giao diện hiện có ngoài phần tổng quan.

## Hành vi trước và sau

Production Web chuyển từ early-hangup-20261017-0430 sang `parrotgo:operator-overview-20261017-0445`, ID `sha256:ad247a4bab8622c033358b26a7040a987cad2b5175040df1dd3195a72ecb1eca`. Mặc định bốn thẻ Đang chờ hỗ trợ, Đang hỗ trợ, Cần gọi lại, Chờ lâu nhất; số lớn, nhấn màu khi có việc chờ/gọi lại. Chỉ số phụ, bộ lọc và chẩn đoán thu gọn. Worker vẫn early-hangup-20261017-0430.

## File/module đã thay đổi

Image kế thừa chính xác Web hiện hành, chỉ COPY `src/web/static/dashboard.html`, `src/web/static/css/dashboard-refresh.css`, `src/web/static/js/dashboard_admin.js`. HTML dùng cache version 20261017_operator_overview cho CSS/JS mới. Không sửa thêm source ứng dụng trong lượt deploy.

Gói chuẩn bị `.tmp/operator-overview-deploy/`; release VPS `/home/nvuoc/parrotgo-operator-overview-20261017-0445`. Local cập nhật handover, thêm báo cáo này và `reports/operator-overview-deploy-result.json`.

## Quyết định kỹ thuật và lý do

Đối chiếu base image, hash ba file source trước thay đổi với Git HEAD sau chuẩn hóa xuống dòng; xác nhận runtime source không bị sửa ngoài image. Build không mạng, backup private env/Caddy/static trên host. Maintenance chặn tạo cuộc gọi, xác minh 503 và admission 0 trước recreate riêng Web. Sau healthy đối chiếu runtime/public hash và env (chỉ PARROTGO_IMAGE đổi) rồi mở lại. Script có rollback về Web base nếu thất bại; không recreate worker/RAG/Redis/app khác và so sánh container ID để xác nhận.

## Kiểm thử

- `node tests/test_dashboard_admin.cjs`: 8 nhóm đạt, gồm priority overview, wait states, date filters và các guard quản trị/nghe trước đó.
- `node tests/test_dashboard_refresh.cjs`: 8 kiểm tra đạt.
- `node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt.
- `node tests/test_dashboard_actions.cjs`: 5 nhóm đạt.
- `node --check src/web/static/js/dashboard_admin.js`: đạt; script deploy compile đạt.
- Mã nguồn trước deploy đã đạt 33 test public UI/dashboard API; bằng chứng `reports/operator-overview-tests.xml`. Không chạy lại Python suite vì chỉ đóng gói đúng ba file frontend đã kiểm thử, không đổi backend.
- VPS preflight/build đạt; maintenance HTTP 503, admission 0 trước recreate. Web healthy; ba file runtime và dashboard HTTPS HTTP 200/hash khớp manifest. Env Web được đối chiếu không đổi trừ image setting; app/customer_account/dashboard_customer/dashboard JS đối chiếu giữ nguyên. Container ID của worker/RAG/Redis/app khác giữ nguyên.
- Sau deploy `cmp` Caddy với backup exit 0; call và landing HTTP 200, POST token unauth và dashboard metrics unauth cùng HTTP 401. Docker ps xác nhận Web healthy, worker và các dịch vụ khác giữ uptime. Bằng chứng [result](../../reports/operator-overview-deploy-result.json).

Chưa nghiệm thu trực quan dashboard đã đăng nhập, mobile/zoom hoặc thao tác trên browser thật vì công cụ browser không khả dụng ở lượt thiết kế. HTTP/hash không thay kiểm tra hình ảnh. Không tạo cuộc gọi/booking hoặc gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API/schema/data/provider/admission hoặc code worker. Chỉ PARROTGO_IMAGE trong env host đổi, Caddy cuối giữ nguyên. Không migration, commit/push/pull GitHub; autodeploy tiếp tục inactive. Giữ thay đổi local và artifact có trước, không in hoặc tải secret/database về repo.

## Hạn chế còn lại và cách hoàn tác

Cần tải lại dashboard để lấy HTML và query asset mới; hình ảnh thực tế cần người dùng kiểm tra. Backup private `/home/nvuoc/parrotgo-backups/operator-overview-20261017-0445` gồm env/Caddy/static/before.json. Rollback riêng Web về `parrotgo:early-hangup-20261017-0430` sau maintenance/drain 0, chờ healthy rồi mở lại; worker giữ nguyên, không restore DB. Giữ release, báo cáo và bằng chứng.
