# PR-06G — Final safety gate (run development, 6 ca, trần 14)

> Đây là kiểm tra an toàn, **chưa phải** phê duyệt gọi API. Chưa gọi Vietmap live, chưa có approval nào được ký hay dùng (ledger `.tmp/address-eval-approvals.jsonl` chưa tồn tại).
> Kết quả exploratory **không phải** độ chính xác thực tế.

## Kết quả kiểm tra

| # | Hạng mục | Kết quả | Bằng chứng |
|---|---|---|---|
| 1 | Dataset SHA | `fc991bf4…fe33b` khớp, ở cả `reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl` và `.tmp/pr06g/…` | `test_dataset_sha_and_split_membership`, wrapper kiểm lại trước khi chạy |
| 2 | 6 ca development | cli-regional_word, cli-generic_chain, cli-ambiguous_city, cli-building_floor, cli-fake, cli-conflict | preflight `to_run` |
| 3 | Holdout không vào run | cli-old_province, cli-coffee_chain bị lọc bởi `--split development` | cùng test |
| 4 | Cờ chỉ áp dụng cho evaluator | `MAP_MODE=live`, `ADDRESS_VERIFICATION_ENABLED=true` là biến môi trường của **một tiến trình** do wrapper khởi chạy. Không ghi `.env`, không đổi cấu hình ứng dụng | `test_configure_keeps_process_key_and_isolates_everything_else` |
| 5 | `PARROTGO_DISABLE_DOTENV=1` và key | Chỉ chặn đọc `.env`. Settings vẫn đọc `VIETMAP_API_KEY` từ môi trường tiến trình | cùng test; `src/env_files.py` |
| 6 | Nạp key | Xem mục "Nạp key an toàn" bên dưới | `scripts/run_exploratory_live.sh` |
| 7 | Không DB/Redis/Web/LiveKit production | SQLite/admission/geo đều trỏ vào `.tmp/<run>`; `DASHBOARD_ENABLED=false`; stage resolver không tạo SQLite. Mô phỏng: 0 module redis/livekit/uvicorn/fastapi/`src.web`/`src.db.dashboard` được nạp. HTTP duy nhất là `maps.vietmap.vn/api/{autocomplete,place}/v4` | `test_simulated_live_run_stays_within_14_and_touches_only_vietmap`, probe |
| 8 | Hard cap 14 gồm fallback | Bộ đếm đặt ngay trước `httpx.get`, nên tính mọi request (Autocomplete, Place, fallback; timeout cũng tính). Request thứ 15 không bao giờ được gửi. Mô phỏng có fallback: 9 request (5 Autocomplete + 4 Place) ≤ 14 | test mô phỏng; preflight conservative 14 |
| 9 | Approval khớp | Evaluator so provider, SHA, cờ, `run_id`, environment, ceiling, mode, split. Lệch một trường → dừng, 0 request (6 test tham số). Wrapper kiểm thêm SHA/run_id/ceiling/chữ ký trước khi đọc key | `test_mismatched_approval_stops_before_first_request` |
| 10 | Partial report | Trần 5 (mô phỏng): dừng đúng ở 5. `results.jsonl` đủ 6 ca (ca chưa chạy là `NOT_EVALUATED`), `checkpoint.json` = `partial`, metrics chỉ tính ca hoàn tất | `test_budget_exhaustion_writes_partial_report_and_never_sends_request_15` |
| 11 | Test | Targeted **98 passed**. Toàn suite **758 passed, 0 failed, 0 skipped** (nền 746 + 12 test mới) | `pytest-final-gate.log` |

### Nạp key an toàn

Wrapper lấy key theo thứ tự:
1. `VIETMAP_API_KEY` đã có trong shell;
2. macOS Keychain, mục `parrotgo-vietmap-eval`;
3. hỏi ẩn (không hiện chữ khi gõ).

Cách xử lý key:
- Key được chuyển cho evaluator qua **stdin**, không qua dòng lệnh hay biến môi trường lúc khởi động. Vì vậy key không có trong history và không hiện ra trong `ps`.
- Không in key, không đọc `.env`, không đọc secret khác.
- Thiếu key → `STOP` trước request đầu tiên.
- Kiểm thử offline xác nhận key không xuất hiện trong `metrics.json`/`results.jsonl`.

**Giới hạn đã biết:** đường nạp key qua stdin trong wrapper **chưa được chạy thật**, vì chạy thật là gọi mạng. Mới kiểm cú pháp (`bash -n`) và chế độ `--check-only`.

## Hướng dẫn ngắn

**1. Tạo approval** (offline; chỉ tạo yêu cầu, anh/chị tự ký):

```sh
cd ~/Downloads/parrotgo-3
PARROTGO_DISABLE_DOTENV=1 ADDRESS_VERIFICATION_ENABLED=true PARROTGO_EVAL_ENVIRONMENT=staging \
.venv/bin/python -m eval.address.evaluate --cases reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl \
  --out .tmp/exploratory-live-01-development --split development --exploratory --dry-run --plan-live --max-requests 14
mkdir -p ~/parrotgo-approvals
cp .tmp/exploratory-live-01-development/approval_request.json ~/parrotgo-approvals/exploratory-live-01-development.json
open -e ~/parrotgo-approvals/exploratory-live-01-development.json   # điền approval_ref (mã MỚI) và approved_by; giữ nguyên các trường khác
scripts/run_exploratory_live.sh --check-only ~/parrotgo-approvals/exploratory-live-01-development.json
```

**2. Kiểm tra quota Vietmap:**
- Đăng nhập `https://maps.vietmap.vn` → mục quản lý API key / thống kê sử dụng.
- Ghi lại số request đã dùng **trước** khi chạy, kiểm tra hạn mức còn lại ≥ 14 và đơn giá.
- Giao diện console có thể khác; nếu không thấy mục thống kê, hỏi Vietmap. Repo không truy cập được tài khoản.

**3. (Tùy chọn) Lưu key vào Keychain** (hỏi ẩn, không vào history):

```sh
security add-generic-password -s parrotgo-vietmap-eval -a "$USER" -w
```

**4. Chạy live (chỉ sau khi duyệt):**

```sh
scripts/run_exploratory_live.sh ~/parrotgo-approvals/exploratory-live-01-development.json
```

**5. Kiểm tra số request thực tế:**
- Wrapper tự in số request (thực tế/trần), số theo endpoint, theo HTTP status, cùng disclaimer.
- Xem lại sau:
  ```sh
  .venv/bin/python -c "import json;g=json.load(open('.tmp/exploratory-live-01-development/metrics.json'))['meta']['live_guard'];print(g['actual_requests'],g['max_requests'],g['stop_reason'])"
  ```
- Theo từng ca: trường `provider_requests` trong `.tmp/exploratory-live-01-development/results.jsonl`.
- Đối chiếu với thống kê trên console Vietmap (lấy số sau trừ số trước).

**6. Dừng khẩn cấp:**
- Nhấn `Ctrl-C` trong terminal đang chạy. Evaluator dừng trước request kế tiếp, và lock được giải phóng trong `finally`.
- Nếu terminal treo: `pkill -INT -f "eval.address.evaluate"`.
- Sau khi dừng: `unset VIETMAP_API_KEY PARROTGO_EVAL_ALLOW_LIVE`.
- Nếu còn file `.tmp/address-eval-live.lock` khi không còn tiến trình nào: kiểm tra `ps` rồi mới xóa.
- Nếu nghi lộ key: thu hồi hoặc tạo lại key trên console Vietmap.
- Approval đã dùng không chạy lại được. Muốn chạy lại phải dùng `--out` mới và approval mới.
