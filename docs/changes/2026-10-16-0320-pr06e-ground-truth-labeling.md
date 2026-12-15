# PR-06E: Ground truth labeling & review

Thời điểm: 16/10/2026 03:20 (UTC+7). Tên file: `2026-10-16-0320-pr06e-ground-truth-labeling.md`.

## Yêu cầu và mục tiêu

Chuẩn bị 30 ca để người dùng tự gán nhãn độc lập. Bổ sung luật kiểm tra nhãn. Kiểm tra và vá cơ chế approval cho live. Không gán nhãn thật, không gọi API live, không đổi key, không sửa `src/`, không commit.

## Hành vi trước và sau

**Trước:**
- Nhãn chỉ cần một người duyệt, và một dòng tự ghi `verified` vẫn được nhận.
- Không bắt buộc ghi nơi kiểm tra bằng chứng.
- Không phát hiện CONFIRM thiếu số nhà khách đã nói, hoặc cổng được nhắc mà chưa xác minh.
- Hai người duyệt cùng `case_id` bị coi là trùng lặp.
- Approval live chỉ là một chuỗi ref.

**Sau:**
- `verified` cần ít nhất 2 người duyệt khác nhau đồng ý; người duyệt bất đồng → ca bị loại. Bắt buộc `evidence_ref`.
- Luật cho số nhà, cổng (`UNVERIFIED` khi không có bằng chứng thấy được cổng) và `reviewer_notes` cho CLARIFY/NOT_FOUND/HANDOFF.
- Báo cáo readiness có `live_ready` cùng danh sách lý do chặn.
- Approval gắn với provider, SHA dataset, cờ, môi trường, trần và run ID. Approval và run ID chỉ dùng một lần.
- Có batch 30 ca và CSV với các cột người dùng yêu cầu.

## File/module đã thay đổi

- `eval/address/ground_truth.py`: cột CSV mới (`utterance`, `expected_category`, `evidence_ref`, `reviewer_notes`) kèm alias cho tên cũ; luật mới; `consolidate`; `--select`; readiness `live_ready`.
- `eval/address/evaluate.py`: `approval_request`, `verify_approval`, `claim_approval` mới; `--approval-file` thay cho `--approval-ref`; `approval_request.json` sinh khi chạy dry-run với `--plan-live`.
- Mới: `eval/address/batches/batch-01.json`, `eval/address/labeling-batch-01.csv`. Sinh lại `eval/address/labeling-template.csv` theo cột mới.
- `eval/address/README.md`, `docs/OPERATIONS.md`.
- `tests/test_ground_truth.py`: fixture có thêm `evidence_ref`; test approval của PR-06D viết lại theo cơ chế mới; thêm 20 test.
- `reports/pilot-v4/pr-06e/`: `labeling-guide.md`, `selected-cases.md`, `readiness-report.md`, pytest log/xml.

## Quyết định kỹ thuật và lý do

- Không có đáp án nào được tạo hay gợi ý từ kết quả Vietmap. Batch chỉ điền sẵn nhóm và split đề xuất (dữ liệu lấy mẫu), người duyệt được sửa.
- Các câu gần giống nhau xếp cùng split để tránh rò.
- Approval được kiểm tra trước khi import provider hay gửi request. Trần chỉ được hạ, không được nâng. `production` luôn bị từ chối.
- Thay đổi chỉ nằm trong evaluator và công cụ; không đụng code ứng dụng.

## Kiểm thử

- `tests/test_ground_truth.py tests/test_address_eval.py`: **68 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06e-full`: **728 passed, 0 failed, 0 skipped** (nền 708).
- Dry-run với `--plan-live` (cờ bật, 15 ca dev) không có key: sinh `approval_request.json` với `max_requests=35`. Không tạo ledger approval.
- `git diff --check` đạt. SHA-256 của 9 artifact live cũ không đổi.
- Chưa chạy: gán nhãn thật (việc của người dùng), Vietmap live (chưa được phép).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi API, DB, cấu hình production hay key.
- CLI evaluator: `--approval-ref` được thay bằng `--approval-file`. Chưa từng có run live nào dùng `--approval-ref`.
- CSV nhãn đổi tên cột; tên cũ vẫn đọc được qua alias.
- `GT_SCHEMA_VERSION` = 2.

## Hạn chế còn lại và cách hoàn tác

- 0 ca có nhãn thật.
- Approval: môi trường chỉ là `APP_ENV`; ledger chỉ local; không có chữ ký mật mã.
- PII dựa trên regex, vẫn cần người kiểm tra.

Hoàn tác:
1. Xóa `eval/address/batches/`, `eval/address/labeling-batch-01.csv`, `reports/pilot-v4/pr-06e/`.
2. Gỡ riêng các khối PR-06E trong `ground_truth.py`, `evaluate.py`, `tests/test_ground_truth.py`, README, `docs/OPERATIONS.md`.

Các file này chưa commit và còn chứa thay đổi PR-06D. Không dùng `git checkout`.
