# Sửa câu hỏi loại xe và đồng bộ phụ đề thoại

Thời điểm: 17/10/2026 20:42, giờ Việt Nam (UTC+7). Tên file: `2026-10-17-2042-sua-cau-hoi-loai-xe-va-dong-bo-phu-de.md`.

## Yêu cầu và mục tiêu

Sửa phản hồi sai khi khách hỏi “những loại ô tô nào” và sửa phụ đề chậm, lệch hoặc không đúng đoạn bot đang nói, đặc biệt khi bot phát filler “Dạ em kiểm tra thông tin ạ.” trước câu trả lời chính.

## Hành vi trước và sau

Trước thay đổi, bộ nhận diện câu hỏi xe không hiểu các biến thể dùng “loại ô tô”, nên câu hỏi bị chuyển nhầm xuống RAG và nhận fallback “chưa có thông tin đã xác nhận về quy định này”. Sau thay đổi, các biến thể loại xe/ô tô được xử lý trực tiếp và trả hai loại được hỗ trợ: ô tô bốn chỗ và bảy chỗ.

Frontend trước đây hiển thị theo event `scheduled`, ghép filler cũ vào response kế tiếp và có timer fallback dùng toàn bộ `bot_response`; `turn_event` lại mang response ID cũ. Sau thay đổi, worker gắn response ID đã lập kế hoạch vào `turn_event`, event playback `started` chứa chính xác text của segment đang phát, và frontend chỉ hiển thị segment đó. Filler được thay bằng response khi audio response bắt đầu, không nối hai đoạn và không có timer ghi đè.

## File/module đã thay đổi

- `src/services/vehicle_advice.py`: nhận các biến thể hỏi danh mục ô tô và giữ câu trả lời trong tầng nghiệp vụ xe.
- `src/services/voice_controller.py`: chuẩn bị response plan trước `turn_event`, phát planned response ID và text chính xác ở playback started.
- `src/web/static/js/app.js`: bỏ fallback toàn lượt và đồng bộ phụ đề theo segment started.
- `src/web/static/index.html`: đổi version query của `app.js` để client nhận asset mới.
- `tests/test_bot_conversation_fixes.py`, `tests/test_voice_controller.py`: hồi quy câu hỏi xe và payload playback started.
- `docs/CONVERSATION_BEHAVIOR.md`: ghi hợp đồng hiện trạng.

## Quyết định kỹ thuật và lý do

Danh mục xe là cấu hình nghiệp vụ xác định, không phải tri thức retrieval, nên không dùng RAG cho câu hỏi này. Phụ đề lấy từ cùng segment mà VoiceController gửi cho TTS; `turn_event` chỉ mang kết quả lượt và không tự render lời bot. Pha started được chọn thay vì scheduled để chữ đại diện đúng đoạn audio thực sự bắt đầu phát. Guard sequence đã có tiếp tục ngăn event cũ ghi đè.

## Kiểm thử

- `pytest tests/test_bot_conversation_fixes.py tests/test_voice_controller.py tests/test_conversation_experience.py tests/test_voice_streaming.py`: `101 passed in 23.78s`.
- Test Web/NLU/planner/public UI/latency liên quan: `133 passed, 1 warning in 14.69s`.
- Suite ứng dụng, loại ba file Bash không chạy được trên Windows (`test_live_safety_gate.py`, `test_vietmap_auth.py`, `test_wrapper_key_sources.py`): `1114 passed, 2 warnings in 231.07s`.
- `node --check src/web/static/js/app.js`: đạt.
- Trước sửa đã tái hiện trên RAG production: truy vấn “Những loại ô tô nào?” trả `faq_not_found`, chứng minh lỗi routing. Không gọi provider có phí và chưa nghiệm thu loa/micro thiết bị thật sau sửa.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, SQLite schema, dữ liệu seed, provider hoặc biến môi trường. Payload `turn_event` giữ trường cũ và làm chính xác `response_id`; payload playback started bổ sung `text`. Client cũ bỏ qua trường bổ sung vẫn hoạt động. URL version của app.js thay đổi để tránh dùng asset cũ.

## Hạn chế còn lại và cách hoàn tác

Test tự động không đo được độ lệch âm thanh–DOM trên thiết bị thật; cần tải lại trang và nghiệm thu một lượt có filler, một lượt trả lời nhiều đoạn và một lượt bị ngắt. Pha started có thể đến trình duyệt sau onset audio một khoảng DataChannel nhỏ, nhưng không còn hiển thị sai segment.

Hoàn tác bằng cách đảo riêng các file nêu trên; không cần migration hay phục hồi dữ liệu. Nếu chỉ hoàn tác frontend, phải hoàn tác đồng thời version query trong `index.html` và hợp đồng text của playback started để tránh hai phiên bản không khớp.
