# Deploy thông tin gọi thu gọn

Thời điểm: 17/10/2026 03:45, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng xác nhận deploy gói tinh gọn đã chuẩn bị và yêu cầu không sửa mã nguồn thêm. Chạy đúng release đã tải lên VPS ở lượt trước, không chỉnh source ứng dụng.

## Hành vi trước và sau

Web chuyển từ quick-call-20261017-0345 sang `parrotgo:compact-notes-20261017-0345`, image ID `sha256:a06cf020b3757d7ed0576c4213615e0eea692d944f65e2c1b5c640a80d02f948`. Nội dung phụ dưới nút gọi thu vào mục Thông tin cuộc gọi; panel cuộc gọi ended không còn hành động được ẩn. Callback đang chờ vẫn giữ.

## File/module đã thay đổi

Không sửa mã nguồn ứng dụng trong lượt deploy này. Image overlay chỉ gồm index.html, css/ui-refresh.css, js/customer_account.js và js/dashboard_customer.js của gói đã chuẩn bị. Release `/home/nvuoc/parrotgo-compact-notes-20261017-0345`; local lưu báo cáo mới và `reports/compact-notes-deploy-result.json`.

## Quyết định kỹ thuật và lý do

Sau xác nhận deploy, dùng lại script đã chuẩn bị, kiểm tra base/hash, build không mạng, backup private trên VPS, maintenance và drain trước recreate riêng Web. Không thay worker, backend hoặc database. Thay đổi định dạng index.html local phát sinh sau khi chuẩn bị gói được bảo toàn, không đưa vào release hoặc ghi đè local.

## Kiểm thử

Preflight đối chiếu source runtime với manifest base đạt. Build thành công; maintenance trả 503, admission 0 trước recreate. Web healthy; bốn URL HTTPS trả 200/hash đúng manifest. Dashboard HTTP 200. Sau deploy `cmp` Caddy với backup exit 0; POST token không đăng nhập trả 401, xác nhận không còn maintenance. Agent/RAG/Redis và ứng dụng khác giữ uptime. Bằng chứng [result](../../reports/compact-notes-deploy-result.json).

Không chạy lại test source vì không chỉnh mã; gói đã qua 4 public UI test và các nhóm Node account/call start cùng 14 kiểm tra dashboard customer ở lượt trước. Chưa nghiệm thu browser/mobile hoặc audio thật; không gọi provider live. Một kiểm tra local hash phát hiện index.html đã được định dạng lại sau khi đóng gói, nên không khẳng định workspace hiện tại giống byte-for-byte release; production đã được đối chiếu với chính manifest của gói.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ PARROTGO_IMAGE trong env host đổi sang image mới; Caddy cuối giữ nguyên. app.js đối chiếu không đổi, agent vẫn accounts-admin-20261016-2223. Không migration/schema/provider, không commit/push. Autodeploy không bật lại. Lượt trước auto-review đã chặn deploy vì thiếu xác nhận; lượt này người dùng cho phép rõ ràng, lệnh escalation được duyệt và hoàn tất.

## Hạn chế còn lại và cách hoàn tác

Chưa kiểm tra hình ảnh hoặc micro trên thiết bị thật. Backup `/home/nvuoc/parrotgo-backups/compact-notes-20261017-0345` chứa env/Caddy/static/before.json trên host. Rollback riêng Web về `parrotgo:quick-call-20261017-0345` sau maintenance/drain 0, chờ healthy rồi mở lại; không restore DB. Giữ source local, release, báo cáo và bằng chứng.
