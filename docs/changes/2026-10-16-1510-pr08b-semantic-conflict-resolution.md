# PR-08B — Semantic Conflict Resolution & Integration Regression

Thời điểm: 2026-10-16 UTC+7.

## Yêu cầu và mục tiêu

Giải sáu semantic conflicts trong sandbox PR-08A và chạy regression mà không sửa
repo gốc hoặc remote.

## Hành vi trước và sau

Preflight đạt và backup đã được sao lưu ngoài repo. Main vẫn ở `37dc65a`.
Sandbox không thể hoàn tất semantic resolution an toàn trong phạm vi hiện tại:
six conflicts chồng lên booking transaction, SQLite fencing và address/Vietmap
safety. Không chọn toàn bộ ours/theirs và không tạo merge commit.

## File/module đã thay đổi

Chưa chỉnh source conflict. Thêm các báo cáo PR-08B trong sandbox để ghi evidence,
remaining risks và kế hoạch tiếp tục.

## Kiểm thử

Không chạy regression vì tree chưa hợp lệ. Không được báo cáo `857 passed` của
feature-only như integration result. Không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đọc/migrate production DB; không đổi code hoặc cấu hình.

## Hạn chế còn lại và cách hoàn tác

Backup tại
`~/parrotgo-backups/pr08b-20261016`; sandbox conflict có thể bỏ riêng mà không
ảnh hưởng repo gốc.

## Quyết định kỹ thuật và lý do

**NO-GO / BLOCKED** cho integration commit, push và Pull Request. Cần quyết định
semantic của reviewer trước khi tiếp tục giải conflict.
