# Chẩn đoán lỗi token và cải thiện giao diện Google khách

Thời điểm: 2026-10-14 16:13, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng báo lỗi cấp token LiveKit trên VPS và yêu cầu cải thiện đăng nhập Google, làm nổi bật nút lưu và đăng xuất. Xác định nguồn lỗi bằng bằng chứng HTTP; sửa giao diện và thông báo lỗi, giữ cơ chế auth/CSRF/admission.

## Hành vi trước và sau

Người dùng gửi console POST token 503, sau đó curl xác nhận HTTP/2 503, content-type text/plain, server Caddy, body “Bao tri, vui long thu lai sau.”. Nguyên nhân xác nhận là maintenance Caddy thủ công còn bật, chặn trước backend; chưa có bằng chứng sai credentials LiveKit. Agent không có SSH để bỏ rule trên VPS; đã hướng dẫn thao tác và ghi điểm tiếp tục trong hồ sơ VPS.

Trước đây frontend bỏ mất response không phải JSON rồi alert thông báo chung. Nay phân biệt HTTP status, fallback bảo trì cho 503, giữ detail JSON hợp lệ và hiện lỗi inline ở màn hình setup. Không hiển thị HTML/plaintext lỗi upstream hoặc chuyển provider mock để che lỗi.

Giao diện tài khoản có thẻ danh tính, tên/email tách dòng, nút Google rõ ràng, lưu hồ sơ xanh đậm, đăng xuất viền đỏ, thông báo lưu/đăng xuất riêng và loading/disabled states. Nút gọi disabled nhìn rõ, thêm responsive điện thoại và cache version mới cho CSS/JS. Không đưa dữ liệu cá nhân thật từ ảnh vào tài liệu/test.

## File/module đã thay đổi

- src/web/static/index.html: cấu trúc tài khoản, thông báo lỗi, labels/hints, cache version.
- src/web/static/css/style.css: kiểu tài khoản/nút/focus/disabled và responsive.
- src/web/static/js/customer_account.js: render account, save/loading/feedback, logout guard và xử lý response.
- src/web/static/js/app.js: lỗi token theo HTTP và thông báo inline khi khởi tạo cuộc gọi thất bại.
- tests/test_customer_account.cjs: chạy JS với DOM/fetch giả lập và kiểm tra lỗi token.
- .github/workflows/docker-publish.yml: thêm test JS tài khoản vào CI gate.
- docs/VPS_AI20K_HANDOVER.md: nguyên nhân 503 đã xác nhận, thao tác khắc phục và trạng thái chưa nghiệm thu.

## Quyết định kỹ thuật và lý do

Không thay backend/token SDK vì bằng chứng chỉ ra Caddy maintenance. Frontend hiển thị mã HTTP mà không dump token/cookie/response nội bộ. Dùng textContent cho thông tin tài khoản và lỗi. Giữ CSRF khi lưu/đăng xuất, cấm logout lúc gọi, chặn gọi trước completed profile. Cache version cập nhật để browser nhận CSS/JS mới. Giao diện không yêu cầu asset bitmap mới.

## Kiểm thử

`node tests/test_customer_account.cjs`: 7 nhóm đạt (503 plaintext, CSRF JSON detail, server error an toàn, guest, lưu profile và CSRF, logout khi gọi, logout hoàn tất). `node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt. `node --check` app.js/customer_account.js đạt.

Đặt trước import LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/customer-ui/bookings.sqlite3, ADMISSION_DB_PATH=.tmp/customer-ui/admission.sqlite3. `.venv/Scripts/python.exe -m pytest tests/test_production_features.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/customer-ui/targeted --junitxml=reports/customer-ui-targeted.xml`: **22 đạt, 0 lỗi**, 7,54 giây. Không chạy lại toàn suite vì không thay Python/runtime/provider/schema; kiểm tra Python hợp đồng/auth liên quan và test JS hành vi.

`git diff --check` đạt, chỉ cảnh báo CRLF. Kiểm tra validate_report, HTML ID/reference, YAML và liên kết local trước bàn giao. Chưa nghiệm thu ảnh/layout trực tiếp: computer-use inventory trả apps=[] và browsers=[]. Không dùng công nghệ UI khác thay cho cua khi không được yêu cầu. Không SSH hoặc sửa Caddy thật; curl evidence do người dùng cung cấp. Chưa chứng minh cuộc gọi sau bỏ maintenance kết nối được.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, database, provider, credentials, migration hoặc Compose. Chỉ frontend assets, test CI và tài liệu. Giao diện mới cần publish image/deploy để xuất hiện trên VPS. Bỏ rule maintenance thủ công là thao tác riêng tại /opt/parrotgo/Caddyfile sau kiểm tra healthy; không bỏ rule autodeploy nếu deployment đang blocked/migrating.

## Hạn chế còn lại và cách hoàn tác

Chưa có browser surface để QA trực tiếp; CSS/JS đã kiểm tra bằng code và hành vi giả lập. Production cần bỏ maintenance, validate/reload, thử token khi đăng nhập và nghiệm thu LiveKit. Khôi phục các hunk frontend/CI của tác vụ nếu cần; không rollback DB. Hồ sơ VPS giữ bằng chứng chẩn đoán. Không commit/push/deploy. Bảo toàn artifact chưa theo dõi có trước tác vụ.
