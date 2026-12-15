# PR-08A — Safe Main Integration

Thời điểm: 2026-10-16 UTC+7.

## Yêu cầu và mục tiêu

Thử tích hợp feature ParrotGo với `origin/main` trong sandbox riêng, bảo toàn
thay đổi chưa commit và không sửa repo gốc.

## Hành vi trước và sau

Không có thay đổi runtime trong repo gốc. Sandbox đã nhận PR-07E patch và merge
được khởi tạo, nhưng dừng ở sáu conflict semantic để tránh tích hợp không an toàn.

## File/module đã thay đổi

Chỉ sandbox có commit tạm cho bốn file PR-07E và các báo cáo PR-08A. Repo gốc
không bị checkout, merge, rebase hoặc ghi file.

## Quyết định kỹ thuật và lý do

Không chọn toàn bộ ours/theirs. Các conflict SQLite/persistence/address/Vietmap
đồng thời chứa safety invariant của feature và behavior nationwide của main; cần
review thủ công theo kế hoạch trong `integration-plan.md`.

## Kiểm thử

Merge simulation: 6 conflict. Full/targeted pytest và Node tests chưa chạy vì
chưa có merged tree hợp lệ. Baseline feature trước integration: 857 passed.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Main có thay đổi booking/address/voice/config và thêm dữ liệu CSV nhạy cảm tiềm
tàng. Không đọc production DB, không migration, không provider live.

## Hạn chế còn lại và cách hoàn tác

Sandbox conflict chưa commit có thể bỏ riêng. Backup của tracked diff và untracked
files được lưu ngoài repo trước khi dựng sandbox.

**GO/NO-GO:** NO-GO cho integration commit, push và Pull Request.
