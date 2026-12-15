# Tối ưu độ trễ thoại

Luồng LiveKit hiện tại dùng bộ điều khiển ngắt lời và prepare/commit riêng.
Xem [hướng dẫn hiện tại](VOICE_INTERRUPTION.md) về audio mẫu, cấu hình,
ngắt lời, phục hồi ngữ cảnh và giới hạn số đo. Mốc commit dưới đây là lịch sử.

Mốc trước tối ưu: `c24e994`. Nhánh: `feature/voice-latency-optimization`.

## Những thay đổi đang áp dụng

- Câu đơn giản như chọn loại xe, số khách, đi ngay, xác nhận booking/hủy và yêu cầu đọc lại được xử lý bằng quy tắc khớp toàn câu. Câu có nhiều ý, phủ định kèm địa chỉ hoặc câu hỏi tiếp tục đi qua NLU theo ngữ cảnh. Có thể tắt các quy tắc mới bằng `LLM_FAST_PATH_ENABLED=false`.
- Client Gemini/Groq được tái sử dụng giữa các lượt. Prompt giữ thông tin khách và trạng thái đang hỏi, bỏ tọa độ/candidate payload không cần cho trích xuất. Không đổi model đang cấu hình.
- Gemini không tự gọi lần thứ hai khi timeout/lỗi mạng. Chỉ thử lại khi lỗi 400 xác định do tùy chọn thinking; lần thử lại dùng phần thời gian còn lại. `GEMINI_THINKING_BUDGET` mặc định không đặt để tránh ép cấu hình model chưa hỗ trợ.
- Cache Vietmap Autocomplete theo truy vấn có dấu và toàn bộ tham số khu vực; Place theo ref_id. TTL mặc định 300 giây, tối đa 256 mục/client. Không cache lỗi HTTP hoặc kết quả rỗng. Mỗi lần dùng vẫn kiểm tra phạm vi phục vụ, dựng địa chỉ và yêu cầu khách xác nhận. Thông tin bổ sung tạo khóa truy vấn mới.
- LiveKit dùng một bộ điều khiển lượt, gửi cập nhật giao diện độc lập với audio. VAD được tải trước và tái sử dụng. Nghi ngắt lời sau 200 ms hạ âm lượng, sau 500 ms chưa rõ ý tạm dừng; lời đệm được lọc theo ngữ cảnh.
- Thời gian chốt lượt: 350 ms cho xác nhận booking/hủy, loại xe và số khách; 650 ms cho địa chỉ và câu xác nhận có thể kèm sửa địa chỉ. Azure STT đặt khoảng im lặng phân đoạn 400 ms. Không cộng trực tiếp thời gian VAD với endpointing.
- Web dùng client HTTP TTS chung và chuyển tiếp audio theo luồng. Trình duyệt phát trực tiếp URL chứa ticket một lần, hết hạn sau 60 giây; nội dung địa chỉ không nằm trong URL. Cache audio chỉ cho câu mẫu cố định, tối đa 64 mục/8 MB, TTL 1 giờ. Audio chứa tên khách/địa chỉ không cache.
- Web giữ kết quả STT chưa chốt trong lượt đang nói và không gửi địa chỉ trong khi transcript mới còn chưa hoàn chỉnh. Chế độ Web Speech vẫn dừng nghe khi bot nói; LiveKit là chế độ hỗ trợ ngắt lời.

## Đo hiệu quả

Khởi động lại worker LiveKit và server Web, tải lại trang để nhận mã mới.

- `GET /api/latency`: p50/p95 của tối đa 200 mẫu gần nhất cho từng bước trong process server.
- Phản hồi `/api/sessions/{id}/turns` có `latency_breakdown_ms`: NLU, bản đồ, reducer, policy, dựng phản hồi, persistence và tổng lượt. Bước không chạy không xuất hiện.
- LiveKit ghi `turn_latency_ms` trong log. Metrics SDK cung cấp thời gian chốt lượt, nhận transcript, adapter TTFT và TTS TTFB. `voice_response_start` đo từ sự kiện khách hết nói đến sự kiện bot bắt đầu nói; đây là mốc phía agent, chưa bao gồm toàn bộ đường truyền tới loa khách.
- Worker LiveKit và Web là hai process riêng. API `/api/latency` chỉ phản ánh process Web; metrics LiveKit có first/useful audio và data channel, xem hướng dẫn hiện tại để diễn giải mốc VAD và browser.
- Console trình duyệt chế độ Web ghi `voice_response_start_ms`, từ lúc gửi câu khách đến sự kiện audio `playing`. Mốc này chưa bao gồm thời gian STT/chờ chốt câu trước khi gửi.

So sánh câu xác nhận, câu sửa địa chỉ, câu có cả điểm đón/đến và lỗi dịch vụ trên cùng mạng/provider. Đo riêng lượt đầu và các lượt tiếp theo; ghi lại p50/p95, lỗi trích xuất và số lần bot cắt lời quá sớm. Kiểm thử mô phỏng xác nhận hành vi nhưng không chứng minh độ trễ của Azure/LLM/Vietmap thật.

Chạy so sánh nhánh xử lý câu đơn giản với commit gốc bằng `python scripts/benchmark_voice_latency.py --baseline c24e994 --samples 12`. Script giả lập thời gian tạo kết nối 20 ms và gọi provider 80 ms, không truy cập mạng. Kiểm tra đã chạy: bản gốc gọi LLM 12 lần, bản tối ưu 0 lần; số đo thời gian mô phỏng không dùng làm cam kết tốc độ cuộc gọi thật.

## Watchdog và ngân sách mới

Xem [Agent resilience](AGENT_RESILIENCE.md) cho ngân sách core 8 giây/audio đầu 12 giây, RAG transport dùng lại, prefetch một đoạn, filler giọng chậm và metrics hữu ích mỗi lượt. Số đo browser/worker phải được đối chiếu; nghiệm thu tại loa chưa chạy.

## Xử lý sớm trước khi khách nói xong

Chưa bật speculative generation cho adapter hiện tại: `handle_turn()` cập nhật graph và có thể commit booking. Cấu hình LiveKit đặt rõ `preemptive_generation.enabled=false` để tránh chạy nhánh cập nhật trên lời khách chưa hoàn chỉnh. Muốn áp dụng bước này cần tách tác vụ dự đoán chỉ đọc, gắn phiên bản transcript, hủy kết quả cũ khi khách sửa và chỉ cập nhật/lưu sau khi chốt lượt. Các tối ưu ở trên không phụ thuộc vào speculative generation.

Hiện trạng ngày 15/10/2026: phạm vi bảy tỉnh/thành, chỉ đặt ô tô bốn/bảy chỗ, ngắt hẳn nội dung thường trên STT final, executor map ba worker và cơ chế gốc/alias có xác nhận. Cấu hình, catalog, giới hạn và nghiệm thu tại [VOICE_UPGRADE](VOICE_UPGRADE.md).

## Metrics thoại lưu bền (BE-01)

Bật bằng `VOICE_METRICS_ENABLED=true` (mặc định `false`); file `VOICE_METRICS_PATH` (production `/app/data/voice_metrics.sqlite3`, chung volume web/agent, tách khỏi DB booking). Mã: `src/services/voice_metrics.py`.

- Chỉ lưu `name`, `value_ms`, `recorded_at`; tên thuộc danh sách cố định (`SERVER_LATENCY_NAMES`, `CLIENT_LATENCY_NAMES`, `COUNTER_NAMES`). Không lưu transcript, địa chỉ, số điện thoại, id phiên hay key.
- Callback thoại chỉ đưa mẫu vào hàng đợi giới hạn (1000); một thread nền ghi theo lô (200), WAL, `busy_timeout` 100 ms, thử lại 3 lần. Hàng đợi đầy hoặc lỗi ghi: bỏ mẫu, không bao giờ raise vào luồng thoại/booking.
- `voice_metric_dropped` là marker event: tối đa một dòng mỗi lô ghi khi đã có mẫu bị bỏ từ lô trước. Số đếm marker không phải số mẫu bị bỏ (số chính xác chỉ nằm trong bộ nhớ process). Ghi marker là best-effort: marker có thể mất cùng lô ghi lỗi; process bị kill cứng (SIGKILL, OOM) mất mẫu và marker chưa flush.
- Khởi tạo: khi bật cờ, lần đầu gọi `default_metrics()` trong process chạy thiết lập SQLite đồng bộ (WAL + schema, thử lại có giới hạn). Ở worker LiveKit việc này diễn ra lúc tạo `VoiceController`, sau khi đã claim admission; tranh khóa file metrics có thể làm chậm khởi động thoại (tối đa khoảng 10,5 giây). Không chạy trong callback audio; không đổi admission.
- Giữ 24 giờ và tối đa 100.000 dòng; dọn định kỳ trong thread ghi. Tắt process: flush có giới hạn 1 giây.
- Mốc thật trong cùng process (`perf_counter`): `voice_vad_speech` (bắt đầu → hết nói), `voice_stt_final` (hết nói → final; khách còn nói thì không đo, sự kiện `stt_final` có `server_elapsed_ms=null`), `voice_endpoint`, `voice_first_audio`/`voice_useful_audio` (mốc server bắt đầu phát, không phải loa trình duyệt), `voice_barge_in_stop` (từ yêu cầu ngắt phía server → callback playout bị ngắt phía server; playout cũ bị bỏ qua; không chứng minh audio đã dừng ở loa khách, không phải độ trễ dừng do client xác nhận, ACK client không đóng khoảng này), `client_delivery_ack` (server lên lịch phát → server nhận ACK; có độ trễ mạng, không dùng đồng hồ trình duyệt). Thiếu mốc gốc: đếm `voice_metric_missing`, không đoán.
- Bộ đếm: ngắt/duck/pause/restore/hủy việc/phục hồi, `voice_stt_final_timeout`, `voice_stt_no_progress`, `voice_delivery_ack_missing`, `nlu_provider_{timeout,rate_limited,error}`. Metrics SDK LiveKit: `voice_ttfb`, `sdk_stt_duration`, `sdk_eou_delay`, `sdk_stt_transcription_delay`, `sdk_llm_ttft`.
- Đọc: `GET /api/latency` thêm khóa `voice` (`enabled`, `window_seconds`, `server`, `client_observed`, `counters`, trong đó `voice_metric_dropped` là số marker, không phải số mẫu bị bỏ; p50/p95 trên tối đa 5000 mẫu mới nhất mỗi tên trong 1 giờ). `/api/health` không đổi. Endpoint này vẫn bị Caddy chặn ở domain khách.
