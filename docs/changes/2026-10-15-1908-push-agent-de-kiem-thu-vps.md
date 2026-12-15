# Push AI Agent để kiểm thử trực tiếp trên VPS

Thời điểm: 15/10/2026 19:08, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu bỏ bước nghiệm thu trước phát hành để push code cho VPS deploy và kiểm thử trực tiếp trên web. Cho phép commit/push các thay đổi AI Agent của tác vụ; không thay branch protection hoặc cấu hình provider.

## Hành vi trước và sau

Không dùng nghiệm thu audio live làm điều kiện chặn push lần này. Giữ nguyên CI offline, kiểm tra định dạng nhạc chờ trong image, maintenance/drain, backup rồi migration v4 và kiểm tra health. Đổi cache version app.js để trình duyệt tải giao thức delivery mới. Không diễn giải chưa đo thành nghiệm thu đạt.

## File/module đã thay đổi

Đóng gói các thay đổi Agent đã báo cáo ở năm đợt: hội thoại/STT, delivery/audio, checkpoint v4, phục hồi và công cụ nghiệm thu. Lần chuẩn bị push bổ sung cache version ở src/web/static/index.html, cập nhật docs/AGENT_RESILIENCE.md và mock DOM trong tests/test_customer_account.cjs.

## Quyết định kỹ thuật và lý do

Main local và main remote đều bắt đầu tại 9685ee208f1947bca9bcec9af8acb18599a52018 khi kiểm tra. Workflow push main chạy test rồi build GHCR và promote deploy-main; poller VPS hiện có chạy backup/migration bằng CLI từ image mới, không hardcode schema v3. Nhạc chờ đã có trong Git và check-audio đạt. Không bỏ kiểm tra nhạc chờ vì đây là kiểm tra file vận hành, không phải nghiệm thu hội thoại live.

## Kiểm thử

Mốc toàn suite Agent: 499 passed, 2 deprecation warnings, log local reports/agent-implementation-20261015/final-suite.txt; nhóm hồi quy cuối 76 passed. Bốn nhóm Node CI đạt lần lượt 7, 8, 11 và 10 nhóm. Lần chạy đầu test_customer_account.cjs lỗi do DOM mock thiếu querySelectorAll; bổ sung mock selection/remove và assertion dọn lựa chọn cuộc gọi cũ, giữ các assertion xác thực hiện có. Node syntax app.js, compileall, validate năm báo cáo triển khai và git diff --check đều đạt. Không chạy provider/live audio hoặc tiêu ngân sách nghiệm thu. Kết quả CI Linux/build/rollout phải đọc sau push, không suy ra từ test local.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Push main kích hoạt workflow và có thể kích hoạt VPS poller nếu timer đang hoạt động. Migration v4 được thực hiện bởi quy trình deploy có backup/drain; chưa chạy trực tiếp trên DB vận hành trong bước chuẩn bị này. Giữ endpoint, provider, secret và deployment config hiện có. Không đưa .env, DB, transcript khách, artifact cũ hoặc log kiểm thử thô vào commit; bằng chứng tóm tắt không chứa dữ liệu khách được lưu riêng. Các artifact chưa theo dõi của người dùng được giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

Không có kết quả nghiệm thu audio live, không khẳng định giảm median/p95 hay xử lý được mọi giọng nền. Luồng resume khi operator tiếp quản/sửa booking còn cần kiểm thử tích hợp. Tình trạng timer VPS là thông tin lịch sử, cần kiểm tra runtime trước khi kết luận deploy thành công. Nếu cần rollback sau migration, dùng image tương thích schema v4; không phục hồi backup cũ đè booking mới. Không force push hoặc reset thay đổi người dùng.
