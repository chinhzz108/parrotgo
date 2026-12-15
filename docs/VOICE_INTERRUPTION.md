# Độ trễ thoại và ngắt lời trên web

Cập nhật 15/10/2026: xem [delivery protocol 1, watchdog và checkpoint v4](AGENT_RESILIENCE.md). Voice eligibility cần server playout và ACK ứng dụng cho đúng lần phát; các mô tả chỉ dựa vào server hoàn tất ở phần lịch sử dưới đây chưa đủ điều kiện xác nhận mới.

LiveKit dùng `VoiceController` làm bộ điều khiển lượt duy nhất. SDK chạy
`turn_detection=manual`: VAD/STT vẫn nhận audio, nhưng không tự gọi LLM hoặc
chốt lượt. SDK interruption theo VAD được tắt, mỗi speech có allow_interruptions=false; controller vẫn ngắt qua session.interrupt(force=true). Đồng thời discard_audio_if_uninterruptible=false để STT tiếp tục nhận lời khách khi bot nói. Không chỉ tắt interruption mà bỏ mất audio đầu vào. Web Speech/HTTP tiếp tục là phương án dự phòng nghe và nói luân phiên.

Core lập `response_plan` để phát từng đoạn đáp án rồi tối đa một câu hỏi. Chỉ phần câu hỏi hoàn tất mới được đánh dấu đã nghe; filler/đáp án không xác nhận câu hỏi. Web Speech gửi response_id và trạng thái phát qua trường tùy chọn của turns. Nghe lại riêng từng phần, nói chậm và đáp án dài được mô tả trong [hành vi hội thoại](CONVERSATION_BEHAVIOR.md). Mặc định VAD/endpoint không đổi.

## Cấu hình và khởi động

Khởi động lại web và worker, tải lại trang sau khi cập nhật. `.env` và
`.env.example` đặt endpoint câu ngắn 350 ms, địa chỉ 650 ms, Azure STT im lặng
400 ms. Các tham số mới có mặc định:

| Biến | Giá trị | Ý nghĩa |
|---|---:|---|
| `VOICE_VAD_SILENCE_SECONDS` | 0.35 | Khoảng im lặng để VAD báo kết thúc nói |
| `VOICE_FILLER_DELAY_SECONDS` | 0.65 | Chờ trước khi phát một audio mẫu |
| `VOICE_DUCK_SECONDS` | 0.2 | Tiếng nói liên tục trước khi hạ âm lượng |
| `VOICE_PAUSE_SECONDS` | 0.5 | Tạm dừng nếu vẫn chưa rõ ý |
| `VOICE_RECOVERY_SECONDS` | 0.9 | Chờ im lặng trước khi phục hồi/hỏi lại |

Giữ 300 ms padding trước tiếng nói. Endpoint địa chỉ dang dở, như “đón tôi ở”
hoặc kết thúc bằng “phường”, kéo dài đến 2,5 giây; transcript tạm và tiếng nói
mới hủy timer cũ. Các ngưỡng VAD/STT/endpoint có thể chồng lấp, không cộng
chúng thành thời gian chờ tổng. Quy tắc này không phải model hiểu hoàn chỉnh
mọi khoảng nghỉ trong địa chỉ tiếng Việt.

## Phát audio và xử lý ngắt lời

Micro mở cả khi bot nói và xử lý, trừ khi khách tự tắt micro hoặc phiên đã kết
thúc. Trình duyệt bật AEC, noise suppression và AGC. Sau 200 ms nghi ngắt,
audio hạ khoảng 9 dB với ramp 60 ms. Sau 500 ms chưa rõ ý, output server tạm
dừng và giữ buffer. Tiếng nói rất ngắn không chốt thành lượt nếu STT không có
nội dung. Nội dung thông thường chỉ ngắt hẳn khi có STT final; partial chỉ ngắt với lệnh dừng rõ ràng. Xem [nâng cấp và nghiệm thu](VOICE_UPGRADE.md).

“Ừm”, “à”, “hiểu rồi” là lời đệm khi nói chồng bot. “Đúng rồi” sau khi câu hỏi
xác nhận phát xong là đầu vào hợp lệ. Câu có cả lời đệm và dữ liệu, như “ừm,
nhưng đổi sang bảy chỗ”, vẫn được xử lý. “Không” là phủ định, không bị lọc như
lời đệm. Quy tắc phụ chỉ bỏ tiếng vọng nhận dạng thành một cụm dài nguyên văn
của bot, bắt đầu bằng “dạ/em”; không dùng nó để nhận diện người nói.

Ngắt nhầm tiếp tục buffer cũ mà không chạy core. “Khoan” rồi im lặng hoặc lượt
ngắt không hiểu được phục hồi phần đáp án chưa phát và câu hỏi còn chờ, không thêm một câu hỏi phụ. Khi transcript phát dở khớp chính xác, phần đáp án đã nghe được bỏ khỏi recovery; câu hỏi phát dở được đọc lại đầy đủ.
Slots, focus và bộ đếm fallback không đổi cho những lượt này. Câu hỏi xác nhận
booking chưa phát xong không được phép chốt booking, kể cả lời xác nhận dài.
Câu hỏi được đánh dấu đã phát khi SpeechHandle hoàn tất không bị ngắt; transcript
đồng bộ lúc bị ngắt cập nhật phần lời thực sự đã phát để NLU không thấy lựa
chọn khách chưa nghe. Phản hồi và offset audio có mã lượt/phản hồi riêng.

Worker nạp trước ba câu mẫu Hoài My khi prewarm (giới hạn 5 giây). Nếu Azure
không sẵn sàng, thử nạp lại đầu phiên; cuộc gọi vẫn hoạt động bằng streaming
TTS. Cache PCM process-local chứa tối đa 64 câu/8 MB, tối đa 512 KB/câu;
không lưu tên khách hoặc địa chỉ. Các câu cố định còn lại được nạp đầu phiên.

Sau 650 ms từ lượt được chấp nhận, nếu chưa có phản hồi và khách không đang
nói, phát tối đa một câu mẫu đã cache. Không gọi TTS mới để câu giờ nếu cache
chưa sẵn sàng. Kết quả đến trước lúc mẫu phát sẽ hủy mẫu; mẫu đang phát được
đọc hết rồi nối đáp án. Audio mẫu không vào lịch sử nghiệp vụ, không đổi câu
hỏi và không khởi động timeout chờ khách. Thời lượng audio thực tế tùy giọng,
không coi độ dài câu văn là cam kết 0,5–1,2 giây.

## An toàn trạng thái khi hủy

`SessionRunner.prepare_voice_turn()` chạy graph trên checkpoint riêng với
persistence tắt. `commit_voice_turn()` kiểm tra token, phiên và phiên bản state
dưới khóa rồi mới lưu SQLite/cập nhật checkpoint chính. Ngắt lời làm token cũ
hết hiệu lực, vì hủy asyncio task không dừng được executor thread. Kết quả
provider đến muộn không được ghi hay phát. Ngắt trong lúc chuẩn bị giữ đầu vào
chưa commit, chỉ ghép khi câu mới có dấu hiệu bổ sung/sửa tiếp; audio mẫu/lời đệm không ghi DB.

Commit đã hoàn tất không bị rollback vì khách ngắt audio. Phiên đã booked,
canceled hoặc operator_required vẫn kết thúc theo quy tắc core hiện có. Chưa
bổ sung nghiệp vụ sửa/hủy chuyến đã booked hoặc chuyển sang realtime model.
`preemptive_generation` tiếp tục tắt; không xử lý nghiệp vụ trên transcript tạm.

## Đo và nghiệm thu

- Core giữ NLU/map/QA/persistence/turn_total. Worker có `voice_first_audio` và
  `voice_useful_audio`, phân biệt mẫu với đáp án; TTS giữ TTFB. Data channel có
  STT final, core start/end, playback scheduled/started/progress/finished.
- Web ping/pong đối chiếu đồng hồ, chọn RTT thấp nhất trong ba mẫu. Số đo phía
  browser ghi RTT/2 là độ bất định; không trừ clock server với `performance.now()`.
- Browser ghi `browser_stream_playing` và `browser_audio_detected` theo onset
  năng lượng trên remote track, kèm turn/response/kind. Đây là phép đo audio
  giải mã, không chứng minh thời điểm âm thanh tới tai khách. Mẫu nối sát đáp
  án không có khoảng im lặng có thể không tạo onset mới; không bịa số đo cho
  trường hợp đó. Clock chưa sẵn sàng thì duration là null.
- Mốc bắt đầu hiện là VAD báo kết thúc nói, có độ trễ phát hiện VAD; đo chính
  xác từ âm tiết cuối đến loa cần ghi và gán nhãn waveform trong buổi nghiệm thu.
- `/api/latency` chỉ tổng hợp process web, không phải worker. Chế độ `/testing`
  lưu browser evidence; console có onset của audio trong cuộc gọi bình thường.

Kiểm thử offline:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_voice_controller.py tests/test_voice_streaming.py tests/test_latency_booking.py -q -p no:cacheprovider --basetemp .tmp/voice-tests
node --check src/web/static/js/app.js
```

Các test kiểm tra resume/pause, echo transcript, lời đệm, stop rồi im lặng,
transcript chưa hoàn chỉnh/đến lặp, mẫu chỉ phát một lần, timeout sau audio,
không commit booking sớm, commit idempotent và thread cũ không ghi đè lượt mới.
Chúng không chứng minh chất lượng AEC hay tốc độ provider thật.

Nghiệm thu Chrome/Edge trên loa ngoài ở tải 1 và 4 phiên: tiếng bot vọng, TV,
người bên cạnh, tiếng xe/ho/va chạm; lời đệm và xác nhận ở biên câu hỏi; sửa địa
chỉ, ngắt rồi im lặng; ngắt khi tra bản đồ/phát mẫu/sát commit; lỗi STT/provider.
So sánh baseline cùng mạng/provider/thiết bị, tách cold/warm và loại lượt.
Mục tiêu: duck <=250 ms; stop <=500 ms trong >=95% ca rõ ý; ngắt nhầm <2%;
không mất context/phát kết quả cũ; p50 đáp án hữu ích giảm >=25%, p95 không
tăng; không tăng cắt sớm địa chỉ hoặc xác nhận sai. Đây là mục tiêu chưa đo.

AEC và các quy tắc transcript không bảo đảm phân biệt giọng khách với người
bên cạnh nói rõ. Nếu tập audio gán nhãn không đạt, bổ sung lọc giọng nền/model
adaptive như một bước nâng cấp riêng, không tăng ngưỡng VAD vô hạn.
