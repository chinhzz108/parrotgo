# PR-03 — Kết quả kiểm thử phục hồi handoff

Môi trường: macOS arm64, Python 3.12.12, SQLite 3.50.4, cách ly PR-01 (mock LLM/map, RAG tắt, chặn mạng ngoài). DB riêng trong `.tmp/handoff-tests/<uuid>/`. Worker giả lập là **process thật** (`multiprocessing` spawn) chạy `SessionRunner` + `DashboardStore` thật tới điểm dừng xác định, rồi bị `SIGKILL` (không chạy callback shutdown, không trả lease, không `end_customer`).

File: `tests/test_handoff_recovery.py`, `tests/handoff_workers.py`.

| # | Yêu cầu | Test | Cách tạo lỗi | Kết quả |
|---|---|---|---|---|
| 1 | Worker chết sau commit `operator_required`, trước enqueue | `test_worker_killed_after_commit_before_enqueue_is_recovered` | Process thật commit qua runner, SIGKILL | Lease còn hạn → không chiếm quyền; sau hạn lease → đúng 1 request `callback`, `reason=recovered:operator_requested`, 1 event `handoff.recovered`, hiển thị ở tab Gọi lại |
| 2 | Chết sau enqueue, trước Redis | `test_worker_killed_after_enqueue_before_redis_publish` | Process thật gọi `request_handoff`, SIGKILL | Request `waiting` bền, đúng 1 event outbox chờ phát, reconcile không đụng tới |
| 3 | Enqueue gọi hai lần | `test_handoff_enqueue_twice_and_reconcile_twice_are_single` | Gọi trực tiếp hai lần | Lần hai `DashboardConflict`; 1 request, 1 event |
| 4 | Redis tạm mất | `test_redis_outage_does_not_block_recovery_and_outbox_publishes_once` | Transport ném `ConnectionError`, chạy vòng `lifecycle` thật | Recovery vẫn ghi DB, `transport_ok=false`, outbox giữ lại; Redis lên lại → phát **đúng 1 lần**, không còn pending |
| 5 | Restart + reconcile chạy lại | trong test 1 | 3 lần, kể cả instance store mới | Không trùng request/event |
| 6 | Operator đã claim | `test_operator_claim_before_reconciliation_is_untouched` | claim trước reconcile | Không đổi lifecycle/owner; ACK token sai vẫn bị từ chối |
| 7 | Call canceled/closed | `test_cancelled_or_closed_requests_are_not_revived` (2 tham số) | đặt status cuối | Không hồi sinh |
| 8 | Booking đã commit / terminal | `test_booked_or_canceled_sessions_are_not_queued` | booking tồn tại; call `canceled` | Không tạo request |
| 9 | Stale generation | `test_stale_generation_is_not_queued` | `agent_requests` chuyển cho session mới | Không tạo request |
| 10 | Hai process cùng reconcile | `test_two_processes_reconciling_queue_once` | 4 process spawn, 3 call | Mỗi call đúng 1 lần, 1 event |
| 11 | SQLite transaction lỗi | `test_transaction_failure_rolls_back_and_retries_next_tick` | lỗi sau khi insert outbox | Rollback toàn bộ (không request, không event, lifecycle `bot`), metric `handoff_recovery_failed` +1, tick sau thành công |
| 12 | Dashboard reload sau mất SSE | `test_dashboard_reload_after_sse_loss_sees_recovered_handoff` | recovery xảy ra khi SSE đứt; gọi API HTTP thật | `/api/dashboard/calls?tab=callback` trả call; `/readiness` có số liệu handoff; event không chứa số điện thoại |
| + | Khách cúp máy lúc nghe lời chuyển máy (W1b) | `test_customer_hangup_during_announcement_is_recovered` | `end_customer` + trả lease | Request `callback` |
| + | Worker còn sống không bị chiếm quyền | `test_live_worker_keeps_ownership_and_finishes_announcement` | lease `voice` còn hạn | Reconcile bỏ qua; worker tự enqueue `waiting` |
| + | Bất biến D | `test_failed_turn_commit_creates_no_intent` | trigger làm commit lượt lỗi | Không có intent, không request |
| + | Metrics không lộ dữ liệu | `test_metrics_and_backlog_without_customer_data` | caplog | Counter tăng đúng; log không có SĐT/tên/lời khách |

## Số liệu thực tế

- `tests/test_handoff_recovery.py`: **16 passed**; chạy lặp 4 lần nữa, đều 16 passed (4,7–5,0 s).
- **Mutation check**: tắt `recover_handoffs` (plugin pytest tạm trong `.tmp/`) → 5 test phục hồi **fail** như mong đợi (1, W1b, 4, 11, 12). 11 test còn lại là kiểm tra bảo vệ/không làm gì nên vẫn pass. Test 10 chạy code thật trong process con nên không bị mutation tác động. Cho thấy test phát hiện được lỗi gốc.
- Nhóm hồi quy (handoff, dashboard store/API, voice controller, agent resilience, request recovery, SQLite concurrency, production features): **163 passed**.
- Toàn suite: **620 passed, 0 failed, 0 skipped** (604 + 16). Node `tests/*.cjs` 5/5. SHA `data/` không đổi. Không gọi provider live.
