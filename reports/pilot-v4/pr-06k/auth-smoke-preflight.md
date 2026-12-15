# Authentication smoke test — preflight (CHƯA gọi live)

0 HTTP request. Không tạo hay ký approval thay người dùng. Không đụng `.env` (SHA trước/sau trùng). Ledger vẫn 1 mục (run 401, approval `…-02`). Approval cũ bị từ chối cho run này (có test).

| Hạng mục | Giá trị / kết quả |
|---|---|
| Run ID | `exploratory-auth-smoke-01`. Chưa có trong ledger; thư mục chỉ có artifact dry-run |
| Dataset | `reports/pilot-v4/pr-06h/auth-smoke.locked.jsonl`: 1 ca `cli-building_floor` (development, `ai_assisted`, CONFIRM) |
| Dataset SHA-256 | `f98c4346f977bc589e46f831a2cf87965f633f6dec629efd588c60223ad77f77` |
| Request ceiling | **2**. Expected 2 (Autocomplete V4 + Place V4); 0 truy vấn fallback; retry 0 |
| Endpoint dự kiến | `https://maps.vietmap.vn/api/autocomplete/v4` rồi `https://maps.vietmap.vn/api/place/v4`. Mô phỏng HTTP giả: đúng 2 lời gọi theo thứ tự này. Nếu Autocomplete lỗi (401…) thì chỉ có 1 request |
| Cờ / môi trường | `ADDRESS_VERIFICATION_ENABLED=true`, `PARROTGO_EVAL_ENVIRONMENT=staging`, `MAP_MODE=live`, `LLM_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, `PARROTGO_DISABLE_DOTENV=1`. Chỉ áp dụng cho tiến trình evaluator |
| Production | SQLite, admission và geo nằm dưới `.tmp/<run>`; dashboard tắt; stage resolver không mở DB; không nạp module Redis, LiveKit hay Web (đã kiểm ở PR-06G, bộ test vẫn xanh) |
| Key (`--key-source env-file`) | `--verify-key-only` trên `.env` thật: **đúng 1 dòng, định dạng hợp lệ**. Giá trị không được in. Định dạng hợp lệ **không chứng minh** key còn hiệu lực |
| `--check-only` | Approval fixture đã ký (file tạm, đã xóa) → `check-only OK`. Approval request chưa ký → STOP (approval_ref/approved_by trống) |
| Dry-run | `to_run=['cli-building_floor']`, expected 2, conservative 2. Đã sinh lại `approval_request.json` |
| Lỗi provider | 401/403/429/5xx/timeout được ghi `PROVIDER_*`, không tính vào kết quả (PR-06I) |

## Thay đổi trong preflight

- Wrapper thêm `--verify-key-only`: đọc nguồn key đã khai báo, kiểm định dạng rồi thoát. Không cần approval, không chạy evaluator, không gửi request.
- Thêm 5 test cho chế độ này, 1 test từ chối approval cũ, 1 test mô phỏng smoke run.
- Toàn suite: **816 passed, 0 failed, 0 skipped** (`pytest-full.log`).

## Người dùng cần làm

1. Chép yêu cầu ra ngoài repo và ký:
   ```sh
   cp .tmp/exploratory-auth-smoke-01/approval_request.json ~/parrotgo-approvals/exploratory-auth-smoke-01.json
   ```
   - Điền `approval_ref` bằng một mã **mới**, ví dụ `PARROTGO-VIETMAP-AUTH-20261016-01` (không dùng `…-DEV-20261016-02`).
   - Điền `approved_by`. Giữ nguyên các trường khác.
2. Kiểm tra trước khi chạy:
   ```sh
   scripts/run_exploratory_live.sh --profile auth-smoke --check-only ~/parrotgo-approvals/exploratory-auth-smoke-01.json
   scripts/run_exploratory_live.sh --key-source env-file --verify-key-only
   ```
3. Xác nhận với chủ tài khoản (repo không kiểm chứng được):
   - Key trong `.env` (dòng hiện tại, sửa lúc 09:49) **chính là** key Active trên console. Đối chiếu bằng mắt vài ký tự cuối trên console; không dán vào chat.
   - Key đã bật Autocomplete V4 và Place V4.
   - Không có giới hạn IP/domain chặn máy này.
   - Quota còn ≥ 2 request; chi phí đã được chấp nhận.
4. Gửi phê duyệt riêng cho đúng một smoke run, trần 2.

## Lệnh chạy (CHƯA thực thi)

```sh
scripts/run_exploratory_live.sh --profile auth-smoke --key-source env-file ~/parrotgo-approvals/exploratory-auth-smoke-01.json
```

## Hạn chế còn lại

- Nguyên nhân 401 trước đó chưa được xác minh. Smoke test chính là phép kiểm tra.
- Đường live thật của wrapper chưa từng chạy sau khi sửa.
- Kết quả smoke chỉ chứng minh xác thực và kết nối, **không** đo chất lượng địa chỉ.
- Nếu vẫn 401: dừng; xem trường `error` (đã khử secret) trong `metrics.json` và kiểm tra console. Không thử key khác tự động.
