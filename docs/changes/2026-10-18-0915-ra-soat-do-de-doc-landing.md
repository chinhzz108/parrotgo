# Rà soát độ dễ đọc landing page

Thời điểm: 18/10/2026 09:15, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-0915-ra-soat-do-de-doc-landing.md`.

## Yêu cầu và mục tiêu

Rà soát landing page quan trọng nhất của ParrotGo, ưu tiên chữ nhỏ trong năm phần mô phỏng quá trình và tìm các điểm khó nhìn khác trên trang.

## Hành vi trước và sau

Trước thay đổi, chữ mô tả trong node xử lý có cỡ 10–11 px desktop và 9–10 px mobile; số thứ tự/biên nhận trong sơ đồ có chỗ chỉ 7–8 px. Transcript hội thoại có cỡ 13 px, nhãn mô tả 8–9 px, còn mô tả tổng quan bốn bước là 14 px.

Sau thay đổi, nội dung node xử lý đạt 13 px desktop, 12 px mobile; tiêu đề node 14 px desktop/13 px mobile. Transcript lên 15 px, mô tả chuyến 14 px, nhãn trạng thái và nhãn tầng 11–13 px. Phần tổng quan, phiếu yêu cầu và mô tả các cảnh cũng được nâng cỡ và tăng tương phản. Sơ đồ được nới chiều cao trên desktop và mobile để giữ chỗ cho chữ lớn hơn.

## File/module đã thay đổi

- `src/web/static/css/landing.css`: bổ sung lớp tinh chỉnh typography cho năm cảnh, tổng quan bốn bước, phiếu yêu cầu và hỗ trợ; tăng tương phản các nhãn nội dung.
- `docs/changes/2026-10-18-0915-ra-soat-do-de-doc-landing.md`: báo cáo tác vụ.

## Quyết định kỹ thuật và lý do

Giữ nguyên HTML, luồng mô phỏng và thứ tự nội dung; dùng override CSS sau cùng để xử lý các breakpoint và quy tắc cỡ chữ đang lặp trong stylesheet. Tăng kích thước node và pipeline ở desktop/mobile để tránh ép chữ trở lại nhỏ hoặc chồng lấn trong khối.

## Kiểm thử

- Đã rà các quy tắc typography và breakpoint landing bằng `rg`/đọc stylesheet.
- Đã thử harness Chrome headless hiện có để xem bố cục 1440, 390 và 320 px. Harness cũ dừng vì tìm nút pause đã bị bỏ khỏi HTML trong thay đổi landing trước đó. Lần thử CDP thay thế không trả kết quả; Chrome remote debugging trên máy này không khởi tạo ổn định. Vì vậy chưa xác nhận bằng ảnh/layout browser sau thay đổi.
- Chưa chạy test tự động theo yêu cầu mặc định chỉ thêm hoặc chạy test khi người dùng yêu cầu kiểm thử.
- Cần kiểm tra trình duyệt thực tế/zoom để xác nhận cảm giác đọc cuối cùng trước khi phát hành.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ đổi CSS tĩnh. Không thay đổi API HTTP, HTML/DOM, JavaScript, database/schema/seed, cấu hình provider hoặc lệnh chạy. Không dùng dữ liệu riêng hay provider live.

## Hạn chế còn lại và cách hoàn tác

Chưa có xác nhận hiển thị bằng trình duyệt sau thay đổi do harness/Chrome CDP không hoạt động trong phiên này. Nếu node bị dày ở một viewport cụ thể, có thể điều chỉnh lại các override ở cuối `landing.css`; hoàn tác tác vụ bằng cách bỏ đúng block `Landing readability pass` và báo cáo này.
