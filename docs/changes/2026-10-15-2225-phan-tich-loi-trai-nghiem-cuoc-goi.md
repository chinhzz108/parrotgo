# Phân tích lỗi trải nghiệm cuộc gọi

Thời điểm: 15/10/2026 22:25, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Phân tích 7 CSV cuộc gọi để tìm lỗi gây khó chịu và ưu tiên xử lý.

## Hành vi trước và sau

Bổ sung phân tích snapshot có bằng chứng và giới hạn, không đổi hành vi ứng dụng.

## File/module đã thay đổi

- [Phân tích](../../outputs/call-analysis-20261015/analysis.md): diễn biến đã diễn giải, mã tham chiếu, đề xuất.
- [Kiểm kê](../../outputs/call-analysis-20261015/metrics.json): số liệu và SHA-256 nguồn.
- Báo cáo mới này ghi phạm vi bàn giao.

## Quyết định kỹ thuật và lý do

Dùng csv/json Python .venv chỉ đọc nguồn, không đếm interim thành lượt mới. Tách legacy, không suy ra tỷ lệ chuyển đổi khách thật. Không chép transcript/PII vào tài liệu. Chỉ đối chiếu code, chưa sửa/replay ứng dụng.

## Kiểm thử

Kiểm kê qua .venv/Scripts/python.exe -X utf8: 7 CSV, 90 calls, 1127 transcript, 260 audit, 7 booking, 33 text, 23 gap, 0 booking audit. Một lần tính median lỗi vì không có latency; xác minh 0/260 có latency và không báo số đo. Script tạo artifact từng lỗi cú pháp, sau đó lỗi encoding PowerShell khiến validate_report không nhận tiêu đề; đã tạo lại UTF-8 đúng. Kiểm tra hash/số liệu, liên kết, định dạng report và định danh nguồn trước bàn giao. Không chạy pytest/live do không thay logic; giả thuyết chưa được xác nhận bằng replay.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi code/API/schema/config/seed/CSV nguồn. Bảo toàn thay đổi người dùng, chưa commit/push. Artifact chỉ chứa diễn giải, số liệu, mã tham chiếu cục bộ.

## Hạn chế còn lại và cách hoàn tác

Thiếu audio/delivery trace, nhãn phiên bản; có dữ liệu thử nghiệm. Không kết luận nguyên nhân STT/ngắt lời hoặc tỷ lệ hài lòng. Xóa riêng hai artifact và báo cáo mới này để hoàn tác, không động dữ liệu/thay đổi có sẵn.
