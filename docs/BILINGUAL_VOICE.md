# Đặt xe tiếng Việt/tiếng Anh và thông tin vị trí (LOC-01)

## Đã có (mức văn bản, kiểm thử offline)

- `src/services/language.py`: chọn ngôn ngữ trả lời (`response_language` = `vi`/`en`).
  - Đổi ngôn ngữ khi khách yêu cầu rõ ("Can we speak Vietnamese?", "cho tôi nói tiếng Anh") hoặc khi câu nói rõ ràng là tiếng Anh (không dấu tiếng Việt, đủ từ tiếng Anh).
  - Câu ngắn như "yes/ok" và tên địa điểm đứng một mình không làm đổi ngôn ngữ.
  - Khi đổi ngôn ngữ, bot nhắc lại thông tin chuyến đã có rồi hỏi tiếp đúng câu đang chờ; slot giữ nguyên.
- Câu trả lời tiếng Anh dùng đúng hành động mà policy đã chọn. Tên riêng (địa chỉ, POI) giữ nguyên văn tiếng Việt, không dịch.
  - Kết quả booking bằng tiếng Anh nói rõ đây là yêu cầu đặt xe, chưa có tài xế.
  - Giá: không bịa; chưa có công cụ báo giá nên trả lời "chưa có báo giá".
- `normalize_english()`: một tập cố định câu tiếng Anh đặt xe được chuyển sang cách nói của bộ phân tích luật, cùng bảng bí danh địa danh có kiểm soát (Hoan Kiem Lake → Hồ Gươm, Hanoi Railway Station → Ga Hà Nội…).
  - Chỉ dùng ở đường luật/mock; NLU live nhận nguyên câu của khách. Đây không phải bộ dịch.
- Vị trí:
  - `split_entrance()` tách tòa/sảnh/tầng có mã, nhà ga, cổng đánh số (tiếng Anh), "lối vào chính/main entrance" đứng sau tên địa điểm thành `entrance_detail` (`entrance_verified=false`) thay vì đưa vào truy vấn bản đồ.
  - "cổng …" tiếng Việt vẫn dùng xử lý cổng hiện có; tên tòa nhà ("tòa Lotte Center") vẫn là địa điểm.
  - Tỉnh của địa chỉ còn lại đã xác nhận được dùng làm gợi ý tìm kiếm (không phải bằng chứng). Đường phố khi đã biết thành phố được hỏi "đoạn nào trên đường X…".
  - Khách không nhớ số nhà thì bot hỏi một địa điểm gần đó (một lần, chỉ khi đã có đường/địa điểm).
- `src/services/location_evidence.py` phân loại bằng chứng vị trí: `UNRESOLVED`, `AREA_ONLY`, `STREET_LEVEL`, `POI_LEVEL`, `ADDRESS_VERIFIED`.
  - Lối vào được báo riêng và không bao giờ nâng mức hay biến tọa độ thành ghim chính xác.
  - Điều kiện đặt xe vẫn là `address_ready`.
- Người lớn tuổi:
  - Đại từ "bác/cháu/ông/bà/cô/chú" sau "đón" không lọt vào địa chỉ.
  - "Cháu nói chậm lại nhé" và "speak more slowly" là lệnh điều khiển (tốc độ nói 0,85 đã có).

## Giọng nói hai ngôn ngữ: chưa bật, cần nghiệm thu live

- Hiện tại STT `vi-VN`, TTS `vi-VN-HoaiMyNeural` (`src/livekit_agent.py`). Browser fallback cũng `vi-VN`.
- `livekit-plugins-azure` 1.8.6 nhận `language=["vi-VN","en-US"]` và bật Continuous language identification (`AutoDetectSourceLanguageConfig`).
  - `src/services/speech_profile.py` và cờ `VOICE_BILINGUAL_STT_ENABLED` (mặc định `false`) đã nối vào STT của worker.
  - Chưa đo độ chính xác tiếng Việt, độ trễ hay chi phí khi bật.
- TTS dùng một giọng mỗi phiên. `VOICE_TTS_VOICE_EN` đã có cấu hình nhưng chưa đổi giọng theo lượt. Cần chọn giọng tiếng Anh, thử độ dễ nghe và độ trễ trên audio thật trước khi nối.
- `phrase_list` của plugin có thể dùng cho tên địa danh nhưng chưa dùng.
- Mọi kết quả trên là mức văn bản; không phải bằng chứng cuộc gọi hai ngôn ngữ.
