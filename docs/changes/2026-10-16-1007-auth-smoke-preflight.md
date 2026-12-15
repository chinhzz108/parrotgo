# Preflight authentication smoke test Vietmap

Thời điểm: 16/10/2026 10:07 (UTC+7). Tên file: `2026-10-16-1007-auth-smoke-preflight.md`.

## Yêu cầu và mục tiêu

Chuẩn bị một authentication smoke test Vietmap: 1 ca, tối đa 2 HTTP request. Không gọi live, không sửa `.env`, không ký approval thay người dùng, không commit.

## Hành vi trước và sau

**Trước:** không có cách kiểm định dạng key mà không cần approval hợp lệ.

**Sau:**
- Wrapper có `--verify-key-only`: đọc nguồn key đã khai báo, kiểm định dạng, thoát mà không chạy evaluator hay gửi request.
- Đã sinh lại approval request cho `exploratory-auth-smoke-01`.

## File/module đã thay đổi

- `scripts/run_exploratory_live.sh`: `--verify-key-only`; khối đọc key được tách thành hàm `load_key`, logic không đổi.
- `tests/test_wrapper_key_sources.py` (+5 test), `tests/test_vietmap_auth.py` (+2 test).
- `reports/pilot-v4/pr-06k/auth-smoke-preflight.md`, pytest log/xml.

## Quyết định kỹ thuật và lý do

- Kiểm định dạng không chứng minh key còn hiệu lực. Chỉ smoke test thật mới chứng minh được, và smoke test cần phê duyệt riêng.
- Approval phải do người dùng ký. Approval cũ bị từ chối vì lệch SHA, run_id, trần.

## Kiểm thử

- Bộ test wrapper/auth/gate: 52 passed; `test_vietmap_auth`: 16 passed.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/smk-full`: **816 passed, 0 failed, 0 skipped**.
- Kiểm thực tế không mạng:
  - `--verify-key-only` trên `.env` thật: hợp lệ, `.env` không đổi;
  - `--check-only` với fixture đã ký: OK;
  - với yêu cầu chưa ký: STOP;
  - dry-run: expected 2, conservative 2.
- `bash -n`, `git diff --check` đạt. Ledger 1 mục; artifact run 401 không đổi; không rò key.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Tùy chọn mới chỉ đọc; các chế độ khác không đổi.
- Không đổi `.env`, `src/`, evaluator, ledger.

## Hạn chế còn lại và cách hoàn tác

- Hiệu lực key, quyền dịch vụ, giới hạn IP và quota cần chủ tài khoản xác nhận.
- Nguyên nhân 401 trước đó vẫn chưa được xác minh.

Hoàn tác:
1. Khôi phục wrapper từ bản sao lưu trong scratchpad của phiên (`run_exploratory_live.before-verify.sh`).
2. Gỡ 7 test mới và `reports/pilot-v4/pr-06k/`.
