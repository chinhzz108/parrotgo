# CI báo cáo và quản lý artifact

Thời điểm: 13/10/2026 15:32 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Bắt buộc báo cáo trên PR/push và bỏ theo dõi node_modules sinh ra, giữ file trên máy.

## Hành vi trước và sau

Trước chưa có gate báo cáo, Git theo dõi 8.094 file dependency. Sau có validator, workflow quyền đọc, mẫu PR/ignore và 0 entry node_modules còn trong index.

## File/module đã thay đổi

`scripts/check_change_reports.py`, `tests/test_change_reports.py`, `.github/workflows/change-reports.yml`, `.github/pull_request_template.md`, `.gitignore`; 8.094 entries dependency được bỏ khỏi index.

## Quyết định kỹ thuật và lý do

Dùng merge-base, NUL-safe paths và nguồn rename; báo cáo mới phải trạng thái A, mẫu không tính, artifact-only miễn. Initial push so với cây rỗng. git rm --cached chỉ đổi index; junction tới runtime cache không bị xóa hoặc thay đổi file đích.

## Kiểm thử

15 test repo Git tạm đạt: thiếu báo cáo code/docs, sửa/rename báo cáo cũ, nhiều commit, path khoảng trắng, placeholder/mục trống/ngày sai, artifact-only, delete/rename, merge-base và CLI -S không cần site-packages. Đã sửa encoding stdout/stderr Windows. Inventory: 8.094/8.094 file vẫn trên đĩa.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ dependency entries được staged removal; không tự commit/stage code/tài liệu. Không đổi dependency runtime hoặc branch protection GitHub.

## Hạn chế còn lại và cách hoàn tác

Workflow chưa chạy remote; maintainer cần đặt change-reports thành required check để chặn merge. Gate kiểm tra cấu trúc, không kiểm tra độ chính xác hoặc working tree. Hoàn tác untracking bằng khôi phục riêng path index từ HEAD, không reset toàn index hoặc viết lại lịch sử.
