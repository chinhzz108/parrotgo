# Tổng hợp nội dung thuyết trình ParrotGo

Thời điểm: 2026-10-18 06:16 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0616-tong-hop-noi-dung-slide.md`.

## Yêu cầu và mục tiêu

Tổng hợp các điểm nổi bật đã trao đổi, bao gồm tính năng trả lời câu hỏi, vào file `parrotgo_slide.md` để chuẩn bị thuyết trình đề tài.

## Hành vi trước và sau

Trước thay đổi chưa có file tổng hợp ở đường dẫn này. Sau thay đổi có dàn ý 12 slide cho 10–15 phút, kịch bản demo, phạm vi hiện tại và liên kết tài liệu đối chiếu.

## File/module đã thay đổi

- `parrotgo_slide.md`: nội dung thuyết trình tiếng Việt về hội thoại, hỏi đáp, địa chỉ, thoại, kiến trúc, lưu đơn và dashboard.
- `docs/changes/2026-10-18-0616-tong-hop-noi-dung-slide.md`: báo cáo mới cho tác vụ tài liệu.

## Quyết định kỹ thuật và lý do

Dùng Markdown theo từng slide, không tạo PPTX vì yêu cầu bàn giao là file Markdown. Tách dữ liệu thực sự biết khỏi thông tin chưa có; phân biệt lưu yêu cầu với điều phối và ghi nhận hủy với thực hiện hủy. Không đưa số đo hiệu năng chưa kiểm chứng vào tài liệu.

## Kiểm thử

Kiểm tra bằng Python trong `.venv`: xác nhận đủ 12 slide, các liên kết Markdown nội bộ trỏ tới file tồn tại và `validate_report` chấp nhận báo cáo. Chạy `git diff --check` và kiểm tra trạng thái Git trước bàn giao. Không chạy suite ứng dụng vì chỉ thêm tài liệu, không sửa mã thực thi; không chạy cuộc gọi live hay benchmark.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thêm hai file tài liệu, không thay đổi API, import, schema SQLite, dữ liệu seed, cấu hình provider hoặc lệnh chạy. Giữ nguyên thư mục chưa theo dõi có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Đây là nội dung slide, chưa phải deck trình chiếu. Ví dụ hội thoại là gợi ý cần chạy thử; chưa nghiệm thu audio hay số đo mới. Hoàn tác bằng cách xóa hai file mới của tác vụ, không tác động file khác.
