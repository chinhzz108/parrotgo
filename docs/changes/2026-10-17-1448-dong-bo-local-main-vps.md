# Đồng bộ code local với main và chuẩn bị phát hành VPS

Thời điểm: 17/10/2026 14:48, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu hợp nhất code local với main đã nhận code cộng tác viên, đưa phần hợp nhất lên GitHub, build image, triển khai VPS và bật lại autodeploy sau khi kiểm tra tương thích.

## Hành vi trước và sau

Local bắt đầu tại da21a1462, có 20 file sửa cùng test và báo cáo mới chưa commit; origin/main tại e0ee4363c đi trước 19 commit. Web VPS dùng operator-overview-20261017-0445, worker dùng early-hangup-20261017-0430, timer disabled/inactive. Nhánh integration/local-vps-sync-20261017 lưu các thay đổi ứng dụng rồi merge origin/main bằng Git, không có conflict. Phần bắt đầu gọi một bước, hủy sớm, chuyển cảnh và tổng quan dashboard được giữ cùng các cải tiến SQLite, handoff, địa chỉ và NLU mới trên main.

## File/module đã thay đổi

Tích hợp src/livekit_agent.py, services/dashboard_voice.py, web/routes/livekit.py, HTML/CSS/JavaScript call và dashboard cùng test và tài liệu liên quan. Workflow docker-publish.yml bổ sung test_call_start.cjs. eval/address/exploratory_review.py ghi JSONL bằng LF; .gitattributes cố định LF cho hai dataset locked nhằm giữ checksum trên Windows. Các artifact có sẵn trong reports/ và outputs/ được giữ tại local, không thêm hàng loạt vào commit.

## Quyết định kỹ thuật và lý do

Commit bảo toàn phần local trước khi merge, không reset hoặc bỏ code của hai bên. Production mới yêu cầu SERVICE_AREA_MODE rõ ràng; cấu hình host cần nationwide để giữ phạm vi toàn quốc đang phục vụ, không tự chuyển sang pilot. Poller host và deploy/autodeploy.py có cùng SHA-256 b6f58c91eb5ac6b221c156a02e5457c26ff9eb099c2ffc119a63cd0665beef51. Chỉ bật timer sau khi image chứa phần hợp nhất đã được quảng bá deploy-main và triển khai thành công theo quy trình drain, backup hai DB, migration tường minh, health và kiểm tra revision. Không đổi provider hoặc engine.

## Kiểm thử

- Tất cả file tests/test_*.cjs bằng node: đạt; node --check với app.js, dashboard_admin.js, customer_account.js: đạt.
- python scripts/check_secrets.py .: 0 finding; python scripts/check_change_reports.py --base origin/main: đạt trước bổ sung báo cáo này; git diff --check đạt.
- Python local là 3.14.7 trên Windows. Lượt đầu dùng basetemp có thư mục cha chưa tạo: 835 đạt, 35 lỗi assertion, 250 setup error; không dùng kết quả này để đánh giá release. Đã tạo thư mục cha và chạy lại toàn suite.
- Lượt toàn suite với thư mục hợp lệ: 1086 đạt, 34 fail, 2 warning, 225.23 giây; bằng chứng reports/sync-20261017-pytest-final.xml và log cùng tên. Các lỗi gồm 32 ca wrapper Bash dùng môi trường Unix trong khi Windows bash trỏ WSL không khả dụng, một checksum CRLF và một timing 25 ms trong test playback. Không xóa hoặc skip assertion. Sau sửa LF, tests/test_exploratory_eval.py: 17 đạt; chạy lại tests/test_exploratory_eval.py và tests/test_voice_controller.py: 53 đạt trong 14.72 giây, reports/sync-20261017-recheck.xml. CI Linux Python 3.11 là gate bắt buộc trước merge/phát hành.
- Robustness smoke: 100 ca, 88 PASS, 10 BLOCKED cancel_pending, 2 FAIL đã nằm trong nền; compare: 0 regression, 0 safety failure, 2 improved, 10 missing giống main. Exit compare 1 do missing; không sửa baseline hoặc giả kết quả đạt. Bằng chứng reports/sync-20261017-robustness/smoke.
- Chưa thực hiện cuộc gọi/audio bằng thiết bị thật trong phần tích hợp mã nguồn; kết quả triển khai phải được ghi bằng báo cáo bàn giao riêng sau khi kiểm tra runtime.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Giữ reducer, version guard, admission SQLite chung và booking sau commit. API hủy reservation bổ sung released để frontend chờ worker trả lease, giữ status cũ. Không thêm schema, seed hoặc cấu hình provider trong phần tích hợp local. Các thay đổi schema có sẵn trên main dùng CLI migration hiện hữu; không startup migration. Secret, database và transcript runtime không được đưa vào commit hoặc log kiểm tra. Cấu hình riêng VPS phải backup và đối chiếu trước cập nhật.

## Hạn chế còn lại và cách hoàn tác

Test wrapper Bash cần Linux/macOS; không suy từ kết quả Windows rằng CI Linux đã đạt. Giữ nhánh và commit bảo toàn 4c8e03730. Trước triển khai lỗi có thể revert PR bằng commit mới; sau triển khai cần maintenance/drain và kiểm tra tương thích DB trước đổi image. Không restore backup DB cũ đè dữ liệu mới. Timer vẫn phải giữ tắt nếu CI, promotion hoặc triển khai chưa thành công.
