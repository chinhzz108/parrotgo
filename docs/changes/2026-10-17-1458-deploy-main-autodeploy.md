# Phát hành main hợp nhất và bật autodeploy VPS

Thời điểm: 17/10/2026 14:58, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Hoàn tất yêu cầu đồng bộ local/GitHub với code cộng tác viên trên main, build và triển khai image chính thức, bật autodeploy sau kiểm tra tương thích. Phần tích hợp source ghi tại [báo cáo trước](2026-10-17-1448-dong-bo-local-main-vps.md).

## Hành vi trước và sau

PR [#10](https://github.com/nvuoc/parrotgo/pull/10) đã merge thành ab11efdf8ad53a818d080fe11160df8a0dfbef62. Main local và checkout VPS đã fast-forward đến commit này. Trước phát hành, Web/worker chạy hai image riêng operator-overview và early-hangup, RAG vẫn ở image cũ; timer disabled/inactive. Sau phát hành, ba service dùng chung `ghcr.io/nvuoc/parrotgo@sha256:416c194c900bd5647f357097a1ecd0f15539e43e4590bf9ae48dce364a16e095`, revision đúng commit merge, restart count 0; Web/RAG healthy, worker registered, poller ready. Timer đã enabled/active, kiểm tra tag deploy-main mỗi phút khi idle.

## File/module đã thay đổi

Cập nhật docs/VPS_AI20K_HANDOVER.md, docs/AUTODEPLOY_AI20K.md và docs/ARCHITECTURE.md để ghi trạng thái đã phát hành. Không đổi thêm application source trong lượt bàn giao này. Các script chuẩn bị/audit ở .tmp/sync-20261017 và bản host /home/nvuoc/parrotgo-github-*-20261017.py; bằng chứng public không chứa dữ liệu khách ở reports/sync-20261017-vps-audit.json, giữ local.

## Quyết định kỹ thuật và lý do

Không pull đè cấu hình riêng: backup trước, so sánh Compose host trùng nội dung upstream rồi fast-forward checkout, giữ phần gitignore và thư mục deploy/deploy có sẵn. Thêm SERVICE_AREA_MODE=nationwide để đáp ứng validation mới mà không đổi phạm vi phục vụ. Poller host đã trùng SHA với repo nên không cài đè hoặc đổi service unit. Pull image, xác minh revision/config/schema/audio trước chạy một lượt systemd service; chỉ bật timer sau ready và audit. Các commit tài liệu sau snapshot này vẫn được pipeline phát hành tự động; đọc status và label revision thay vì coi digest ghi trong báo cáo là mãi mãi mới nhất.

## Kiểm thử

- [PR CI](https://github.com/nvuoc/parrotgo/actions/runs/39014920901): Linux Python 3.11, 1120 test đạt trong 46.53 giây; JavaScript, secret scan, báo cáo và robustness safety gate đạt. Compare 0 regression, 0 safety failure, 10 missing cancel_pending như nền; không đổi baseline.
- [Main CI/build/promotion](https://github.com/nvuoc/parrotgo/actions/runs/39015078432): completed/success. Preflight trên VPS: revision đúng ab11efdf8, nationwide, AddressBridge on, NLU legacy, schema v5, audio hợp lệ; maintenance container network none.
- Poller thực hiện maintenance HTTP 503, chờ admission 0, dừng writer, backup/migration tường minh cả hai SQLite, khởi động và kiểm tra ổn định trước mở lại. Phase ready lúc 14:55:51 UTC+7, service Result=success; Web/RAG healthy.
- Xác minh integrity_check và foreign_key_check cả hai backup bằng CLI verify-backup: đạt. Ba image label đúng commit merge; Caddy byte-for-byte khớp backup, provider/secret không thay đổi. Worker có log registered worker; không xuất log thô.
- 9 URL landing/call/dashboard và HTML/JS/CSS trả 200, bytes khớp source checkout; health 200, POST token với JSON hợp lệ chưa đăng nhập 401, dashboard metrics chưa đăng nhập 401, call /dashboard 404. Probe ban đầu thiếu JSON trả 422 và URL metrics sai trả 404; đã sửa probe theo contract, không sửa ứng dụng.
- systemctl enable --now parrotgo-autodeploy.timer: enabled và active. Không tạo cuộc gọi khách, booking hoặc thực hiện đánh giá provider live. Kiểm thử Windows và giới hạn Bash/timing ghi đầy đủ ở báo cáo tích hợp.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Schema booking giữ v5; CLI migration hiện hữu chạy idempotent có backup, không startup migration hoặc restore dữ liệu. Host env chỉ thêm scope và cập nhật digest image. So với env runtime cũ, Web thêm scope; worker thêm scope/image setting; RAG còn nhận ADDRESSBRIDGE_MODE/TRUSTED_PROXY_NETWORKS đã có trên Web từ đợt trước. Các giá trị provider/secret giữ nguyên qua đối chiếu private snapshot; Redis/Caddy/app khác không recreate. Tất cả secret/DB/snapshot runtime nằm riêng trên VPS.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu audio/micro/nghe trực tiếp trên thiết bị thật; HTTP/hash và worker registration không chứng minh toàn bộ cuộc gọi. Backup cấu hình, before/after và audit tại /home/nvuoc/parrotgo-backups/github-sync-20261017. Hai backup DB tên autodeploy-20261017-075439-713179.sqlite3 và autodeploy-20261017-075439-713179-admission.sqlite3 trong PARROTGO_BACKUP_DIR của host. Dừng timer và chờ service kết thúc trước sửa hạ tầng; khi rollback cần maintenance/drain, backup dữ liệu mới và kiểm tra tương thích image/schema. Không restore DB cũ đè booking mới hoặc tự resume phase blocked. Các image riêng cũ còn được giữ, không prune. Source được lưu trên main và nhánh integration/local-vps-sync-20261017.
