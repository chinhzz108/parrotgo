# Bỏ slide kỹ thuật riêng, mở rộng kiến trúc

Thời điểm: 18/10/2026 09:17, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-0917-mo-rong-slide-kien-truc.md`.

## Yêu cầu và mục tiêu

Bỏ slide 12 về kỹ thuật đảm bảo luồng xử lý và làm slide 11 về kiến trúc kỹ thuật chi tiết hơn; cập nhật số thứ tự các slide phía sau.

## Hành vi trước và sau

Trước thay đổi, slide 11 có sơ đồ kiến trúc rút gọn, slide 12 trình bày riêng một số nguyên tắc kỹ thuật, và hai slide cuối mang số 13–14. Sau thay đổi, slide 11 thể hiện các kênh giao tiếp, Web app/SessionRunner, các bước trong core LangGraph, nhóm dịch vụ và lưu trữ, cùng bước commit booking; nội dung slide 12 cũ đã bỏ. Hai slide cuối được đánh số 11–12; slide kiến trúc thành slide 10 để giữ thứ tự liên tục sau slide 9.

## File/module đã thay đổi

- `parrotgo_slide.md`: mở rộng sơ đồ kiến trúc tại slide 11, gộp các nguyên tắc cốt yếu vào đoạn giải thích ngắn, bỏ slide kỹ thuật riêng và đánh số lại nội dung cuối.
- `docs/changes/2026-10-18-0917-mo-rong-slide-kien-truc.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Sơ đồ mô tả luồng ở mức trình bày: kênh → quản lý phiên/lượt → core hội thoại và các nhánh NLU/Maps/QA/Booking → reducer → response → lưu trữ/commit. Giữ rõ ranh giới reducer quyết định state và booking chỉ báo thành công sau commit để phù hợp kiến trúc hiện trạng.

## Kiểm thử

- Rà nội dung slide 11 và tìm tiêu đề slide để xác nhận slide 12 cũ đã bỏ, các tiêu đề còn lại được đánh số liên tục.
- Không chạy test tự động vì đây là chỉnh sửa tài liệu thuyết trình.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thay đổi đề cương Markdown và thêm báo cáo; không ảnh hưởng mã nguồn, API, dữ liệu hay cấu hình.

## Hạn chế còn lại và cách hoàn tác

Sơ đồ kiến trúc được giản lược cho mục đích thuyết trình và không liệt kê mọi module triển khai. Có thể hoàn tác bằng cách phục hồi slide 11–14 trước thay đổi và xóa báo cáo này.

