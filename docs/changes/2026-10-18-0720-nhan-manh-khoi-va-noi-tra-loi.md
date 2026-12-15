# Nhấn mạnh khối đang xử lý và nối thẳng tới lời bot

Thời điểm: 18/10/2026 07:20, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu tăng rõ tương phản khối đang xử lý so với khối đã qua, sắp xếp khối cuối sát bên trái và thêm mũi tên trực tiếp tới nơi bot hiện câu trả lời.

## Hành vi trước và sau

Trước: sáu khối chạy zíc-zắc từ trên trái tới dưới phải; độ sáng các khối gần nhau, trả kết quả chỉ bằng dải thông báo. Sau: luồng bắt đầu trên phải, đi trái → xuống → phải → xuống → trái; khối cuối ở dưới trái, sát hội thoại. Đường truyền và các hạt sáng cập nhật theo thứ tự mới.

Khối đang xử lý giữ opacity 1, nền trắng, viền xanh 2 px, quầng sáng và chữ đậm. Khối đã qua giảm opacity còn 0,32, khối chưa tới 0,55; chuyển trạng thái 300 ms. Khối cuối vẫn sáng khi trả kết quả đến hết cảnh. Khi trả kết quả, một đoạn mũi tên SVG nối từ mép trái khối cuối đến mép phải ô bot trả lời, có tín hiệu chạy 650 ms; lời bot xuất hiện theo thời điểm tín hiệu đến. Đường đi trong khe nối, không phủ chữ.

Trên mobile giữ luồng dọc và dải trả kết quả, không vẽ mũi tên bắc qua toàn sơ đồ. Reduced-motion hoặc không JavaScript vẫn giữ nội dung tĩnh đọc được; reduced-motion khôi phục độ sáng các khối.

## File/module đã thay đổi

- `src/web/static/landing.html`: vị trí sáu khối và mũi tên mới, SVG nối trả lời, thời điểm hiện lời bot, version asset `20261018_focusreturn_v7`.
- `src/web/static/js/motion.js`: tọa độ làn truyền mới, thời gian sáng khối cuối, đo mép node/ô trả lời để căn SVG; cập nhật khi resize hoặc kích thước figure đổi qua ResizeObserver.
- `src/web/static/css/landing.css`: tương phản trạng thái, SVG trả lời và bố cục hội thoại để ô trả lời ở gần khối cuối.
- `tests/test_public_ui.py`: kiểm tra thứ tự vị trí và đường nối trả lời; `docs/REPO_GUIDE.md` cập nhật mô tả; báo cáo mới này.

Giữ toàn bộ thay đổi có trước, file người dùng và bằng chứng các đợt trước.

## Quyết định kỹ thuật và lý do

Đảo chiều zíc-zắc thay vì thêm đường vòng để khối cuối ở sát hội thoại mà không tăng đường giao nhau. Đường trả lời là một đoạn thẳng nối hai mép thực tế, căn lại theo layout, không cố định tọa độ pixel toàn màn hình. Kích thước chỉ được đo khi chọn cảnh hoặc resize, không đo mỗi frame; tín hiệu vẫn dùng timeline chung. Mũi tên desktop không vẽ trên mobile vì ô trả lời nằm phía trên toàn bộ sơ đồ.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/focusreturn-tests --junitxml=reports/landing-focusreturn-public.xml`: **10 passed**, 0 lỗi; fixture mock/offline và SQLite riêng trước import.
- `node tests/test_landing_motion.cjs`: **12 tình huống đạt**, gồm các trạng thái node, tín hiệu trong làn, tự lặp và visibility/reduced-motion.
- `.venv/Scripts/python.exe .tmp/landing-scenes/focusreturn_check.py`: Chrome headless profile riêng, tại thời điểm trả lời có đúng một node active opacity 1, node trước opacity 0,32, node cuối bên trái và điểm cuối SVG trùng mép ô trả lời sai số dưới 1 px. Kiểm tra tự chạy tiếp, reduced-motion, không JavaScript và các khổ 1920×1080, 1536×864, 1366×768, 390×844, 320×740; không tràn ngang, node hoặc nhãn. Bridge hiện ở desktop, ẩn trên mobile.
- Bằng chứng [browser JSON](../../reports/landing-focusreturn-browser.json), [ảnh trả kết quả đang hoạt động](../../reports/landing-focusreturn-active.png), [mobile tĩnh](../../reports/landing-focusreturn-390-static.png). Đã xem ảnh desktop để kiểm tra mũi tên, tương phản và khoảng trống.
- `node --check src/web/static/js/motion.js`, `git diff --check`, `validate_report`: đạt.

Không chạy toàn bộ backend suite vì thay đổi frontend; không gọi provider live, kiểm tra thiết bị vật lý, screen reader thực hoặc Lighthouse.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay backend/API, database/schema/seed, provider, luồng gọi hoặc allowlist Caddy. Asset giữ đường dẫn cũ, đổi query version để tránh cache. Preview local mới: `http://127.0.0.1:8768/static/landing.html?preview=20261018-focusreturn-v7#tinh-nang`. Không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Các khối đã qua được làm mờ có chủ đích theo yêu cầu; reduced-motion và nội dung tĩnh vẫn hiển thị đầy đủ độ sáng. Mũi tên là đoạn thẳng có thể hơi chéo tùy chiều cao lời trả lời, điểm cuối luôn nằm ở mép ô và không chạy qua chữ. Hoàn tác riêng thứ tự/tọa độ node, độ sáng trạng thái và SVG bridge nếu cần trở về bố cục trước; giữ báo cáo và bằng chứng, không reset thay đổi khác.
