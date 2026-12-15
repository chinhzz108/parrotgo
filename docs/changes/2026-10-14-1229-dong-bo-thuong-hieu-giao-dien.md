# Đồng bộ thương hiệu và tinh gọn màn hình gọi

Thời điểm: 14/10/2026 12:29, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Tinh gọn giao diện gọi còn tên và số điện thoại; bỏ chữ Taxi và dòng phụ thương hiệu theo cách hiểu đã thông báo. Dashboard dùng chung logo và màu nút gọi, ba nút góc phải chuyển thành biểu tượng.

## Hành vi trước và sau

Màn hình gọi bỏ select giao thức, chữ Taxi và dòng Tổng Đài Đặt Xe Trực Tiếp dưới thương hiệu. Giữ tiêu đề cuộc gọi và hướng dẫn nhập số. Gọi dùng LiveKit mặc định, cơ chế fallback hiện có giữ nguyên. Bỏ tên giao thức khỏi dòng thông tin người gọi.

Hai trang tham chiếu cùng logo SVG chiếc xe, có khung xanh nhạt. Nút dashboard dùng gradient #16a34a đến #15803d, hover #15803d đến #166534 giống nút gọi. Hàng cuộc gọi vẫn là hàng dữ liệu. Các nút tạm nghỉ, chuông và đăng xuất dùng SVG; tooltip, aria-label và aria-pressed cập nhật theo trạng thái. Icon tạm nghỉ chuyển thành tiếp tục khi nghỉ; icon chuông có gạch chéo khi tắt. Handler giữ SVG thay vì ghi đè bằng textContent.

## File/module đã thay đổi

- `src/web/static/index.html`: thương hiệu, logo dùng chung và form hai trường.
- `src/web/static/images/parrotgo-logo.svg`: asset dùng chung trích từ logo vector hiện có.
- `src/web/static/js/app.js`: bỏ tham chiếu select, dùng LiveKit mặc định và bỏ tên giao thức khỏi subtitle.
- `src/web/static/dashboard.html`: logo và ba icon button.
- `src/web/static/css/dashboard.css`: màu gradient, khung logo và trạng thái icon.
- `src/web/static/js/dashboard.js`: cập nhật tooltip/aria/trạng thái, bảo toàn SVG.

## Quyết định kỹ thuật và lý do

Tái sử dụng logo vector hiện có dưới dạng asset chung để hai trang đồng nhất, không dùng ImageGen. Không thêm dependency. Nút icon có tên truy cập và title để vẫn hiểu được chức năng. Chỉ tinh gọn lựa chọn giao thức trên giao diện, giữ logic dự phòng hiện có.

## Kiểm thử

`node --check src/web/static/js/app.js` và `node --check src/web/static/js/dashboard.js`: đạt. `node tests/test_dashboard_events.cjs`: 3 kiểm tra đạt.

Đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false và hai DB riêng trong .tmp/brand-ui-20261014 trước import. Chạy `.\.venv\Scripts\python.exe -m pytest tests/test_dashboard_api.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/brand-ui-20261014/pytest --junitxml=reports/brand-ui-20261014/targeted.xml`: 30 đạt, 0 lỗi, 7,78 giây. [JUnit](../../reports/brand-ui-20261014/targeted.xml).

Rà soát markup, tham chiếu select đã bỏ, đường dẫn asset và diff. Chưa chạy toàn suite vì sửa UI; không gọi provider thật. Chưa xác minh layout/click bằng browser do inventory kết nối hiện rỗng, cũng chưa kiểm tra âm thanh live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API, DB, seed, cấu hình provider và lệnh chạy giữ nguyên. Tải lại trang để nhận giao diện mới. Bảo toàn các thay đổi có sẵn trong index/app.js và các file dashboard chưa theo dõi. Không commit/push hoặc deploy.

## Hạn chế còn lại và cách hoàn tác

Cần xác minh trực quan desktop/mobile ở browser khi kết nối được. Việc bỏ chữ Taxi và dòng phụ thương hiệu là cách hiểu đã nêu trong commentary. Hoàn tác riêng các thay đổi form/brand/icon/gradient và tham chiếu select của tác vụ này; giữ các hunk dashboard và voice có sẵn. Asset logo chỉ xóa khi hai trang đã trở lại logo cũ.
