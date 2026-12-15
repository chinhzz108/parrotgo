# PR-06H — Kết quả kiểm thử xác thực (offline)

Mọi test dùng key giả (placeholder) và HTTP giả. Không test nào đi tới nhánh live của wrapper: các test wrapper dùng `--check-only`, hoặc dừng ở bước kiểm tra định dạng key trước khi evaluator khởi động. Ledger approval không đổi (1 mục).

## `tests/test_vietmap_auth.py` (mới, 14 test, đều pass)

| Test | Chứng minh |
|---|---|
| `test_key_is_sent_only_as_apikey_query_parameter_exactly` | Autocomplete và Place nhận `apikey` nguyên byte, đúng 1 lần, không header |
| `test_client_does_not_sanitize_…` | Key có nháy hoặc khoảng trắng bị gửi nguyên văn → lý do wrapper phải chặn |
| `test_401_is_one_request_no_retry_and_error_is_recorded_redacted` | 401 → 1 request, không retry, `API_ERROR`. Sự kiện có `error` đã khử key, không có URL |
| `test_error_summary_redacts_key_and_long_tokens` | Hàm khử secret loại key và chuỗi giống token |
| `test_disable_dotenv_keeps_process_key_and_ignores_dotenv_file` | Tiến trình con `PARROTGO_DISABLE_DOTENV=1`: dùng key từ môi trường, không nạp `GEMINI_API_KEY` từ `.env` |
| `test_wrapper_launcher_passes_exact_key_via_stdin_not_argv` | Chạy chính launcher của wrapper với evaluator giả: SHA key khớp, key không có trong argv |
| `test_auth_smoke_profile_dataset_and_check_only` | Dataset smoke SHA `f98c4346…7f77`, 1 ca, `--check-only` đạt với trần 2 |
| `test_wrapper_refuses_malformed_key_…` (×5) | Key có nháy, khoảng trắng cuối, CR, quá ngắn, `#` → STOP trước evaluator, không tạo metrics |
| `test_wrapper_never_reports_an_older_runs_metrics_as_new` | Logic so SHA metrics trước/sau |
| `test_wrapper_reports_key_source_name_only` | Chỉ in tên nguồn; không có `<<<`, không `echo $key` |

## Regression

| Bộ | Kết quả |
|---|---|
| Auth + wrapper + budget + approval ledger (`test_vietmap_auth`, `test_live_safety_gate`, `test_exploratory_eval`, `test_address_eval`, `test_ground_truth`) | **115 passed** |
| Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06h-full` | **775 passed, 0 failed, 0 skipped** (nền 761 + 14) |
| `bash -n scripts/run_exploratory_live.sh`, `git diff --check` | đạt |
| Artifact run 401 + ledger (SHA trước/sau) | khớp 7/7 |
| Quét rò key (giá trị `.env` so với các file mới, script, artifact) | không có |

Log: `pytest-full.log`, `pytest-full.xml`.

**Chưa kiểm chứng:** đường live thật của wrapper (cần gọi mạng) và nội dung lỗi 401 thật của Vietmap.
