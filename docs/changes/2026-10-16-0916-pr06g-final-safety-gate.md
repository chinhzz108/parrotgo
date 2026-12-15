# PR-06G: Final safety gate cho run exploratory development

Thời điểm: 16/10/2026 09:16 (UTC+7). Tên file: `2026-10-16-0916-pr06g-final-safety-gate.md`.

## Yêu cầu và mục tiêu

Kiểm tra an toàn cuối cùng trước khi xin phê duyệt riêng cho run Vietmap exploratory: 6 ca development, trần 14 request. Không gọi live, không dùng approval cũ, không sửa `.env`, không commit.

## Hành vi trước và sau

**Trước:**
- Lệnh live phải gõ tay.
- Key phải export vào shell (dễ lọt vào history hoặc tiến trình con).
- Chưa có mô phỏng end-to-end chứng minh trần, approval và partial report trên đúng dataset khóa.

**Sau:**
- `scripts/run_exploratory_live.sh` kiểm SHA dataset, chữ ký/`run_id`/trần trong approval, rồi mới lấy key (shell → Keychain → hỏi ẩn).
- Key được chuyển qua stdin. Wrapper in số request thực tế.
- Có `--check-only` để kiểm tra mà không đọc key.
- Có 12 test mô phỏng offline cho đường live.

## File/module đã thay đổi

- `scripts/run_exploratory_live.sh` (mới).
- `tests/test_live_safety_gate.py` (mới, 12 test).
- `reports/pilot-v4/pr-06g/final-safety-gate.md`, `pytest-final-gate.log/.xml`.

Không sửa evaluator, validator, CSV, `src/` hay `.env`.

## Quyết định kỹ thuật và lý do

- Chuyển key qua stdin thay vì đối số hay biến môi trường lúc khởi động, để không hiện trong `ps`/history.
- Wrapper chỉ kiểm phần chắc chắn (SHA, run_id, trần, chữ ký). Mọi ràng buộc khác vẫn do evaluator kiểm trước request đầu tiên.
- Mô phỏng thay `_get_http_client` bằng HTTP giả, có trường hợp fallback, để đo trần mà không cần mạng.

## Kiểm thử

- `tests/test_live_safety_gate.py`: 12 passed.
- Targeted (cùng `test_exploratory_eval`, `test_address_eval`, `test_ground_truth`): **98 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/gate-full`: **758 passed, 0 failed, 0 skipped** (nền 746).
- Probe (đã xóa sau khi chạy): mô phỏng dùng 9/14 request; không nạp module redis/livekit/web/dashboard DB.
- `bash -n` đạt; `git diff --check` đạt.
- SHA của dataset khóa và CSV người dùng không đổi. Ledger approval chưa tồn tại.
- Chưa chạy: đường nạp key qua stdin với mạng thật, vì đó là gọi live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thêm file mới; không đổi hành vi hiện có.

## Hạn chế còn lại và cách hoàn tác

- Đường live thật của wrapper chưa chạy.
- Nhãn environment `staging` là tự khai báo.
- Quota/đơn giá Vietmap phải kiểm thủ công.

Hoàn tác: xóa `scripts/run_exploratory_live.sh`, `tests/test_live_safety_gate.py`, `reports/pilot-v4/pr-06g/final-safety-gate.md` và log `pytest-final-gate.*`.
