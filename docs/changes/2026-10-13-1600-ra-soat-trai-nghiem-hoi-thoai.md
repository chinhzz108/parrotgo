# Rà soát trải nghiệm hội thoại và làm rõ yêu cầu

Thời điểm: 13/10/2026 16:00 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Phân tích trải nghiệm nói chuyện với bot, đặc biệt ghép đáp án/câu hỏi/gợi ý và đầu vào nhiều ý. Chuyển yêu cầu mở thành tình huống, bằng chứng, mức ưu tiên và tiêu chí nghiệm thu.

## Hành vi trước và sau

Không sửa runtime. Xác nhận cơ chế ghép ba khối gây hai câu hỏi, đồng ý mơ hồ; tái hiện bỏ câu hỏi thứ hai, mất yêu cầu địa chỉ có “được không”, hiểu “Nói lại” thành địa chỉ và lỗi parser mock trong câu dài. Sau rà soát có đặc tả đề xuất cùng ma trận rủi ro, phân biệt lỗi tái hiện với phần chưa đo live.

## File/module đã thay đổi

- [Tài liệu rà soát](../CONVERSATION_UX_AUDIT.md): kết luận, tám tình huống tái hiện, ma trận bổ sung và yêu cầu đề xuất.
- [Bằng chứng lượt tổng hợp](../../reports/conversation-audit-20261013/probes.json): bảy kịch bản, chín lượt, chạy graph không persistence với dữ liệu tổng hợp.
- [Kết quả pytest](../../reports/conversation-audit-20261013/pytest.txt): kết quả kiểm thử liên quan.
- Báo cáo mới này; script tái hiện tạm ở `.tmp/conversation-audit/probe.py`.

## Quyết định kỹ thuật và lý do

Đánh giá trên working tree hiện tại, bảo toàn thay đổi sẵn. Chưa sửa hành vi vì yêu cầu là phân tích và làm rõ; chính sách mới cần thống nhất nghĩa của một quyết định mỗi lượt, cách giữ câu hỏi đang chờ và xử lý từng ý. Giữ reducer, revision, version/turn guard và commit SQLite. Không bỏ assertion hiện hữu để làm test xanh.

## Kiểm thử

Trước import đặt `PYTHONUTF8=1`, `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH` và `ADMISSION_DB_PATH` riêng dưới `.tmp/conversation-audit/`.

Lệnh `.\.venv\Scripts\python.exe .tmp/conversation-audit/probe.py` với `PYTHONPATH` là root: thành công, bảy kịch bản/chín lượt; lưu bằng chứng JSON. Đây là probe quan sát, không phải chín test có assertion.

Lệnh `.\.venv\Scripts\python.exe -m pytest tests/test_booking_suggestions.py tests/test_voice_controller.py tests/test_voice_streaming.py tests/test_nlu_recovery.py tests/test_latency_booking.py -q -p no:cacheprovider --basetemp=.tmp/conversation-audit/pytest-1557`: **78 đạt, 1 lỗi**, 10,80 giây. Lỗi `test_place_lookup_then_explicit_replacement_keeps_address_validation`: mong Hồ Gươm nhưng formatted là Hà Nội; cùng lỗi nền được báo trong tài liệu repo. Không sửa/skip test.

Chưa chạy toàn suite vì không thay implementation. Chưa gọi provider live, chưa bật RAG/đánh giá retrieval, chưa nghe/đo STT-TTS/AEC; test offline không chứng minh tốc độ hay khả năng nghe hiểu thực tế.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi code runtime, HTTP API, import, schema SQLite, seed, cấu hình provider hoặc lệnh khởi chạy. Graph probe tắt persistence, không ghi booking vận hành; không đưa key, dữ liệu khách thật hay transcript vận hành vào báo cáo.

## Hạn chế còn lại và cách hoàn tác

Không cam kết tìm hết mọi tình huống hội thoại. Lỗi parser mock cần xác minh riêng với live; lỗi tách câu trước provider có bằng chứng code nhưng cần nghiệm thu biến thể. Đặc tả chỉ là đề xuất, chưa triển khai. Hoàn tác bằng xóa riêng tài liệu/báo cáo/bằng chứng của đợt này; không reset working tree hoặc xóa bằng chứng cũ.
