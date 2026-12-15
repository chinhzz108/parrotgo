# Thu gọn tổng quan cho tổng đài viên

Thời điểm: 17/10/2026 04:41, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng phản hồi khu vực Tổng quan hệ thống khó nhìn, nhiều thông tin; yêu cầu chọn những chỉ số tổng đài viên thường quan tâm và trình bày đẹp, dễ đọc hơn. Giới hạn thay đổi trong khu vực tổng quan, giữ nghiệp vụ hàng đợi, account và nghe trực tiếp.

## Hành vi trước và sau

Trước 18 thẻ chỉ số cùng bộ lọc ngày và timestamp đầy đủ hiện cùng lúc. Sau mặc định có bốn thẻ: Đang chờ hỗ trợ, Đang hỗ trợ, Cần gọi lại và Chờ lâu nhất. Số lớn, nhãn ngắn, mô tả ý nghĩa; waiting/callback có số dương được nhấn màu, trạng thái không có việc không tạo cảnh báo. Đang hỗ trợ chỉ tính operator, không gộp bot hoặc cuộc gọi đang kết nối.

Thời gian chờ chuyển từ số giây dài sang giây/phút/giờ; null vẫn hiển thị chưa có dữ liệu. Chỉ hiển thị giờ cập nhật HH:mm ngoài phần chi tiết. 14 chỉ số còn lại và bộ lọc ngày nằm trong Thống kê và bộ lọc mặc định đóng; dữ liệu chẩn đoán nằm trong disclosure riêng. Phần chi tiết nêu rõ khoảng thống kê áp dụng cho callback/lịch sử, còn hàng đợi/hỗ trợ/chờ lâu là hiện tại. Chọn ngày rồi bấm Làm mới; giữ logic truy vấn ngày theo UTC+7 và tự cập nhật hiện có.

Desktop bốn cột, từ 1050 px trở xuống hai cột; ở mobile giảm padding/font, giữ số đủ lớn và nhãn có thể xuống dòng. Không đổi phần quản lý cuộc gọi bên dưới.

## File/module đã thay đổi

- `src/web/static/dashboard.html`: cấu trúc tổng quan, nhóm ưu tiên/chi tiết, nút làm mới và cache version CSS/JS 20261017_operator_overview.
- `src/web/static/js/dashboard_admin.js`: phân nhóm render, nhấn màu theo việc chờ/gọi lại, định dạng thời gian chờ và timestamp gọn; giữ metricsVersion chống response cũ.
- `src/web/static/css/dashboard-refresh.css`: thẻ ưu tiên, nhấn màu, footer và responsive riêng trong metrics-overview.
- `tests/test_dashboard_admin.cjs`: kiểm tra bốn thẻ ưu tiên, giá trị/thời gian, nhấn màu, zero/null, giữ 14 chỉ số phụ và bộ lọc UTC+7.
- `docs/DASHBOARD.md`: cách đọc tổng quan mới; `reports/operator-overview-tests.xml`: bằng chứng Python.

## Quyết định kỹ thuật và lý do

Ưu tiên tín hiệu công việc cần xử lý thay vì đưa sức chứa kỹ thuật, lỗi provider hoặc latency ngang hàng hàng đợi. Giữ số liệu phụ trong phần mở rộng để không mất khả năng chẩn đoán. Không thay định nghĩa số liệu backend: callback vẫn theo khoảng ngày API trả, operator/waiting/current wait vẫn hiện tại. Dùng DOM textContent để giữ dữ liệu hiển thị an toàn, không thêm HTML từ response. Không thêm framework/dependency/ảnh hoặc hoạt ảnh.

## Kiểm thử

- `node tests/test_dashboard_admin.cjs`: 8 nhóm đạt, gồm ba nhóm mới cho priority overview, wait states và date filters; giữ kiểm tra metadata plain text, token nghe đến muộn, thu hồi grant, stale search và đổi cuộc gọi.
- `node tests/test_dashboard_refresh.cjs`: 8 kiểm tra đạt.
- `node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt.
- `node tests/test_dashboard_actions.cjs`: 5 nhóm đạt.
- `node --check src/web/static/js/dashboard_admin.js`: đạt.
- `.venv\Scripts\python.exe -m pytest tests/test_public_ui.py tests/test_dashboard_api.py -q -p no:cacheprovider --basetemp=.tmp/operator-overview/pytest --junitxml=reports/operator-overview-tests.xml`: **33 passed**, 0 lỗi, 8.81 giây. Đặt trước import LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false; PERSISTENT_DB_PATH và ADMISSION_DB_PATH trong `.tmp/operator-overview/`.
- `git diff --check`: đạt, chỉ cảnh báo LF/CRLF của workspace.

Không chạy toàn Python suite vì chỉ sửa HTML/CSS/JS trình bày, không đổi backend hoặc refactor Python. Không gọi provider live. Browser inventory qua cua trả apps/browsers rỗng; chưa nghiệm thu screenshot, responsive thực tế, contrast/zoom hoặc thao tác trên trình duyệt thật. Test cấu trúc/hành vi không thay nghiệm thu hình ảnh.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API/schema database, provider, seed, auth, worker hoặc admission. Các ID handler hiện có giữ nguyên; thêm metrics-extra-grid và metrics-period phục vụ hiển thị. Không đọc/sửa env hoặc dữ liệu khách. Bảo toàn thay đổi và file chưa theo dõi của tác vụ trước. Chưa commit/push/deploy; production vẫn early-hangup-20261017-0430.

## Hạn chế còn lại và cách hoàn tác

Chưa xem trực quan trong trình duyệt; cần kiểm tra desktop/mobile trước hoặc sau phát hành. Số cần gọi lại vẫn chịu khoảng thời gian đã chọn theo hợp đồng metrics hiện tại, mô tả ngay trên thẻ và chi tiết. Hoàn tác riêng diff năm file của tác vụ, không reset workspace hoặc tác động dữ liệu. Khi deploy, cập nhật đồng bộ dashboard HTML/CSS/JS và giữ query cache mới; không cần worker/schema migration. Giữ báo cáo và bằng chứng.
