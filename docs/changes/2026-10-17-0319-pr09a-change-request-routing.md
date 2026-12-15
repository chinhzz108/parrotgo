# PR-09A — Định tuyến đúng yêu cầu "đổi sang/thành" loại xe, giờ, số người

Thời điểm: 17/10/2026 03:19 (Việt Nam, UTC+7). Tên file: `2026-10-17-0319-pr09a-change-request-routing.md`.

## Yêu cầu và mục tiêu

Sửa bug B1 (P1, audit PR-09): khi bot đang hỏi một địa chỉ, "Đổi sang xe 7 chỗ.", "Đổi sang 8 giờ sáng mai.", "Đổi thành 3 người." bị ghi vào slot địa chỉ. Chỉ đổi đúng slot khách nêu; "Đổi sang Hồ Gươm." vẫn đổi địa chỉ.

## Hành vi trước và sau

Trước: `focused_reply` dùng regex `(?:đổi|chuyển) (?:sang|thành) (.+)` và gán mọi nội dung cho slot địa chỉ đang được hỏi; nhánh này chạy trước fast path và LLM, nên xảy ra cả ở live. Kết quả: `pickup.raw = "xe 7 chỗ"`, loại xe/giờ/số người không đổi, bot hỏi tỉnh/thành. Sau: nếu phần sau "đổi sang/thành" có cụm loại xe hoặc số người, hoặc toàn bộ là biểu thức thời gian, `focused_reply` nhường cho trích xuất thông thường (fast path, mock hoặc LLM), nên chỉ slot đó thay đổi và địa chỉ giữ nguyên.

## File/module đã thay đổi

- `src/services/address_dialogue.py`: helper `_names_other_slot`; nhánh "đổi sang/thành" chỉ áp cho địa chỉ khi helper trả False.
- `tests/test_pr09a_change_requests.py`: 7 test (3 câu B1 end-to-end, đối chứng Hồ Gươm/Hoàng Mai, giữ pickup đã có, định tuyến ở mức extractor gồm câu kết hợp và ca biên).

## Quyết định kỹ thuật và lý do

Dùng lại `VEHICLE_PATTERN`, `TIME_PATTERN`, `NUMBER_TOKEN` có sẵn. Thời gian chỉ được nhận khi toàn bộ phần còn lại là thời gian (cộng buổi trong ngày), vì `TIME_PATTERN` khớp "mai" trong tên địa danh như "Hoàng Mai". Không trả kết quả rỗng: utterance đi tiếp xuống trích xuất thông thường; câu kết hợp như "Chuyển sang 7 chỗ, đón ở Hồ Gươm." được tách thành loại xe và pickup. Không đổi readiness, xác nhận, xác minh địa chỉ, service area hay booking.

## Kiểm thử

- Trước khi sửa: 5/7 test mới fail đúng lý do (giá trị bị gán cho `pickup`); 2 test đối chứng đạt.
- Sau khi sửa: 7/7 đạt.
- Python 3.12.12: targeted 12 file 347 passed; full 1103 passed.
- Python 3.11.17 (Docker `python:3.11-slim@sha256:e88e9763…`, arm64, `--network none`): targeted 347 passed; full 1103 passed ×2.
- Robustness smoke so với baseline: 0 regression, 0 safety failure; `correction_09_destination_confirmed` chuyển sang đạt. 10 ca `cancel_pending` "missing" giống hệt code gốc (B3, ngoài phạm vi). Baseline không đổi.
- Đường live chỉ kiểm tra với LLM bị chặn (không gọi provider): ba câu B1 không còn được gán cho địa chỉ trước LLM.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu, cấu hình, workflow hay robustness baseline. Lệnh "đổi sang/thành <địa điểm>" giữ hành vi cũ.

## Hạn chế còn lại và cách hoàn tác

Ở parser mock, "Đổi sang chiều nay." bị `DESTINATION_PATTERN` hiểu "sang …" là điểm đến (thuộc nhóm B4, PR-09C); ở live câu này tới LLM. Câu thời gian kèm từ khác ngoài danh sách (ví dụ "đổi sang khoảng tầm 8 giờ") vẫn được coi là địa chỉ như trước. Hoàn tác bằng cách revert `src/services/address_dialogue.py`, xóa test và báo cáo này.
