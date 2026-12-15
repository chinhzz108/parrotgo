# Tách sáu tính năng thành slide riêng

Thời điểm: 18/10/2026 09:08, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-0908-tach-tinh-nang-thanh-slide-rieng.md`.

## Yêu cầu và mục tiêu

Cập nhật đề cương `parrotgo_slide.md`: từ slide 5 trình bày sáu tính năng, mỗi tính năng một slide; giữ tính năng đặt xe qua hội thoại đầu tiên và bổ sung năm tính năng người dùng cung cấp.

## Hành vi trước và sau

Trước thay đổi, slide 5 gộp bốn ý tính năng trong một danh sách. Sau thay đổi, slide 5 trình bày đặt xe qua hội thoại; slide 6–10 lần lượt trình bày ngắt lời tự nhiên, hỗ trợ tên địa điểm khó đọc, đối chiếu địa chỉ trước/sau sáp nhập, hỏi đáp theo ngữ cảnh và sửa thông tin qua hội thoại. Các slide kiến trúc, kỹ thuật, phạm vi và giới hạn được đánh số lại thành slide 11–14.

## File/module đã thay đổi

- `parrotgo_slide.md`: tách nội dung thành sáu slide tính năng và cập nhật số slide phía sau.
- `docs/changes/2026-10-18-0908-tach-tinh-nang-thanh-slide-rieng.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Giữ nguyên nội dung các slide 1–4 và nội dung chủ đề của các slide cũ 6–9. Dùng đúng tiêu đề và mô tả cho năm tính năng mới theo yêu cầu; giữ bốn ý cũ của slide tính năng đầu tiên làm nội dung hỗ trợ cho tính năng đặt xe.

## Kiểm thử

- Đọc lại nội dung slide 5–14 và diff `parrotgo_slide.md` để xác nhận sáu mục tính năng có một slide riêng và các slide sau được đánh số liên tục.
- Không chạy test tự động vì đây là chỉnh sửa đề cương Markdown, không thay đổi mã nguồn.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thay đổi tài liệu thuyết trình và thêm báo cáo thay đổi. Không ảnh hưởng API, mã nguồn, dữ liệu, cấu hình hoặc lệnh chạy.

## Hạn chế còn lại và cách hoàn tác

Nội dung mô tả năm tính năng được chuyển nguyên ý từ yêu cầu; tính đúng đắn khi trình bày như tính năng đang có cần được người dùng/nhóm dự án xác nhận. Có thể hoàn tác bằng cách khôi phục phần slide 5–14 trước thay đổi và xóa báo cáo tác vụ này.
