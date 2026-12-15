# PR-06K — Preflight đánh giá exploratory 6 ca development (CHƯA gọi live)

> Kết quả exploratory dùng nhãn AI-assisted, **không phải** độ chính xác thực tế.

## Hiện trạng

- **Git:** 24 file tracked đã sửa, 53 file chưa track. Không ghi đè file chưa commit nào ngoài test của chính PR-06H (xem mục "Thay đổi").
- **Ledger** (2 mục, đều đã dùng):

| approval_ref | run_id | Trần | Kết quả |
|---|---|---:|---|
| `PARROTGO-VIETMAP-DEV-20261016-02` | `exploratory-live-01-development` | 14 | 4 × 401 |
| `PARROTGO-VIETMAP-AUTH-20261016-01` | `exploratory-auth-smoke-01` | 2 | 2 × 200 |

- **Smoke run** (10:13:41, đã xác minh từ artifact):
  - Autocomplete 200 (398 ms), Place 200 (36 ms).
  - `cli-building_floor` → `correct_resolution`, khớp tọa độ trong 75 m.
  - **Quan sát:** tên được chọn là "Lotte Mart Hà Nội Center Phố Liễu Giai", tức **siêu thị bên trong tòa nhà**, không phải tòa Lotte Center. Đây là lỗi lẫn POI và cửa hàng bên trong (cùng loại với ca sân bay/sảnh). Metric chỉ chấm theo tọa độ nên không phát hiện được.

## Dataset

- `reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl`, SHA-256 **`fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b`** (khớp).
- 6 ca development: cli-regional_word, cli-generic_chain, cli-ambiguous_city, cli-building_floor, cli-fake, cli-conflict.
- Holdout (cli-old_province, cli-coffee_chain) bị loại bởi `--split development`.

## Tận dụng response của auth-smoke

**Không tận dụng.** Lý do:
- Checkpoint của smoke có fingerprint khác (`dataset_sha256` `f98c…` so với `fc99…`), nên `--resume` từ chối. Ghép tay record vào là thay đổi quy tắc, không được phép.
- TTL cache chỉ tồn tại trong tiến trình. Không có cache dùng chung giữa các run, nên không có response nào bị dùng lại âm thầm.

**Phương án thay thế (không khuyến nghị):** dataset 5 ca (bỏ building_floor) tiết kiệm khoảng 2 request, nhưng tạo SHA mới và khiến kết quả nằm rải ở hai run.

## Request

| | Số request |
|---|---:|
| Expected (1 Autocomplete + 1 Place mỗi ca) | **12** |
| Conservative (gồm fallback của cli-regional_word và cli-fake, +1 mỗi ca) | **14** |
| Trần đề xuất | **14** |

- Run 401 trước cho thấy cli-ambiguous_city và cli-conflict không gọi provider (resolver trả NOT_FOUND cục bộ). Vì vậy số thực tế có thể thấp hơn.
- Không có retry. Lỗi provider (401/403/429/5xx/timeout) tính 1 request, ghi `PROVIDER_*`, và **không** vào accuracy (PR-06I, có test).
- Hết trần thì dừng trước request kế tiếp và ghi partial report (completed / partial / not_started).

## Run mới & approval

- **Run ID:** `exploratory-live-02-development` (mới, chưa có trong ledger).
- **Approval request chưa ký:** `.tmp/exploratory-live-02-development/approval_request.json` (`max_requests=14`, `address_verification_enabled=true`, `environment=staging`, `evaluation_mode=exploratory`).
- Approval cũ không dùng được (đã nằm trong ledger; lệch run_id và trần).

Các bước ký và kiểm tra:

```sh
cp .tmp/exploratory-live-02-development/approval_request.json ~/parrotgo-approvals/exploratory-live-02-development.json
# điền approval_ref MỚI (ví dụ PARROTGO-VIETMAP-DEV-20261016-03) và approved_by
scripts/run_exploratory_live.sh --run-id exploratory-live-02-development --check-only ~/parrotgo-approvals/exploratory-live-02-development.json
scripts/run_exploratory_live.sh --key-source env-file --verify-key-only
```

Lệnh live (CHƯA chạy; chỉ chạy sau phê duyệt riêng):

```sh
scripts/run_exploratory_live.sh --run-id exploratory-live-02-development --key-source env-file \
  ~/parrotgo-approvals/exploratory-live-02-development.json
```

## Kiểm tra offline đã chạy

- Dry-run `--plan-live --max-requests 14`: `to_run` đúng 6 ca; expected 12, conservative 14.
- `--check-only`:
  - với yêu cầu chưa ký: STOP;
  - với approval fixture đã ký (file tạm, đã xóa): OK, ceiling 14, run_id khớp.
- `--verify-key-only --key-source env-file`: đúng 1 dòng, định dạng hợp lệ (không in giá trị).
- `.env` không đổi. Artifact của smoke run không đổi. Ledger vẫn 2 mục.

## Thay đổi

- `tests/test_vietmap_auth.py::test_wrapper_refuses_malformed_key_before_starting_the_evaluator`: trước đây test khẳng định thư mục run thật **không có** `metrics.json`. Giả định này sai từ khi smoke run thật tạo ra file đó. Nay test so SHA trước/sau, giữ đúng ý định "wrapper không tạo hay sửa metrics". Không nới lỏng assertion.

## Regression

- Targeted (7 bộ): **156 passed**.
- Toàn suite: **816 passed, 0 failed, 0 skipped** (`pytest-dev-preflight.log`).
- Lần chạy trước đó có 1 failure ở test chập chờn đã biết `test_voice_controller::test_interim_holds_endpoint_and_duplicate_final_is_ignored` (phụ thuộc timing, không liên quan).
- `git diff --check` đạt.

## GO/NO-GO

**GO có điều kiện** cho một run exploratory 6 ca, trần 14. Điều kiện:
1. Anh/chị ký approval mới;
2. `--check-only` báo OK;
3. Quota còn ≥ 14 và chi phí đã được chấp nhận;
4. Phê duyệt riêng cho đúng một run.

**NO-GO** cho mọi tuyên bố về độ chính xác thực tế.
