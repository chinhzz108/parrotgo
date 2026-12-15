# PR-06E — Readiness report

Thời điểm: 16/10/2026 03:20 (UTC+7). Không gọi API live. Không đổi key. Không sửa code production (`src/`).

## Trạng thái dữ liệu

`report --csv eval/address/labeling-batch-01.csv` cho kết quả:

- 30 dòng, 30 ca, **0 ground truth hợp lệ**, 0 verified, 0 holdout hợp lệ, 0 dòng lỗi.
- `live_ready=false`. Lý do: thiếu nhãn ở mọi tiêu chí (≥ 30 ca, ≥ 10 verified, ≥ 6 holdout, đủ số ca cho từng nhóm).
- Batch có 6 ca house_number, 6 entrance, 5 poi, 4 admin_old, 4 duplicate_name, 3 landmark, 2 other. Development 24, holdout 6.
- Nhóm `street` không có ca nào trong batch. Nếu cần, lấy `cli-street_only` từ tập dự phòng.

## Validation (thêm trong PR-06E)

| Yêu cầu | Luật | Mức |
|---|---|---|
| Thiếu bằng chứng | `labeled`/`verified` cần `evidence_source` độc lập và `evidence_ref` (nơi đã kiểm tra) | lỗi |
| Địa điểm không xác định | CONFIRM cần tên + (tọa độ hoặc place_id). Chỉ có `field_visit` + tên thì vẫn hợp lệ nhưng có cảnh báo không chấm tự động | lỗi |
| CONFIRM thiếu thông tin quan trọng | Khách nói số nhà mà `expected_house_number` trống. CLARIFY/NOT_FOUND/HANDOFF không có `reviewer_notes` | lỗi |
| Cổng chưa xác minh | Khách nói cổng/sảnh/cửa mà `expected_entrance` trống. Tên cổng cụ thể mà không có bằng chứng `field_visit`/`street_imagery`/`official_map`/`operator_confirmed` → phải ghi `UNVERIFIED`. Cổng `UNVERIFIED` không được chấm | lỗi |
| Hai reviewer mâu thuẫn | Cùng `case_id`, khác người duyệt: khác action, không có địa điểm chung trong tolerance, hoặc khác số nhà/cổng/split → loại khỏi ground truth | lỗi |
| Verified | Cần ≥ 2 người duyệt khác nhau đồng ý. Một người tự ghi `verified` là lỗi. Một người hợp lệ → `labeled` | lỗi |
| Case trùng | Cùng `case_id` và cùng người duyệt | lỗi |
| Data leakage | Cùng lời nói (chuẩn hóa) xuất hiện ở cả hai split | lỗi |
| PII / không đưa vào Git | Regex số điện thoại, email, số 12 chữ số, biển số, "anh/chị + Họ Tên" (kể cả trong `evidence_ref`). Importer từ chối ghi nhãn `real_call`/`operator_labeled` vào repo ngoài `.tmp/` | cảnh báo + chặn `live_ready` / chặn ghi |

Mọi luật đều có test với dữ liệu synthetic (`tests/test_ground_truth.py`).

## Approval mechanism

**Lỗ hổng của PR-06D:** `--approval-ref` chỉ là một chuỗi dùng một lần. Approval không gắn với provider, dataset, cờ, môi trường hay run, nên một mã phê duyệt cho tập A, cờ tắt vẫn dùng được cho tập B, cờ bật. Trần request cũng không bị ràng buộc với số đã duyệt.

**Đã sửa (chỉ trong evaluator):**

1. `--dry-run --plan-live` sinh `approval_request.json`, gồm: `provider=vietmap_v4`, `dataset_sha256`, `address_verification_enabled`, `environment`, `max_requests`, `run_id` (= tên thư mục `--out`), `stage`, `split`. Hai trường `approval_ref` và `approved_by` để trống cho chủ dự án ký.
2. `--live` bắt buộc `--approval-file`. Evaluator so từng trường với run thực tế **trước khi import provider hay gửi request**.
   - Lệch bất kỳ trường nào → dừng.
   - `--max-requests` được thấp hơn trần đã duyệt, không được cao hơn.
   - `production` luôn bị từ chối.
3. Ledger `.tmp/address-eval-approvals.jsonl` ghi lại từng approval đã dùng. Cùng `approval_ref` hoặc cùng `run_id` không dùng lại được.

**Kiểm chứng:**

- Preflight thật (cờ bật, 15 ca dev) sinh ra request có `max_requests=35`, `run_id=pr06e-preflight`. Ledger không được tạo vì không chạy live.
- Test có cho từng trường lệch (provider, dataset, cờ, môi trường, run, split), trần bị nâng, production, thiếu trường, dùng lại ref/run, và live bị chặn trước khi gọi observer.

**Giới hạn còn lại:**

- `environment` lấy từ `APP_ENV`, mà evaluator luôn đặt là `local`, nên trường này chỉ phân biệt local và các môi trường khác. Approval chưa ràng buộc được với máy chạy.
- Ledger chỉ nằm trong `.tmp/` local, không chặn được lần chạy từ máy khác.
- Approval chưa có chữ ký mật mã; `approved_by` là tự khai.

Muốn chặt hơn thì cần một kho approval tập trung. Việc này ngoài phạm vi PR-06E.

## Kiểm thử

- Targeted: `tests/test_ground_truth.py tests/test_address_eval.py`, **68 passed**.
- Toàn suite (`LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`, `--basetemp=.tmp/pr06e-full`): **728 passed, 0 failed, 0 skipped**. Nền PR-06D là 708; thêm 20 test.
- `git diff --check` đạt. SHA-256 của 9 artifact live/báo cáo cũ không đổi. Log: `pytest-full.log` / `.xml`.

## GO/NO-GO

**NO-GO cho live evaluation** đến khi `report` trả `live_ready=true` **và** chủ dự án ký approval mới.

Bộ công cụ gán nhãn: **sẵn sàng** để người duyệt bắt đầu.
