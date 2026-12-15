# Tư vấn xe và địa điểm trong luồng đặt xe

Core trả đủ các câu hỏi rồi quay lại tối đa một câu hỏi đặt xe ngắn. Gợi ý khác slot được hoãn; gợi ý cùng slot có thể thay câu hỏi đang chờ khi đáp án được xác minh. Đáp án dài được chia đoạn và hoãn câu hỏi đặt xe. Xem [hành vi hội thoại](CONVERSATION_BEHAVIOR.md).

- Xe được nhắc trong câu hỏi không tự trở thành xe đã chọn. Số khách trong câu hỏi chỉ dùng để tư vấn; chỉ ghi vào chuyến khi khách cung cấp riêng hoặc yêu cầu ghi nhận.
- Tư vấn sức chứa dùng chung cấu hình `MAX_PASSENGERS_OTO_4_CHO` và `MAX_PASSENGERS_OTO_7_CHO` với kiểm tra đặt xe. Không tự chia nhóm thành nhiều chuyến.
- Câu hỏi về một loại xe chỉ nhận câu trả lời về loại đó. Giá và chính sách lấy từ FAQ được duyệt; câu trả lời theo loại xe được lưu trong metadata `answer_oto_4_cho` và `answer_oto_7_cho`.
- `pending_suggestion` chỉ lưu đề xuất đã mời chọn; `deferred_suggestion` chưa được mời không nhận “vâng”. Checkpoint cũ có cả xác nhận và gợi ý vẫn hỏi rõ trước khi cập nhật. Tên xe/yêu cầu đổi địa chỉ rõ ràng đi qua reducer và các bước xác minh hiện có.
- Địa điểm tra cứu chỉ được gợi ý khi xác định được một kết quả và kiểm tra được phạm vi phục vụ. Khi chưa có câu hỏi địa chỉ đang chờ và cả hai địa chỉ chưa xác nhận, khách chọn vai trò đón/đến. Khi cả hai đã xác nhận, bot không thêm gợi ý địa chỉ.
- Chấp nhận đề xuất địa điểm vẫn đi qua xử lý bản đồ, chi tiết đón/cổng và xác nhận địa chỉ. Chọn xe chưa xác nhận chuyến.
- Gợi ý được giữ trong lượt hỏi rõ hoặc nhắc lại; được bỏ khi xử lý, từ chối, không còn phù hợp hoặc khách chuyển nội dung. Câu hỏi/xác nhận trước đó chỉ được nhắc khi còn hiệu lực.

CLI, web và thoại dùng chung core. Metadata `has_pending_suggestion` cho phép câu đồng ý ngắn được chuyển vào core sau khi bot đọc xong câu hỏi, giữ nguyên quy tắc bỏ lời đệm khi khách nói chồng lên bot.

## Cập nhật dữ liệu

Chạy `python scripts/ingest_rag_policies.py --upsert` để đồng bộ seed và Chroma. Nếu không có `rag.md`, bộ sinh dùng quy tắc đã duyệt có cùng nguồn trong seed cho quy tắc hút thuốc hiện có; không tạo chính sách thay thế.

## Kiểm thử

`tests/test_booking_suggestions.py` kiểm tra nhiều lượt, phạm vi tư vấn, vai trò địa điểm, xác nhận mơ hồ và các adapter CLI/web/thoại. Kiểm thử FAQ kiểm tra giá theo loại xe và chính sách hành lý không giới thiệu loại xe khác; kiểm thử voice controller bảo đảm lời đồng ý chỉ được xử lý sau khi câu hỏi đã đọc xong.

Hiện trạng ngày 15/10/2026: phạm vi bảy tỉnh/thành, chỉ đặt ô tô bốn/bảy chỗ, ngắt hẳn nội dung thường trên STT final, executor map ba worker và cơ chế gốc/alias có xác nhận. Cấu hình, catalog, giới hạn và nghiệm thu tại [VOICE_UPGRADE](VOICE_UPGRADE.md).
