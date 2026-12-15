# Rút gọn slide tech stack

Thời điểm: 18/10/2026 09:30, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Tập trung slide tech stack vào các công nghệ chính, bỏ phần giao diện và triển khai theo yêu cầu người dùng.

## Hành vi trước và sau

Slide 10 trước đây liệt kê cả giao diện, thư viện backend, triển khai và Redis dashboard. Sau thay đổi, bảng còn năm nhóm chính: LangGraph, LLM, giọng nói, Vietmap, lưu trữ/RAG.

## File/module đã thay đổi

- `parrotgo_slide.md`: rút gọn bảng slide 10 và bỏ ghi chú Redis.
- `docs/changes/2026-10-18-0930-rut-gon-slide-tech-stack.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Giữ công nghệ trực tiếp phục vụ hội thoại, nhận dạng/tổng hợp tiếng nói, địa chỉ, dữ liệu booking và FAQ. Dòng lõi hội thoại chỉ giữ LangGraph (Python), tránh liệt kê thư viện phụ trợ trên slide.

## Kiểm thử

Kiểm tra bằng Python trong `.venv`: bảng còn năm dòng công nghệ, không còn giao diện/triển khai/Redis, số slide liên tục 1–13 và báo cáo hợp lệ: 4 kiểm tra đạt, 0 lỗi. Không chạy suite ứng dụng vì chỉ sửa nội dung Markdown.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay đổi mã nguồn, API, dữ liệu, cấu hình hoặc các slide khác. Giữ nguyên thay đổi có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Slide chỉ liệt kê công nghệ cốt lõi. Hoàn tác bằng cách phục hồi riêng bảng slide 10 từ nội dung trước tác vụ và xóa báo cáo này.
