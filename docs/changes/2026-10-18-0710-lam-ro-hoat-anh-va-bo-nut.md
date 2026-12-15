# Làm rõ luồng chuyển tiếp và bỏ nút điều khiển minh hoạ

Thời điểm: 18/10/2026 07:10, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu bỏ Tạm dừng/Xem lại và đơn giản hoá hoạt ảnh: khối nhận thông tin sáng lên, sau đó mũi tên chuyển tiếp sang khối kế tiếp; tránh thẻ chữ di chuyển đè nội dung như ảnh phản hồi.

## Hành vi trước và sau

Trước có packet chữ chạy qua tâm node, đường trả kết quả vòng qua phần hội thoại và hai nút dưới mỗi cảnh. Sau đã xoá các thành phần này khỏi HTML và bỏ code điều khiển tương ứng.

Mỗi bước chỉ có một khối đang xử lý sáng nền/viền. Nhãn “Đã nhận thông tin” cố định ở chân khối, chừa khoảng cách với nội dung. Trong phần cuối bước, mũi tên ở khoảng trống giữa hai khối sáng và chạy nét đứt theo hướng gửi; khối tiếp theo sáng khi nhận. Chữ và các token luôn đứng yên. Kết quả trả về được báo bằng dải nhỏ cố định dưới sơ đồ và cập nhật hội thoại, không có đường vòng xuyên qua nội dung.

Giữ bố cục ngang laptop, dọc mobile, timeline 14–16 giây, tự lặp sau 1,2 giây giữ kết quả, chỉ một cảnh chạy. Ra khỏi viewport/ẩn tab thì dừng; reduced-motion hoặc không JavaScript đọc được toàn sơ đồ tĩnh.

## File/module đã thay đổi

- `src/web/static/landing.html`: xoá button, packet và đường return vòng; năm đoạn mũi tên riêng/cảnh, nhãn nhận thông tin trong node; version asset `20261018_clearflow_v5`.
- `src/web/static/js/motion.js`: bỏ đường đi packet và handler nút, điều phối node/mũi tên theo cùng timeline.
- `src/web/static/css/landing.css`: tăng độ rõ node chưa xử lý, viền/nền active, mũi tên chuyển tiếp, nhãn cố định và tăng khoảng chừa nội dung desktop/mobile.
- `tests/test_public_ui.py`, `tests/test_landing_motion.cjs`: kiểm tra không còn các phần chồng lấn và vòng đời tự động với trạng thái chuyển tiếp/nhận dữ liệu.
- `docs/REPO_GUIDE.md`: cập nhật cách hoạt động; báo cáo mới này. Giữ tất cả file/thay đổi khác và bằng chứng lịch sử.

## Quyết định kỹ thuật và lý do

Chỉ vẽ mũi tên trong khe giữa các node; không di chuyển nội dung qua mặt node. Nét đứt nhận offset từ timeline chung thay vì animation độc lập để dừng đúng khi ra khỏi màn hình. Node nhận và node gửi dùng trạng thái phân biệt: viền/nền xanh đậm cho bước hiện tại, dấu nhận nhỏ cho bước đã qua. Không dùng opacity thấp làm chữ các bước còn lại khó đọc.

Xoá cả DOM và handler của hai nút theo yêu cầu, không chỉ ẩn chúng. Giữ `prefers-reduced-motion` và trạng thái nền/viewport. Các nhãn trạng thái tự lặp là trình bày, không thông báo liên tục qua screen reader.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/clearflow-tests --junitxml=reports/landing-clearflow-public.xml`: **9 passed**, 0 lỗi; fixture offline/mock và DB riêng trước import.
- `node tests/test_landing_motion.cjs`: **12 tình huống đạt**: ngưỡng, độc quyền chạy, transcript, một node active, mũi tên gửi, node nhận, tab ẩn, ngoài viewport, giữ kết quả, tự lặp, đổi cảnh, reduced-motion.
- `.venv/Scripts/python.exe .tmp/landing-scenes/clearflow_check.py`: Chrome headless profile riêng; không button/packet/đường vòng; một node active; hết 16 giây hiện kết quả rồi tự lặp; reduced-motion và không JavaScript. Tại 1920×1080, 1536×864, 1366×768, 390×844, 320×740: không tràn ngang, không tràn nội dung node và không giao nhau giữa đoạn nội dung với nhãn nhận thông tin.
- Bằng chứng [browser JSON](../../reports/landing-clearflow-browser.json), ảnh [đang xử lý trên desktop](../../reports/landing-clearflow-active.png), [Full HD tĩnh](../../reports/landing-clearflow-1920-static.png) và [mobile](../../reports/landing-clearflow-390-static.png). Đã xem ảnh desktop/mobile để rà độ rõ và khoảng cách.
- `node --check src/web/static/js/motion.js`, `git diff --check`, `validate_report`: đạt.

Không chạy toàn bộ backend suite vì không thay backend; không gọi provider live hoặc kiểm tra thiết bị vật lý, screen reader thực và Lighthouse.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API/backend, database/schema/seed, provider hoặc luồng gọi. Asset giữ đường dẫn tương thích allowlist, chỉ đổi version query. Preview local tiếp tục dùng no-store/no-cache; URL duyệt mới `http://127.0.0.1:8768/static/landing.html?preview=20261018-clearflow-v5#tinh-nang`. Không deploy production, commit hay push.

## Hạn chế còn lại và cách hoàn tác

Đây là sơ đồ chức năng minh hoạ, không phải log hoặc thời gian thực của provider. Không còn dừng thủ công theo yêu cầu người dùng; hoạt ảnh vẫn dừng khi ra ngoài màn hình, ẩn tab và theo reduced-motion. Hoàn tác riêng phần HTML/node/edge CSS và scheduler của đợt này nếu muốn trở về packet/nút cũ; không reset workspace hoặc xoá báo cáo/bằng chứng trước.
