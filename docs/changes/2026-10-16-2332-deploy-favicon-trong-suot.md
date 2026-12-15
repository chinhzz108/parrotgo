# Deploy favicon trong suốt

Thời điểm: 2026-10-16 23:32, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy favicon và hỏi các lần phát hành gần đây có qua GitHub hay không.

## Hành vi trước và sau

Đã phát hành ICO trong suốt và URL favicon phiên bản mới cho landing, call, dashboard. Web healthy trên image `parrotgo:favicon-transparent-20261016-2325`, ID `sha256:8fd4d666e0c474a2c7db7cddd3da09925c27876635c5a55c8fbfea90bc9af893`.

## File/module đã thay đổi

Image kế thừa bản transition-mobile-20261016-v3, chỉ COPY ba HTML, ICO và SVG logo hiện có. Local thêm báo cáo này, cập nhật bàn giao và `reports/favicon-transparent-deploy-result.json`. Script/manifest chuẩn bị trong `.tmp/favicon-deploy`, release VPS `/home/nvuoc/parrotgo-favicon-transparent-20261016-2325`.

## Quyết định kỹ thuật và lý do

Deploy SSH/SCP trực tiếp như các lần gần đây, không commit/push/pull GitHub. Đối chiếu base image, hash manifest, runtime không sửa source và HTML chỉ khác query favicon trước build. Build image không mạng; chặn phiên mới, drain admission về 0, recreate riêng Web và gỡ maintenance sau health/hash. JavaScript nghiệp vụ giữ nguyên; worker không recreate. Autodeploy vẫn inactive vì GHCR chưa chứa đầy đủ release VPS hiện tại.

## Kiểm thử

Kiểm thử favicon trước deploy: 4 test public UI đạt, 0 lỗi; alpha cả 7 kích thước ICO trong suốt, preview nền xám đã xem. Script deploy py_compile đạt. VPS preflight đạt, build thành công, maintenance trả 503 và admission 0 trước recreate. Web healthy, restart 0. Hai HTML và favicon SVG/ICO qua landing HTTPS trả 200/hash khớp; SVG/ICO qua call cũng khớp. Dashboard trả 200. Bằng chứng trong `reports/favicon-transparent-deploy-result.json`. Không chạy toàn suite vì chỉ asset/HTML, không gọi provider live hoặc nghiệm thu tab bằng trình duyệt thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ đổi PARROTGO_IMAGE trong env; Caddy cuối giữ nguyên sau maintenance. Không migration, đổi DB/provider/model hoặc API. Giữ backend, worker và dịch vụ khác. Không commit/push.

## Hạn chế còn lại và cách hoàn tác

Browser có thể cần mở lại tab để bỏ favicon cache. Chưa xác minh hình ảnh tab trên thiết bị người dùng. Backup env/Caddy/static tại `/home/nvuoc/parrotgo-backups/favicon-transparent-20261016-2325`. Rollback riêng Web về `parrotgo:transition-mobile-20261016-v3` sau maintenance/drain 0, đợi healthy rồi mở lại. Không restore DB. Giữ thay đổi repo có trước.
