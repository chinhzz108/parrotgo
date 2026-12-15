# PR-06F: Review nhãn AI-assisted & exploratory evaluation

Thời điểm: 16/10/2026 04:05 (UTC+7). Tên file: `2026-10-16-0405-pr06f-exploratory-evaluation.md`.

## Yêu cầu và mục tiêu

Review 30 nhãn AI-assisted trong `labeling-batch-01.filled.csv`. Tạo chế độ đánh giá thăm dò tách khỏi đánh giá verified. Chuẩn bị dry-run và preflight. Không gọi live, không sửa `.env`, không nâng nhãn, không commit.

## Hành vi trước và sau

**Trước:** chưa có cách dùng nhãn AI-assisted. Validator chính thức từ chối toàn bộ 30 dòng.

**Sau:**
- `eval.address.exploratory review` phân loại 30 ca: 8 READY_EXPLORATORY / 15 NEEDS_EVIDENCE / 6 AMBIGUOUS / 1 INVALID. Lệnh này xuất ca `ai_assisted` (chỉ ghi dưới `.tmp/`).
- `evaluate --exploratory` chấm các ca này kèm disclaimer bắt buộc. Chế độ thường vẫn coi chúng là thiếu ground truth.
- Approval gắn thêm `evaluation_mode`.
- Gate verified/`live_ready` không đổi.

## File/module đã thay đổi

- `eval/address/exploratory.py`: **ghi đè** file có sẵn của người dùng. Xem mục Hạn chế.
- Mới: `eval/address/batches/batch-01.exploratory-review.json` (review thủ công của AI, chỉ làm trạng thái xấu đi).
- `eval/address/schema.py`: thêm `ai_assisted`, `EXPLORATORY_LABELS`, `has_exploratory_label`.
- `eval/address/evaluate.py`: thêm `--exploratory`, `evaluation_mode` trong fingerprint/approval/metrics/record, `EXPLORATORY_DISCLAIMER`.
- `eval/address/report.py`: in disclaimer khi chạy exploratory.
- Mới: `tests/test_exploratory_eval.py` (10 test).
- `reports/pilot-v4/pr-06f/`: `exploratory-readiness.md`, `case-review.md/.json`, `official-validator.md`, pytest log/xml.

## Quyết định kỹ thuật và lý do

- Transcript audit là output của hệ thống, nên không được coi là bằng chứng của đáp án.
- CONFIRM không có tọa độ không chấm được, nên xếp NEEDS_EVIDENCE.
- Exploratory chỉ nhận dataset toàn `ai_assisted` và output có tên rõ ràng, để không lẫn với verified.
- File người dùng chỉ đọc; SHA không đổi.

## Kiểm thử

- Targeted (`test_exploratory_eval`, `test_ground_truth`, `test_address_eval`): 77 passed, **1 failed**. Test fail là `test_ai_assisted_review_never_promotes_verified_status`, test có sẵn của module `exploratory.py` gốc mà tôi đã ghi đè.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06f-full`: **737 passed, 1 failed** (cùng test trên). Không xóa hay skip test.
- Validator chính thức trên file đã điền: 0/30 hợp lệ, `live_ready=false`.
- Exploratory offline mock: 6 ca dev chạy được.
- Dry-run/preflight không mạng: dev expected 12, tối đa 14 (cờ bật).
- `git diff --check` đạt. SHA của 9 artifact live cũ không đổi. Không tạo ledger approval.
- Chưa chạy: Vietmap live (chưa có approval).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi `src/`, `.env`, API, DB.
- Chế độ verified và gate live không đổi.
- Approval cũ không có `evaluation_mode` được hiểu là `verified`.

## Hạn chế còn lại và cách hoàn tác

- **Chưa giải quyết:** `eval/address/exploratory.py` gốc (không do tôi tạo) bị ghi đè. Bản dựng lại từ bytecode và file pyc gốc nằm ở scratchpad của phiên. Bước khôi phục bị hệ thống quyền chặn, cần người dùng quyết định.
- Review thủ công do AI làm, không độc lập.
- 7/8 ca READY là CLARIFY/NOT_FOUND.

Hoàn tác:
1. Xóa `tests/test_exploratory_eval.py`, `eval/address/batches/batch-01.exploratory-review.json`, `reports/pilot-v4/pr-06f/`.
2. Gỡ riêng các khối PR-06F trong `schema.py`, `evaluate.py`, `report.py`.
3. Khôi phục `exploratory.py` từ bản dựng lại.

Không dùng `git checkout` vì các file này chưa commit.
