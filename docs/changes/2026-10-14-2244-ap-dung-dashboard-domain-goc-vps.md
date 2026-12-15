# Áp dụng dashboard tại domain gốc trên VPS

Thời điểm: 2026-10-14 22:44, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu truy cập VPS hoặc hướng dẫn cập nhật để `https://dashboard.parrotgo.me/` mở thẳng dashboard, không cần đường `/dashboard`. Đã thực hiện trực tiếp bằng SSH theo hướng dẫn được cung cấp.

## Hành vi trước và sau

Trước: Caddy host còn `handle / { redir /dashboard 302 }`; request HTTPS `/` trả 200 với content-length 0. Backend health online.

Sau: `/` rewrite nội bộ tới `/dashboard` rồi proxy `parrotgo-backend:8000`, trả HTML dashboard và giữ URL `/`. `/dashboard` trả 302 về `/`, nên đường cũ/callback của image cũ vẫn đưa người dùng về domain gốc. API/auth/static tiếp tục proxy như trước. Validate rồi reload Caddy thành công.

## File/module đã thay đổi

- VPS `/opt/parrotgo/Caddyfile`: sửa riêng route dashboard gốc và alias, giữ domain khác và rule private hiện có. Không thay container image hoặc dữ liệu ứng dụng.
- Repo `deploy/Caddyfile`, `deploy/Caddyfile.production`: đồng bộ canonical URL `/` và alias redirect tường minh.
- `docs/VPS_AI20K_HANDOVER.md`, `docs/DASHBOARD.md`: ghi trạng thái thực đã áp dụng và backup.
- Báo cáo mới này; không sửa báo cáo lịch sử. Bảo toàn file chưa theo dõi có trước `assets/audio/HONGKONG1_louder.wav` và artifact trong outputs.

## Quyết định kỹ thuật và lý do

Rewrite giữ domain gốc trên trình duyệt mà không thay route backend. Redirect alias dùng `redir * / 302` để không bị diễn giải nhầm path matcher. Gỡ `/dashboard` khỏi matcher allowed để route redirect chuyên biệt xử lý rõ ràng. Dùng khóa `/var/lib/parrotgo-autodeploy/deploy.lock` và kiểm tra phase ready trước ghi, tránh đè cấu hình autodeploy đang hoạt động.

Validate candidate qua stdin trước sửa host; backup bằng copy2 giữ metadata; ghi vào inode hiện có để bind mount file nhận nội dung mới. Kiểm tra nội dung mount khớp, validate file mount, reload rồi thử HTTPS. Script có nhánh khôi phục nội dung cũ/reload nếu bước áp dụng hoặc kiểm tra thất bại; không cần kích hoạt nhánh này.

## Kiểm thử

- SSH đọc cấu hình, backend `/api/health`, HTTPS `/`: trước sửa xác nhận online và response rỗng 200.
- Lần lấy lock đầu bị `BlockingIOError` do autodeploy đang giữ khóa, chưa ghi cấu hình. Kiểm tra service sau đó inactive/dead, MainPID 0; lần tiếp theo lock thành công, phase `ready`. Không stop timer/service hoặc bỏ khóa.
- Một lệnh đọc phase bằng python -c lỗi quoting; đã đọc phase trong script stdin ở lần áp dụng thành công. Không diễn giải lỗi lệnh thành lỗi deployment.
- Caddy candidate validate và mounted file validate: exit 0, `Valid configuration`. Reload exit 0. Có cảnh báo format Caddyfile, không có lỗi cấu hình.
- HTTPS `/`: 200, HTML 9737 byte, có liên kết đăng nhập operator, final URL `https://dashboard.parrotgo.me/`.
- HTTPS `/dashboard`: redirect về domain gốc, final 200 và cùng 9737 byte. Kiểm tra riêng header sau áp dụng để xác nhận Location `/` và status alias 302.
- `git diff --check`, validate_report và liên kết tài liệu được kiểm tra trước bàn giao.
- Không chạy pytest vì chỉ thay route proxy và tài liệu; đã validate bằng Caddy thực và HTTP thực. Chưa thử OAuth Google bằng tài khoản/browser hoặc cuộc gọi live, vì yêu cầu hiện tại chỉ là mở dashboard tại domain gốc.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API/backend/schema/provider, không cập nhật FAQ, không restart Web/agent hoặc build/pull image. Reload Caddy áp dụng route mới; domain khách và website khác giữ nguyên cấu hình. Không commit/push hoặc thay branch protection.

## Hạn chế còn lại và cách hoàn tác

HTTP chứng minh dashboard HTML được phục vụ tại domain gốc, chưa chứng minh toàn luồng Google/browser. Người dùng chưa đăng nhập vẫn thấy màn hình đăng nhập như quy tắc cũ.

Backup: `/opt/parrotgo/Caddyfile.backup-dashboard-root-20261014-224405`. Nếu cần hoàn tác, giữ khóa autodeploy và đối chiếu thay đổi phát sinh trước khi phục hồi riêng route dashboard; validate/reload sau phục hồi. Không ghi đè toàn bộ backup nếu đã có cập nhật domain khác sau thời điểm này. Production không có dữ liệu ứng dụng bị thay đổi.
