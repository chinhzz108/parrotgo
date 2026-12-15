# PROD-03 — Xác nhận lại đúng mục và câu đồng ý hủy tự nhiên

Thời điểm: 2026-10-18 01:11 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0111-prod03-journey-reconfirm-cancel.md`.

## Yêu cầu và mục tiêu

Rà soát 12 hành trình khách hàng trên mã `39cb737` (`release/product01-watchdog`) và sửa lỗ hổng chứng minh được có ảnh hưởng lớn nhất. Làm trong clone riêng `~/parrotgo-work/prod03`, nhánh `feature/prod03-journeys`. Chỉ kiểm thử offline, không gọi provider, không commit hay push.

## Hành vi trước và sau

| Hành trình | Trước | Sau |
|---|---|---|
| Sau câu tóm tắt, khách nói "Không, đổi sang xe 7 chỗ." | Xe đổi đúng, nhưng bot hỏi "Mình muốn đổi điểm đến sang địa chỉ nào ạ?" dù khách không nhắc địa chỉ | Giữ nguyên hai địa chỉ đã xác nhận, đọc lại tóm tắt với xe 7 chỗ; "Đúng rồi" tạo đúng 1 booking |
| Câu hỏi xác nhận hủy, khách đáp "Đúng, hủy đi." / "Có, hủy đi" / "Phải, hủy luôn" | Bị hiểu là không rõ (hoặc bị giữ như thông tin mới), bot hỏi lại mãi | Hủy đúng một lần, không có booking |
| "Không, đổi điểm đến." (chưa có giá trị mới) | Hỏi điểm đến mới | Không đổi |
| Câu đồng ý hủy khi câu hỏi chưa phát xong (barge-in) | Không quyết định gì | Không đổi |

## File/module đã thay đổi

- `src/core/nodes/state_reducer.py`: yêu cầu đổi (`change_info`) không mở lại các địa chỉ đã xác nhận khi lượt đó đã có giá trị mới cho một slot.
- `src/core/nodes/cancel_gate.py`: mẫu `CANCEL` nhận thêm "có/phải/đúng (rồi)" đứng trước "hủy". Khi cả câu là câu hủy, bỏ các slot do NLU tách nhầm từ câu đó.
- `tests/test_prod03_journeys.py` (mới, 9 test).
- `reports/prod03/pytest-py312.log`, `reports/prod03/pytest-py311.log`: bằng chứng kiểm thử.

## Quyết định kỹ thuật và lý do

- Sửa tại reducer và cổng hủy, là các lớp luật cố định. Không thêm lời gọi LLM. Reducer vẫn là nơi duy nhất quyết định slot và trạng thái.
- Chỉ bỏ slot khi toàn bộ câu khớp mẫu hủy. Mẫu này không chứa từ nào mang dữ liệu booking.
- Chưa sửa lỗi parser mock mất điểm đón trong câu "từ X đến Y" (hành trình 1). Lỗi chỉ thấy với parser mock và chưa đo trên NLU live.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- RED trước khi sửa: 5 failed, 4 passed trong `tests/test_prod03_journeys.py`. Sau khi sửa: 9 passed.
- Python 3.12, toàn bộ suite: 1521 passed. Nền: 1512 test, cộng 9 test mới.
- Robustness regression (`--addressbridge off`), so với nền `39cb737` bằng `compare --gate-safety`:
  - 0 regression, 0 missing, 0 safety failure.
  - Exit 0.
- Python 3.11.17 (Docker, `--network none`):
  - Kết quả: 1508 passed, 2 failed, 11 errors.
  - 11 test RAG cần tải model embedding và bị chặn mạng.
  - Test keychain cần macOS.
  - Bản nền chạy cùng môi trường lỗi đúng các test này, cộng 2 test lỗi do môi trường worktree.
  - Chưa có lần chạy 3.11 xanh hoàn toàn trong môi trường này.
- Chưa chạy: NLU/STT/TTS live, cuộc gọi LiveKit thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, cấu hình hay dữ liệu seed. Engine `model_v2` không bị ảnh hưởng vì nhánh reducer đã sửa không chạy với engine này.

## Hạn chế còn lại và cách hoàn tác

- Hành trình 1: parser mock bỏ điểm đón trong "từ X đến Y". Hành trình 11: sau khi đặt xong, phiên kết thúc nên không trả lời được "tài xế khi nào đến" (dispatch chưa tích hợp; câu trả lời hiện tại không bịa tài xế). Hành trình 12: "gần chợ" chỉ nhận câu hỏi chung "Xe đón mình ở đâu ạ?".
- Hoàn tác: revert hai thay đổi trong `src/core/nodes` và xóa file test mới.
