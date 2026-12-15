# PR-03: Handoff bền vững và phục hồi sau sự cố worker

Thời điểm: 16/10/2026 02:12 (UTC+7). Tên file: `2026-10-16-0212-pr03-handoff-recovery.md`.

## Yêu cầu và mục tiêu

Pilot V4.1, PR-03 (nền: PR-01, PR-02, 604 pass). Loại bỏ tình huống AI đã chuyển sang `operator_required` nhưng request không xuất hiện trên dashboard hoặc không phục hồi được. Không đổi semantics booking, xác nhận, revision guard, quyền operator, VoiceController hay LangGraph.

## Hành vi trước và sau

Trước: `operator_required` được commit cùng lượt, nhưng `dashboard_requests` chỉ được tạo bởi vòng poll của worker còn sống, đọc state LangGraph trong RAM, sau khi đọc xong lời chuyển máy. Worker bị kill, **khách cúp máy trong lúc nghe lời chuyển máy**, hoặc job tắt trong cửa sổ đó → call `ended` không có request: tổng đài không thấy, không gọi lại được. Phân tích đầy đủ: `reports/pilot-v4/pr-03/handoff-crash-window.md`.

Sau: vòng `lifecycle` Web có sẵn đối chiếu ý định bền với `dashboard_requests` và tạo một request `callback` cho mỗi ý định bị mất. Worker còn giữ lease vẫn sở hữu luồng cũ (lời chuyển máy không bị cắt). Có metrics và backlog trong readiness.

## File/module đã thay đổi

- `src/db/dashboard_store.py`: `recover_handoffs(room_alive)`, `handoff_backlog()`; `request_handoff` ghi metric `handoff_queued`.
- `src/services/dashboard_transport.py`: `room_alive`, `recover_handoffs(runtime)` (bắt lỗi, metric `handoff_recovery_failed`), gọi trong tick `lifecycle` sau `expire`; demo bỏ qua.
- `src/db/sqlite_manager.py`: metric `handoff_intent_persisted` sau khi commit lượt `operator_required`.
- `src/services/handoff_metrics.py` (mới): counter theo process; log chỉ có tên metric và ID mờ.
- `src/web/routes/dashboard.py`: `/api/dashboard/readiness` thêm khóa `handoff` (bổ sung, không đổi khóa cũ).
- `tests/test_handoff_recovery.py`, `tests/handoff_workers.py` (mới): 16 test failure-injection.
- `docs/DASHBOARD.md`; `reports/pilot-v4/pr-03/` (crash window, kết quả test, log/JUnit).

## Quyết định kỹ thuật và lý do

- **Durable reconciliation thay vì enqueue nguyên tử trong `persist_turn`.** Ý định đã ghi nguyên tử với lượt (`call_sessions.booking_status`), nên không cần migration. Enqueue ngay trong commit buộc DAL legacy phụ thuộc bảng dashboard, và làm worker `detach_bot` ngay, cắt lời chuyển máy khách đang nghe (đổi hành vi thoại).
- **Điều kiện chiếm quyền**: chỉ khi room không còn lease admission hoặc call đã `ended`. Lease là heartbeat bền có sẵn (gia hạn 30 s, hết hạn 120 s), nên không cần cột/heartbeat mới.
- **Trạng thái phục hồi là `callback`** (call `ended`), vì khách không còn kết nối với worker nào; nhất quán với `end_customer` (waiting/claimed/active → callback). Operator mời gọi lại theo luồng có sẵn.
- **Idempotency**: khóa chính `dashboard_requests.call_id` (một request/call), đọc lại và ghi trong cùng `BEGIN IMMEDIATE`; request đã tồn tại ở **bất kỳ** trạng thái nào → không làm gì (không hồi sinh canceled/closed, không kéo request đã claim về hàng chờ).
- **Generation guard**: bỏ qua nếu `agent_requests.owner_session_id` đã chuyển sang session khác. Bỏ qua nếu booking đã commit hoặc call `booked/canceled`.
- **Audit**: `reason='recovered:<handoff_reason trong audit_trail>'` + event outbox `handoff.recovered` có `recovered_at`; outbox ghi cùng giao dịch.
- Redis/SSE vẫn chỉ là thông báo; dashboard đọc SQLite.

## Kiểm thử

- `tests/test_handoff_recovery.py`: 16 passed, lặp 4 lần đều pass; gồm 12 trường hợp yêu cầu với worker là process thật bị SIGKILL ở điểm dừng xác định. Chi tiết: `reports/pilot-v4/pr-03/handoff-recovery-tests.md`.
- Mutation check: tắt `recover_handoffs` → 5 test phục hồi fail đúng như mong đợi.
- Nhóm hồi quy (handoff, dashboard store/API, voice controller, agent resilience, request recovery, SQLite concurrency, production features): 163 passed.
- Toàn suite `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr03/full`: **620 passed, 0 failed, 0 skipped**. Node 5/5. SHA `data/` không đổi; không gọi provider live.
- Chưa chạy: LiveKit/Redis thật, VPS (BLOCKED, cần hạ tầng).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không migration, không đổi schema, seed, cấu hình hay lệnh chạy. API: chỉ bổ sung khóa `handoff` vào readiness. Topic outbox mới `handoff.recovered` là invalidation như các topic khác; UI đọc lại view. Hành vi mới duy nhất: call `operator_required` không có request và mất worker sẽ xuất hiện ở tab Gọi lại thay vì biến mất. Web và worker không cần nâng cấp đồng thời (logic chạy ở Web; worker cũ vẫn tương thích).

## Hạn chế còn lại và cách hoàn tác

- Phát hiện worker chết dựa vào hạn lease: tối đa khoảng 120 s sau SIGKILL; tắt bình thường hoặc khách cúp máy thì trong khoảng 1 s.
- Reconcile chỉ chạy khi dashboard bật (`lifecycle` thuộc dashboard runtime). Web text không dashboard không có hàng chờ operator (như trước).
- Metric là counter theo process (worker và Web riêng); số liệu bền là backlog từ DB trong readiness.
- Request phục hồi không mang hold/waiting live; operator phải dùng mời gọi lại.
- Nếu có hàng nghìn call `bot/ended` không request, truy vấn mỗi giây quét `dashboard_calls`; hiện được giới hạn bởi số call thực tế (chưa thêm index để tránh migration).

Hoàn tác: `git checkout` các thay đổi PR-03 trong `src/db/dashboard_store.py`, `src/services/dashboard_transport.py`, `src/db/sqlite_manager.py`, `src/web/routes/dashboard.py`; xóa `src/services/handoff_metrics.py`, hai file test và đoạn mới trong `docs/DASHBOARD.md`. Không có dữ liệu cần rollback: request đã phục hồi là hàng bình thường, có thể đóng bằng `close_request`.

## Tác động tới PR-04 (checkpoint consistency)

Recovery chỉ đọc `agent_requests` để chặn generation cũ, không ghi checkpoint. PR-04 (đồng bộ checkpoint khi operator sửa/hủy booking) sẽ dùng cùng `owner_session_id`/generation; khi PR-04 thêm cập nhật checkpoint từ dashboard, cần giữ quy tắc "request đã tồn tại thì reconcile không đụng tới" và thêm test kết hợp resume + recovered handoff.
