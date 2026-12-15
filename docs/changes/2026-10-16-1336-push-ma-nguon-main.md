# Đóng gói mã nguồn để push main

Thời điểm: 16/10/2026 13:36, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đưa mã nguồn hiện tại lên nhánh main của https://github.com/nvuoc/parrotgo theo yêu cầu người dùng, bao gồm các module mới và tài nguyên AddressBridge cần để build image.

## Hành vi trước và sau

Trước: local ở 663038f, nhiều thay đổi và module chưa được theo dõi; origin/main có thêm commit a013779 cài hook AI log. Đóng gói các thay đổi nguồn hiện có, giữ commit remote và dữ liệu local ngoài phạm vi commit. Hợp nhất xung đột cuối .env.example bằng cách giữ cả HOST/PORT và nhóm cấu hình AI log trống; không đổi .env vận hành. Không trực tiếp triển khai VPS trong tác vụ này.

## File/module đã thay đổi

Tập bàn giao gồm src, tests, scripts, deploy, workflow, pyproject.toml, .env.example và tài liệu/báo cáo liên quan. Có catalog AddressBridge, corpus/baseline kiểm thử, module model_v2, sửa chốt booking/địa chỉ/toàn quốc. Chọn thêm bằng chứng nhẹ và 15 trace/cassette tổng hợp cần cho script chạy lại; không gom toàn bộ thư mục reports/outputs.

## Quyết định kỹ thuật và lý do

Stage theo danh sách cụ thể, không dùng git add toàn workspace. Loại .env, khóa, .ai-log, dữ liệu khách parrotgo_data_user, cache và file tạm. Quét nội dung file thường và trace nén trong tập bàn giao bằng giá trị credential local, không in giá trị khóa; 231 file trước khi thêm báo cáo này, khoảng 5 MB, không có credential hit. Tích hợp origin/main thay vì force push hoặc ghi đè commit mới. Hàng đợi AI log không tồn tại tại thời điểm kiểm tra; không tạo log hội thoại để gửi đi.

## Kiểm thử

Kiểm tra git status, remote/branch, diff --check, cấu trúc đóng gói Docker và checksum catalog. Không chạy lại suite ứng dụng vì đây là tác vụ đóng gói/push, không sửa logic; kết quả kiểm thử bản nguồn đã ghi tại [báo cáo triển khai](2026-10-16-1229-sua-chot-booking-dia-chi-toan-quoc.md): 718 test offline đạt, 15/15 ca live và 15/15 exact replay đạt. Hai assertion nền khi ép AddressBridge bật trong test legacy và phần audio tại loa thật chưa đạt nghiệm thu vẫn được giữ nguyên trong báo cáo đó. Kiểm tra báo cáo commit bằng scripts/check_change_reports.py; trạng thái push được đối chiếu remote khi bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API/schema/provider hoặc .env vận hành trong tác vụ push. .env.example vẫn chỉ là cấu hình mẫu. GitHub Actions có thể chạy test/build/publish khi main cập nhật; việc push không chứng minh image đã triển khai hoặc VPS đã nhận bản mới. Không thay branch protection hay timer deploy trên VPS.

## Hạn chế còn lại và cách hoàn tác

Giữ các artifact lớn, dữ liệu riêng và bằng chứng trung gian ngoài tập chọn ở local. Không tự xóa chúng. Nếu cần hoàn tác sau push, dùng commit revert được review, không reset/force push lịch sử main và không khôi phục DB cũ đè booking mới. Cần theo dõi CI sau push để xác định trạng thái build/publish thực tế.
