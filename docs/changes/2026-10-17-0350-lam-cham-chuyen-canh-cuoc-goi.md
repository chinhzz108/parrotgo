# Làm chậm chuyển cảnh cuộc gọi

Thời điểm: 17/10/2026 03:50, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng đã thấy chuyển cảnh từ chuẩn bị sang đang gọi ổn, yêu cầu chuyển động chậm hơn một chút cho cảm giác mượt hơn.

## Hành vi trước và sau

Biểu mẫu mờ/thu từ 280 lên 420 ms với ease-in-out; màn hình đang gọi hiện từ 320 lên 480 ms với cubic-bezier(.22,.61,.36,1), giảm tốc nhẹ cuối chuyển động. Giữ quãng dịch chuyển và mức thu cũ. Kết nối tiếp tục chạy song song, không chờ animation. Reduced motion giữ nguyên.

## File/module đã thay đổi

`src/web/static/js/app.js`: chỉ thời lượng và easing của hai animation nội bộ. `src/web/static/index.html`: query version app.js sang 20261017_smooth_call, bảo toàn định dạng/nội dung có sẵn của người dùng. Báo cáo mới này ghi thời lượng hiện hành thay số liệu của lần triển khai trước.

## Quyết định kỹ thuật và lý do

Tăng khoảng 1,5 lần thời lượng, giữ bố cục và logic cuộc gọi hiện có. Easing chỉ tác động hình ảnh, không thêm timeout hay trì hoãn yêu cầu cấp token/room. Không chỉnh chuyển cảnh giữa landing và trang gọi.

## Kiểm thử

`node --check src/web/static/js/app.js`: đạt. `node tests/test_call_start.cjs`: đạt các nhóm single submit, lỗi, quyền micro và chuyển sang nhập chữ. `node tests/test_booking_result.cjs`: đạt kiểm tra kết quả commit và disconnect. `git diff --check`: đạt, có cảnh báo LF/CRLF của các file có sẵn.

Không chạy lại Python suite vì chỉ đổi tham số animation và query asset. Chưa nghiệm thu độ mượt bằng browser/thiết bị thật; không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, DB, provider, admission, worker, auth hoặc logic kết nối. Chưa deploy bản thời lượng mới, production vẫn dùng compact-notes-20261017-0345.

## Hạn chế còn lại và cách hoàn tác

Độ mượt cần kiểm tra trên thiết bị thực. Hoàn tác riêng hai tham số animation/easing và version app.js của tác vụ, không ghi đè định dạng HTML và thay đổi có trước của người dùng. Không commit/push hoặc thay production trong lượt này.
