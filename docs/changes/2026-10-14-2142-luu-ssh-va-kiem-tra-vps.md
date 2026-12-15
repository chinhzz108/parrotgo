# Lưu hướng dẫn SSH và kiểm tra truy cập VPS ai20k

Thời điểm: 14/10/2026 21:42, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Lưu lệnh SSH người dùng cung cấp vào hướng dẫn deploy và thử thực thi lệnh trên VPS. Phạm vi gồm tài liệu và kiểm tra SSH chỉ đọc.

## Hành vi trước và sau

Trước đây agent chỉ có bằng chứng ảnh terminal, chưa truy cập trực tiếp. Sau tác vụ, hướng dẫn có lệnh SSH từ Windows và agent đã xác nhận truy cập tài khoản/host đúng bằng lệnh chỉ đọc.

## File/module đã thay đổi

- `docs/DEPLOYMENT_VPS.md`: lệnh kết nối, kiểm tra và yêu cầu quyền/host key.
- `docs/VPS_AI20K_HANDOVER.md`: cập nhật nguồn bằng chứng SSH trực tiếp, giữ phân biệt lịch sử triển khai.
- Báo cáo mới này ghi kết quả và giới hạn kiểm tra.

## Quyết định kỹ thuật và lý do

Dùng khóa tại đường dẫn người dùng chỉ định, không đọc/in hoặc sao chép nội dung khóa. Giữ `StrictHostKeyChecking=yes`, `BatchMode=yes` và timeout 15 giây cho phép kiểm tra không tương tác. Không thay đổi dịch vụ để chứng minh quyền thực thi lệnh.

## Kiểm thử

Lệnh: `ssh -i "C:\Users\vanuo\.ssh\ai20k_key.pem" -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=yes nvuoc@4.193.178.251 "whoami; hostname; pwd; uptime; free -h"`.

Lượt chạy sandbox thất bại vì bị chặn đọc khóa/kết nối. Chạy lại với quyền nâng ngoài sandbox thành công, exit code 0: user `nvuoc`, host `ai20k`, cwd `/home/nvuoc`, uptime 11 ngày, RAM 3,8 GiB và khả dụng khoảng 2,2 GiB, swap 0 B. Kiểm tra cấu trúc báo cáo bằng `validate_report` và `git diff --check` khi bàn giao. Không chạy suite ứng dụng vì chỉ thay đổi tài liệu; không kiểm tra health, Docker hoặc sudo.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, seed, provider hoặc runtime VPS. Chỉ lưu lệnh kết nối theo yêu cầu trực tiếp; không lưu nội dung private key, mật khẩu, transcript hoặc dữ liệu khách hàng. Bảo toàn file chưa theo dõi có trước; không commit/push.

## Hạn chế còn lại và cách hoàn tác

SSH thành công chứng minh thực thi lệnh dưới user `nvuoc`, chưa chứng minh quyền sudo hoặc sức khỏe ứng dụng. Kết quả tài nguyên là snapshot thời điểm kiểm tra. Hoàn tác các phần bổ sung trong hai tài liệu và xóa riêng báo cáo này nếu cần; không có thay đổi runtime cần hoàn tác.
