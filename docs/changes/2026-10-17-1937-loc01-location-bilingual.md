# LOC-01 — Thông tin vị trí và hội thoại tiếng Việt/tiếng Anh (mức văn bản)

Thời điểm: 2026-10-17 19:37 (giờ Việt Nam, UTC+7). Tên file: `2026-10-17-1937-loc01-location-bilingual.md`.

## Yêu cầu và mục tiêu

Mục tiêu: cải thiện xử lý vị trí và cho phép khách nói tiếng Anh mà không làm yếu các lớp an toàn booking.

- Base `1d7cfe3` (tree `492df77`).
- Làm trong clone riêng `~/parrotgo-work/loc01`, nhánh `feature/loc01-location-bilingual`. Không đụng int01 hay thư mục của tác nhân khác.
- Chỉ triển khai local và kiểm thử offline. Không gọi API thật, không commit, push hay deploy.

## Hành vi trước và sau

Kiểm chứng trên base (NLU/bản đồ mock, `ADDRESS_VERIFICATION_ENABLED=true`):

| Trường hợp | Trước | Sau |
|---|---|---|
| Khách nói tiếng Anh | Không có hỗ trợ: mọi câu trả lời tiếng Việt; "I want to go to Tran Quoc Hoan Street" bị hiểu là điểm đón | Trả lời bằng tiếng Anh |
| "Tôi muốn đi đường Trần Quốc Hoàn" khi điểm đón đã ở Hà Nội | Hỏi lại tỉnh/thành phố | Hỏi "đoạn nào trên đường…" |
| "Times City, tòa T5" | Mất "T5" | Giữ T5 làm chi tiết lối vào, `entrance_verified=false` |
| "Đón bác ở…" | Đại từ "bác" lọt vào địa chỉ | Đại từ không vào địa chỉ |
| "Cháu nói chậm lại nhé" | Bị hiểu là địa chỉ | Là lệnh điều khiển |
| "Bác không nhớ số nhà đâu" | Bị coi là không hiểu, câu hỏi lặp lại | Hỏi một địa điểm gần đó |

Ngoài ra sau thay đổi:

- Tên đường khách nói không dấu được đọc lại theo cách viết của provider khi khớp chính xác.
- Có phân loại bằng chứng vị trí.
- Có cờ STT hai ngôn ngữ, mặc định tắt.

## File/module đã thay đổi

- Mới:
  - `src/services/language.py`
  - `src/services/location_evidence.py`
  - `src/services/speech_profile.py`
  - `docs/BILINGUAL_VOICE.md`
  - `tests/test_loc01_location_bilingual.py` (24 test RED → GREEN)
  - `tests/test_loc01_hardening.py` (40 test)
- Sửa:
  - `src/core/state.py`: `response_language`, `language_switched`, `no_house_number`, `entrance_detail`, `entrance_verified`.
  - `src/core/nodes/extractor.py`: nhận diện ngôn ngữ; chuẩn hóa tiếng Anh chỉ khi `LLM_MODE=mock`; lượt chỉ đổi ngôn ngữ; nhận diện "không nhớ số nhà".
  - `src/core/nodes/action_policy.py`: hỏi lại câu đang chờ khi đổi ngôn ngữ; hỏi địa điểm gần đó.
  - `src/core/nodes/response_synthesizer.py`: câu trả lời và câu QA bằng tiếng Anh, lời xác nhận khi đổi ngôn ngữ, gợi ý chống lặp bằng tiếng Anh.
  - `src/services/booking_outcome.py`: kết quả tiếng Anh, không nói là đã có tài xế.
  - `src/services/driver_address.py`: `split_entrance()`, `_canonical_spelling()`.
  - `src/services/map_resolver.py`: tách lối vào khỏi truy vấn; tỉnh của địa chỉ còn lại chỉ làm gợi ý.
  - `src/services/templates.py`: đọc lại kèm lối vào, câu hỏi đoạn đường, câu hỏi địa điểm gần đó.
  - `src/services/nlu/rules.py`, `src/services/utterance.py`: đại từ xưng hô, lệnh nói chậm/nhắc lại tiếng Anh.
  - `src/livekit_agent.py`: STT dùng `stt_languages()`. Mặc định vẫn `vi-VN`.
  - `src/config.py`, `.env.example`: `VOICE_BILINGUAL_STT_ENABLED` (mặc định `false`), `VOICE_TTS_VOICE_VI`, `VOICE_TTS_VOICE_EN`.

## Quyết định kỹ thuật và lý do

- Không thêm lời gọi LLM. Ngôn ngữ và các luật đều là luật cố định. Câu trả lời tiếng Anh dùng đúng hành động policy đã chọn, nên logic booking không đổi theo ngôn ngữ.
- Chuẩn hóa tiếng Anh không phải bộ dịch: chỉ cho bộ phân tích luật khi chạy mock. NLU live nhận nguyên câu của khách.
- Bảng bí danh địa danh nhỏ và có kiểm soát.
- Tách lối vào chặt:
  - Chỉ áp dụng cho tòa/sảnh/tầng có mã và đứng sau tên địa điểm.
  - Bản rộng ban đầu đã làm hỏng 3 test (cổng cấp cứu Bệnh viện E, Lotte Center của PR-06M, smoke Vietmap) và đã được thu hẹp.
- Luật "không nhớ số nhà":
  - Chỉ áp dụng một lần, sau câu hỏi `clarify_address`, khi slot đang `needs_clarification` và đã có một phần địa chỉ.
  - Bản rộng ban đầu làm hỏng 9 kịch bản robustness `recovery_07_*` (bỏ qua bộ đếm thất bại và đề nghị hỗ trợ) và đã được thu hẹp.
- STT hai ngôn ngữ: plugin `livekit-plugins-azure` 1.8.6 hỗ trợ danh sách ngôn ngữ (Continuous LID). Chỉ nối sau cờ tắt; chưa đổi giọng TTS theo lượt.

## Kiểm thử

Offline, `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- RED → GREEN: `tests/test_loc01_location_bilingual.py` 19 RED / 5 xanh → 24 xanh.
  - Đã sửa một lỗi trong test: lượt "Yes" thừa sau khi booked gặp phiên đã kết thúc. Số bản ghi trong DB (= 1) vẫn kiểm idempotency. Không sửa assertion nào khác.
- `tests/test_loc01_hardening.py`: 40 xanh.
- Python 3.12 toàn bộ suite: 1487 passed.
- Nhóm riêng:
  - CONV-01: 63
  - PR-06M: 25
  - toàn bộ test địa chỉ/bản đồ: 226
  - booking: 150
  - hủy/idempotency: 88
  - PR-09: 134
  - BE-01/BE-02: 83
  - AUTH-01: 41
  - voice/web/model: 197
- Node 10/10. Secret scan 0 finding. `git diff --check` sạch.
- Robustness so với base cùng môi trường: giống hệt (smoke 100; regression 999/1, `correction_06` đã biết; an toàn 0). Không làm mới baseline.
- Benchmark offline 13 kịch bản (văn bản, không phải audio):
  - Đúng ngôn ngữ: 7 → 13.
  - Đạt mục tiêu: 3 → 13.
  - Câu hỏi tỉnh/thành phố không cần thiết: 9 → 1.
  - Booking: 1 → 2. Booking tiếng Anh nay hoàn tất, mỗi kịch bản đúng 1 bản ghi.
- Python 3.11 (Docker `python:3.11-slim`, `--network none`), chạy trên mã cuối: 2 lần toàn bộ suite, mỗi lần 1487 passed; nhóm LOC-01 64, CONV-01 63, AUTH-01 41, PR-09 134, PR-06M 25, booking 121 đều passed; cặp PR-07E 20/20.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi API, schema hay luật booking.
- Thêm trường state có giá trị mặc định; checkpoint cũ thiếu trường thì dùng mặc định tiếng Việt.
- Cờ mới mặc định tắt. Khách tiếng Việt không đổi hành vi (có test).

## Hạn chế còn lại và cách hoàn tác

- Chưa có bằng chứng audio: STT/TTS tiếng Anh, giọng đọc tên địa danh, độ trễ.
- NLU live (Cerebras/Gemini) với câu tiếng Anh chưa được đo.
- Bí danh địa danh mới có 4 mục.
- Chưa có công cụ báo giá.
- Hoàn tác: revert commit; các cờ để `false`.
