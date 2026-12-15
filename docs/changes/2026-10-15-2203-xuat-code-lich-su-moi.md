# Xuất code sang P-016 với lịch sử mới

Thời điểm: 15/10/2026 22:03, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đưa phiên bản code hiện tại lên repo private AI20K-Build-Phase-Cohort-4/P-016 với một commit gốc mới.

## Hành vi trước và sau

Nhánh parrotgo-import-20261015 đã chứa lịch sử cũ. Nhánh parrotgo-fresh-20261015 dùng snapshot từ 663038f và báo cáo này, không liên kết commit cha.

## File/module đã thay đổi

Chỉ thêm báo cáo docs/changes/2026-10-15-2203-xuat-code-lich-su-moi.md. Code ứng dụng giữ nguyên.

## Quyết định kỹ thuật và lý do

Dùng git commit-tree không truyền parent và index tạm trong .tmp để giữ nguyên branch, index và working tree hiện tại. Đẩy nhánh mới, giữ các nhánh đã có. Không đưa hai mục untracked có sẵn vào snapshot.

## Kiểm thử

Kiểm tra trạng thái Git, cây nguồn và nội dung báo cáo. Kiểm tra commit mới không có parent và diff với nguồn chỉ có báo cáo này trước push. Không chạy lại test ứng dụng vì không sửa code. Kết quả push được xác minh riêng khi bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, schema, seed, provider hoặc remote origin. Snapshot giữ các file đã được theo dõi trong phiên bản hiện tại.

## Hạn chế còn lại và cách hoàn tác

Các nhánh cũ trên P-016 vẫn giữ lịch sử cũ; nhánh mới chỉ có một commit. Muốn hoàn tác có thể xóa riêng nhánh mới sau khi được yêu cầu. File untracked vẫn chỉ ở máy local.
