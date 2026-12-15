# Làm rõ thông điệp và tổng quan landing

Thời điểm: 18/10/2026 07:35, Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Bổ sung nội dung giúp người xem hiểu vai trò ParrotGo và hiệu ứng nhẹ phù hợp landing hiện tại.

## Hành vi trước và sau

Trước: hero mô tả trải nghiệm chung, đi thẳng vào hướng dẫn và năm cảnh chi tiết. Sau: hero định nghĩa trợ lý AI tiếp nhận yêu cầu đặt xe; thêm luồng bốn bước, ví dụ lời nói thành phiếu yêu cầu và lý do xây dựng sản phẩm. Ví dụ phân biệt chờ xác nhận và kết quả sau xác nhận, ghi rõ minh họa và chưa điều phối tài xế.

## File/module đã thay đổi

- `src/web/static/landing.html`: nội dung mới và phiên bản asset overview_v9.
- `src/web/static/css/landing.css`: bố cục desktop/mobile và hiệu ứng hiện nhẹ, nhấn thông tin.
- `src/web/static/js/motion.js`: observer riêng kích hoạt một lần, không tạo session.
- `tests/test_public_ui.py`: đồng bộ phiên bản script.
- `docs/REPO_GUIDE.md`: chỉ dẫn phần tổng quan.

## Quyết định kỹ thuật và lý do

Giữ toàn bộ nội dung trong HTML; hiệu ứng bổ sung chạy một lần khi cuộn tới, độc lập với năm cảnh lặp hiện có. Không dùng hiệu ứng gõ chữ. Reduced-motion tắt hiệu ứng; không JavaScript vẫn đọc được toàn bộ nội dung. Bảo toàn thay đổi và file chưa theo dõi có trước.

## Kiểm thử

- Offline: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, SQLITE_DB_PATH=.tmp/landing-overview/test.db trước import.
- `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py tests/test_pr08k1_pilot_pages.py -q -p no:cacheprovider --basetemp=.tmp/landing-overview/pytest --junitxml=reports/landing-overview-public.xml`: 10 passed.
- `node tests/test_landing_motion.cjs`: 12 tình huống hiện có đạt.
- `node --check src/web/static/js/motion.js`: đạt.
- Không chạy toàn bộ backend suite vì chỉ sửa giao diện tĩnh, không gọi provider live. Chrome headless kiểm tra 1920, 1536, 1366, 390 và 320 px: không tràn ngang; năm cảnh cũ giữ hoạt ảnh, reduced-motion và không JavaScript hoạt động. Bằng chứng: [JSON](../../reports/landing-overview-browser.json).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu, provider hay lệnh chạy. Không commit, push hoặc deploy.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu trên thiết bị vật lý. Hoàn tác riêng phần overview/purpose, các rule CSS tương ứng, IIFE reveal cuối motion.js và phiên bản asset; giữ nguyên thay đổi có trước và bằng chứng cũ.
