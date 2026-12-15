# Sửa lỗi phát lặp 2 lần lời chào khi bắt đầu cuộc gọi

Thời điểm: 16/10/2026 18:32, Việt Nam UTC+7. Tên file: `2026-10-16-1832-sua-loi-lap-loi-chao-bot.md`.

## Yêu cầu và mục tiêu

Khắc phục lỗi bot tự động phát lại lời chào lần thứ 2 ("ParrotGo chào [Tên]. Xe đón mình ở đâu ạ?") ngay sau khi lời chào thứ nhất vừa kết thúc ở đầu phiên thoại LiveKit.

## Hành vi trước và sau

- **Trước**: Khi người dùng vào cuộc gọi, `controller.delivery.available` bị gán cứng là `False` ban đầu. Lời chào lần 1 được phát ra. Ngay sau đó, trình duyệt nhận track audio và gửi sự kiện WebRTC `voice_output_state: {available: true}`. VoiceController diễn giải việc chuyển đổi từ `False` sang `True` như một lượt "vừa bật lại loa sau khi mute" và kích hoạt coroutine `repeat_when_ready()`. Do lời chào 1 vừa dứt và cờ `question_delivered` chưa kịp nhận ACK từ trình duyệt qua mạng (độ trễ ~30-50ms), `repeat_when_ready()` lập tức kích hoạt phát lại lời chào lần 2. Ngoài ra, sau 10 giây im lặng người dùng chưa nói gì, timeout tiếp tục hỏi lại ngắn gọn "Xe đón mình ở đâu ạ?".
- **Sau**: `controller.delivery.available` được khởi tạo là `True` trong LiveKit agent (phù hợp với thực tế người dùng bắt đầu cuộc gọi có loa hoạt động bình thường). Sự kiện kết nối ban đầu `voice_output_state: {available: true}` không còn bị coi là sự kiện unmute đột ngột, lời chào chỉ phát duy nhất 1 lần. Đồng thời, `repeat_when_ready()` có thêm khoảng đệm 100ms chờ ACK trong trường hợp vừa dứt lượt phát bận.

## File/module đã thay đổi

- `src/livekit_agent.py`: Khởi tạo `controller.delivery.available = True` thay vì `False`.
- `src/services/voice_controller.py`: Bổ sung khoảng chờ ngắn 100ms trong `repeat_when_ready()` sau khi hết trạng thái bận để tránh đọc sai trạng thái `question_delivered` trước khi gói ACK kịp tới.
- `tests/test_agent_resilience.py`: Bổ sung kiểm thử đơn vị `test_livekit_connection_voice_output_state_does_not_repeat_greeting`.

## Quyết định kỹ thuật và lý do

- Client web vào cuộc gọi luôn bật loa mặc định (`speakerMuted = false`). Nếu client gặp lỗi autoplay hoặc người dùng chủ động tắt loa, client sẽ gửi `voice_output_state: available: false` ngay lập tức. Do đó, server khởi tạo `available = True` là nhất quán với vòng đời phiên thoại và loại bỏ false-trigger replay.

## Kiểm thử

- Chạy kiểm thử đơn vị hồi quy và resilience:
  `.venv\Scripts\python.exe -m pytest tests/test_agent_resilience.py -q`
  Kết quả: `29 passed in 13.53s`.
- Chạy kiểm thử luồng streaming giọng nói:
  `.venv\Scripts\python.exe -m pytest tests/test_voice_streaming.py -q`
  Kết quả: `8 passed in 9.73s`.
- Chạy kịch bản mô phỏng kiểm tra số lần gọi `session.say`: Kết quả giảm từ 2 lần (`['ParrotGo chào Quý khách. Xe đón mình ở đâu ạ?', 'ParrotGo chào Quý khách. Xe đón mình ở đâu ạ?']`) về đúng 1 lần duy nhất.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không thay đổi API HTTP, contract LiveKit hay cấu hình môi trường.
- Tương thích 100% với các tính năng recovery khi người dùng thực sự mute/unmute loa trong phiên gọi.

## Hạn chế còn lại và cách hoàn tác

- Nếu mạng WebRTC của client cực kỳ lag dẫn đến mất gói tin đầu tiên, WebRTC data channel vẫn có độ tin cậy (`reliable: true`).
- Cách hoàn tác: Khôi phục dòng 263 trong `src/livekit_agent.py` và dòng 342 trong `src/services/voice_controller.py`.
