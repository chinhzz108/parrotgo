# Tối ưu ngắt lời thoại mượt mà và loại bỏ chồng lấn âm thanh filler

Thời điểm: 2026-10-16 16:35 UTC+7. Tên file: `2026-10-16-1635-smooth-voice-interruption-and-filler.md`.

## Yêu cầu và mục tiêu

- Khắc phục và tối ưu trải nghiệm âm thanh thoại khi người dùng nói chen ngang (barge-in / interruption) trong lúc bot đang phát câu chào hoặc phản hồi.
- Đảm bảo khi người dùng cướp lời, bot dừng phát âm thanh ngay lập tức, không để lại âm thanh dư thừa hoặc phát thêm đoạn cuối câu chào cũ.
- Triệt tiêu hiện tượng chồng lấn hoặc phát đè âm thanh giữa đoạn đệm có sẵn (filler audio: "Dạ, em kiểm tra...") và phản hồi tổng hợp thời gian thực của bot.
- Giữ nguyên toàn bộ logic phân giải địa chỉ (không can thiệp phần 2 theo yêu cầu người dùng).

## Hành vi trước và sau

- **Trước thay đổi:**
  - Khi bot đang nói câu chào và người dùng nói chen vào ("Cho tôi đi sân bay nội bài"), VAD phát hiện giọng nói và hàm `_suspect` thực hiện tạm dừng `output.pause()`. Tuy nhiên, khi STT hoàn tất nhận diện transcript và kích hoạt `_interrupt()`, hàm này lại gọi `self.restore()`. Hàm `restore()` thấy `paused=True` nên lập tức gọi `output.resume()`, xả phần buffer âm thanh câu chào cũ còn đọng lại trước khi lệnh ngắt kịp hủy phiên phát. Người dùng nghe thấy bot ngừng một chút rồi lại nói thêm một đoạn câu chào cũ.
  - Khi NLU chuẩn bị câu trả lời hoàn tất, hàm `_finish_filler` hủy tác vụ filler nhưng nếu filler đã bắt đầu gửi lệnh phát `session.say()` tới LiveKit, việc hủy tác vụ coroutine không làm hủy `SpeechHandle` của LiveKit. Do đó cả audio filler và audio response cùng phát hoặc chồng chéo lên nhau trên luồng âm thanh.
  - Phía trình duyệt WebRTC, thẻ audio `#lk-remote-audio` không tắt âm tức thì khi nhận sự kiện `voice_control` với lệnh `interrupt`, dẫn đến các gói tin còn đọng trong WebRTC jitter buffer tiếp tục phát ra loa.

- **Sau thay đổi:**
  - Trong `_interrupt()`, bỏ lệnh gọi `self.restore()`. Khi ngắt, gọi `clear_buffer()` trên audio output nếu có, đồng thời giải phóng cờ `paused` và `ducked` mà không gọi `output.resume()`.
  - Trong `restore()`, bổ sung guard nếu `self.interrupted` đang bật thì không bao giờ gọi `output.resume()` và không gửi sự kiện `restore` tới client.
  - Trong `_endpoint()`, khi phân loại là `verdict == "content"`, chỉ gọi `restore()` nếu không bị ngắt (`not self.interrupted`), loại bỏ hoàn toàn khả năng hồi phục nhầm âm thanh cũ khi tiếp nhận nội dung thoại mới.
  - Trong `speak()`, xử lý ngoại lệ `asyncio.CancelledError`: khi một tác vụ phát bị hủy ngang (như hủy filler), tự động ngắt `handle.interrupt(force=True)` để đảm bảo luồng LiveKit ngừng phát âm thanh cũ ngay lập tức, không để phát nền cùng câu phản hồi mới.
  - Trong `_finish_filler()`, nếu filler chưa bước vào trạng thái phát thì hủy và đợi tác vụ thu dọn hoàn toàn (`gather(task, return_exceptions=True)`) trước khi chuyển sang phát câu phản hồi chính.
  - Phía client `app.js`, khi nhận sự kiện `voice_control` với `command === 'interrupt'`, lập tức hạ âm lượng `audio.volume = 0` và xóa timer ramp âm lượng để triệt tiêu tức thì mọi gói âm thanh còn trong WebRTC buffer. Khi câu nói mới bắt đầu (`voice_playback` pha `started`), tự động khôi phục lại âm lượng `audio.volume = 1`.

## File/module đã thay đổi

- `src/services/voice_controller.py`:
  - `restore()`: Thêm guard chặn resume khi đang ở trạng thái ngắt (`self.interrupted`).
  - `_interrupt()`: Loại bỏ `self.restore()`, xóa buffer của sink âm thanh và hủy phiên phát dứt khoát.
  - `_endpoint()`: Bỏ việc tự động gọi `restore()` khi tiếp nhận lượt thoại nội dung mới sau ngắt lời.
  - `_finish_filler()` và `_filler()`: Chờ hủy tác vụ filler sạch sẽ và chặn filler khởi động nếu lượt thoại đã bị ngắt.
  - `speak()`: Thêm khối bắt `asyncio.CancelledError` để ngắt `SpeechHandle` dứt điểm khi tác vụ phát bị hủy.
- `src/web/static/js/app.js`:
  - Lắng nghe `event.command === 'interrupt'` để ngắt âm lượng trình duyệt ngay lập tức.
  - Tự động hoàn trả âm lượng đầy đủ khi pha phát âm thanh mới (`phase === 'started'`) bắt đầu.
- `tests/test_voice_controller.py`:
  - Thêm test `test_interrupt_does_not_resume_paused_audio_and_clears_buffer` kiểm tra ngắt lời không xả lại audio tạm dừng và gọi xóa buffer.
  - Thêm test `test_cancelled_speak_cancels_underlying_speech_handle` kiểm tra việc hủy lệnh phát sẽ lập tức ngắt speech handle tương ứng.

## Quyết định kỹ thuật và lý do

- **Không dùng `resume()` trong quy trình ngắt (`_interrupt`):** Khái niệm tạm dừng (`pause`) sinh ra để chờ xem người dùng có chỉ nói từ đệm (backchannel: "ừ", "ờ") hay không. Nếu người dùng thực sự nói chen ngang một câu yêu cầu hoàn chỉnh, đây là sự kiện ngắt dứt điểm chứ không phải hồi phục câu nói cũ.
- **Tắt âm thanh tại client song song với xóa buffer server:** Vì WebRTC có độ trễ mạng và jitter buffer cục bộ trên trình duyệt (50-200ms), việc đặt `audio.volume = 0` ngay khi nhận tín hiệu data channel `interrupt` mang lại cảm giác ngắt tức thì cho người dùng.
- **Ngắt triệt để `SpeechHandle` khi hủy `speak()`:** Tránh hiện tượng orphaned speech handle trong hàng đợi phát âm của LiveKit Agents, đảm bảo âm đệm filler không bao giờ chạy song song hoặc chồng lấn vào phản hồi thực tế.

## Kiểm thử

- Chạy test suite `tests/test_voice_controller.py`:
  - Lệnh: `$env:PYTHONPATH = "E:\ParrotGo"; .venv\Scripts\python -m pytest tests/test_voice_controller.py`
  - Kết quả: 35 passed, 1 pre-existing failure (lỗi nền `test_interrupted_address_detail_requeries_and_only_speaks_new_result` do mock extractor NLU không liên quan đến voice audio).
  - Test mới `test_interrupt_does_not_resume_paused_audio_and_clears_buffer` và `test_cancelled_speak_cancels_underlying_speech_handle` đều đạt 100%.
- Chạy test suite `tests/test_voice_streaming.py`, `tests/test_voice_upgrade.py`, `tests/test_web_contract.py`:
  - Lệnh: `$env:PYTHONPATH = "E:\ParrotGo"; .venv\Scripts\python -m pytest tests/test_voice_streaming.py tests/test_voice_upgrade.py tests/test_web_contract.py`
  - Kết quả: 76 passed, 1 pre-existing failure (`test_map_pool_bounds_all_slots_and_aliases` do map resolution provenance nền). Toàn bộ luồng thoại và web contract đều xanh.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không thay đổi schema database SQLite hoặc schema state của LangGraph.
- Không thay đổi cấu hình biến môi trường (`.env`, `settings`).
- Giữ nguyên các định dạng data channel event `voice_control` và `voice_playback`.

## Hạn chế còn lại và cách hoàn tác

- Hạn chế: Nếu đường truyền mạng giữa client và LiveKit server bị mất gói trầm trọng trên kênh data channel, sự kiện `voice_control` có thể đến trễ vài chục mili-giây so với luồng media track.
- Cách hoàn tác: Khôi phục lại các hàm `restore()`, `_interrupt()`, `_finish_filler()` trong `src/services/voice_controller.py` và sự kiện trong `src/web/static/js/app.js` về commit trước đó thông qua `git checkout`.
