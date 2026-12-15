# Đặt hội thoại và sơ đồ xử lý cạnh nhau trên laptop

Thời điểm: 18/10/2026 06:54, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng thấy bản hai tầng quá cao, không xem cùng lúc hội thoại và xử lý trên laptop. Chuyển hai phần sang chiều ngang và giữ khả năng đọc trên mobile.

## Hành vi trước và sau

Trước: phần giới thiệu nằm cạnh một khung minh hoạ xếp dọc, cao khoảng 1000 px. Sau: từ viewport 960 px, tiêu đề và mô tả nằm trên khung ngang; hội thoại bên trái, sơ đồ bên phải. Khung đầu khoảng 590 px ở laptop 1366×768, hai phần cùng nằm trong viewport khi cuộn tới cảnh. Mobile/tablet hẹp tiếp tục xếp dọc. Điều chỉnh hướng packet đầu vào và đường trả kết quả theo bố cục hiện tại.

Phát hiện trang tràn ngang ở 1366 px do vòng trang trí hero cũ; giới hạn phần trang trí trong vùng hero bằng overflow clip, không che tràn ngang toàn trang.

## File/module đã thay đổi

- `src/web/static/css/landing.css`: breakpoint 960 px, khung hai cột, tiêu đề phía trên, khoảng cách và chiều cao phù hợp laptop, giới hạn trang trí hero.
- `src/web/static/landing.html`, `src/web/static/js/motion.js`: đường trả kết quả theo chiều ngang, hướng packet theo breakpoint; đổi version asset sang `20261018_horizontal_v3`.
- `tests/test_public_ui.py`, `tests/test_landing_motion.cjs`: cập nhật version và DOM mock cho nhãn hướng trả kết quả.
- `docs/REPO_GUIDE.md`: ghi breakpoint và bố cục; báo cáo mới này. Các thay đổi triển khai trước và file của người dùng được bảo toàn.

## Quyết định kỹ thuật và lý do

Giữ nguyên nội dung và timeline 14–16 giây, chỉ thay bố cục theo kích thước màn hình. Không thu nhỏ toàn bộ sơ đồ để vừa laptop; dùng chiều rộng toàn cảnh để cả hai phần vẫn dễ đọc. Dưới 960 px giữ dọc để không ép chữ vào cột hẹp.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/horizontal-tests --junitxml=reports/landing-horizontal-public.xml`: **8 passed**, 0 lỗi; fixture mock/offline và DB riêng trước import.
- `node tests/test_landing_motion.cjs`: **12 tình huống đạt**, gồm chạy độc quyền, pause/replay, ra ngoài viewport, tab ẩn và reduced-motion.
- `.venv/Scripts/python.exe .tmp/landing-scenes/horizontal_check.py`: Chrome headless profile riêng; xác nhận hai vùng nằm cạnh nhau và cùng trong viewport 1366×768; chạy trọn 16 giây, pause/replay, reduced-motion, không JavaScript; kiểm tra layout 1366×768, 1440×900, 390×844 và 320×740. Kết quả [browser JSON](../../reports/landing-horizontal-browser.json), ảnh [laptop](../../reports/landing-horizontal-desktop-complete.png) và [mobile](../../reports/landing-horizontal-390-static.png).
- Đợt browser đầu phát hiện tràn ngang do `.demo-orbit.orbit-two` của hero; đã sửa và chạy lại. Không bỏ assertion.
- `git diff --check`, `node --check src/web/static/js/motion.js` và `validate_report`: đạt.

Chưa chạy toàn bộ backend suite vì thay đổi frontend; chưa đo Lighthouse, zoom 200% hoặc thiết bị vật lý. Không gọi provider live hoặc phát hành production.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi backend, HTTP API, database, dữ liệu seed, provider hoặc luồng gọi. Preview tại `http://127.0.0.1:8768/static/landing.html#tinh-nang`; asset vẫn cùng đường dẫn và Caddy allowlist. Không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Ở màn hẹp dưới 960 px, hai phần vẫn xếp dọc để giữ độ rõ. Màn có chiều cao thấp hơn khổ đã kiểm tra có thể cần cuộn thêm. Hoàn tác riêng CSS ngang, đường SVG/packet, version asset và đoạn tài liệu của đợt này; giữ bản hai tầng trước, báo cáo và bằng chứng. Không reset các thay đổi khác trong workspace.
