# PR-04 — Kiểm thử race và nhất quán checkpoint

Môi trường: macOS arm64, Python 3.12.12, SQLite 3.50.4, cách ly PR-01. DB riêng `.tmp/checkpoint-tests/<uuid>/`. File: `tests/test_checkpoint_consistency.py`.

## Đỏ trước khi sửa

Chạy file test mới trên code chưa sửa: **11 failed, 6 passed** (log: `red-before-fix.log`).
- 5 × `DID NOT RAISE PersistenceError`: resume + AI hoàn tất → booking thứ hai (cả sau operator hủy).
- 2 × lượt bot vẫn commit sau khi operator sửa.
- 1 × generation không tăng; 1 × checkpoint lỗi thời vẫn được offer; 1 × outbox thiếu revision; 1 × race 8b AI commit thắng.

## Xanh sau khi sửa

| # | Yêu cầu | Test | Kết quả |
|---|---|---|---|
| 1–4 | Operator sửa pickup / destination / pickup_time / vehicle_type, khách resume | `test_operator_modify_wins_over_resume[...]` (4) | Không offer, resume từ chối, `bookings` giữ giá trị operator, revision 2, 1 booking |
| 5 | Operator hủy, khách resume | `test_operator_cancel_is_never_rebooked_by_checkpoint` | Từ chối; `status=canceled`; không booking mới |
| 6 | Sửa khi bot đang phát TTS | `test_operator_edit_while_bot_speaking_blocks_next_bot_commit` | Lượt bot kế tiếp "chưa lưu được", không ghi message/booking |
| 7 | Prepared nhưng chưa commit | `test_operator_edit_fences_prepared_voice_turn` | `commit_voice_turn` bị fence; booking của operator giữ nguyên |
| 8 | Sửa đồng thời với booking commit (**fault injection**) | `test_race_ai_commit_holds_lock_then_operator_confirm_conflicts`, `test_race_operator_holds_lock_then_ai_commit_is_superseded` | Dùng `sqlite3.set_trace_callback` dừng giao dịch **đang giữ write lock** đúng tại `INSERT INTO bookings` / `INSERT INTO dashboard_booking_audit`, xác nhận bên kia đang chờ, rồi nhả. AI thắng → operator `DashboardConflict`; operator thắng → AI `superseded`. Luôn 1 booking |
| 9 | Hai operator | `test_two_operators_cannot_edit_same_booking` | Token giả/khác thiết bị và revision cũ bị từ chối |
| 10 | Resume sau worker restart | `test_resume_after_worker_restart_and_generation_bump` | Instance mới không được offer |
| 11 | Generation đã tăng | cùng test | `generation+1`; writer cũ `superseded` |
| 12 | Resume sau handoff PR-03 | `test_resume_after_recovered_handoff_does_not_revive_or_duplicate` | Không thêm request, không booking |
| 13 | Handoff closed không hồi sinh | cùng test | `dashboard_requests` vẫn `closed` |
| 14 | Lỗi giao dịch giữa operator edit | `test_operator_edit_transaction_failure_changes_nothing` | Booking, revision, generation, audit không đổi |
| 15 | Không trùng khi retry/resume | mọi test | Đếm `bookings` |
| 16 | Dashboard tắt | `test_dashboard_disabled_database_keeps_legacy_behaviour` | Không `agent_requests`; booking + replay idempotent như cũ |
| 17 | Thứ tự outbox | `test_outbox_order_and_audit_carry_request_revision` | `call.created → handoff.requested → claimed → active → booking.confirm → modify → cancel`, sequence tăng, payload revision 1,2,3 + request_id |
| 18 | Revision cũ bị từ chối | test 9 | `DashboardConflict: Draft revision changed` |
| + | Tương thích: booking AI không bị operator chạm vẫn resume | `test_untouched_ai_booking_still_resumes_without_rebooking` | Như trước PR-04 |

## Số liệu thực tế

- `tests/test_checkpoint_consistency.py`: **17 passed**; lặp 5 lần với `-W error::PytestUnhandledThreadExceptionWarning`, đều 17 passed.
- Nhóm hồi quy (checkpoint, dashboard store/API, production features, agent resilience, request recovery, voice controller/streaming, handoff PR-03, SQLite PR-02, latency booking, booking suggestions): **252 passed**.
- Toàn suite: **637 passed, 0 failed, 0 skipped** (620 + 17). Node `tests/*.cjs` 5/5. SHA `data/` không đổi. Không gọi provider live.
