# Làm rõ chuyển tiếp giữa điểm đến và điểm đón

Thời điểm: 17/10/2026 21:40, giờ Việt Nam (UTC+7). Tên file: `2026-10-17-2140-lam-ro-chuyen-tiep-dia-chi.md`.

## Yêu cầu và mục tiêu

Sửa nhanh trải nghiệm sau khi khách xác nhận điểm đến Bệnh viện E trong lúc điểm đón Hạ Long vẫn cần làm rõ. Bot phải cho khách biết điểm đến đã được chốt và nói rõ câu tiếp theo đang hỏi điểm đón, không tạo cảm giác quay lại địa chỉ cũ.

## Hành vi trước và sau

Trước thay đổi, sau câu “Ừm đúng rồi” xác nhận Bệnh viện E, bot chuyển thẳng sang “Em đã nhận địa chỉ Hạ Long…”. State vẫn đúng nhưng từ “địa chỉ” không nêu vai trò, khiến khách hiểu nhầm Bệnh viện E bị mất. Sau thay đổi, response plan phát câu xác nhận ngắn “đã xác nhận điểm đến là Bệnh viện E” trước câu hỏi tiếp; câu làm rõ nói “điểm đón là Hạ Long” và nhắc mốc gần điểm đón.

## File/module đã thay đổi

- `src/services/response_planner.py`: thêm đoạn chuyển tiếp khi một địa chỉ vừa được xác nhận và action kế tiếp hỏi địa chỉ vai trò khác.
- `src/services/templates.py`: lời `need_place` gọi rõ điểm đón, điểm đến hoặc điểm dừng.
- `tests/test_bot_conversation_fixes.py`: hồi quy đúng state Bệnh viện E/Hạ Long.
- `docs/CONVERSATION_BEHAVIOR.md`: ghi hợp đồng lời chuyển tiếp địa chỉ.

## Quyết định kỹ thuật và lý do

Chỉ sửa lớp lập kế hoạch/lời thoại; reducer vẫn là nơi duy nhất chốt slot, revision và readiness. Đoạn xác nhận chỉ xuất hiện khi lượt hiện tại có intent `confirm`, action trước xác nhận/làm rõ đúng một địa chỉ, slot đó đã `confirmed`, và action mới nhắm một địa chỉ khác. Guard này tránh xác nhận giả khi state chưa chốt hoặc khi bot vẫn hỏi cùng slot.

## Kiểm thử

Đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, SQLite và basetemp riêng trong `.tmp/quick-role-transition/`. Chạy `python -m pytest tests/test_bot_conversation_fixes.py tests/test_booking_suggestions.py tests/test_address_refinement.py -q --basetemp=.tmp/quick-role-transition/pytest`: 123 test đạt trong 15,26 giây. Có một cảnh báo pytest cache do đường dẫn `.pytest_cache` hiện hữu trên Windows; không ảnh hưởng test. Không gọi provider/audio live và chưa chạy toàn suite vì thay đổi giới hạn ở hai template/planner cùng test mục tiêu.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, import, lệnh chạy, schema/database, seed, provider hay cấu hình. State booking và thứ tự chọn action không đổi; chỉ thêm một answer segment trước question trong trường hợp chuyển vai trò địa chỉ sau xác nhận.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu micro/loa thật; transcript bị STT cắt thành nhiều mảnh vẫn phụ thuộc cơ chế voice hiện có. Tên trong câu xác nhận được rút gọn trước dấu phẩy để lời nói ngắn. Hoàn tác bằng cách đảo riêng thay đổi trong planner, template, test và tài liệu nêu trên; không khôi phục database hoặc dữ liệu runtime.
