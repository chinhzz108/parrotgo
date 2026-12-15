# Bỏ phần hướng dẫn ba bước trên landing

Thời điểm: 18/10/2026 09:54, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Xoá phần “BẮT ĐẦU THẬT ĐƠN GIẢN” cùng tiêu đề “Bạn kể hành trình. ParrotGo hỏi phần còn lại.” và ba thẻ hướng dẫn theo ảnh người dùng, để giảm nội dung lặp trên landing.

## Hành vi trước và sau

Trước: landing có phần tổng quan bốn bước và phần hướng dẫn ba bước riêng. Sau: bỏ toàn bộ section ba bước; phần giới thiệu mục đích tiếp nối phần mô phỏng khả năng hỗ trợ theo luồng bố cục sẵn có. Liên kết “Cách sử dụng”, “Xem cách hoạt động” và hướng dẫn từ trang gọi chuyển tới tổng quan bốn bước.

## File/module đã thay đổi

- `src/web/static/landing.html`: xoá section ba bước, chuyển ID `cach-su-dung` sang section tổng quan hiện có.
- `docs/changes/2026-10-18-0954-bo-huong-dan-ba-buoc-landing.md`: báo cáo tác vụ.
- `reports/remove-landing-steps-public.xml`: bằng chứng pytest.

## Quyết định kỹ thuật và lý do

Xoá section khỏi HTML để không giữ chỗ trống. Giữ nguyên fragment `#cach-su-dung` và gắn vào tổng quan nhằm bảo toàn liên kết nội bộ và liên kết từ trang gọi. Không cần chỉnh CSS hoặc JavaScript cho việc xoá một section trong luồng bố cục thông thường. Bảo toàn thay đổi và file chưa theo dõi có trước của người dùng.

## Kiểm thử

Đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/remove-landing-steps/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/remove-landing-steps/admission.sqlite3` trước khi chạy pytest; conftest tiếp tục cách ly môi trường kiểm thử.

- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/remove-landing-steps/pytest --junitxml=reports/remove-landing-steps-public.xml`: 10 passed, 0 failed; kiểm tra route, cấu trúc HTML, ID duy nhất và nội dung công khai.
- `node tests/test_landing_motion.cjs`: 12 tình huống đạt.
- `node tests/test_page_transition.cjs`: 7 kiểm tra điều hướng và 4 kiểm tra hình học mobile/arrival đạt.
- `git diff --check`: đạt, không có lỗi whitespace.

Không chạy toàn bộ backend suite vì chỉ xoá nội dung HTML tĩnh. Chưa nghiệm thu hình ảnh trực tiếp trên trình duyệt; các kiểm tra mobile trên là harness tự động, không phải ảnh chụp giao diện. Không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API HTTP, database, seed, provider hoặc lệnh chạy. Các liên kết `#cach-su-dung` tiếp tục có đích hợp lệ. Thay đổi chỉ ở repo local; chưa commit, push hoặc triển khai.

## Hạn chế còn lại và cách hoàn tác

Chưa xác nhận hiển thị trên thiết bị thực tế. Để hoàn tác riêng tác vụ, khôi phục section ba bước đã xoá và chuyển ID `cach-su-dung` từ tổng quan về section đó; không hoàn tác các thay đổi khác của người dùng.
