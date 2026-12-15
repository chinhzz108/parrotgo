# Tổng hợp cấu hình và bàn giao VPS ai20k

Thời điểm: 2026-10-14 15:43, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu lưu toàn bộ thông tin triển khai VPS đã trao đổi để coding agent lần sau hướng dẫn ngay, giảm hỏi lại và chỉ dẫn thiếu thao tác.

## Hành vi trước và sau

Trước đây thông tin nằm rải rác trong hội thoại và runbook tổng quát. Nay có hồ sơ VPS cụ thể với cấu hình đã xác nhận, trạng thái cuối phiên, thao tác Caddy/Nano, kiểm tra runtime, migration/backup và thông tin chưa có bằng chứng. Không mô tả các bước đã hướng dẫn như đã thực hiện thành công nếu chưa có xác nhận.

## File/module đã thay đổi

- docs/VPS_AI20K_HANDOVER.md: tài liệu bàn giao VPS nvuoc@ai20k.
- docs/REPO_GUIDE.md: liên kết để agent tìm tài liệu trong quy trình đọc repo.
- Báo cáo mới này: ghi phạm vi và kiểm tra tác vụ.

## Quyết định kỹ thuật và lý do

Tách cấu hình host đã kiểm kê khỏi mẫu runbook chung. Ghi rõ đường dẫn /home/nvuoc/parrotgo và /opt/parrotgo/Caddyfile, bảo toàn ứng dụng khác, dùng alias backend mới. Trạng thái Started không được diễn giải thành healthy hay nghiệm thu thoại. Không ghi secret, email operator thực, transcript hoặc dữ liệu khách. Các giá trị chưa cung cấp có nhãn trạng thái rõ ràng, không phải cấu hình runtime hoàn chỉnh.

## Kiểm thử

Tác vụ chỉ thay tài liệu; không chạy pytest vì không đổi code/runtime. Kiểm tra validate_report trực tiếp, liên kết Markdown tương đối trong các file thay đổi và git diff --check sẽ được ghi kết quả sau kiểm tra. Không SSH, gọi live, commit hoặc push. Đối chiếu nội dung với kết quả terminal/ảnh trong hội thoại và cấu hình production đã đọc.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, database, cấu hình provider, image hay VPS. Tài liệu chứa các lệnh tham chiếu; agent phải xác minh trạng thái trước bước có tác động. Thay đổi có sẵn và artifact chưa theo dõi được giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

Không có kết nối VPS trực tiếp; DNS/OAuth, digest, health, schema version và trạng thái Caddy cuối cần xác minh khi tiếp tục. Hoàn tác bằng xóa tài liệu mới/báo cáo này và bỏ dòng liên kết riêng trong REPO_GUIDE, giữ nội dung khác. Không cần rollback runtime hoặc dữ liệu.
