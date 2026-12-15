# Bổ sung sửa lỗi, kỹ thuật và khó khăn vào nhật ký tuần

Thời điểm: 2026-10-18 19:01 (giờ Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Bổ sung nội dung sửa lỗi, kỹ thuật và khó khăn mã nguồn vào nhật ký; người dùng cho phép tự phân bổ qua các tuần, không cần theo thời điểm thực tế.

## Hành vi trước và sau

Trước nhật ký chủ yếu mô tả nghiệp vụ và phân công. Sau mỗi tuần có bảng vấn đề và giải pháp kỹ thuật, kèm tình huống tiêu biểu hoặc khó khăn chính. Nội dung bao phủ thiết kế state, NLU, địa chỉ, SQLite, concurrency, STT, delivery, admission và vòng đời đơn.

## File/module đã thay đổi

- `outputs/nhat-ky-tuan-parrotgo.md`: bổ sung 5 bảng kỹ thuật, khó khăn và nguồn đối chiếu.
- `docs/changes/2026-10-18-1901-bo-sung-ky-thuat-nhat-ky-tuan.md`: báo cáo mới của lượt cập nhật.

## Quyết định kỹ thuật và lý do

Phân bổ từ nền tảng tới tích hợp, bất đồng bộ và hoàn thiện sản phẩm. Dựa vào kiến trúc, tài liệu Agent/ngắt lời/hội thoại, báo cáo HTTP 409, P1/P2 và tra cứu mã nguồn/test liên quan. Phân biệt vấn đề thiết kế với lỗi đã có báo cáo; giữ chú thích lịch trình hồi cứu. Không suy diễn số liệu hiệu năng hoặc kết quả test theo tuần.

## Kiểm thử

Chạy script kiểm tra bằng Python `.venv`: đủ 5 tuần, mỗi tuần có bảng kỹ thuật, tổng 5 bảng vấn đề/giải pháp; kiểm tra các liên kết tương đối đều tồn tại, UTF-8 không có ký tự thay thế và `validate_report` không có lỗi. Kết quả đạt. `git diff --check` đạt; kiểm tra riêng khoảng trắng hai file của tác vụ đạt, cho phép xuống dòng Markdown có chủ đích ở đầu artifact. Không chạy test ứng dụng/provider live vì chỉ cập nhật Markdown; các nhóm test được nhắc là nguồn đối chiếu, không phải kết quả chạy mới.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không sửa code, API, schema, XLSX, cấu hình hoặc dữ liệu. Giữ nguyên file có sẵn và báo cáo lịch sử; không commit/push.

## Hạn chế còn lại và cách hoàn tác

Tuần thể hiện cách sắp xếp nội dung, không chứng minh ngày hoàn thành hoặc tác giả commit. Nghiệm thu audio live và feedback chưa được xác nhận hoàn tất. Hoàn tác bằng cách bỏ các đoạn bổ sung kỹ thuật/nguồn trong nhật ký và xóa đúng báo cáo mới này; không xóa artifact gốc.
