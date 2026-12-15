# PR-06B: Address Safety Gate & Controlled Vietmap Live Evaluation

Thời điểm: 16/10/2026 02:55 (UTC+7). Tên file: `2026-10-16-0255-pr06b-address-safety-live-evaluation.md`.

## Yêu cầu và mục tiêu

Chuẩn bị đánh giá Vietmap có giới hạn, giữ xác minh địa chỉ không tự bật khi production deploy, và dừng trước mọi API live cho đến khi có phê duyệt riêng.

## Hành vi trước và sau

- `ADDRESS_VERIFICATION_ENABLED` mặc định chuyển từ `true` sang `false`; `.env.example` và tài liệu staging/rollback phản ánh opt-in.
- Không thay thuật toán chọn địa chỉ, pickup, `gate_id` hay lời thoại. Luồng hiện có vẫn tách POI khỏi cổng; cổng khách yêu cầu nhưng provider chưa trả bằng chứng vẫn không tạo `gate_id`/tọa độ giả và ghi rõ chưa xác minh.
- Evaluator live yêu cầu `--live`, `PARROTGO_EVAL_ALLOW_LIVE=1`, key trong environment và `--max-requests` dương. Runner khóa một job live, reserve trước từng HTTP call và dừng trước request vượt trần.

## File/module đã thay đổi

- `src/config.py`, `.env.example`: production-compatible default false.
- `eval/address/evaluate.py`, `src/services/vietmap_v4.py`: request budget, live opt-in, khóa job và metadata số request thực tế.
- `tests/conftest.py`, `tests/test_address_eval.py`: fixture opt-in cho bộ PR-06 cũ và test default/budget.
- `eval/address/README.md`, `docs/OPERATIONS.md`: endpoint, lệnh staging, rollback và giới hạn an toàn.

## Quyết định kỹ thuật và lý do

Endpoint repo sử dụng là `https://maps.vietmap.vn/api/autocomplete/v4` và `https://maps.vietmap.vn/api/place/v4`. Bộ đếm đặt ngay trước `httpx.Client.get`, nên tính request thực tế qua Autocomplete/Place và không thể vượt ceiling do fallback/retry nếu các đường đó dùng transport chung. Semaphore hiện có vẫn giới hạn tối đa ba request map đồng thời trong process; file lock ngăn hai evaluation live chạy song song từ runner.

Không dùng holdout để tune. Report chỉ ghi provider response/metrics và ground truth đã được schema cho phép; không ghi key, transcript thật hay địa chỉ riêng tư.

## Kiểm thử

- `py_compile` cho config, evaluator và Vietmap client: đạt.
- `.venv/bin/python -m pytest tests/test_address_eval.py tests/test_address_reliability.py tests/test_candidate_filter.py -q -p no:cacheprovider --basetemp=.tmp/pr06b-targeted`: **49 passed**.
- `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06b-full`: **678 passed, 0 failed, 0 skipped**.
- `git diff --check`: đạt.
- Chưa chạy: Vietmap live, staging thật, ground truth thật, chi phí tài khoản. Không có phê duyệt request ceiling cụ thể và không có bảng giá/tài khoản được cung cấp; do đó không gọi API trả phí.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API HTTP, schema DB, seed data và thuật toán địa chỉ không đổi. Production không bật xác minh nếu không cấu hình rõ. Lệnh staging mẫu dùng `APP_ENV=local`, DB/output dưới `.tmp`, `LLM_MODE=mock`, `RAG_ENABLED=false`; không được dùng từ production.

Chi phí live chưa thể ước lượng đáng tin cậy từ repo: số tiền phụ thuộc bảng giá và tài khoản Vietmap, hiện chưa có dữ liệu đó. Trước khi chạy cần chốt ceiling request bằng văn bản và lấy đơn giá/tài khoản từ chủ sở hữu.

## Hạn chế còn lại và cách hoàn tác

Điểm dừng thủ công: không gọi Vietmap live cho đến khi người dùng phê duyệt riêng một giới hạn request cụ thể. Dừng khẩn bằng cách kết thúc process, bỏ `PARROTGO_EVAL_ALLOW_LIVE`, gỡ key khỏi environment và đặt `MAP_MODE=mock`; production giữ `ADDRESS_VERIFICATION_ENABLED=false`.

Repo đang có nhiều thay đổi có sẵn chưa commit và file chưa theo dõi ngoài phạm vi PR-06B; không commit, push, deploy hoặc hoàn tác chúng.
