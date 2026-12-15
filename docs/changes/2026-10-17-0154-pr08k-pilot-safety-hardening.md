# PR-08K — Pilot Safety Hardening (stopover tests, staging example)

Thời điểm: 17/10/2026 01:54 (Việt Nam, UTC+7). Tên file: `2026-10-17-0154-pr08k-pilot-safety-hardening.md`.

## Yêu cầu và mục tiêu

Xử lý các rủi ro PR-08J trong sandbox: chuyển probe stopover thành regression test Hà Nội-only (Task A), phân tích defense-in-depth readiness ở persistence (Task B), phân tích booking thủ công trên dashboard (Task C), tạo mẫu cấu hình staging pilot (Task D). Không đổi production code khi chưa chứng minh tương thích.

## Hành vi trước và sau

Không đổi hành vi runtime. Trước: không có test riêng cho stopover trong pilot và không có mẫu staging. Sau: có 10 test mới khóa hành vi đã có (stopover ngoài Hà Nội, thiếu tỉnh, không có hoặc có bản ghi `unverified` đều không book; stopover Hà Nội verified vẫn book) và mẫu `deploy/staging.env.example` fail closed khi thiếu biến scope.

## File/module đã thay đổi

- `tests/test_pr08k_pilot_stopovers.py`: 5 test stopover với cấu hình đúng `Hà Nội` và trip thật sự ready.
- `tests/test_pr08k_staging_config.py`: 5 test cho mẫu staging (pilot Hà Nội, không chứa secret, thiếu từng biến scope thì không khởi động).
- `deploy/staging.env.example`: mẫu cấu hình staging, không có key, mật khẩu hoặc dữ liệu khách hàng.
- `docs/DEPLOYMENT_VPS.md`: thêm liên kết mẫu staging và lưu ý `CUSTOMER_ORIGIN` bị ghim trong compose production.

## Quyết định kỹ thuật và lý do

- Task A: base trip được dựng ready thật (`check_is_ready_to_book` đúng), nên mỗi ca chỉ cô lập stopover. Mutation check trong worktree tạm: bỏ stopover khỏi `check_is_ready_to_book`, `addresses_verified` và `addresses_serviceable` thì 4/4 ca an toàn fail, ca đối chứng vẫn đạt.
- Task B: thử thêm `check_is_ready_to_book` vào `persistence_node` trong worktree tạm thì full suite còn 1063 passed, 3 failed (`test_pilot_books_inside_scope`, `test_nationwide_default_books_a_southern_address`, `test_hanoi_pilot_route_matrix[HN-HN]`). Cả ba dựng tay candidate `booking_pending` chưa ready (precision `unknown`, giờ đón không hợp lệ). Áp dụng thay đổi này đòi hỏi sửa fixture của test có sẵn, việc chưa được duyệt, nên không sửa production code.
- Task C: chỉ phân tích và đề xuất policy, chưa triển khai.
- Task D: staging chạy `APP_ENV=production` để mọi kiểm tra production áp dụng; origin dùng tên miền `.invalid` vì repo không có thông tin staging thật.

## Kiểm thử

- Python 3.12.12 (macOS): targeted 8 file 132 passed; full `pytest -q -p no:cacheprovider` 1076 passed.
- Python 3.11.17 (Docker `python:3.11-slim@sha256:e88e9763…`, arm64, `--network none`, 142 pin, repo trên filesystem trong container): targeted 132 passed; full 1076 passed ×2.
- Lần chạy 3.11 trên bind mount macOS lỗi do môi trường (khóa SQLite đa tiến trình, thiếu model ONNX khi offline, thiếu biến `USER`); đã chạy lại trên filesystem trong container có cache model và `USER`, không đổi test.
- Node: không chạy vì không đổi JavaScript.
- `check_secrets.py`, `git diff --check`, `validate_report`: xem báo cáo bàn giao PR-08K.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu seed, workflow, baseline hay production code. Chỉ thêm file mẫu cấu hình mới; `docker-compose.production.yml` và `deploy/production.env.example` giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

R1 (readiness ở persistence) và R2 (policy dashboard) chờ quyết định của chủ dự án. Staging còn cần override `CUSTOMER_ORIGIN` và E2E audio trên trình duyệt thật. Hoàn tác bằng cách xóa hai file test, `deploy/staging.env.example`, đoạn thêm trong `docs/DEPLOYMENT_VPS.md` và báo cáo này.
