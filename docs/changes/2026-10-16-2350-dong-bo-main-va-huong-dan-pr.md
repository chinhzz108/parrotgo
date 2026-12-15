# Đồng bộ code hiện tại lên main và hướng dẫn PR

Thời điểm: 16/10/2026 23:50, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu push code hiện có lên main và viết hướng dẫn cho cộng tác viên tạo nhánh, mở PR mới để tích hợp với main. Bảo toàn thay đổi có sẵn; không đưa artifact thử nghiệm, dữ liệu runtime hoặc thông tin bí mật vào commit.

## Hành vi trước và sau

Workspace main có một commit local sửa lặp lời chào và các thay đổi chưa commit về Garden, tài khoản contact ổn định, admission theo tài khoản, quản trị/nghe trực tiếp, migration v5, chuyển cảnh và favicon. Đợt này đóng gói code/test/tài liệu hiện có để push theo yêu cầu. Hướng dẫn mới mô tả tạo nhánh từ origin/main, chọn commit tính năng, xử lý conflict, chuẩn hóa báo cáo, kiểm thử và review PR. CI bổ sung test/cú pháp JavaScript quản trị, motion và chuyển cảnh theo các file hiện tại.

## File/module đã thay đổi

Code sẵn có thuộc src/services/customer_auth.py, admission.py, dashboard_admin.py, request_metadata.py, dashboard_voice.py, dashboard_transport.py; src/db/dashboard_migrations.py, dashboard_store.py; CLI, Web runtime/router và LiveKit; HTML/CSS/JS cùng favicon. Cấu hình gồm .env.example, Compose, Caddy, deploy/autodeploy.py. Test và tài liệu đi kèm được giữ theo các báo cáo trước ngày 16/10/2026. Đợt đóng gói thêm docs/PR_MERGE_GUIDE.md, liên kết từ docs/REPO_GUIDE.md và kiểm thử chuyển cảnh trong .github/workflows/docker-publish.yml. Không stage outputs/ hoặc reports/ chưa được theo dõi.

## Quyết định kỹ thuật và lý do

Giữ nguyên tính năng người dùng đã làm, không reset hoặc viết đè thay đổi workspace. Fetch origin trước khi tích hợp; tại thời điểm kiểm tra main local đi trước origin/main một commit, không đi sau. Không force-push hoặc thay branch protection. Chọn commit tính năng sang nhánh mới từ main giúp review diff rõ ràng, tránh phục hồi phiên bản auth/UI/CI cũ. Validator báo cáo đọc commit nên kiểm tra lại sau commit trước push. Quét giá trị credential dài hơn 12 ký tự từ .env theo nhóm KEY/TOKEN/SECRET/PASSWORD trên các file code/test/tài liệu/cấu hình dự kiến đưa lên: không có trùng khớp; kiểm tra này không phải bộ dò bí mật toàn diện.

## Kiểm thử

Dùng .venv/Scripts/python.exe, Python local 3.14; CI dùng Python 3.11 trên Ubuntu. Trước import đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, ADDRESSBRIDGE_MODE=off, STT_ALIAS_ENABLED=false, NLU_ENGINE=legacy, OUTING_ENABLED=false, APP_ENV=local, DASHBOARD_ENABLED=false, CUSTOMER_AUTH_ENABLED=false; hai DB riêng dưới .tmp/main-push.

- Lần chạy đầu pytest lỗi setup vì thư mục cha basetemp chưa được tạo. Đã tạo .tmp/main-push và chạy lại, không sửa assertion hoặc skip test.
- `-m pytest -q -p no:cacheprovider --basetemp=.tmp/main-push/pytest-retry --junitxml=reports/main-push-pytest-retry.xml`: 737 passed, 0 lỗi, 2 cảnh báo deprecation, 93.77 giây.
- Chạy tất cả 8 file tests/test_*.cjs bằng node: exit 0; node --check cho mọi file src/web/static/js/*.js: 0 lỗi.
- `-X utf8 -m src.testing.robustness run --profile smoke --run-id smoke --output reports/main-push-robustness`: 86 PASS, 10 BLOCKED, 4 FAIL. Compare baseline.smoke.v1.json với run smoke, có --gate-safety: regressions rỗng, safety_failures rỗng, missing 10 ca; exit 1 vì missing. Không thay baseline hoặc làm giả artifact. Workflow hiện có continue-on-error cho bước này.
- validate_report trực tiếp cho các báo cáo sẵn có trong thay đổi: 0 lỗi. git diff --check: đạt. Kiểm tra commit bằng check_change_reports.py --base origin/main được thực hiện trước push; trạng thái push/CI cuối được báo trong bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Đây là push cả tính năng hiện tại, có thay đổi auth khách và migration v5 như docs/DASHBOARD.md và DEPLOYMENT_VPS.md mô tả; không xem là refactor thuần. Google operator giữ nguyên, Google khách và sửa hồ sơ trả 410. Admission dùng SQLite chung, yêu cầu nâng cấp tường minh cho DB cũ. Push có thể kích hoạt workflow build/publish; không trực tiếp chạy migration/deploy VPS trong tác vụ này, không sửa .env hoặc key. Artifact và bằng chứng local được giữ nguyên. Hướng dẫn mới không bảo đảm PR bất kỳ xanh nếu tính năng còn lỗi.

## Hạn chế còn lại và cách hoàn tác

Chưa có kết quả GitHub Actions của commit mới tại thời điểm lập báo cáo; chưa nghiệm thu provider/audio/thiết bị thật. Robustness còn 10 ca thiếu và 4 FAIL đã được phép tiếp tục theo workflow hiện tại, cần đánh giá riêng; không tuyên bố robustness đạt. Nếu cần hoàn tác sau push, tạo revert commit có báo cáo mới, không reset/force-push main. Rollback production phải theo runbook với backup hai DB và phiên bản schema tương thích; revert code không tự hoàn tác migration.
