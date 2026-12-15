# Làm gọn giao diện bắt đầu cuộc gọi

Thời điểm: 17/10/2026 03:28, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Triển khai kế hoạch đã chốt: hai ô tên/số, một nút bắt đầu, không có thao tác đăng nhập riêng hoặc vùng chọn cách trao đổi. Giữ bố cục đang gọi, tự nhận diện khách qua API hiện có, thêm chuyển cảnh và hỗ trợ nhập chữ khi micro lỗi. Chỉ thay đổi workspace, không commit/push/deploy.

## Hành vi trước và sau

Trước cần đăng nhập tên/số rồi chọn cách trao đổi và bấm gọi. Sau biểu mẫu điền sẵn khách quay lại, cho sửa trước khi gọi, kiểm tra tên và số nội địa đúng 10 chữ số bắt đầu bằng 0. Chuẩn hóa khoảng trắng, dấu chấm/gạch/ngoặc và +84 theo backend. Lỗi hiển thị cạnh ô, cập nhật khi sửa, focus ô lỗi đầu tiên; Enter gửi biểu mẫu. Khi xử lý, khóa nút và đặt hai ô chỉ đọc để tránh dữ liệu đổi giữa bước nhận diện và kết nối.

Một lần bấm gọi tự nhận diện nếu cần rồi cấp token LiveKit, micro mặc định bật. Không bỏ auth khi health lỗi. Lỗi cấp token/nhận diện giữ dữ liệu để thử lại; 401 token xóa thông tin phiên phía frontend để lần thử sau nhận diện lại. Kết nối lỗi local cũng trả lỗi rõ thay vì tự đổi pipeline Web Speech. Micro lỗi hiện nút chuyển sang nhập chữ trên phiên hiện có, phát input_mode typed và focus ô soạn thảo. Giữ guard tắt micro khi quyền được cấp sau khi đã kết thúc; thêm kiểm tra room sau kết nối/audio và tránh sự kiện disconnect room cũ kết thúc room mới.

Chuyển cảnh dùng bản sao trình bày inert, aria-hidden và bỏ ID, đo khung trước khi ẩn, dùng cùng tọa độ viewport; biểu mẫu mờ/thu 280 ms, màn hình gọi hiện 320 ms. Kết nối chạy song song, không chờ animation. Reduced motion bỏ hiệu ứng. Chuyển cảnh landing không sửa.

## File/module đã thay đổi

- `src/web/static/index.html`: biểu mẫu chung, hướng dẫn, lỗi từng ô, nút hỗ trợ micro, cache version.
- `src/web/static/js/customer_account.js`: kiểm tra cấu hình/phiên, điền sẵn, validate và pgPrepareCall; giữ luồng text/lifecycle.
- `src/web/static/js/app.js`: submit một lần, nhận diện trước kết nối, chuyển cảnh, lỗi kết nối và micro fallback.
- `src/web/static/css/ui-refresh.css`: biểu mẫu, lỗi, chữ phụ và overlay chuyển cảnh.
- `tests/test_customer_account.cjs`, `tests/test_call_start.cjs`, `tests/test_public_ui.py`: hành vi mới thay kỳ vọng đăng nhập/radio cũ và bổ sung kiểm thử submit/micro.
- `docs/REPO_GUIDE.md`, `docs/ARCHITECTURE.md`: cập nhật luồng bắt đầu; `reports/quick-call-tests.xml`: bằng chứng Python.

## Quyết định kỹ thuật và lý do

Giữ endpoint contact, cookie/CSRF, account ownership, admission và schema hiện có. `window.pgPrepareCall()` trả tên/số hợp lệ, null nếu biểu mẫu lỗi, ném lỗi nếu nhận diện thất bại; app chịu trách nhiệm khóa thao tác và khởi tạo gọi. Chỉ local được health xác nhận không production và auth disabled mới không gọi auth API. API vẫn kiểm tra quyền và dữ liệu phía server. Không thêm framework, dependency hoặc cấu hình provider.

## Kiểm thử

Thiết lập offline trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false; PERSISTENT_DB_PATH và ADMISSION_DB_PATH trong `.tmp/quick-call/`.

- `.venv\Scripts\python.exe -m pytest tests/test_public_ui.py tests/test_web_contract.py tests/test_production_features.py -q -p no:cacheprovider --basetemp=.tmp/quick-call/pytest --junitxml=reports/quick-call-tests.xml`: **27 passed**, 0 lỗi, 17.64 giây.
- `node tests/test_customer_account.cjs`: đạt nhóm HTTP 401/403/429/500/503, CSRF detail, tạo/tái dùng/đổi contact, tên trống, số thiếu/dư/ký tự/đầu số, +84, cập nhật lỗi, local, production guard, khách bị khóa, health network/timeout, giữ thông tin và text lifecycle.
- `node tests/test_call_start.cjs`: đạt submit lặp chỉ chuẩn bị/gọi một lần, lỗi chuẩn bị và biểu mẫu sai, micro thành công/từ chối/không có thiết bị, quyền trả muộn tắt micro sau kết thúc, nút nhập chữ mở composer và gửi input_mode trên room hiện có.
- `node tests/test_booking_result.cjs`: đạt kết quả đã commit giữ sau disconnect, dữ liệu chưa commit/thiếu ID không báo thành công.
- `node tests/test_page_transition.cjs`: 7 kiểm tra routing và 4 geometry/arrival đạt.
- `node tests/test_dashboard_customer.cjs`: 11 kiểm tra đạt.
- `node --check src/web/static/js/app.js`, `node --check src/web/static/js/customer_account.js`, `git diff --check`: đạt; Git có cảnh báo chuẩn hóa LF/CRLF theo cấu hình workspace.

Đợt đầu chạy test account cũ không đạt vì mock DOM chưa có addEventListener; cập nhật harness và kỳ vọng theo luồng mới, giữ kiểm tra HTTP/CSRF/production guard/text lifecycle còn áp dụng. Một lệnh Python sửa test ban đầu dừng do đọc mặc định cp1252; đã thay bằng patch Unicode, các lệnh kiểm thử cuối nêu trên đạt.

Không chạy toàn bộ Python suite vì thay đổi frontend, không refactor module Python. Không gọi provider live. Browser inventory qua cua trả apps/browsers rỗng; chưa có nghiệm thu trực quan 360/390 px/desktop, zoom 200%, bàn phím ảo, reduced motion thực tế, độ mượt hoặc micro/STT/TTS live. Test DOM/VM không thay thế kiểm tra trên trình duyệt thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay HTTP API, database/seed, provider, runtime, reducer, booking commit, admission hoặc lệnh chạy. Nhận diện contact vẫn có tài khoản nội bộ và bảo vệ cookie/CSRF; chỉ bỏ bước đăng nhập riêng trên UI. Không sửa landing/dashboard layout; dashboard callback mặc định micro qua optional lookup vẫn tương thích khi radio bị loại bỏ. Bảo toàn file chưa theo dõi có trước; không đọc/sửa .env hoặc dữ liệu khách hàng.

## Hạn chế còn lại và cách hoàn tác

Chưa triển khai hoặc xác nhận hình ảnh/cuộc gọi thật; cần nghiệm thu browser trước phát hành. Chỉ hoạt ảnh nội bộ có fallback khi Web Animations API không có; nhận diện vẫn phụ thuộc backend sẵn sàng. Hoàn tác riêng diff frontend/test/tài liệu của tác vụ, phát hành HTML/JS/CSS đồng bộ nếu triển khai về sau, không khôi phục DB hoặc reset workspace. Giữ báo cáo và bằng chứng.
