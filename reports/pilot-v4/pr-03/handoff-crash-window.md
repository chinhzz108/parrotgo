# PR-03 — Phân tích crash window của handoff

Thời điểm: 16/10/2026 (UTC+7). HEAD `a013779` + thay đổi chưa commit của người dùng, PR-01, PR-02 (giữ nguyên). Đây là phân tích mã nguồn trước khi sửa.

## Truy vết luồng (mã nguồn thật)

| # | Câu hỏi | Trả lời | Vị trí |
|---|---|---|---|
| 1 | AI quyết định handoff ở đâu | `action_policy` trả `human_handoff` + `booking_status='operator_required'` (khách yêu cầu, lỗi lặp, chính sách) | `src/core/nodes/action_policy.py:43,57,97` |
| 2 | `operator_required` được commit ở đâu | `response_synthesizer` đặt `is_terminal=True`; `persistence_node` → `SQLiteManager.persist_turn` ghi `call_sessions.booking_status='operator_required'`, `ended_at`, `audit_trail.decision_json.handoff_reason`, `agent_requests.checkpoint_json`, **một giao dịch**. Voice: qua `commit_voice_turn` dưới `_turn_lock`. Commit lỗi → `persistence_node` hạ về `collecting`, không báo chuyển máy | `response_synthesizer.py:84`, `persistence.py`, `sqlite_manager.py persist_turn` |
| 3 | `dashboard_requests` tạo ở đâu | `DashboardStore.request_handoff` (giao dịch **riêng**, `BEGIN IMMEDIATE`): insert `dashboard_requests(waiting)`, `lifecycle bot→waiting`, outbox `handoff.requested`. Gọi từ: (a) vòng poll worker `DashboardVoice.poll`; (b) API khách `POST /api/customer/handoff` | `dashboard_store.py:113`, `dashboard_voice.py:210-215`, `routes/dashboard.py:404` |
| 4 | Phần polling | Worker `DashboardVoice.poll` mỗi 0,5 s (hoặc khi Redis đánh thức): đọc **state LangGraph trong RAM** (`runner.voice_snapshot`), `update_snapshot`, rồi `request_handoff` khi `controller.busy()` false (chờ đọc xong lời chuyển máy). Web `lifecycle()` mỗi 1 s: `expire`, kết thúc call "active" mất lease, phát outbox lên Redis | `dashboard_voice.py poll`, `dashboard_transport.py lifecycle` |
| 5 | Worker chết ở từng điểm | Xem bảng dưới | |
| 6 | Reconcile/replay khi restart | **Không có cho handoff.** Job LiveKit không tái tạo sau khi worker chết; worker mới không nhận lại room. Web `lifecycle` chỉ `end_customer` các call mất lease. Outbox/command có replay; handoff intent thì không | |
| 7 | Redis/SSE là gì | **Chỉ thông báo.** SSE đọc `dashboard_outbox` từ SQLite (`store.events`, `Last-Event-ID`); Redis Streams chỉ đánh thức worker; UI đọc lại view qua API. Outbox chưa phát được giữ lại (`published_at IS NULL`) | `routes/dashboard.py:326`, `dashboard_transport.py` |
| 8 | Khi claim, bot invalidate lúc nào | `claim` chỉ ghi quyền + command `takeover`. Worker xử lý command: `detach_bot()` (`runner.invalidate_voice_turn` dưới lock commit, `controller.aclose`, ngắt audio) **rồi** `acknowledge_claim`. Ngoài ra, bất cứ khi nào poll thấy lifecycle `waiting/connecting/operator/reconnecting`, worker `detach_bot` | `dashboard_voice.py poll`, `detach_bot` |

## Crash-window analysis

| Cửa sổ | Thời điểm lỗi | Trạng thái bền còn lại | Hậu quả trước PR-03 |
|---|---|---|---|
| W0 | Trước/trong commit `operator_required` | Giao dịch rollback; `persistence_node` báo "chưa lưu được", hạ về `collecting` | An toàn (bất biến D đã giữ) |
| **W1** | Sau commit `operator_required`, trước `request_handoff`: worker SIGKILL/OOM/mất kết nối khi đang đọc lời chuyển máy | `call_sessions.booking_status='operator_required'`, `dashboard_calls.lifecycle='bot'`, **không có `dashboard_requests`** | Web `lifecycle` thấy call `active` mất lease → `end_customer` → `ended`. Không có request nào → **handoff mất**: không ở hàng chờ, không ở Gọi lại |
| **W1b** | Không crash: **khách cúp máy** trong lúc nghe lời chuyển máy (poll đợi `controller.busy()`) | Như W1; `participant_disconnected` → `end_customer` → `ended` trước khi poll kịp enqueue | **Handoff mất** dù không có lỗi hạ tầng |
| **W1c** | Job tắt bình thường (shutdown/hết lease) trong cửa sổ trên | `DashboardVoice.close` → `end_customer` → `ended` | **Handoff mất** |
| W2 | Trong giao dịch `request_handoff` | Rollback nguyên tử → quay về W1 | Như W1 |
| W3 | Sau `request_handoff` commit, trước phát Redis | Request `waiting` + outbox `published_at NULL` | An toàn: Web phát lại outbox; SSE đọc DB |
| W4 | Redis mất kết nối | Outbox giữ lại; `transport_ok=false`; worker reconcile qua poll DB | An toàn: dashboard reload đọc DB |
| W5 | Worker chết khi request `waiting` (đang nhạc chờ) | Request `waiting` | `lifecycle` → `end_customer` → `callback`; `expire` theo deadline. An toàn |
| W6 | API khách `handoff`: crash giữa `request_handoff` và `command('wait')` | Request `waiting`, không có command | An toàn: poll tự `detach_bot` khi thấy `waiting` |
| W7 | Operator claim, worker chết trước ACK | `connecting` + claim_deadline | `expire` trả về `waiting` → hết hạn → `callback`. An toàn |

## Root cause đã xác minh

Ý định handoff được ghi bền trong cùng giao dịch với lượt hội thoại (`call_sessions.booking_status='operator_required'`), nhưng việc đưa vào hàng chờ phụ thuộc vào **state trong RAM của một worker còn sống**, thực hiện **sau khi** đọc xong lời chuyển máy. Không thành phần nào đối chiếu ý định bền đó với `dashboard_requests`. Mọi cách worker/phiên kết thúc trong cửa sổ W1/W1b/W1c đều để lại call `ended` không có request: tổng đài không nhìn thấy và không thể gọi lại.

Ghi chú: W1b xảy ra cả khi không có sự cố hạ tầng, là tình huống thường gặp khi khách cúp máy lúc nghe "cần nhân viên hỗ trợ".
