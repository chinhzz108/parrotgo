# PR-05: Baseline và bộ công cụ đánh giá địa chỉ

Thời điểm: 16/10/2026 02:33 (UTC+7). Tên file: `2026-10-16-0233-pr05-address-evaluation.md`.

## Yêu cầu và mục tiêu

Pilot V4.1, PR-05 (nền PR-01..04, 637 pass). Thiết lập bộ đánh giá chất lượng địa chỉ tái lập được, xác định lỗi đến từ tầng nào trước khi sửa. Không sửa thuật toán production, STT/TTS, map provider; không migration; không gọi API trả phí.

## Hành vi trước và sau

Trước: chỉ có ma trận audit 11/10 (225 lượt, trạng thái công cụ, không có địa điểm kỳ vọng) và test đơn vị; không đo được recall/ranking/xác minh, không phân biệt tầng lỗi. Sau: có `eval/address/` với schema, runner hai stage (resolver/graph), metric tách theo loại lỗi, báo cáo và CSV phân loại; baseline synthetic. Ứng dụng không đổi hành vi (không file `src/` nào bị PR-05 sửa).

## File/module đã thay đổi

- `eval/__init__.py`, `eval/address/__init__.py`, `schema.py`, `evaluate.py`, `report.py`, `README.md` (mới).
- `eval/address/cases.example.jsonl` (18 ca synthetic), `cases.cli-audit-unlabeled.jsonl` (75 đầu vào do người kiểm thử soạn, chưa nhãn).
- `tests/test_address_eval.py` (mới, 14 test).
- `reports/pilot-v4/pr-05/`: `address-pipeline-audit.md`, `address-baseline.md`, `address-error-taxonomy.csv`, `baseline-{resolver,graph}.md`, `metrics-*.json`, `results-*.jsonl`, log/JUnit pytest.

## Quyết định kỹ thuật và lý do

- Quan sát resolver thật bằng cách bọc `vietmap_client.resolve_address` và `geo_cache.lookup_address` trong process đánh giá (gỡ sau mỗi ca), không thêm hook vào code production.
- Hai stage: `resolver` dùng `address_phrase` chuẩn để cô lập resolver khỏi NLU; `graph` chạy `SessionRunner` với NLU mock để đo lỗi trích xuất.
- Nhận dạng địa điểm theo ID hoặc khoảng cách tới tọa độ nhãn (khác provider ID vẫn khớp; trùng tên khác vị trí không khớp). Việc đọc lại mất tên được chấm riêng (tầng trình bày).
- Không có xác suất hiệu chỉnh; "tự tin" = trả địa chỉ mà không hỏi. Điểm xếp hạng không được dùng.
- An toàn: chỉ ghi dưới `.tmp/`; từ chối DB booking không tạm; live cần `--live` + `PARROTGO_EVAL_ALLOW_LIVE=1` + key; holdout bị `select_tuning_cases` từ chối; schema chặn số điện thoại/email và cấm gắn `verified` cho synthetic.
- Không tạo ground truth giả mạo dữ liệu thật: mọi ca có kỳ vọng đều `source_type=synthetic`, `label_status=synthetic_fixture`.

## Kiểm thử

- `tests/test_address_eval.py`: 14 passed (12 trường hợp yêu cầu + tích hợp resolver mock + kiểm tra PII/nhãn).
- Nhóm địa chỉ (eval, POI catalog, refinement, candidate filter/speech, AddressBridge service/resolver): 89 passed.
- Toàn suite `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr05-full`: **651 passed, 0 failed, 0 skipped**. Node 5/5. SHA `data/` không đổi; không gọi provider live.
- Baseline: xem `reports/pilot-v4/pr-05/address-baseline.md` (synthetic; kết luận chất lượng thật BLOCKED).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi `src/`, API, schema DB, seed, cấu hình hay lệnh chạy. Thư mục mới `eval/` không được ứng dụng import. Không có dữ liệu khách; 75 đầu vào audit là câu do người kiểm thử soạn.

## Hạn chế còn lại và cách hoàn tác

- 0 ca có nhãn người duyệt: mọi kết luận tần suất lỗi đều BLOCKED. Fixture mock (18 khóa) và catalog (2 địa điểm) không đại diện thực tế.
- Category, số nhà, cổng hiện không đánh giá được (resolver không trả trường so sánh, hoặc ca không resolve).
- E2E là mô phỏng; chưa đo STT.
- Chế độ live chỉ được viết sẵn, chưa chạy.

Hoàn tác: xóa `eval/`, `tests/test_address_eval.py`, `reports/pilot-v4/pr-05/` và báo cáo này. Không có thay đổi dữ liệu hoặc code ứng dụng cần khôi phục.
