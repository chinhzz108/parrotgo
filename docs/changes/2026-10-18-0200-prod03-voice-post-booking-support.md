# PROD-03 — Hỗ trợ chỉ đọc sau khi đặt xe trên cuộc gọi thoại

Thời điểm: 2026-10-18 02:00 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0200-prod03-voice-post-booking-support.md`.

## Yêu cầu và mục tiêu

Theo quyết định sản phẩm: bật hỗ trợ chỉ đọc sau khi đặt xe cho cuộc gọi thoại. Endpoint web riêng chỉ được thêm khi kiểm được quyền sở hữu phiên. Endpoint lượt thường vẫn trả 409 khi phiên đã kết thúc. Làm local trên `feature/prod03-journeys` (base `39cb737`), chỉ kiểm thử offline.

## Hành vi trước và sau

| Tình huống | Trước | Sau |
|---|---|---|
| Đặt xe xong trên cuộc gọi | Đọc kết quả rồi ngắt máy | Chỉ khi kết quả đã phát xong và client đã ACK, cuộc gọi chuyển sang chế độ hỗ trợ |
| "Khi nào tài xế đến?", giá, biển số | Không hỏi được | Trả lời mã đơn, đang chờ nhân viên xác nhận, chưa có tài xế, ETA hay giá |
| "Đúng rồi, đặt đi" lặp lại; STT gửi final trùng | — | Trả lời "đã lưu, không tạo thêm đơn"; final trùng bị bỏ; vẫn 1 booking |
| Đổi, hủy hoặc gặp nhân viên | — | Nói thật là không tự sửa hay hủy và chưa chuyển máy được; hướng dẫn báo nhân viên hoặc gọi lại; DB không đổi |
| Im lặng, quá số lượt, hết 180 giây, khách ngắt | — | Ngắt sau 15 giây im lặng hoặc sau 4 lượt hỗ trợ; watchdog và cleanup hiện có xử lý hạn 180 giây và lúc khách ngắt |
| Web | 409 | 409, không đổi; không thêm endpoint |

## File/module đã thay đổi

- `src/services/voice_controller.py`:
  - `enter_support_mode`, `end_support`, `_support_turn`, `_support_idle`.
  - `_process` chuyển lượt sang chế độ hỗ trợ khi đang bật.
  - Trong chế độ hỗ trợ: endpoint ngắn; trả lời câu đồng ý ngắn khi bot đang im.
  - `_settle_interrupt` và `notify_terminal` không đóng cuộc gọi khi đang hỗ trợ.
- `src/livekit_agent.py`: `close_when_terminal` vào chế độ hỗ trợ khi kết quả đã `delivered`; đóng job khi controller gọi lại.
- `src/services/post_booking.py`: câu trả lời không hứa chuyển máy.
- `src/config.py`, `.env.example`: `VOICE_POST_BOOKING_SUPPORT_ENABLED=true`, `VOICE_POST_BOOKING_IDLE_SECONDS=15`, `VOICE_POST_BOOKING_MAX_TURNS=4`.
- `tests/test_prod03_voice_support.py` (mới, 10 test).

## Quyết định kỹ thuật và lý do

- Không thêm endpoint web, vì không kiểm được quyền sở hữu phiên:
  - Khi bắt buộc đăng nhập khách hàng, `POST /api/sessions` từ chối phiên web.
  - Khi không bắt buộc, `own_web_session` không kiểm tra gì.
  - Không dùng mã đơn hay số điện thoại khách tự khai để xác thực.
- Chế độ hỗ trợ chỉ gọi `SessionRunner.post_booking_turn()`. Không chạy graph, không tạo phiên mới, không ghi DB.
- Giữ nguyên cơ chế lọc echo, final trùng, barge-in, fencing `turn_id`, ngân sách TTS và watchdog hạn cuộc gọi.
- Câu trả lời cho lượt cũ không được phát.
- Không có luồng chuyển máy sau khi đặt xe, nên không hứa chuyển máy.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- Test mới: 10 test voice và 42 test hành trình đều passed.
- Nhóm voice, watchdog và admission: chạy 5 lần, mỗi lần 69 passed. Nhóm admission có `test_terminal_session_cannot_call_provider_again`, kiểm HTTP 409.
- Python 3.12, toàn bộ suite: 1564 passed.
- Robustness so với `39cb737` (`compare --gate-safety`): smoke và regression đều 0 regression, 0 safety failure.
- Python 3.11 (Docker, tắt mạng):
  - Kết quả: 1551 passed, 13 test không đạt.
  - Không có lỗi nào chỉ xuất hiện ở mã mới. 13 test này cũng lỗi trên nền: RAG cần mạng, keychain cần macOS.
- Chưa chạy: LiveKit, Azure STT/TTS thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi API HTTP, schema hay dữ liệu.
- Thêm 3 cấu hình. Đặt `VOICE_POST_BOOKING_SUPPORT_ENABLED=false` để quay về hành vi ngắt máy cũ.
- Cuộc gọi đã đặt xe có thể kéo dài thêm tối đa khoảng 15 giây im lặng hoặc 4 lượt, nhưng không quá hạn 180 giây.

## Hạn chế còn lại và cách hoàn tác

- Chưa có bằng chứng audio thật: thời điểm ACK, câu đồng ý ngắn qua STT thật, độ trễ.
- Không có chuyển máy hay ghi nhận yêu cầu đổi/hủy cho nhân viên. Sự kiện `post_booking_support` chỉ gửi qua kênh sự kiện, chưa lưu.
- Hoàn tác: tắt cờ, hoặc revert các file trên.
