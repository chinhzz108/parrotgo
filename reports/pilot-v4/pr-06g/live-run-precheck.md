# PR-06G — Precheck trước run live đã duyệt: STOP, chưa gọi Vietmap

Kết quả: **0 HTTP request.** Ledger approval chưa tồn tại. Không chạy holdout. Không tự chạy lại.

## Điều kiện

| # | Điều kiện | Kết quả |
|---|---|---|
| 1 | Giải thích mô phỏng trần 5 | Đạt (xem bên dưới) |
| 2 | Cache/fallback không vượt trần | Đạt |
| 3 | Key không lộ | **Lúc đầu không đạt**, đã sửa (xem bên dưới) |
| 4 | Approval hợp lệ, chưa dùng | **KHÔNG ĐẠT** |
| 5 | Quota và chi phí đã được chủ tài khoản kiểm tra | **CHƯA XÁC NHẬN** |

### 1. Mô phỏng trần 5 (HTTP giả)

5 request đã gửi; request thứ 6 bị chặn trước khi gửi.

| Ca | Trạng thái | Request |
|---|---|---:|
| cli-regional_word | complete | 3 |
| cli-generic_chain | complete | 2 |
| cli-ambiguous_city | complete | 0 |
| cli-building_floor | **partial**: lượt đặt request bị chặn, không gửi | 0 |
| cli-fake | **not_started** | 0 |
| cli-conflict | **not_started** | 0 |

- Tổng: **3 completed / 1 partial / 2 not_started**. Ba ca cuối đều có outcome `NOT_EVALUATED` và không nằm trong mẫu số.
- Outcome của 3 ca hoàn tất do phản hồi giả sinh ra, không có ý nghĩa chất lượng.
- PR-06G trước đây ghi "ca chưa chạy là NOT_EVALUATED" mà không tách partial với not_started. Bảng trên là phân loại đúng.

### 2. Cache và fallback

- Bộ đếm `reserve()` nằm ngay trước `httpx.get`.
- Cache hit trả về trước đó, nên không tốn request.
- Singleflight: tiến trình chờ không gửi request.
- Fallback chỉ là thêm lời gọi `resolve` → đi qua cùng bộ đếm.
- Không có retry.
- `--max-requests` không được vượt trần trong approval.

### 3. Key: hai lỗ hổng đã sửa

- macOS dùng bash **3.2**. Here-string `<<<"$key"` của wrapper sẽ ghi key ra một **file tạm**.
  → Sửa: dùng builtin `printf … |` (pipe, không file, không argv).
- `_git()` trong evaluator truyền toàn bộ biến môi trường, gồm `VIETMAP_API_KEY`, cho tiến trình con `git`.
  → Sửa: loại key khỏi env của tiến trình con.

Các kiểm tra khác:
- Không còn `<<<`, không có `set -x` hay `echo` key.
- Lời nhắc nhập ẩn chỉ in nhãn, không in key.
- Báo cáo và metrics không chứa key (có test).

Đã thêm test hồi quy cho cả hai lỗi.

### 4. Approval không hợp lệ

File `~/parrotgo-approvals/exploratory-live-01-development.json` có lỗi:
- `approval_ref` trống;
- `approved_by` trống;
- `address_verification_enabled=false`, trong khi phê duyệt yêu cầu `true`;
- `environment=local`, trong khi phê duyệt yêu cầu `staging`.

Nguyên nhân có thể: file được sinh từ dry-run chạy không có `ADDRESS_VERIFICATION_ENABLED=true PARROTGO_EVAL_ENVIRONMENT=staging`.

Tôi **không** tự sửa hay ký file này. Wrapper `--check-only` hiện báo đủ cả 4 lỗi.

### 5. Quota và chi phí

Repo không truy cập được tài khoản Vietmap. Lời phê duyệt không nói đã kiểm tra quota và chi phí.

## Kiểm thử sau sửa

- Targeted: **101 passed**.
- Toàn suite: **761 passed, 0 failed, 0 skipped** (`pytest-run-precheck.log`).
- `bash -n` và `git diff --check` đạt.

## Việc cần làm để chạy

1. Sinh lại approval request với đúng cờ:
   ```sh
   PARROTGO_DISABLE_DOTENV=1 ADDRESS_VERIFICATION_ENABLED=true PARROTGO_EVAL_ENVIRONMENT=staging \
   .venv/bin/python -m eval.address.evaluate --cases reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl \
     --out .tmp/exploratory-live-01-development --split development --exploratory --dry-run --plan-live --max-requests 14
   cp .tmp/exploratory-live-01-development/approval_request.json ~/parrotgo-approvals/exploratory-live-01-development.json
   ```
2. Tự điền `approval_ref` (mã mới) và `approved_by`.
3. Chạy `scripts/run_exploratory_live.sh --check-only ~/parrotgo-approvals/exploratory-live-01-development.json`, phải in `check-only OK`.
4. Xác nhận bằng văn bản đã kiểm tra quota (còn ≥ 14 request) và chi phí trên console Vietmap.
5. Gửi lại phê duyệt. Phê duyệt trước chỉ cho đúng một run; run đó **chưa** diễn ra.
