# PR-04 — Thiết kế nhất quán checkpoint và chỉnh sửa của operator

Thời điểm: 16/10/2026 02:21 (UTC+7). HEAD `a013779` + PR-01..03 chưa commit + file của người dùng (giữ nguyên).

## Audit luồng dữ liệu (bằng chứng code)

| # | Câu hỏi | Trả lời | Vị trí |
|---|---|---|---|
| 1 | Booking canonical ở đâu | Bảng `bookings` (`UNIQUE(session_id)`, `booking_revision`, `status confirmed/canceled`) | `sqlite_manager.py SCHEMA_SQL` |
| 2 | Operator sửa qua DAL nào | `DashboardBooking.commit` trong `DashboardStore._connection(write=True)` = `BEGIN IMMEDIATE`: kiểm tra owner/claim token, lifecycle `operator`, `draft.revision`, trạng thái booking; insert/update `bookings` (`booking_revision+1`), `dashboard_calls/call_sessions.booking_status`, `dashboard_booking_audit`, outbox `booking.<action>` | `dashboard_booking.py:75` |
| 3 | Cancel có làm terminal không | Đặt `bookings.status='canceled'`, `call_sessions/dashboard_calls.booking_status='canceled'`. **Không** đụng `agent_requests` hay checkpoint LangGraph | như trên |
| 4 | Checkpoint chứa gì | LangGraph `InMemorySaver` trong RAM của runner; bản bền là `agent_requests.checkpoint_json = {**state, booking_id}`, ghi cùng giao dịch `persist_turn` (slots, `booking_revision`, `booking_status`, `is_terminal`) | `sqlite_manager.py persist_turn` |
| 5 | Generation/checkpoint_version | `agent_requests.generation` tăng khi `resume_request` (owner mới); `persist_turn` dưới `BEGIN IMMEDIATE` từ chối nếu `(generation, owner_session_id)` khác → `Request ownership superseded`. `checkpoint_version` cố định 1 (định dạng) | `resume_request`, `persist_turn` |
| 6 | Resume đọc từ đâu | `resumable_request` (offer, 900 s, theo account hoặc quyền call) → `VoiceController.choose_resume('continue')` → `RunnerBridge` → `SessionRunner.resume_request` → `SQLiteManager.resume_request` đọc `checkpoint_json`, rồi `graph.update_state(as_node='persistence_node')` | `runner.py`, `voice_controller.py:209` |
| 7 | Event khi operator đổi booking | Outbox `booking.confirm/modify/cancel` `{booking_id}` + `dashboard_booking_audit(before, after, reason, actor, created_at)` | `dashboard_booking.py` |
| 8 | Resume sau handoff phục hồi (PR-03) | Checkpoint `operator_required` terminal; resume trả state terminal, không ghi `dashboard_requests` | `resume_request`, PR-03 |
| 9 | Prepared voice turn khi operator sửa | Luồng chuẩn: operator chỉ sửa khi lifecycle `operator`, chỉ đạt được sau khi worker `detach_bot()` (`invalidate_voice_turn`) rồi ACK. **Nhưng** đây là quy ước của worker, không phải ràng buộc DB: operator commit không fence request; process/worker khác vẫn ghi được qua `persist_turn` | `dashboard_voice.py`, `dashboard_booking.py` |
| 10 | Hai operator cùng sửa | `_owned` (email, device, claim_token) + `draft.revision` + kiểm tra trạng thái booking, dưới `BEGIN IMMEDIATE` | `dashboard_booking.py` |

## Source of Truth & Ownership

| Dữ liệu | Nguồn sự thật | Ai ghi | Bản sao / dẫn xuất |
|---|---|---|---|
| Booking đã commit (slots, revision, status) | `bookings` | AI: `persist_turn` (chỉ insert khi chưa có); operator: `DashboardBooking.commit` | `agent_requests.checkpoint_json` (bản chụp AI), `dashboard_calls.booking_status` (hiển thị) |
| Trạng thái hội thoại AI | `agent_requests.checkpoint_json` (bền), LangGraph RAM (đang chạy) | `persist_turn` / `commit_voice_turn` | — |
| Quyền ghi của AI cho một yêu cầu | `agent_requests.(generation, owner_session_id)` | `start_session`, `resume_request`, **(mới) operator commit** | `SQLiteManager.request_generation` trong RAM |
| Quyền operator | `dashboard_calls.(owner_email, owner_device, claim_token, lifecycle)` | `DashboardStore` | — |
| Hàng chờ handoff | `dashboard_requests` | `request_handoff`, `recover_handoffs` (PR-03) | outbox → Redis/SSE (thông báo) |
| Audit thay đổi booking | `dashboard_booking_audit` + outbox cùng giao dịch | `DashboardBooking.commit` | — |

## Root cause (đã tái hiện bằng test đỏ trước khi sửa)

Khi khách bấm "Gặp tổng đài viên" trên giao diện (`POST /api/customer/handoff`), `request_handoff` chạy **không qua graph**: checkpoint vẫn là `collecting`, không terminal. Operator tiếp quản và `confirm`/`modify`/`cancel` booking trên `bookings`, nhưng `agent_requests` không đổi. Trong 900 s, khách gọi lại và chọn "tiếp tục":

1. `resumable_request`/`resume_request` không đối chiếu `bookings` → nạp checkpoint cũ.
2. AI hoàn tất lượt trên session mới → `persist_turn` insert booking cho **session mới** (`UNIQUE` theo session) → **booking trùng**, kể cả khi operator đã **hủy** (C5, C6 bị vi phạm). Test đỏ: 5 × "DID NOT RAISE", 1 × offer vẫn được đưa.
3. Operator commit không tăng generation → một runner/worker còn giữ quyền (prepared voice turn, lượt tiếp theo khi bot chưa bị tách, worker khác) vẫn commit lượt sau khi operator đã sửa (C3). Test đỏ: 2 lượt bot được ghi, generation không đổi.
4. Outbox `booking.*` thiếu revision/request_id (C9).

## Hai phương án

| Tiêu chí | A. Đồng bộ checkpoint có kiểm soát | B. Rehydrate/fence canonical khi resume (**chọn**) |
|---|---|---|
| Cách làm | Trong giao dịch operator, viết lại `checkpoint_json` (slots, status, booking_id, revision) | Trong giao dịch operator: tăng `generation` (fence). Khi offer/resume: đối chiếu `bookings` + audit của mọi session thuộc request; lệch → không offer / `resume_request` từ chối |
| Atomicity | Cùng giao dịch | Cùng giao dịch (fence); kiểm tra resume dưới `BEGIN IMMEDIATE` |
| Crash window | Không có | Không có (mỗi bước là một giao dịch) |
| Rủi ro đúng/sai | Dashboard phải tự dựng state LangGraph (slots, `presented_question`, `response_plan`, readiness) → vi phạm "reducer quyết định slots/revision", ghi checkpoint bằng SQL | Không tạo bản sao mutable; LangGraph không bị sửa; AI không tự chọn giữa checkpoint và booking |
| Hành vi khách | Có thể tiếp tục từ state đã đồng bộ, nhưng lời thoại cũ trong checkpoint (xác nhận địa chỉ cũ) sẽ sai | Fail closed: không mời tiếp tục; lỗi race đi qua đường có sẵn "chưa thể khôi phục… nhờ tổng đài viên" |
| Chi phí | Cao, phải tái tạo logic reducer ngoài core | Thấp: khoảng 25 dòng ở 2 module, không migration |
| Tương thích | Thay định dạng checkpoint | Checkpoint giữ nguyên; resume AI không có operator can thiệp không đổi |
| Rollback | Phải khôi phục checkpoint đã ghi đè | Bỏ code; dữ liệu không cần hoàn tác (generation chỉ tăng) |

Chọn **B** vì là phương án tối thiểu an toàn đúng với nguyên tắc AGENTS (reducer sở hữu state, service không sửa checkpoint) và dùng lại `generation` có sẵn. Schema hiện tại đủ: `dashboard_booking_audit` là dấu vết operator, `agent_request_sessions` nối mọi session của một request.

## Invariant và cách bảo vệ

| Invariant | Cơ chế | Test |
|---|---|---|
| C1 booking canonical | Đối chiếu `bookings` + audit khi offer/resume | modify ×4, confirm, cancel |
| C2 checkpoint không ghi đè revision mới | Fence generation; resume từ chối khi lệch | race 8b, prepared, speaking |
| C3 vô hiệu prepared turn | `generation+1` trong giao dịch operator (độc lập với invalidate của worker) | `test_operator_edit_fences_prepared_voice_turn` |
| C4 resume nhận biết operator | `_operator_changed` trong `resumable_request` và `resume_request` | modify ×4, restart |
| C5 không trùng | Fail closed + `UNIQUE`/kiểm tra booking có sẵn | mọi test đếm `bookings` |
| C6 canceled không thành booked | `status != 'confirmed'` → stale | `test_operator_cancel_is_never_rebooked_by_checkpoint` |
| C7 không hồi sinh handoff | Resume không ghi `dashboard_requests`; PR-03 bỏ qua request đã có | `test_resume_after_recovered_handoff_does_not_revive_or_duplicate` |
| C8 hai operator | `_owned` + `draft.revision` (có sẵn) | `test_two_operators_cannot_edit_same_booking` |
| C9 audit | `dashboard_booking_audit` (actor, reason, thời điểm, before/after có revision) + outbox `{booking_id, revision, request_id, generation}` cùng giao dịch | `test_outbox_order_and_audit_carry_request_revision` |
| C10 fail closed | Không offer; `resume_request` ném lỗi, voice dùng lời "nhờ tổng đài viên"; commit AI bị fence trả "chưa lưu được" | các test trên |
