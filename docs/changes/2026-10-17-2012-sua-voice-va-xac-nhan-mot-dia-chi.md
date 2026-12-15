# Sửa lỗi voice và chỉ xác nhận một địa chỉ

Thời điểm: 17/10/2026 20:12, giờ Việt Nam (UTC+7). Tên file: `2026-10-17-2012-sua-voice-va-xac-nhan-mot-dia-chi.md`.

## Yêu cầu và mục tiêu

Áp dụng các sửa lỗi có thể kiểm chứng từ ba báo cáo voice/hội thoại ngày 17/10/2026. Ưu tiên bắt buộc là bot chỉ hỏi khách một địa chỉ tốt nhất, không đưa hai phương án; đồng thời xử lý xác nhận lặp, greeting lặp, event phụ đề lệch thứ tự, trạng thái truy vấn vị trí cũ, từ đọc bồi và khoảng yên lặng STT/VAD.

## Hành vi trước và sau

Trước thay đổi, AddressBridge giữ tối đa ba ứng viên, template có thể đọc phương án một/hai, metadata trình bày cho phép hai lựa chọn và sau khi khách đồng ý slot vẫn `requires_confirmation=True`. Sau thay đổi, Bridge chỉ giữ top-1, template chỉ hỏi “có đúng địa điểm…”, presented question chỉ cho index 0 và reducer chốt địa chỉ đầy đủ sau một lần khách đồng ý.

Client không còn báo trạng thái loa từ pha `scheduled`; greeting không được recovery tự phát lại khi loa vừa chuyển trạng thái. Echo guard nhận lời chào bắt đầu bằng ParrotGo. Event LiveKit được nối chuỗi gửi tuần tự; frontend có fallback phụ đề giới hạn theo lượt/response hiện hành. Lượt đặt xe có cập nhật địa chỉ xóa `pending_location_query` cũ. Normalization bổ sung alias có ranh giới từ cho Ocean Park, Smart City, Aeon Mall, Lotte Mall và Lăng Bác. Azure STT có phrase list; mặc định STT/VAD tăng lần lượt lên 650 ms/0,55 giây.

## File/module đã thay đổi

- `src/services/addressbridge_runtime.py`, `templates.py`, `response_planner.py`, `address_dialogue.py`: giới hạn top-1 và hợp đồng xác nhận duy nhất.
- `src/core/nodes/state_reducer.py`: chốt ứng viên đã được khách xác nhận và xóa truy vấn vị trí cũ; reducer tiếp tục sở hữu slot/revision/readiness.
- `src/livekit_agent.py`, `src/services/voice_controller.py`, `src/web/static/js/app.js`: phrase list, thứ tự DataChannel, echo/output recovery và fallback phụ đề.
- `src/services/maps/normalization.py`, `src/config.py`, `.env.example`: alias phát âm và ngưỡng STT/VAD.
- `tests/test_addressbridge_booking.py`, `test_bot_conversation_fixes.py`, `test_voice_controller.py`: hồi quy top-1, xác nhận một lần, alias, state cũ và echo.
- `docs/CONVERSATION_BEHAVIOR.md`, `docs/VOICE_UPGRADE.md`: ghi hành vi hiện tại.

## Quyết định kỹ thuật và lý do

Giới hạn ứng viên được thực hiện cả tại nguồn Bridge và hợp đồng presented question để không adapter nào có thể vô tình lộ lựa chọn thứ hai. Map resolver vẫn chỉ trả đề xuất; reducer dựa trên metadata xác nhận của khách để đổi trạng thái slot, giữ nguyên ranh giới kiến trúc. Event DataChannel được nối theo task trước thay vì bỏ sequence guard ở client, tránh event cũ ghi đè lượt mới. Fallback phụ đề chỉ chạy khi chưa thấy playback cùng response.

Không đổi HTTP API, schema SQLite, seed hoặc chế độ provider. Không gọi provider live.

## Kiểm thử

- `python -m py_compile ...` cho các module Python sửa: đạt.
- `node --check src/web/static/js/app.js`: đạt.
- Pytest mục tiêu gồm AddressBridge, voice controller, conversation fixes và resilience: `116 passed in 19.64s`.
- Toàn suite offline: `1095 passed, 32 failed, 2 warnings in 216.43s`. Cả 32 lỗi thuộc `test_live_safety_gate.py`, `test_vietmap_auth.py`, `test_wrapper_key_sources.py`; Bash trên máy Windows trả `E_ACCESSDENIED` hoặc thiếu `/bin/bash`. Không có failure thuộc module thay đổi. Chưa chạy provider/audio live và chưa nghiệm thu loa/micro thiết bị thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API/import/lệnh chạy và database không đổi. Cấu hình mặc định `VOICE_STT_SILENCE_MS` đổi 400 thành 650 và `VOICE_VAD_SILENCE_SECONDS` đổi 0,35 thành 0,55; deployment có biến môi trường riêng vẫn giữ giá trị được cấu hình. Trải nghiệm có thể chờ thêm khoảng 200 ms sau khi khách ngừng nói. AddressBridge không còn hỗ trợ chọn ứng viên thứ hai bằng câu “phương án 2”; khách phải phủ định và cung cấp thêm chi tiết để tra lại.

## Hạn chế còn lại và cách hoàn tác

Chưa có đo audio live nên chưa khẳng định mức cải thiện WER, latency hoặc đồng bộ phụ đề trên thiết bị thật. Phrase list hiện là danh sách nhỏ trong worker, chưa sinh tự động từ toàn bộ speech catalog. Fallback phụ đề phụ thuộc `turn_id`/`response_id` mà worker phát.

Hoàn tác riêng tác vụ bằng cách đảo diff các file liệt kê ở trên; không phục hồi database hoặc dữ liệu runtime. Nếu cần giảm độ trễ trước khi hoàn tác code, đặt lại hai biến STT/VAD trong môi trường triển khai và restart worker. Không cần migration.
