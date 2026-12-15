# Chỉnh bố cục dashboard và sửa sự kiện realtime

Thời điểm: 14/10/2026 12:18, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng phản ánh dashboard demo offline thiếu cân đối và chỉn chu qua ảnh giao diện. Chỉnh giao diện dashboard dùng chung demo/live và sửa lỗi JavaScript xuất hiện trong ảnh.

## Hành vi trước và sau

Thanh lọc trước dùng flex stretch nên nút và ô tìm kiếm cao bằng nhãn ngày. Danh sách trước gom thông tin vào một dòng, thiếu tiêu đề và phân cấp. Giao diện mới có tiêu đề không gian làm việc, khung hàng đợi, bộ lọc cùng chiều cao 40px, bảng danh sách theo khách/trạng thái/thời gian, badge trạng thái, empty state và breakpoint mobile. Phần chi tiết giữ transcript/form hai cột trên desktop và một cột trên mobile. Quy tắc hidden được giữ rõ ràng.

Hàm guard trước bỏ tham số sự kiện, khiến callback SSE đọc e.data khi e undefined. Hàm mới truyền tiếp toàn bộ tham số cho callback; handler không tham số và xử lý exception vẫn hoạt động.

## File/module đã thay đổi

- `src/web/static/dashboard.html`: tiêu đề, nhãn tìm kiếm, khung hàng đợi và tiêu đề cột.
- `src/web/static/css/dashboard.css`: bố cục, typography, màu sắc, khoảng cách, input/button, danh sách, form, focus và responsive.
- `src/web/static/js/dashboard.js`: render hàng bằng textContent theo cột, empty state và chuyển tiếp tham số guard.
- `tests/test_dashboard_events.cjs`: regression kiểm tra event forwarding, error handling và callback không tham số.

## Quyết định kỹ thuật và lý do

Giữ HTML/CSS/JavaScript hiện có, không thêm framework hoặc font tải mạng. Render dữ liệu bằng textContent để tránh chèn HTML từ dữ liệu khách. Không sửa API hoặc vòng đời booking. CSS dùng align-items:flex-end cho thanh lọc và grid cho hàng danh sách. Giữ tất cả ID để tương thích handler hiện có.

## Kiểm thử

Đặt môi trường trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/dashboard-ui-20261014/booking.sqlite3, ADMISSION_DB_PATH=.tmp/dashboard-ui-20261014/admission.sqlite3.

Lệnh `.\.venv\Scripts\python.exe -m pytest tests/test_dashboard_api.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/dashboard-ui-20261014/pytest-final --junitxml=reports/dashboard-ui-20261014/targeted-final.xml`: 30 đạt, 0 lỗi, 13,17 giây. [JUnit](../../reports/dashboard-ui-20261014/targeted-final.xml).

Lệnh `node tests/test_dashboard_events.cjs`: 3 kiểm tra đạt. `node --check src/web/static/js/dashboard.js` đạt. Kiểm tra whitespace bằng git diff --check đạt cho thay đổi được theo dõi; các file dashboard vốn chưa được theo dõi được kiểm tra trực tiếp.

Lần chạy pytest đầu thiếu thư mục cha basetemp: 5 đạt, 25 lỗi setup FileNotFoundError. Đã tạo thư mục cha riêng và chạy lại thành công, không thay/skip assertion. Không chạy toàn suite vì phạm vi thay đổi frontend và một wrapper sự kiện. Không gọi provider live. Inventory computer-use trả apps/browsers rỗng nên chưa kiểm tra screenshot/click desktop/mobile trực tiếp; responsive hiện được kiểm tra theo code, chưa nghiệm thu trực quan.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Đường dẫn dashboard, lệnh demo, API, schema, seed và provider không đổi. Dashboard demo và live cùng dùng giao diện mới. Chỉ cần tải lại trang để nhận static assets; không cần migration. Bảo toàn toàn bộ thay đổi có sẵn và artifact cũ. Không commit/push hoặc deploy.

## Hạn chế còn lại và cách hoàn tác

Cần xác minh trực quan ở browser desktop/mobile khi có browser kết nối. Chưa kiểm tra audio/OAuth live. Hoàn tác riêng các phần chỉnh HTML/CSS/render danh sách và guard của tác vụ này; giữ các file dashboard có sẵn, không xóa vì chúng vốn chưa được Git theo dõi. Khi hoàn tác guard, lỗi SSE trước đây sẽ quay lại nên nên giữ sửa lỗi này.
