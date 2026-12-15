# Thêm slide tech stack ParrotGo

Thời điểm: 18/10/2026 09:26, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đọc mã nguồn repo và thêm một slide về công nghệ đang sử dụng vào đề cương `parrotgo_slide.md`.

## Hành vi trước và sau

Trước thay đổi, đề cương chưa có bảng tech stack và thiếu số slide 10. Sau thay đổi, slide 10 trình bày các nhóm công nghệ và vai trò, ngay trước slide kiến trúc; nội dung các slide còn lại được giữ nguyên.

## File/module đã thay đổi

- `parrotgo_slide.md`: thêm slide 10 về tech stack.
- `docs/changes/2026-10-18-0926-them-slide-tech-stack.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Đối chiếu requirements với graph LangGraph, FastAPI application, provider NLU, LiveKit worker, maps client, Chroma client, Redis transport và cấu hình deployment. Nhóm công nghệ theo vai trò để phù hợp một slide. Các provider LLM được ghi là lựa chọn theo cấu hình; Redis được ghi riêng là thành phần dashboard tùy chọn. Không suy đoán provider đang bật từ cấu hình bí mật của môi trường triển khai.

## Kiểm thử

- Kiểm tra bằng Python trong `.venv`: tiêu đề slide liên tục từ 1 đến 13, slide tech stack xuất hiện đúng một lần và `validate_report` không trả lỗi; 3 kiểm tra đạt, 0 lỗi.
- Rà nội dung slide mới với các module triển khai và dependency trong repo.
- Không chạy suite ứng dụng hoặc provider live vì chỉ bổ sung tài liệu Markdown, không thay đổi runtime.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay đổi mã nguồn, API, database, seed, cấu hình provider hoặc lệnh chạy. Bảo toàn các thay đổi có sẵn và file chưa được theo dõi của người dùng.

## Hạn chế còn lại và cách hoàn tác

Slide tóm tắt các công nghệ chính, không liệt kê toàn bộ thư viện hoặc xác nhận trạng thái dịch vụ production. Hoàn tác bằng cách xóa riêng khối slide 10 vừa thêm và báo cáo này.
