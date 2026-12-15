# Chốt booking và giao kết quả

Thay đổi local ngày 16/10/2026; cần phát hành đồng bộ Web/worker, chưa tự deploy.

## Lưu và đọc kết quả

SQLite chọn/tái sử dụng booking_id và render lời thành công cùng response_plan trong giao dịch lưu booking, transcript và checkpoint. Chỉ trả kết quả sau commit. Lỗi commit giữ trạng thái xác nhận và đường thử lại; khôi phục dùng booking_id cũ, không tạo booking mới.

VoiceController theo dõi riêng kết quả terminal, lần phát bằng response/segment/playback ID và ACK nhận kết quả trên giao diện. Worker chờ lời chốt hoàn tất và ACK rồi mới shutdown/release admission. Timeout không tiến triển dùng VOICE_CLOSE_TIMEOUT_SECONDS hiện có; audio đang tiến triển được gia hạn. Lỗi TTS không đổi booking đã commit và được hiển thị bằng chữ. ACK chỉ chứng minh ứng dụng đã nhận kết quả, không chứng minh khách đã nghe tại tai.

Sự kiện data mới `booking_result` chứa result_id, session_id, booking_id, booking_status, text. Client trả `booking_result_ack` với result_id và booking_id. `turn_event.booking_state` bổ sung booking_id/booking_status. HTTP giữ endpoint và schema cũ. Client cũ không ACK sẽ tới timeout; không bypass guard xác nhận booking.

Giao diện giữ mã đơn và thông báo thành công sau disconnect, có nút sao chép/đặt mới. Không tự tạo đơn khi kết nối đứt. Kết quả chưa nhận được không được suy ra là thành công. Không thêm dữ liệu khách vào localStorage.

Log `terminal_delivery` chỉ chứa stage, turn_id, result_id và reason. Dùng các mốc terminal_committed, terminal_tts_scheduled, terminal_playout_finished, terminal_delivery_timeout, terminal_shutdown để đối chiếu; không log nội dung lời khách hoặc địa chỉ.

## Địa chỉ toàn quốc

Phục vụ tất cả tỉnh/thành Việt Nam trong danh mục chuẩn hóa hiện có. Thiếu tỉnh/thành là cần làm rõ, không phải ngoài vùng. Địa chỉ cùng tên ở nhiều tỉnh phải hỏi lại; không tự mặc định Hà Nội. Provider nhận địa chỉ gốc trước; chỉ giản lược tối đa một lần khi không có kết quả hoặc chỉ có ứng viên hành chính, giữ chung ngân sách request/deadline của lượt.

Giữ raw riêng với search query. Tên phường trùng tên đường không làm mất số nhà; đồng thời không ghép số nhà vào tâm phường. Chỉ dùng số nhà khách cung cấp sau khi xác minh đường/POI phù hợp. Các nhánh selected candidate và AddressBridge cũng giữ guard này.

## Kiểm chứng

`tests/test_booking_nationwide.py` kiểm tra SQLite/idempotency/restore, delivery, địa chỉ và phân loại harness; `node tests/test_booking_result.cjs` kiểm tra UI sau disconnect. Chạy suite offline với mock/mock, RAG tắt và SQLite/basetemp riêng trong .tmp.

`python scripts/rerun_live_15.py --run-id RUN_ID` chạy fixture offline; thêm `--live` dùng provider/model từ run gốc cho đúng 15 ID đã audit. Không thay câu mục tiêu/oracle gốc. Kết quả có setup_status, target_status và failure_categories; comparison.md/json tách setup_failed, target_not_run, target_assertion_failed. Cassette chỉ replay khi request khớp chính xác. Kiểm thử văn bản không thay cho nghiệm thu audio trên trình duyệt/loa thật.
