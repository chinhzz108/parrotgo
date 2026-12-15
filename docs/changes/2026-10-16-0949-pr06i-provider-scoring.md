# PR-06I: Provider Error Scoring Safety

Thời điểm: 16/10/2026 09:49 (UTC+7). Tên file: `2026-10-16-0949-pr06i-provider-scoring.md`.

## Yêu cầu và mục tiêu

Bảo đảm lỗi hạ tầng Vietmap không bị chấm như kết quả địa chỉ.

## Hành vi trước và sau

Trước: run 401 trước đây đi qua adapter thành `API_ERROR`, trong khi evaluator chỉ nhìn business-facing status; vì vậy summary có thể bị hiểu nhầm thành `correct_clarification` hoặc `correct_rejection`. Sau: lỗi provider được phân loại riêng và loại khỏi accuracy.

## File/module đã thay đổi

- `eval/address/evaluate.py`: thêm phân loại `PROVIDER_AUTH_ERROR`, `PROVIDER_RATE_LIMIT`, `PROVIDER_TIMEOUT`, `PROVIDER_SERVER_ERROR`, `NETWORK_ERROR`; lưu sự kiện theo case; loại failure khỏi accuracy và thêm infrastructure metrics.
- `tests/test_address_eval.py`: test 401/403/429/500 và loại provider failure khỏi mẫu số.
- Tạo hai báo cáo PR-06I; giữ nguyên artifact 401 và approval ledger.

## Kiểm thử

- Targeted: **79 passed**.
- Full offline pytest: **782 passed, 0 failed, 0 skipped**.
- `git diff --check`: đạt.
- Không gọi live, không thay key/.env, không sửa billing/quota, không commit/push/deploy.

## Quyết định kỹ thuật và lý do

Nếu adapter không phát telemetry transport thì case phải được coi là chưa đánh giá, không suy luận NOT_FOUND/CLARIFY. Run 401 được đánh dấu không hợp lệ cho accuracy; chỉ dùng được request/status/latency evidence.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ đổi evaluator và test; không đổi API ứng dụng, key/.env, billing/quota.

## Hạn chế còn lại và cách hoàn tác

**NO-GO** cho authentication smoke test. Cần xử lý key/provider authorization và xin approval mới trước mọi request live. Hoàn tác bằng cách revert thay đổi ở `eval/address/evaluate.py` và `tests/test_address_eval.py`.
