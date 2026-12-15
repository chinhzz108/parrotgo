# PROD-03 — Hỗ trợ sau đặt xe, câu "từ X đến Y" và điểm đón mơ hồ

Thời điểm: 2026-10-18 01:47 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0147-prod03-complete-journeys.md`.

## Yêu cầu và mục tiêu

Tiếp tục PROD-03 trên `39cb737`, nhánh local `feature/prod03-journeys`. Giữ hai bản sửa trước (báo cáo `2026-10-18-0111-prod03-journey-reconfirm-cancel.md`). Có ba mục tiêu:

- Hỗ trợ trung thực sau khi đặt xe.
- Nhận đủ điểm đón và điểm đến trong câu "từ X đến Y".
- Hỏi đúng trọng tâm khi điểm đón mơ hồ.

Chỉ kiểm thử offline; không gọi provider, không commit, push hay deploy.

## Hành vi trước và sau

| Hành trình | Trước | Sau |
|---|---|---|
| Câu báo đặt xong | "Đã lưu… Mã đơn …" | Thêm: nhân viên điều phối sẽ xác nhận khả năng phục vụ, chưa có tài xế được phân công |
| Hỏi sau khi đặt ("tài xế khi nào đến", "giá", "biển số") | Phiên kết thúc, không có cách trả lời | `SessionRunner.post_booking_turn()` trả lời từ bản ghi đã commit: mã đơn, chờ nhân viên xác nhận, chưa có tài xế, ETA hay giá cuối |
| Xác nhận lặp lại sau khi đặt | (bị từ chối) | "đã lưu, không tạo thêm đơn", vẫn đúng 1 bản ghi |
| Đổi hoặc hủy đơn đã lưu | (bị từ chối) | Không sửa gì; đề nghị chuyển nhân viên (chưa có luồng sửa/hủy đơn đã lưu được kiểm chứng) |
| "Đặt xe 4 chỗ từ Times City đến sân bay Nội Bài lúc 7 giờ sáng mai." | Mất điểm đón | Có cả điểm đón và điểm đến, đúng chiều; vẫn hỏi xác nhận, không đánh dấu đã xác minh |
| "Gần chợ." / "Ở cổng bệnh viện." / "Gần cổng số 2." | "Địa điểm này thuộc tỉnh hoặc thành phố nào ạ?" | Hỏi một lần "gần chợ nào", "cổng bệnh viện nào", "cổng số 2 của địa điểm nào" |
| "Tôi không nhớ địa chỉ." | "Xe đón mình ở đâu ạ?", sau đó đề nghị hỗ trợ | Hỏi một lần một địa điểm dễ thấy gần đó; bộ đếm thất bại vẫn tính để đề nghị hỗ trợ đúng lượt như trước |

## File/module đã thay đổi

- `src/services/post_booking.py` (mới): phân loại câu hỏi sau khi đặt, trả lời chỉ từ bản ghi `bookings` (`status`, `dispatch_status`), chỉ đọc.
- `src/cli/runner.py`: `post_booking_turn()` (không chạy graph, không ghi checkpoint hay DB); `post_booking_turns` để kiểm tra.
- `src/services/booking_outcome.py`, `src/services/language.py`: câu báo đặt xong nói rõ cần nhân viên xác nhận; câu tiếng Anh cho câu hỏi mốc gần đó và mốc chung chung.
- `src/services/utterance.py`, `src/services/nlu/mock.py`: `clauses(text, join_routes=False)`; chỉ parser luật bật việc nối "từ X" với "đến Y".
- `src/services/vague_location.py` (mới): nhận diện cụm chỉ loại địa điểm, không tên riêng.
- `src/core/nodes/action_policy.py`: hỏi mốc chung chung một lần; hỏi địa điểm gần đó một lần khi chưa biết gì về điểm đón.
- `src/services/templates.py`: câu hỏi cho hai trường hợp trên.
- `src/core/nodes/state_reducer.py`: câu hỏi `nearby_landmark` dùng chung khóa đếm thất bại với câu hỏi điểm đón.
- `tests/test_prod03_journeys.py`: 42 test (9 test cũ, 33 test mới).
- `reports/prod03/`: log kiểm thử.

## Quyết định kỹ thuật và lý do

- `handle_turn` vẫn từ chối phiên đã kết thúc và HTTP vẫn trả 409. Hai test an toàn có sẵn (`test_admission`, `test_robustness_tool`) khóa hợp đồng này. Vì vậy hỗ trợ sau đặt xe là phương thức riêng, người gọi phải chủ động dùng. Không đổi API.
- Voice không đổi: controller vẫn kết thúc cuộc gọi sau câu báo đặt xong, nên watchdog 180 giây và xử lý ngắt kết nối giữ nguyên. Thông tin trung thực nằm ngay trong câu báo đặt xong.
- `dispatch_status` khác `not_integrated`/`pending` hoặc không có bản ghi: không mô tả trạng thái, chuyển nhân viên.
- Không đổi số mệnh đề mà NLU live dùng cho fast path. Việc nối mệnh đề chỉ áp dụng cho parser mock.
- Không tạo POI, không đặt `verified`. Câu hỏi mốc chỉ hỏi một lần, sau đó luồng làm rõ hoặc hỗ trợ hiện có xử lý tiếp.
- Bản đầu của câu hỏi `nearby_landmark` đổi khóa đếm thất bại, nên đề nghị hỗ trợ đến chậm một lượt. Robustness `recovery_07_*` (5 kịch bản) phát hiện lỗi này; đã sửa.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- `tests/test_prod03_journeys.py`: chạy trên nền `39cb737` được 33 failed, 9 passed; trên mã mới 42 passed.
- Python 3.12, toàn bộ suite: 1554 passed.
- Robustness (`--addressbridge off`), so với nền `39cb737` bằng `compare --gate-safety`: 0 regression, 0 safety failure.
  - smoke: 100/100.
  - regression: 999/1. Lỗi duy nhất là `correction_06` đã biết, giống nền.
- Python 3.11.17 (Docker, `--network none`):
  - Mã mới: 1541 passed; 13 test lỗi gồm 11 test RAG cần tải model qua mạng, 1 test keychain cần macOS, 1 test RAG fare.
  - Nền cùng môi trường lỗi đúng 13 test này, cộng 11 lỗi do môi trường worktree.
  - Kết luận: không có regression do mã nguồn.
- Chưa chạy: NLU/STT/TTS live, cuộc gọi thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi API HTTP, schema, cấu hình, dữ liệu seed hay vòng đời voice.
- Câu báo đặt xong dài hơn một câu.
- NLU live không đổi.

## Hạn chế còn lại và cách hoàn tác

- Web và voice chưa gọi `post_booking_turn`. Mở cho khách cần quyết định của chủ sản phẩm (đổi hợp đồng 409 và vòng đời cuộc gọi).
- Chưa có luồng sửa hoặc hủy đơn đã lưu; chỉ chuyển nhân viên.
- Câu tiếng Anh cho mốc chung chung không nhắc lại loại địa điểm.
- Hoàn tác: revert các file trên; xóa `post_booking.py`, `vague_location.py` và file test.
