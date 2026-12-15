# Tự lặp minh hoạ và làm mới preview Full HD

Thời điểm: 18/10/2026 07:01, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng gửi ảnh Full HD vẫn hiển thị bố cục cũ và yêu cầu cảnh tự chạy liên tục khi cuộn đến, không phải bấm nút.

## Hành vi trước và sau

Ảnh người dùng có phần giới thiệu ở trái, khung xếp dọc ở phải, trong khi source và HTTP preview đã phục vụ khung ngang. Đổi phiên bản asset thành `20261018_autoloop_v4`, cung cấp URL preview mới có query riêng và khởi động lại preview local với header no-store/no-cache cho HTML và asset để tránh dùng bản cũ.

Các cảnh tự chạy khi ít nhất 50% khung trong viewport, giữ kết quả 1,2 giây rồi tự bắt đầu vòng tiếp theo. Không cần nút để phát lại; vẫn giữ nút dừng/tiếp tục và xem lại như lựa chọn chủ động. Ra ngoài viewport hoặc ẩn tab thì dừng. Reduced-motion vẫn hiển thị sơ đồ tĩnh. Giữ bố cục ngang từ 960 px, dọc ở màn hẹp.

## File/module đã thay đổi

- `src/web/static/js/motion.js`: bỏ điều kiện chỉ chạy một lần, thêm vòng lặp và thời gian giữ kết quả, không vô hiệu hoá nút dừng khi hết cảnh; kiểm tra reduced-motion/tab ẩn ngay trong tick.
- `src/web/static/landing.html`, `tests/test_public_ui.py`: version CSS/JS mới.
- `tests/test_landing_motion.cjs`: đổi assertion từ không tự lặp sang giữ kết quả và tự lặp; giữ kiểm tra pause/visibility.
- `docs/REPO_GUIDE.md`: mô tả hành vi tự lặp. Báo cáo mới này.
- `.tmp/landing-scenes/preview.py`: server preview tạm, chỉ loopback, có no-store/no-cache; không đổi server production.

## Quyết định kỹ thuật và lý do

Vòng lặp tiếp tục dùng timeline duy nhất để không lệch transcript, packet và kết quả. Chỉ một cảnh chạy tại một thời điểm, giữ nguyên vị trí khi rời viewport; cảnh đủ điều kiện sẽ tự tiếp tục. Giữ lựa chọn dừng để người xem có thể đọc sơ đồ đứng yên. Cache-control chỉ áp dụng server preview, không thay cấu hình Caddy hoặc cache production.

## Kiểm thử

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-scenes/autoloop-tests --junitxml=reports/landing-autoloop-public.xml`: **8 passed**, 0 lỗi, fixture offline/mock và SQLite riêng trước import.
- `node tests/test_landing_motion.cjs`: **12 tình huống đạt**, gồm ngưỡng viewport, độc quyền chạy, giữ kết quả, tự lặp, pause/replay, tab ẩn và reduced-motion.
- Chrome headless profile riêng qua `.tmp/landing-scenes/autoloop_check.py`: kiểm tra hai phần cùng trong viewport Full HD, vòng lặp không bấm nút, pause/replay, reduced-motion, không JavaScript và layout 1920×1080, 1536×864, 1366×768, 390×844, 320×740. Bằng chứng [browser JSON](../../reports/landing-autoloop-browser.json), [Full HD](../../reports/landing-autoloop-1920-static.png) và [scale 125%](../../reports/landing-autoloop-1536-static.png).
- Kiểm tra HTTP preview: HTML chứa version mới; Cache-Control trả `no-store, no-cache, must-revalidate, max-age=0`.
- `node --check src/web/static/js/motion.js`, `git diff --check`, `validate_report`: đạt.

Đợt test đầu cần đặt lại timeline trước khi kiểm tra mốc giữ kết quả vì scene đã chạy từ bước trước; đã sửa thiết lập test, không bỏ assertion. Browser phát hiện việc bật reduced-motion khi đang lặp cần guard trong tick; đã bổ sung và chạy lại. Không chạy toàn bộ backend suite, provider live hoặc kiểm thử thiết bị vật lý vì phạm vi chỉ frontend.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi backend/API, schema, seed, provider hoặc nghiệp vụ gọi. Asset giữ đường dẫn cũ để tương thích allowlist. Chỉ server preview localhost được khởi động lại; không deploy production, commit hoặc push. Bảo toàn tất cả thay đổi có trước trong workspace.

## Hạn chế còn lại và cách hoàn tác

Không kết luận nguyên nhân cache trên máy người dùng từ ảnh chụp; bản source/HTTP mới và URL riêng giúp tránh dùng tài nguyên cũ. Người dùng cần mở URL preview mới để tải HTML mới. Hoàn tác riêng logic loop/version và mô tả mới nếu muốn trở về một lần; giữ báo cáo lịch sử. Preview tạm có thể dừng bằng process python phục vụ cổng 8768; không tác động app production.
