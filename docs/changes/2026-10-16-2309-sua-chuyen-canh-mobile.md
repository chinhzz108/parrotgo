# Sửa tọa độ chuyển cảnh trên điện thoại

Thời điểm: 16/10/2026 23:09, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng thấy xe ở giữa rồi nhảy xuống góc phải trước khi về vị trí đích trên điện thoại. Kiểm tra, sửa và phát hành trong luồng cập nhật website đang được yêu cầu.

## Hành vi trước và sau

Trước logo fixed nằm trong overlay grid, animation thay left/top/width/height lấy từ client rect và innerWidth/innerHeight. Sau overlay gắn trực tiếp dưới documentElement, xe absolute ở gốc 0,0 với kích thước cố định 112px; chỉ animate translate3d/scale. Vị trí nguồn/đích đổi sang tọa độ của cùng lớp overlay và điểm giữa lấy từ kích thước lớp thực tế. Không đọc rect của xe đang animate. Commit transform cuối trước cancel. Logo thật tạm ẩn trong chuyển cảnh để tránh hình đôi.

Trang đến cuộn tức thì về đầu trước khi dựng/đo hoạt ảnh, giữ hash hướng dẫn và cuộn tới mục sau khi xong. Tránh CSS scroll-behavior:smooth làm di chuyển đích lúc đo. CSS/JS version v3 làm mới cache cả hai trang.

## File/module đã thay đổi

- src/web/static/js/page-transition.js: gốc tọa độ chung, root overlay, transform, cuộn tức thì và ẩn/khôi phục logo thật.
- src/web/static/css/page-transition.css: bỏ grid/fixed lồng nhau, thêm absolute/transform và quy tắc ẩn logo thật.
- src/web/static/landing.html, index.html: cache version v3 cho hai asset.
- tests/test_page_transition.cjs: kiểm tra routing, geometry mobile và arrival.
- tests/test_public_ui.py: version script mới.
- docs/REPO_GUIDE.md, docs/VPS_AI20K_HANDOVER.md và reports/logo-transition-mobile-*.

## Quyết định kỹ thuật và lý do

Loại bỏ phối hợp nhiều hệ tọa độ và thay đổi layout mỗi frame, vốn có thể lệch khi mobile viewport và bố cục thay đổi. Đây là sửa cơ chế có rủi ro từ code, chưa khẳng định tái hiện được nguyên nhân chính xác trên thiết bị của người dùng. Không thêm framework hoặc thay vòng đời gọi. Chỉ phát hành asset và HTML trên image hiện tại; preflight đối chiếu hash năm file của release trước, HTML chỉ khác version asset. Landing CSS giữ nguyên.

## Kiểm thử

- node --check src/web/static/js/page-transition.js: đạt.
- node tests/test_page_transition.cjs: 7 routing checks và 4 geometry/arrival checks đạt. Mô phỏng 390x664, 390x844 và 844x390; innerWidth/innerHeight cố tình khác overlay, có offset 5/7px; kiểm tra frame bắt đầu/kết thúc, commit/cancel và không đo xe đang chạy. Arrival giữ hash, cuộn instant và thu về tọa độ logo. Đây là kiểm thử JS với DOM mô phỏng, không phải WebKit/iPhone thực.
- .venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/logo-transition/mobile-pytest --junitxml=reports/logo-transition-mobile-tests.xml: 4 passed, 1,82 giây. Trước import đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local; SQLite riêng trong .tmp/logo-transition.
- Script deploy py_compile đạt. Không chạy toàn suite vì chỉ frontend, không gọi provider live.
- Browser inventory qua cua trả apps/browsers rỗng; không có nghiệm thu hình ảnh hoặc tái hiện trên điện thoại thật. HTTP/hash không thay thế kiểm chứng độ mượt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, DB, auth, provider, controller thoại, domain hoặc allowlist Caddy cuối. Giữ reduced motion, mở tab mới và hai chiều link. Vẫn là điều hướng document khác domain. Worker giữ nguyên. Không commit/push. Overlay root tránh phụ thuộc layout body của call/landing.

## Hạn chế còn lại và cách hoàn tác

Cần người dùng kiểm tra lại trên chính điện thoại gặp lỗi; chưa có bằng chứng WebKit thật. Trình duyệt vẫn có thể khác viewport giữa hai document. Rollback riêng Web về parrotgo:single-divider-20261016-2305 sau maintenance/drain 0, đợi healthy rồi mở lại, không restore DB. Backup/release tương ứng transition-mobile-20261016-v3 dưới /home/nvuoc/parrotgo-backups/ và /home/nvuoc/parrotgo-transition-mobile-20261016-v3. Giữ các thay đổi có trước.

Phát hành hoàn tất: ready, Web healthy trên parrotgo:transition-mobile-20261016-v3, image ID sha256:37d843100641158179acb0dfa3022d8bc1d360ee8e97b18d8babd854e85a7e1d. Maintenance 503, admission 0 trước thay Web; đã mở lại sau health/hash. Hai HTML và CSS/JS HTTPS trả 200/hash khớp; hai asset trên call cũng khớp. Dashboard 200; call /dashboard 404, token chưa đăng nhập 401, xác nhận không còn maintenance. Worker và các dịch vụ khác không restart. Bằng chứng [deploy](../../reports/logo-transition-mobile-deploy-result.json), [Node](../../reports/logo-transition-mobile-node.txt), [pytest](../../reports/logo-transition-mobile-tests.xml). Chưa xác nhận trên điện thoại thật; đã thông báo giới hạn này.
