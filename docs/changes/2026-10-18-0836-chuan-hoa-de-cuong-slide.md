# Chuẩn hóa đề cương slide ParrotGo

Thời điểm: 18/10/2026 08:36, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-0836-chuan-hoa-de-cuong-slide.md`.

## Yêu cầu và mục tiêu

Biên tập `parrotgo_slide.md` để đề cương thuyết trình định vị ParrotGo là AI Agent hỗ trợ tổng đài đặt xe và tra cứu dịch vụ bằng giọng nói. Bài toán thực tế cần nêu áp lực lượng yêu cầu và chi phí nhân sự vào giờ cao điểm; phạm vi trình bày/demonstration tập trung trên web.

## Hành vi trước và sau

Trước thay đổi, tệp có tiêu đề slide đầu rồi trộn lẫn tiêu đề, ghi chú người trình bày và nội dung gợi ý trong cùng một danh sách, chưa có định dạng nhất quán. Sau thay đổi, tài liệu có cấu trúc 9 slide: bối cảnh, giải pháp, demo web, tính năng, kiến trúc, độ tin cậy, ứng dụng/phạm vi, giới hạn/hướng phát triển; có thêm gợi ý trình bày.

## File/module đã thay đổi

- `parrotgo_slide.md`: viết lại thành đề cương slide tiếng Việt có thể dùng trực tiếp để dựng bài thuyết trình.
- `docs/changes/2026-10-18-0836-chuan-hoa-de-cuong-slide.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Phân biệt rõ tính năng và kiến trúc hiện có với giá trị ứng dụng kỳ vọng. Nêu web là giao diện demo chính, không khẳng định đã tích hợp cuộc gọi tổng đài thật hoặc tiết kiệm chi phí đã được đo. Giữ các điểm kỹ thuật phù hợp tài liệu hiện trạng: hội thoại LangGraph dùng chung các adapter, xác minh địa chỉ, SQLite và commit booking.

## Kiểm thử

- Đọc lại `parrotgo_slide.md` và đối chiếu phạm vi, kiến trúc với `docs/REPO_GUIDE.md` và `docs/ARCHITECTURE.md`.
- Không chạy test tự động vì chỉ biên tập tài liệu; người dùng không yêu cầu kiểm thử.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thay đổi Markdown. Không thay đổi API, mã nguồn, schema, dữ liệu, cấu hình hoặc lệnh chạy.

## Hạn chế còn lại và cách hoàn tác

Đề cương chưa có kết quả đo hiệu năng, độ chính xác hay mức giảm chi phí; các số liệu này chỉ nên bổ sung sau khi có kiểm chứng. Có thể hoàn tác bằng cách khôi phục `parrotgo_slide.md` về bản trước và xóa báo cáo này.
