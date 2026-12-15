# Dòng sáng dẫn đường cho minh hoạ landing

Thời điểm: 18/10/2026 07:15, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng chốt hướng thiết kế cân bằng độ rõ và thẩm mỹ: dòng sáng trong làn nối riêng, khối nhận phản ứng nhẹ, nhịp xử lý và kết quả bên trong; chữ đứng yên, không khôi phục nút hoặc thẻ nổi gây chồng lấn.

## Hành vi trước và sau

Trước: sơ đồ node/arrow đơn giản, chỉ đổi nền và nét đứt. Sau: các node có biểu tượng chức năng SVG riêng, cổng nhận/gửi, ánh viền lúc nhận, ba chấm xử lý và kết quả xuất hiện bằng dịch nhẹ 4 px/đổi opacity. Kết quả và token giữ trong khối; không bay qua nội dung.

Trong 650 ms cuối mỗi bước, tín hiệu gồm đầu sáng và hai hạt theo sau chạy mượt qua khe nối với easing smoothstep; đích sáng khi nhận. Node đã hoàn tất giữ dấu nhận, node đang hoạt động nổi bật; các khối còn lại vẫn đọc được. Nhánh giữ ngữ cảnh có nền tím dịu, các token trong khối đối chiếu/LLM có nhấn thị giác. Các cảnh giữ đặc trưng nội dung và thay đổi thông tin hội thoại đã có. Dải trả kết quả đổi trạng thái nhẹ, không dùng đường vòng phủ hội thoại.

Giữ hai phần cạnh nhau từ 960 px, xếp dọc mobile, tự chạy/lặp, dừng ngoài viewport/tab ẩn, không nút. Reduced-motion và không JavaScript giữ sơ đồ tĩnh đầy đủ.

## File/module đã thay đổi

- `src/web/static/landing.html`: icon SVG theo chức năng, cổng và ba hạt tín hiệu trong từng đoạn nối, nhịp xử lý node; version asset `20261018_lightflow_v6`.
- `src/web/static/js/motion.js`: tính tín hiệu trên làn cố định, easing 650 ms, trạng thái nhận/kết quả/nhịp xử lý trên timeline chung.
- `src/web/static/css/landing.css`: bề mặt, icon, viền nhận, trạng thái xử lý/hoàn tất, ánh tín hiệu, khoảng chừa nội dung và reduced-motion.
- `tests/test_landing_motion.cjs`, `tests/test_public_ui.py`: cập nhật DOM và version; kiểm tra giới hạn vị trí tín hiệu trong làn cùng các hợp đồng trước.
- `docs/REPO_GUIDE.md`: ghi điểm sửa và thời lượng chuyển tiếp; báo cáo mới này. Bảo toàn các thay đổi/file có trước và toàn bộ bằng chứng lịch sử.

## Quyết định kỹ thuật và lý do

Tín hiệu chạy giữa mép các khối thay vì qua tâm, không có nhãn chữ di chuyển. Mỗi đoạn có tọa độ cố định tương ứng đường SVG; vị trí hạt và các hiệu ứng node tính từ cùng elapsed time, không thêm animation timer riêng. Tăng khoảng chừa node vừa đủ để icon, nội dung và nhãn không chồng lên nhau. SVG nội tuyến, không thêm dependency hoặc asset ngoài.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/lightflow-tests --junitxml=reports/landing-lightflow-public.xml`: **9 passed**, 0 lỗi. Fixture offline/mock, tắt RAG và DB riêng trước import; không gọi provider live.
- `node tests/test_landing_motion.cjs`: **12 tình huống đạt**, giữ kiểm tra threshold, độc quyền, transcript, nhận/chuyển dữ liệu, viewport/tab ẩn, tự lặp và reduced-motion; thêm assertion hạt nằm trong khe nối.
- `.venv/Scripts/python.exe .tmp/landing-scenes/lightflow_check.py`: Chrome headless profile riêng; kiểm tra không có button/packet cũ, một node active, tín hiệu không giao vùng chữ, kết quả và hoạt động tự lặp, reduced-motion, không JavaScript. Layout 1920×1080, 1536×864, 1366×768, 390×844, 320×740 đều không tràn ngang, không tràn node, nhãn nhận không giao nội dung.
- Bằng chứng [browser JSON](../../reports/landing-lightflow-browser.json), [ảnh desktop đang truyền](../../reports/landing-lightflow-active.png), [ảnh mobile](../../reports/landing-lightflow-390-static.png). Đã xem ảnh để rà icon, làn tín hiệu, bố cục và khoảng cách.
- `node --check src/web/static/js/motion.js`, `git diff --check`, `validate_report`: đạt.

Không chạy toàn bộ backend suite vì không thay backend, không kiểm tra provider live, thiết bị vật lý, screen reader thực hoặc Lighthouse.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API/backend, database/schema/seed, provider, luồng gọi, Caddy hoặc đường dẫn asset. Chỉ đổi query version CSS/JS. Preview local tiếp tục no-store/no-cache tại `http://127.0.0.1:8768/static/landing.html?preview=20261018-lightflow-v6#tinh-nang`. Không commit/push/deploy; không dùng dữ liệu khách hoặc .env.

## Hạn chế còn lại và cách hoàn tác

Sơ đồ chức năng đã giản lược, thời lượng không phản ánh tốc độ provider thật. Các hiệu ứng ánh sáng nhẹ có thể khác đôi chút giữa màn hình; chưa đo GPU hoặc fps trên thiết bị yếu. Hoàn tác riêng icon/cổng/hạt, CSS và cách render tín hiệu của đợt này nếu cần quay về sơ đồ node/arrow trước; giữ báo cáo và bằng chứng, không reset các thay đổi khác.
