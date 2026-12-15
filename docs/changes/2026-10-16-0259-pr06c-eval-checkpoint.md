# PR-06C: Live Evaluation Checkpoint & Request Efficiency

Thời điểm: 16/10/2026 02:59 (UTC+7). Tên file: `2026-10-16-0259-pr06c-eval-checkpoint.md`.

## Yêu cầu và mục tiêu

Audit 20 request của PR-06B và cải thiện evaluator để lưu checkpoint từng case, dừng an toàn khi hết budget, hỗ trợ preflight, dry-run và resume. Không gọi Vietmap live trong PR-06C.

## Hành vi trước và sau

Trước: evaluator không lưu checkpoint từng case, nên khi hết budget giữa chừng (PR-06B) kết quả bị dừng dở. Sau: có atomic request budget, preflight estimator, checkpoint/partial records, trạng thái `NOT_EVALUATED`, resume và dry-run.

## File/module đã thay đổi

- `eval/address/evaluate.py`: atomic request budget, preflight estimator, checkpoint/partial records, `NOT_EVALUATED`, resume và dry-run.
- `tests/test_address_eval.py`: test estimator, dry-run, budget exhaustion, concurrency, failed-attempt accounting và resume.
- `reports/pilot-v4/pr-06c/request-analysis.md`: audit 20 requests.
- `reports/pilot-v4/pr-06c/partial-evaluation.md`: partial result và hướng dẫn.

## Quyết định kỹ thuật và lý do

Kết quả audit dùng làm cơ sở cho thay đổi evaluator:

20 request gồm 11 Autocomplete và 9 Place Detail; tất cả trả HTTP 200; retry/fallback/timeout đều 0. 10 case hoàn chỉnh, case tiếp theo bị dừng giữa chừng, 5 case chưa chạy. Evaluation không đủ ngân sách vì development split có 15 case; estimator mới cho 30 expected và 45 conservative request. Exact duplicate không thể xác minh từ artifact cũ vì thiếu query/ref_id hash.

## Kiểm thử

- Targeted evaluator: **25 passed**.
- Full offline pytest: **685 passed, 0 failed, 0 skipped**; không gọi network live.
- `git diff --check`: đạt trước khi tạo báo cáo.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API ứng dụng, API key, billing, quota hoặc production DB. Dry-run không gọi network. Resume chỉ bỏ qua case checkpoint hoàn chỉnh trong cùng output; cache hit không được tính là HTTP request. Case `NOT_EVALUATED` bị loại khỏi accuracy.

## Hạn chế còn lại và cách hoàn tác

Người dùng cần xác nhận dataset/configuration cùng checkpoint, phê duyệt một ceiling mới nếu muốn chạy live, và kiểm tra quota/đơn giá Vietmap trong tài khoản. Không dùng holdout để tune. Không chạy live trong PR-06C. Hoàn tác bằng cách revert thay đổi ở `eval/address/evaluate.py`, `tests/test_address_eval.py` và các báo cáo PR-06C.

## Quyết định

**STOP / NO-GO cho live.** PR-06C chỉ hoàn thiện cơ chế và audit offline theo yêu cầu; không có quyền gọi thêm request live.
