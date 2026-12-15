# Phát hành bản sửa hội thoại qua Git

Thời điểm: 15/10/2026 15:28 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu đưa bản sửa lên Git sau khi hotfix đã chạy trên VPS. Lưu source, test, tài liệu và bằng chứng vào main để quy trình CI/GHCR/autodeploy tiếp tục từ source chính thức, tránh release sau bỏ mất bản sửa.

## Hành vi trước và sau

Trước tác vụ, source sửa hội thoại chưa commit; VPS dùng image hotfix riêng. Gom đúng thay đổi của hai lượt phân tích/sửa cùng báo cáo và bằng chứng để commit/push main. Không thay logic nghiệp vụ thêm trong lượt phát hành này. Nội dung sửa và triển khai thực tế ở [báo cáo bản sửa](2026-10-15-1525-sua-hoi-thoai-va-trien-khai-vps.md).

## File/module đã thay đổi

Báo cáo phát hành mới này; đóng gói các thay đổi đã kiểm tra trong src/services, LiveKit/Web, test hồi quy, tài liệu và reports/bot-audit-20261015, reports/bot-fixes-20261015. Không đưa outputs/review-cache-template-20261012 hoặc file tạm vào commit.

## Quyết định kỹ thuật và lý do

Đối chiếu origin/main trước phát hành: HEAD và origin/main cùng 976bf1c, ahead/behind 0/0; không cần merge/rebase hoặc force push. Dùng commit thông thường trên main hiện tại. Không sửa báo cáo lịch sử để thay báo cáo mới. Không đổi branch protection hoặc workflow.

## Kiểm thử

Giữ kết quả source đã kiểm tra ở lượt trước: toàn suite 464 đạt, 0 lỗi; 5 test frontend đạt; SDK/image Linux preflight và 127 hash source đạt. Không chạy lại suite vì lượt này không thay code. Chạy git diff --check, validate_report, kiểm tra liên kết và kiểm tra phạm vi staged trước commit. Sau commit dùng scripts/check_change_reports.py --base 976bf1c kiểm tra diff đã commit. Kết quả CI/build/GHCR của commit phát hành phải đọc từ workflow thực, không suy từ test local.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thêm thay đổi API/schema/provider/dữ liệu trong lượt này. Push main sẽ kích hoạt workflow test/build/publish; VPS chỉ chuyển sang digest upstream mới sau khi CI/build/promotion đạt. Hotfix vẫn chạy trong lúc chờ; không restart hay thay image trực tiếp thêm ở lượt này.

## Hạn chế còn lại và cách hoàn tác

Chất lượng micro/loa thật và các cờ catalog/alias/map parallel vẫn theo giới hạn trong báo cáo bản sửa. Push thành công không đồng nghĩa CI hoặc autodeploy đã hoàn tất. Nếu cần hoàn tác source, dùng commit revert có báo cáo mới, không force push main; rollback runtime phải maintenance/drain và giữ DB như runbook.
