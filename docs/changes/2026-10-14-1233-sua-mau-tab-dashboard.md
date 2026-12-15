# Sửa màu chữ tab được chọn trên dashboard

Thời điểm: 14/10/2026 12:33, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Sửa tab Chờ chỉ đọc rõ khi hover sau khi đồng bộ màu nút dashboard.

## Hành vi trước và sau

CSS cũ nav button.selected có specificity cao hơn quy tắc màu nút chung nên giữ chữ xanh trên nền xanh. Xóa quy tắc selected cũ và đặt color #fff rõ ràng tại quy tắc selected cuối. Mọi tab được chọn hiện có chữ trắng cả khi không hover.

## File/module đã thay đổi

`src/web/static/css/dashboard.css`: loại bỏ màu selected cũ và đặt màu chữ trắng cho selected hiện tại.

## Quyết định kỹ thuật và lý do

Sửa nguồn xung đột cascade thay vì dùng important hoặc thay logic chuyển tab. Giữ màu gradient và viền tab đang chọn.

## Kiểm thử

Rà soát trực tiếp CSS: chỉ còn một quy tắc nav button.selected, có color #fff; không còn color #13764f. Kiểm tra git diff --check. Không chạy pytest vì chỉ sửa CSS, không đổi hành vi/API. Chưa kiểm tra trực quan bằng browser vì không có trình duyệt kết nối trong phiên.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, DB, JavaScript, cấu hình hoặc lệnh chạy. Bảo toàn thay đổi có sẵn. Tải lại trang để nhận CSS mới; không commit/push.

## Hạn chế còn lại và cách hoàn tác

Chưa xác minh screenshot trực tiếp; nguyên nhân được xác định từ ảnh và specificity CSS. Hoàn tác hai dòng CSS của tác vụ này sẽ khôi phục lỗi màu chữ cũ.
