# Tối ưu giao diện gọi xe, dashboard và landing ParrotGo

Thời điểm: 2026-10-14 23:00, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Triển khai kế hoạch giao diện xanh–trắng, giảm mật độ thao tác, đưa hỗ trợ tổng đài xuống cuối vùng gọi, tổ chức dashboard danh sách/chi tiết và thêm landing giới thiệu bản trải nghiệm tại `/gioi-thieu`. Giữ trang gọi ở `/`, dashboard ở domain riêng và không triển khai production.

## Hành vi trước và sau

Trước: phần hỗ trợ được chèn trước thanh điều khiển; tài khoản và đăng xuất chiếm nhiều diện tích; lựa chọn nhập chữ là checkbox. Dashboard có danh sách phía trên chi tiết, bộ lọc và nút xuất dàn ngang, nhiều nút không áp dụng vẫn xuất hiện.

Sau: khung chuẩn bị dùng hai lựa chọn nói/nhập, tên và số liên hệ gọn, email và đăng xuất nằm trong phần tài khoản mở rộng. Màn hình gọi desktop chia trạng thái/điều khiển và hội thoại; mobile một cột với thanh điều khiển sticky. Panel hỗ trợ nằm sau thanh điều khiển trong DOM, CSS đặt phía trên thanh sticky trên mobile. Lời mời gọi lại vẫn hiện sau hangup. Ô nhập có thể thu gọn, trạng thái realtime tôn trọng lựa chọn; lịch sử chữ chỉ tự cuộn khi đang ở cuối.

Dashboard từ 1024px có danh sách khoảng một phần ba và chi tiết khoảng hai phần ba; mobile ẩn danh sách khi mở chi tiết. Bộ lọc ngày và xuất dữ liệu nằm trong phần mở rộng. Form chia nhóm khách/hành trình/xe; điểm dừng và ghi chú thu gọn. Thao tác cuộc gọi và sửa/hủy đặt xe hiển thị theo trạng thái. Thông báo lỗi đặt ngoài danh sách để vẫn thấy khi mobile mở chi tiết.

Landing có giới thiệu, ba bước, tính năng, FAQ và CTA về `/`, không có liên kết dashboard hay script khởi tạo cuộc gọi. Hình SVG là minh họa với dữ liệu giả, không phải ảnh chụp kiểm thử. Nêu rõ chưa tích hợp điều phối tài xế thực.

## File/module đã thay đổi

- `src/web/routes/pages.py`: thêm route trang giới thiệu, không đưa route trình bày này vào OpenAPI nghiệp vụ.
- `src/web/static/`: sửa hai HTML và bốn JS hiện có; thêm CSS refresh cho trang gọi/dashboard, HTML/CSS landing và SVG minh họa. Cache version frontend đổi sang `20261014_ui_v5`.
- `tests/test_public_ui.py`, các test DOM customer/account/events và `tests/test_dashboard_actions.cjs`: kiểm tra route, cấu trúc, vị trí panel, chế độ nhập và thao tác theo trạng thái.
- `docs/REPO_GUIDE.md`, `docs/ARCHITECTURE.md`: cập nhật điểm sửa giao diện và route mới. Không sửa báo cáo lịch sử.

## Quyết định kỹ thuật và lý do

Giữ HTML/CSS/JavaScript thuần và ID handler để bảo toàn luồng LiveKit, xác minh địa chỉ, nháp, idempotency và reconnect. Dùng CSS trình bày riêng theo sau CSS hiện có để giới hạn ảnh hưởng. Giữ logic phát sự kiện và reconcile DOM; chỉ điều chỉnh thứ bậc hiển thị, không dựng lại control theo heartbeat.

Ảnh minh họa landing dùng SVG chữ và hình cơ bản, không thêm ảnh stock, số liệu hoặc lời chứng thực. Không thêm framework hoặc dependency. Landing không dùng Google Fonts request; các trang dùng Inter nếu có và fallback Segoe UI/system cùng hỗ trợ tiếng Việt.

## Kiểm thử

- Môi trường trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/ui-refresh/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/ui-refresh/admission.sqlite3`. Dùng Python `.venv`.
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/ui-refresh/pytest-run --junitxml=reports/ui-refresh-20261014.xml`: 366 đạt, 0 lỗi, 52.94 giây. Hai cảnh báo deprecation từ google-genai và Chroma. Bao gồm provider SDK mock, voice, admission, dashboard, production features và RAG fixture riêng; không gọi provider live.
- Sau bổ sung kiểm tra thẻ HTML cân bằng: `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/ui-refresh/pytest-final --junitxml=reports/ui-refresh-public-20261014.xml`: 2 đạt, 0 lỗi.
- `node tests/test_dashboard_refresh.cjs`: 8 kiểm tra đạt. `node tests/test_dashboard_events.cjs`: các kiểm tra cũ và assertion desktop không cuộn đạt. `node tests/test_dashboard_customer.cjs`: 11 assertion đạt. `node tests/test_customer_account.cjs`: 10 nhóm cũ cùng assertion bổ sung chế độ nhập/thu gọn/kết thúc và số liên hệ đạt. `node tests/test_dashboard_actions.cjs`: 5 nhóm trạng thái đạt.
- `node --check` cho app.js, dashboard.js, dashboard_customer.js, customer_account.js: đạt. Rà diff, kiểm tra báo cáo và liên kết tài liệu trước bàn giao.
- Trong quá trình sửa, test DOM ban đầu thất bại do fixture còn dùng anchor cũ, email hiển thị ở vị trí cũ và không cung cấp matchMedia. Đã cập nhật fixture/expectation theo hành vi mới, giữ kiểm tra callback/focus/realtime cũ. Một lần ghi Python qua PowerShell làm mất dấu ở nội dung mới; đã thay bằng apply_patch và rà Unicode.

Chưa render/screenshot thật ở 360, 390, 768, 1024, 1440px: công cụ browser trả inventory rỗng; Windows Computer Use đã khởi tạo nhưng hai lần list_apps đều báo native pipe không tồn tại. Không có ảnh trước/sau để bàn giao, không coi kiểm tra DOM là nghiệm thu hình ảnh. Chưa thử bàn phím ảo, OAuth, quyền mic, STT/TTS live hoặc cuộc gọi thật. Bản HTML/CSS trước sửa được giữ cục bộ trong `.tmp/ui-refresh/` để hỗ trợ đối chiếu sau khi công cụ browser hoạt động.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Thêm duy nhất GET `/gioi-thieu`; API nghiệp vụ, OpenAPI cũ, DB schema, seed, provider và lệnh chạy giữ nguyên. Không đổi Caddy/domain, không restart dịch vụ. CSS cần phát hành cùng HTML/JS vì có ID anchor và bố cục mới. Không commit/push/deploy. Bảo toàn các thay đổi Caddy/tài liệu VPS và các file chưa theo dõi có trước tác vụ.

## Hạn chế còn lại và cách hoàn tác

Cần nghiệm thu hình ảnh/browser thực trên năm viewport, bàn phím ảo và luồng quyền micro trước release. Hình landing là minh họa, metadata chia sẻ dùng SVG; một số nền tảng có thể không tạo thumbnail từ SVG.

Hoàn tác riêng diff giao diện, route mới, test và tài liệu của tác vụ; bỏ các asset mới tương ứng, giữ các thay đổi có sẵn của người dùng và bằng chứng kiểm thử. Không cần migration hoặc phục hồi DB. Giữ báo cáo lịch sử này khi hoàn tác hành vi.
