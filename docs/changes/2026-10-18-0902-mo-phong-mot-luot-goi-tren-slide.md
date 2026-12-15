# Mô phỏng một lượt gọi trong slide ParrotGo

Thời điểm: 2026-10-18 09:02 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0902-mo-phong-mot-luot-goi-tren-slide.md`.

## Yêu cầu và mục tiêu

Sửa phần 4 của `parrotgo_slide.md` để slide thể hiện trực quan một lượt gọi đặt xe từ lúc khách nêu yêu cầu đến khi xác nhận và nhận kết quả.

## Hành vi trước và sau

Trước thay đổi, phần 4 chỉ liệt kê các bước chung của demo. Sau thay đổi, phần này có hội thoại mẫu theo hai vai, trạng thái các thông tin chuyến đi và kết quả đặt xe, kèm ghi chú rằng đây là mô phỏng web chứ không phải cuộc gọi điện thoại thật.

## File/module đã thay đổi

- `parrotgo_slide.md`: thay nội dung Slide 4 bằng mô phỏng hội thoại đặt xe và trạng thái chuyến đi.
- `docs/changes/2026-10-18-0902-mo-phong-mot-luot-goi-tren-slide.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Dùng ví dụ khách đặt xe 7 chỗ cho 5 người, có lượt xác nhận điểm đón và lượt xác nhận toàn chuyến trước kết quả. Mã đặt xe dùng dạng minh họa `PG-…`; slide nêu kết quả chỉ xuất hiện sau khi xác nhận và lưu thành công, phù hợp nguyên tắc commit booking.

## Kiểm thử

- Đọc lại phần 4 và kiểm tra cấu trúc Markdown, các vai hội thoại, trạng thái và giới hạn demo.
- Không chạy test tự động vì đây là thay đổi nội dung tài liệu; người dùng không yêu cầu kiểm thử.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thay đổi tài liệu Markdown. Không thay đổi mã nguồn, API, schema, dữ liệu, cấu hình hoặc lệnh chạy.

## Hạn chế còn lại và cách hoàn tác

Đoạn hội thoại là nội dung mô phỏng để trình bày, không phải transcript của một cuộc gọi đã chạy. Có thể hoàn tác bằng cách khôi phục phần Slide 4 trước đó và xóa báo cáo này.
