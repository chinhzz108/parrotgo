# PR-06H tiếp theo — Nguồn key `env-file` và sửa PR-06I

Không gọi Vietmap. Không tạo approval. Ledger vẫn 1 mục. Artifact run 401 không đổi (SHA 7/7). `.env` không bị ghi (test xác nhận từng byte trên `.env` fixture; `.env` thật chỉ được đọc để quét rò key).

## 1. Wrapper: nguồn key tường minh

`--key-source` là **bắt buộc** khi chạy live. Không còn thứ tự ưu tiên tự động, nên nguồn key không bao giờ mơ hồ. Thiếu tham số → `STOP: key source not specified`.

| Nguồn | Cách đọc |
|---|---|
| `env-file` | Đọc **chỉ** dòng `VIETMAP_API_KEY` trong `$ROOT/.env` bằng builtin bash (`read`, `[[ =~ ]]`). Không `source`, không `eval`, không tiến trình con, không file tạm. Chấp nhận `export`, nháy bao ngoài cân bằng, CR cuối dòng. 0 hoặc ≥ 2 dòng khớp → STOP |
| `shell` | Chỉ biến `VIETMAP_API_KEY` của shell hiện tại |
| `keychain` | Mục `parrotgo-vietmap-eval` (account `$USER`) |
| `hidden-input` | Nhập ẩn; cần terminal tương tác |

Cách xử lý key sau khi đọc:
- Kiểm định dạng `^[A-Za-z0-9_-]{16,128}$`. Nháy lệch, khoảng trắng, `# comment` → STOP.
- Chỉ in `key source: <tên> (value not shown)`.
- Key đi qua pipe bằng builtin `printf` tới launcher của evaluator. Biến `VIETMAP_API_KEY` bị gỡ khỏi môi trường lúc khởi động tiến trình con; không nằm trong argv.
- `git` (chỉ dùng để lấy metadata) chạy với env đã loại key.
- `--check-only` không đọc nguồn key nào.
- Approval, ledger, trần request: không đổi.

Lệnh (chỉ chạy sau khi có phê duyệt mới):

```sh
scripts/run_exploratory_live.sh --profile auth-smoke --key-source env-file --check-only ~/parrotgo-approvals/<file>.json
scripts/run_exploratory_live.sh --profile auth-smoke --key-source env-file ~/parrotgo-approvals/<file>.json
```

### Kiểm thử trên `/bin/bash` 3.2.57 (`tests/test_wrapper_key_sources.py`, 19 test)

- Wrapper được chép vào một ROOT tạm, có `.env` fixture, dataset smoke thật và `.venv/bin/python` giả. Nhánh live chạy trọn mà không có evaluator thật, không mạng.
- `env-file`, 6 dạng dòng hợp lệ: SHA key nhận được khớp; key không có trong argv; lúc khởi động không có biến key; `OTHER_SECRET` không lọt sang; dòng `$(touch …)` **không** được thực thi; `.env` giữ nguyên từng byte.
- 6 trường hợp lỗi đều dừng trước evaluator: trùng dòng, không có dòng, không có file, rỗng, comment inline, nháy lệch.
- Các nguồn khác:
  - `shell`: đúng giá trị;
  - `keychain`: dùng `security` giả;
  - `hidden-input` không có terminal → STOP;
  - không khai báo nguồn hoặc nguồn lạ → STOP;
  - `--check-only` không đọc key.
- Kiểm tĩnh: khối `env-file` không có `source`, `eval`, `grep`, `sed`, `cut`, `python`, command substitution, `<<<` hay redirect ghi.

## 2. PR-06I: lỗi provider không phải kết quả nghiệp vụ

Phân loại sự kiện HTTP đã có sẵn trong `evaluate.py` trước phiên này (`classify_provider_events`, `PROVIDER_FAILURES`, `provider_error_record`; file được sửa lúc 09:48, không phải do tôi). Tôi giữ nguyên phần đó và vá 4 lỗ hổng:

1. `clarify_report` và `exploratory_scope` vẫn tính lỗi provider (vào "bot_asked" và "expected_action_cases"). Nay dùng `NOT_SCORED`.
2. `tool_status=API_ERROR` mà không có sự kiện HTTP (chạy mock, hoặc lỗi trước khi kịp ghi sự kiện) vẫn được chấm như kết quả nghiệp vụ. Nay là `PROVIDER_ERROR`.
3. `TimeoutError` do hết hạn admission làm hỏng cả run. Nay ghi `PROVIDER_TIMEOUT` và chạy tiếp.
4. Bản ghi lỗi provider bị ghi đè `evaluation_status=complete`, nên `--resume` sẽ bỏ qua chúng. Nay giữ `failed`, và resume chạy lại các ca này.

Kiểm thử `tests/test_provider_failure_scoring.py` (9 test, đi qua đường live mô phỏng):
- 401, 403 → `PROVIDER_AUTH_ERROR`; 429 → `PROVIDER_RATE_LIMIT`; 500, 503 → `PROVIDER_SERVER_ERROR`; ReadTimeout → `PROVIDER_TIMEOUT`. Không ca nào là `correct_clarification`/`correct_rejection`.
- `with_ground_truth`, `clarify.bot_asked`, `exploratory_scope` loại các ca lỗi.
- **Đỏ trước sửa:** 9/9 fail khi chạy trên bản sao `evaluate.py` trước khi vá (một phần vì thiếu `NOT_SCORED`). Sau khi vá: 9/9 pass.

Metrics của run 401 cũ (`.tmp/exploratory-live-01-development/metrics.json`) **không được tính lại hay sửa**. Các số "correct" trong đó vẫn sai và không được trích dẫn.

## 3. Kết quả test

- Targeted (7 bộ: provider failure, key sources, auth, gate, exploratory, address eval, ground truth): **150 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider`: **810 passed, 0 failed, 0 skipped** ở 2 lần chạy gần nhất (log: `pytest-full-envfile-pr06i.log`).
- **Test chập chờn:** 2 lần chạy toàn suite trước đó có **1 failed / 809 passed**, đều ở `tests/test_voice_controller.py::test_interim_holds_endpoint_and_duplicate_final_is_ignored` (`call_args` là `None`).
  - Chạy riêng 5/5 pass; cả file 34/34 pass; toàn suite khi bỏ một trong hai file mới đều pass.
  - Nguyên nhân khả dĩ: test dựa vào `asyncio.sleep(0.02–0.05)` nên nhạy với tải CPU; các test subprocess mới làm tăng tải.
  - Không sửa vì ngoài phạm vi (voice). Cần theo dõi.
- `bash -n`, `git diff --check` đạt. Quét rò key: không có.
