# Phát hành đăng nhập tên và số điện thoại

Thời điểm: 15/10/2026 20:48, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu commit/push thay đổi đăng nhập liên hệ và triển khai lên VPS qua pipeline hiện có.

## Hành vi trước và sau

Mã đã hoàn tất và kiểm thử offline nhưng chưa phát hành. Release đưa lựa chọn tên/số điện thoại và bỏ quota hồ sơ lên main để CI build image rồi VPS polling triển khai. Không thay đổi cơ chế deployment.

## File/module đã thay đổi

Phạm vi release là các file được liệt kê trong [báo cáo triển khai tính năng](2026-10-15-2046-them-dang-nhap-ten-so-dien-thoai.md), hai JUnit `reports/contact-login-targeted.xml`, `reports/contact-login-full.xml` và báo cáo phát hành này. Thư mục outputs có sẵn được giữ ngoài commit.

## Quyết định kỹ thuật và lý do

Giữ pipeline main → CI offline → GHCR deploy-main → poller VPS. Xác nhận trước push main local/remote không lệch commit; VPS phase ready, timer active. Không triển khai image chưa qua CI, không ngắt cuộc gọi hay đổi cấu hình provider.

## Kiểm thử

Tính năng: 584 pytest đạt, 2 cảnh báo dependency; nhóm liên quan 27 đạt; JavaScript 10 nhóm đạt và syntax đạt theo báo cáo tính năng. Đọc trạng thái VPS bằng SSH: phase ready, timer active; digest trước release `sha256:e96d7987d6fcac40f623702e65eec993c968b4df1c0627af9e24cb85fae0d9fd`. `git fetch origin main` đạt; HEAD và origin/main cùng `9757688` trước commit. Kết quả CI/rollout cần theo dõi sau push, không suy ra từ kiểm thử local.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không chỉnh Compose, Caddy, secret, provider, schema hoặc seed. Cấu hình quota cũ vẫn đọc được và không còn hiệu lực. Poller giữ backup/drain/migration/health theo quy trình hiện có. Quyền commit/push/deploy được người dùng cấp rõ trong lượt này.

## Hạn chế còn lại và cách hoàn tác

Health và phiên bản image không chứng minh âm thanh hai chiều hoặc đăng nhập Google thực. Khi phát hành gặp lỗi, đọc phase/log và xử lý theo AUTODEPLOY_AI20K; không ép reset state hoặc rollback DB. Hoàn tác tính năng bằng revert commit và phát hành lại qua CI, giữ dữ liệu khách phát sinh.
