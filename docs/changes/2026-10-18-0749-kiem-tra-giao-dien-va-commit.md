# Kiểm tra độ khớp giao diện landing và tạo commit

Thời điểm: 18/10/2026 07:49, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Kiểm tra các thay đổi giao diện hiện có, đối chiếu HTML/CSS/JavaScript và kiểm thử trước khi tạo commit theo yêu cầu người dùng.

## Hành vi trước và sau

Landing có phần tổng quan, ví dụ yêu cầu và năm cảnh xử lý tự lặp. Đã xác nhận cấu trúc và lịch hoạt ảnh khớp nhau; sửa khoảng trắng giữa hai câu chú thích khi desktop ẩn thẻ xuống dòng. Không phát hiện lỗi bố cục trong phạm vi kiểm tra.

## File/module đã thay đổi

- `src/web/static/landing.html`, `css/landing.css`, `js/motion.js`: gói thay đổi landing hiện có; bổ sung khoảng trắng chú thích trong HTML.
- `tests/test_public_ui.py`, `tests/test_landing_motion.cjs`: kiểm tra cấu trúc, asset và vòng đời hoạt ảnh.
- `docs/REPO_GUIDE.md` và các báo cáo landing ngày 18/10: tài liệu đi kèm thay đổi.
- `reports/ui-commit-review-*`: bằng chứng kiểm tra lần này.

## Quyết định kỹ thuật và lý do

Giữ nguyên thiết kế và luồng hiện có sau khi kiểm tra. Chỉ đưa code, test, tài liệu và bằng chứng landing liên quan vào commit; giữ ngoài commit tài liệu slide và thư mục template không thuộc giao diện. Không chỉnh báo cáo lịch sử.

## Kiểm thử

- Offline đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false; fixture conftest cô lập DB trước import. Lần cuối cũng đặt PERSISTENT_DB_PATH và ADMISSION_DB_PATH dưới `.tmp/ui-commit-review/`.
- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/ui-commit-review-final/pytest --junitxml=reports/ui-commit-review-public.xml`: 10 passed, 0 lỗi.
- `node tests/test_landing_motion.cjs`: 12 tình huống đạt.
- `node tests/test_page_transition.cjs`: 7 kiểm tra routing và 4 kiểm tra hình học/arrival mobile đạt.
- `node --check src/web/static/js/motion.js`: đạt.
- Chrome headless chạy harness local `.tmp/ui-commit-review/browser_check.py`: 1920, 1536, 1366, 390, 320 px không tràn ngang, không tràn nội dung node hoặc chồng receipt; một cảnh hoạt động, kết quả hiện, tự lặp, reduced-motion và không JavaScript đạt. Đã xem ảnh desktop/mobile. Bằng chứng [JSON](../../reports/ui-commit-review-browser.json). Kiểm tra browser trước sửa khoảng trắng chú thích; thay đổi khoảng trắng được chạy lại test Python.
- Không chạy toàn bộ backend suite vì thay đổi chỉ thuộc giao diện tĩnh; không gọi provider live hoặc production. Chưa kiểm tra điện thoại vật lý và screen reader.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API HTTP, schema, seed, cấu hình provider hoặc luồng booking. Tạo commit local theo yêu cầu; không push hoặc deploy. Các file ngoài phạm vi được giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

Kiểm tra responsive bằng Chrome headless không thay thế nghiệm thu trên thiết bị thật. Có thể dùng git revert với commit giao diện để hoàn tác; không reset workspace hoặc chỉnh database.
