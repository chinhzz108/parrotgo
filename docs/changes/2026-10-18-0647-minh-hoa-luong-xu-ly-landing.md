# Minh hoạ hội thoại và luồng xử lý bên trong landing

Thời điểm: 18/10/2026 06:47, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-0647-minh-hoa-luong-xu-ly-landing.md`.

## Yêu cầu và mục tiêu

Triển khai năm cảnh khi cuộn theo kế hoạch người dùng chốt: phía trên là hội thoại giả, phía dưới là các khối mô phỏng xử lý nội bộ. Lời khách hiện dần, trở thành thẻ dữ liệu, đi qua sơ đồ rồi kết quả cập nhật lên hội thoại. Chỉ thay landing local, không phát hành production.

## Hành vi trước và sau

Trước tác vụ có bản triển khai dở của cùng yêu cầu: năm cảnh một tầng, nội dung mới bị mất dấu do truyền Unicode qua stdin PowerShell. Đã thay toàn bộ phần này bằng nội dung UTF-8 đúng và mô hình hai tầng. Giữ hero, hướng dẫn bắt đầu, phần kiểm tra, FAQ và CTA.

Năm cảnh: ngắt lời, đối chiếu cách đọc địa danh, đối chiếu địa chỉ cũ/mới Hà Nội, tư vấn giữ ngữ cảnh và cập nhật nhiều thông tin. Transcript hiện theo cụm, khối thu nhỏ, thẻ dữ liệu di chuyển trên đường nối, khối đang xử lý sáng lên và kết quả quay lại tầng hội thoại. Cảnh ngắt lời thể hiện controller trước LLM; tư vấn xe chưa tự chọn xe; đối chiếu hành chính chưa xác minh vị trí; kết thúc luôn chờ khách xác nhận.

Mỗi cảnh chạy 14 hoặc 16 giây, một lần khi ít nhất 50% khung hiện trong viewport. Chỉ một cảnh chạy; ra khỏi vùng nhìn hoặc ẩn tab thì dừng. Có dừng/tiếp tục và xem lại. Reduced-motion hoặc không JavaScript hiển thị toàn bộ nội dung tĩnh. Không có âm thanh, yêu cầu micro hay tạo phiên.

## File/module đã thay đổi

- `src/web/static/landing.html`: storyboard hai tầng, ví dụ tiếng Việt, transcript, khối xử lý, đường nối SVG, thông tin chuyến và điều khiển; version CSS/JS mới.
- `src/web/static/css/landing.css`: bố cục desktop/mobile, khối xử lý, thẻ dữ liệu, trạng thái timeline và reduced-motion.
- `src/web/static/js/motion.js`: một timeline cho transcript, packet, node, kết quả, pause/replay, visibility và IntersectionObserver.
- `tests/test_public_ui.py`, `tests/test_landing_motion.cjs`: Unicode, cấu trúc storyboard, hợp đồng asset và vòng đời timeline.
- `docs/REPO_GUIDE.md`: cập nhật điểm sửa và hành vi frontend; báo cáo này.
- `reports/landing-pipeline-public.xml`, `reports/landing-pipeline-browser.json`, các ảnh `reports/landing-pipeline-*.png`: bằng chứng kiểm thử. Giữ nguyên bằng chứng thử nghiệm trước.

## Quyết định kỹ thuật và lý do

Dùng HTML/CSS, SVG nội tuyến và JavaScript có sẵn; không thêm framework, dependency hoặc asset cần đổi Caddy allowlist. Tính vị trí packet theo timeline chung, nên pause/replay không làm lệch các tầng. Nút điều khiển dùng button gốc và có focus; transcript mô phỏng không dùng live region, nhãn trạng thái chỉ thay khi trạng thái thay đổi.

Ví dụ “lốt te mon” / Lotte Mall West Lake Hanoi / 272 Võ Chí Công đối chiếu với `src/addressbridge/resources/speech_places.v1.json`. Quan hệ Trúc Bạch cũ → Ba Đình đối chiếu với `hanoi_legal_crosswalk_verified.csv` trong tài nguyên AddressBridge; không coi crosswalk là geocode. Thứ tự ngắt lời đối chiếu với `VoiceController.on_transcript`, `_barge_in_verdict` và tài liệu VOICE_INTERRUPTION. Đây là sơ đồ chức năng đã giản lược, không phải trace production hoặc cam kết thời gian provider.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/pipeline-final --junitxml=reports/landing-pipeline-public.xml`: **8 passed**, 0 lỗi. Fixture `tests/conftest.py` đặt mock LLM/maps, tắt RAG và dotenv, cô lập DB trước import; không gọi provider live.
- `node tests/test_landing_motion.cjs`: **12 tình huống đạt**: ngưỡng 50%, độc quyền chạy, bước transcript, dừng/tiếp tục, tab ẩn, ra khỏi viewport, hoàn tất, không tự lặp, phát lại, reduced-motion và đổi preference. Test chạy script thật trong môi trường DOM/clock giả.
- `node --check src/web/static/js/motion.js`: đạt.
- `.venv/Scripts/python.exe .tmp/landing-scenes/browser_check.py`: Chrome headless với profile riêng, chỉ tải preview local; kiểm tra transcript hoàn chỉnh, một cảnh chạy, pause giữ timeline, replay reset, hoàn tất cảnh 16 giây trả lời, reduced-motion, không JavaScript và layout 1440×1100, 390×844, 320×740. Cả ba khổ không tràn ngang, không tràn chữ node. Kết quả trong [browser JSON](../../reports/landing-pipeline-browser.json); ảnh [desktop khi dừng](../../reports/landing-pipeline-desktop-active.png), [desktop hoàn tất](../../reports/landing-pipeline-desktop-complete.png), [mobile](../../reports/landing-pipeline-390-static.png), [mobile địa chỉ](../../reports/landing-pipeline-mobile-address.png).
- Đã xem ảnh desktop và mobile để rà hai tầng, Unicode và độ rõ của sơ đồ. CUA không có browser; lần thử Chrome mặc định gặp lỗi GPU sandbox, harness ban đầu chọn nhầm extension target. Đã sửa harness chọn page target và dùng Chrome headless với `--in-process-gpu --no-sandbox`, profile tạm riêng cho nội dung local; không thay cấu hình trình duyệt người dùng. Kết quả browser cuối mới là bằng chứng nghiệm thu.
- `git diff --check` đạt; báo cáo được kiểm tra bằng `validate_report`.

Không chạy toàn bộ suite Python vì không đổi backend hoặc refactor nghiệp vụ. Chưa kiểm tra thiết bị di động vật lý, screen reader thực, zoom 200%, Lighthouse, cuộc gọi live hoặc production. Test asset/pilot vẫn bao gồm page-transition và Caddy allowlist; không sửa chuyển cảnh trang gọi.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, database/schema/seed, provider configuration, reducer, runtime, admission hoặc luồng gọi thật. Không đọc `.env` hoặc dùng dữ liệu khách. Static preview phục vụ tại `http://127.0.0.1:8768/static/landing.html`; đây là preview HTML, không khởi chạy backend hay cuộc gọi. Giữ các thay đổi và file chưa theo dõi có sẵn của người dùng, không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Đồ hoạ mô phỏng giản lược thành sáu khối chức năng/cảnh; thời gian được điều chỉnh để dễ theo dõi và không phản ánh latency thật. Cần người dùng duyệt cảm giác chuyển động trên preview trước khi phát hành. Nếu muốn hoàn tác, bỏ riêng các thay đổi landing HTML/CSS, motion.js, test và đoạn REPO_GUIDE của tác vụ; giữ báo cáo/bằng chứng lịch sử. Không reset workspace hoặc sửa DB. Dừng preview bằng process của `python -m http.server 8768` khi không cần dùng nữa.
