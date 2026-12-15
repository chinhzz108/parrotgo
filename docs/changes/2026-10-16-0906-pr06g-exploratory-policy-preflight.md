# PR-06G: Chính sách exploratory & preflight

Thời điểm: 16/10/2026 09:06 (UTC+7). Tên file: `2026-10-16-0906-pr06g-exploratory-policy-preflight.md`.

## Yêu cầu và mục tiêu

Thống nhất `exploratory_review.py` làm tiêu chí READY. Phân biệt ba loại kiểm thử: connectivity, expected-action và location. Rà soát dataset, chạy preflight offline (Vietmap, cờ bật, môi trường staging, khóa SHA dataset), chạy regression. Không gọi live, không sửa `.env`, không commit.

## Hành vi trước và sau

**Trước:**
- Có hai tiêu chí exploratory với kết quả khác nhau.
- Approval ghi môi trường từ `APP_ENV`, mà evaluator luôn đặt là `local`, nên không thể khai báo staging.
- Metrics exploratory không nói rõ con số nào có ý nghĩa.

**Sau:**
- READY = 8 ca theo `exploratory_review` (6 dev, 2 holdout).
- `PARROTGO_EVAL_ENVIRONMENT` (local/staging; production bị từ chối) được gắn vào approval.
- `metrics.exploratory_scope` tách connectivity, expected-action và location; location chỉ tính ca có tọa độ.
- Dataset READY được khóa SHA `fc991bf4…fe33b`.

## File/module đã thay đổi

- `eval/address/evaluate.py`: `eval_environment()`, `EVAL_ENVIRONMENTS`, `exploratory_scope()`.
- `eval/address/README.md`: một dòng mô tả biến môi trường.
- `tests/test_exploratory_eval.py`: thêm 8 test.
- `reports/pilot-v4/pr-06g/`: `preflight.md`, `review.json`, `batch-01.ready.locked.jsonl`, pytest log/xml.
- Ngoài repo: `~/parrotgo-labels/proposals/labeling-batch-01.proposed-pr06g.csv` (đề xuất sửa cli-alley; chưa áp dụng).

Không sửa `exploratory.py`, `exploratory_review.py`, validator verified, CSV người dùng hay `src/`.

## Quyết định kỹ thuật và lý do

- Không thêm `staging` vào `APP_ENV` của ứng dụng (`src/config.py` chỉ nhận local/production), mà dùng nhãn riêng của evaluator.
- Không nâng hạng ca nào. Đưa thêm tập con 3 ca mà cả hai module đều READY làm phương án thận trọng.
- Sửa cli-alley chỉ là đề xuất ngoài repo; số 8 lấy từ chính lời khách.

## Kiểm thử

- Targeted: **86 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06g-full`: **746 passed, 0 failed, 0 skipped** (nền 738).
- Preflight offline:
  - dev: expected 12, conservative 14;
  - holdout: 4/4;
  - `PARROTGO_EVAL_ENVIRONMENT=production` bị từ chối.
- `git diff --check` đạt. SHA của CSV người dùng, `exploratory.py` và 9 artifact live cũ không đổi. Không tạo ledger approval.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Approval request giờ ghi `environment` theo `PARROTGO_EVAL_ENVIRONMENT`, mặc định `local`. Chưa từng có approval nào được ký, nên không ảnh hưởng gì.
- Không đổi API, DB, cấu hình ứng dụng.

## Hạn chế còn lại và cách hoàn tác

- 7/8 ca READY chỉ đo hành động; location chỉ có 1 ca.
- Nhãn environment là tự khai báo.
- Review thủ công do AI làm.

Hoàn tác:
1. Gỡ `eval_environment`, `exploratory_scope` (và 2 chỗ gọi) trong `evaluate.py`.
2. Gỡ 8 test PR-06G và dòng README.
3. Xóa `reports/pilot-v4/pr-06g/` và file đề xuất ngoài repo.
