# PR-06N: Evaluation metric integrity

Thời điểm: 16/10/2026 11:28 (UTC+7). Tên file: `2026-10-16-1128-pr06n-metric-integrity.md`.

## Yêu cầu và mục tiêu

Sửa evaluator để không báo đúng khi hệ thống chọn sai thực thể, xác nhận thiếu thông tin, đưa lựa chọn sai nghĩa, hoặc từ chối ngoài vùng thay vì hỏi lại. Không đổi resolver/booking, không gọi live, không commit.

## Hành vi trước và sau

**Trước:**
- Mọi trường hợp không resolve với nhãn CLARIFY đều là `correct_clarification` (kể cả OUT_OF_AREA, lựa chọn sai).
- `correct_resolution` chỉ cần tọa độ trong tolerance.
- Số nhà được đọc từ lời đọc lại, vốn có thể chứa chữ của khách.

**Sau:**
- Mỗi record có `decision` (7 giá trị), `resolution` (check theo bằng chứng của provider), `invalid_options`.
- Outcome mới: `clarification_with_invalid_options`, `INSUFFICIENT_EVIDENCE` (ngoài mẫu số).
- OUT_OF_AREA với nhãn CLARIFY → `wrong_rejection`.
- Tọa độ không phải danh tính.
- Có `rescore_record` để chấm lại artifact mà không sửa file gốc.

## File/module đã thay đổi

- `eval/address/evaluate.py`: `decision_of`, `entity_match`, `resolution_checks`, `invalid_options`, `rescore_record`, `INSUFFICIENT`/`DECISIONS`; `score_case`, `compute_metrics`, `clarify_report`, `provider_error_record`, `not_evaluated_record`.
- Test:
  - `tests/test_metric_integrity_pr06n.py` (mới, 15);
  - `tests/fixtures/eval_history_pr06n.json` (bản sao kết quả 3 run);
  - `tests/test_address_eval.py`: 4 fixture thêm `name_tokens`, 1 assertion chặt hơn (cổng sai).
- `reports/pilot-v4/pr-06n/`: `metric-design.md`, `historical-reassessment.md` / `.json`, `regression-results.md`, log, pytest.

## Quyết định kỹ thuật và lý do

- Check định danh độc lập với resolver (hàm riêng trong evaluator), để không dùng logic của chính hệ thống để chấm hệ thống.
- Chỉ dùng ứng viên provider; lời đọc lại có thể chứa chữ của khách.
- Thiếu bằng chứng danh tính → INSUFFICIENT_EVIDENCE thay vì đoán.

## Kiểm thử

- Đỏ trước: 15 failed. Xanh sau: 15 passed.
- Regression 9 bộ: 195 passed.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06n-full`: **855 passed, 0 failed, 0 skipped**.
- `git diff --check` đạt. Artifact và ledger không đổi (SHA 19/19). Không gọi mạng.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- `metrics.json` có thêm khóa; khóa cũ giữ nguyên.
- Nhãn chỉ có tọa độ nay cho INSUFFICIENT_EVIDENCE thay vì correct_resolution.
- Cổng sai khi nhãn yêu cầu cổng nay là false_confident_match.
- Không đổi `src/`, `.env`, dataset hay CSV.

## Hạn chế còn lại và cách hoàn tác

- So khớp danh tính dựa trên token và danh sách từ mô tả.
- Nhãn vẫn là AI-assisted.
- Hành vi sau PR-06M chưa có run live.

Hoàn tác:
1. Khôi phục `eval/address/evaluate.py` và `tests/test_address_eval.py` từ bản sao lưu trong scratchpad của phiên (`pr06n/`).
2. Xóa test, fixture và báo cáo PR-06N.

Không dùng `git checkout`.
