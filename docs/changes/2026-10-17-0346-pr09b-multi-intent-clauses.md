# PR-09B — Câu hỏi và yêu cầu đổi slot trong cùng một lượt nói

Thời điểm: 17/10/2026 03:46 (Việt Nam, UTC+7). Tên file: `2026-10-17-0346-pr09b-multi-intent-clauses.md`.

## Yêu cầu và mục tiêu

Sửa bug B2 (audit PR-09): "Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ." chỉ được trả lời câu hỏi, yêu cầu đổi xe bị bỏ. Một lượt phải vừa trả lời câu hỏi theo cấu hình, vừa ghi nhận yêu cầu, không đổi slot khác, không tạo booking khi chưa xác nhận.

## Hành vi trước và sau

Trước: `clauses()` không tách "…, cho tôi xe 7 chỗ" hay "…? Cho tôi xe 7 chỗ" vì "cho tôi (xe) 4/7 chỗ" không có trong `START` và `REQUEST`; cả câu bị coi là câu hỏi và nhánh chỉ-câu-hỏi trong `run_llm_extractor` trả `ask_question` không kèm cập nhật. Ngoài ra `BOUNDARY` tách "không cần"/"đừng"/"không" khỏi "đổi sang xe 7 chỗ", để lại một mệnh đề yêu cầu không còn phủ định. Sau: câu hỏi-trước được tách như câu yêu-cầu-trước (đã chạy đúng từ trước); kết quả trích xuất mang cả `questions` và cập nhật slot, một lần commit. Phần phủ định ở lại cùng mệnh đề nó phủ định.

## File/module đã thay đổi

- `src/services/utterance.py`: thêm "cho (tôi|mình|em) (xe|ô tô) 4/7 chỗ" vào `START` và `REQUEST`; negative lookbehind (không, cần, đừng, muốn) cho nhánh tách theo khoảng trắng của `BOUNDARY`.
- `tests/test_pr09b_multi_intent.py`: 11 test.

## Quyết định kỹ thuật và lý do

Kiến trúc đã hỗ trợ multi-intent (`turn_questions` + `turn_extracted_slots` + `clarification_response` trong một kết quả, một persistence commit); lỗi nằm ở bước tách mệnh đề trước LLM, nên sửa tại đó thay vì thêm cấu trúc mới ở action policy hay reducer. Mẫu mới bắt buộc có loại xe nên không cắt tên địa điểm; không thêm regex tách câu tổng quát. Ở live, các câu này được chuyển nguyên câu tới LLM như ca yêu-cầu-trước (đã kiểm tra với LLM bị chặn). Không đổi idempotency, voice epoch, state version, service area, xác minh địa chỉ hay xác nhận booking.

## Kiểm thử

- Trên code PR-09A (`06dc7f2`): 8/11 test mới fail đúng lý do; 3 ca đã đúng từ trước (yêu-cầu-trước, mệnh đề không rõ, tự sửa trong lượt). Sau khi sửa: 11/11 đạt.
- Python 3.12.12: targeted 271 passed; full 1114 passed.
- Python 3.11.17 (Docker `python:3.11-slim@sha256:e88e9763…`, arm64, `--network none`): targeted 265 passed; full 1114 passed ×2.
- Robustness smoke so với baseline: 0 regression, 0 safety failure; `correction_09_destination_confirmed` và `correction_10_vehicle_known` (ca B2) đạt. 10 ca `cancel_pending` "missing" như base (B3). Baseline không đổi.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu, cấu hình, workflow hay robustness baseline. `booking_request()` nay đúng với "cho tôi xe 7 chỗ", nên "Cho tôi xe 7 chỗ được không?" được xử lý như yêu cầu lịch sự (giống "chọn xe 7 chỗ được không?").

## Hạn chế còn lại và cách hoàn tác

Parser mock không hiểu phủ định "không cần đổi sang xe 7 chỗ" và vẫn trích xuất xe 7 chỗ (nhóm B4, PR-09C); ở live câu này tới LLM. Yêu cầu dạng khác ngoài loại xe đứng sau câu hỏi (ví dụ "…, đón tôi lúc 8 giờ") chưa được bổ sung trong PR này. Hoàn tác bằng cách revert `src/services/utterance.py`, xóa test và báo cáo này.
