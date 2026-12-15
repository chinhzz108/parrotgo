# PR-04: Nhất quán giữa chỉnh sửa của operator và checkpoint AI

Thời điểm: 16/10/2026 02:21 (UTC+7). Tên file: `2026-10-16-0221-pr04-checkpoint-consistency.md`.

## Yêu cầu và mục tiêu

Pilot V4.1, PR-04 (nền PR-01..03, 620 pass). Chỉnh sửa booking của operator (confirm/modify/cancel) phải có hiệu lực khi khách resume hoặc AI tiếp tục; checkpoint cũ không được ghi đè booking mới hơn. Giữ booking guard, voice epoch, state version, request generation và handoff recovery PR-03.

## Hành vi trước và sau

Trước: khi khách bấm hỗ trợ trên giao diện, checkpoint vẫn `collecting`. Operator sửa hoặc hủy booking chỉ trên `bookings`. Khách resume trong 900 s thì AI tiếp tục từ checkpoint cũ và tạo **booking thứ hai** cho session mới, kể cả sau khi operator hủy. Operator commit không fence lượt AI đang chuẩn bị hoặc worker khác. Đã tái hiện: 11 test đỏ.

Sau: operator commit tăng `agent_requests.generation` cùng giao dịch, nên mọi ghi AI cũ thất bại có kiểm soát. Offer/resume đối chiếu `bookings` + `dashboard_booking_audit` của mọi session thuộc request; nếu lệch thì không offer / từ chối resume (fail closed). Outbox `booking.*` có `revision`, `request_id`, `generation`.

## File/module đã thay đổi

- `src/services/dashboard_booking.py`: trong giao dịch `commit`, fence generation của request sở hữu session; payload outbox bổ sung revision/request_id/generation.
- `src/db/sqlite_manager.py`: `_operator_changed()`; dùng trong `resumable_request` (không offer) và `resume_request` (dưới `BEGIN IMMEDIATE`, ném `PersistenceError`).
- `tests/test_checkpoint_consistency.py` (mới): 17 test, gồm 2 test fault-injection dừng giao dịch đang giữ write lock.
- `docs/AGENT_RESILIENCE.md`; `reports/pilot-v4/pr-04/` (thiết kế, kết quả test, log đỏ, log/JUnit).

## Quyết định kỹ thuật và lý do

Chọn **B: fence + đối chiếu canonical khi resume**, loại **A: đồng bộ checkpoint**, vì A buộc dashboard tự dựng state LangGraph và ghi checkpoint bằng SQL, trái nguyên tắc reducer sở hữu slots/revision. Lời thoại trong checkpoint cũ cũng vẫn sai. B dùng lại `generation` và `BEGIN IMMEDIATE` có sẵn, không tạo bản sao booking mutable, không migration, và AI không tự giải quyết xung đột. Dấu vết operator lấy từ `dashboard_booking_audit` (đã có actor/reason/thời điểm/before/after). Chi tiết so sánh: `reports/pilot-v4/pr-04/checkpoint-consistency-design.md`. Không sửa VoiceController: lỗi resume dùng nhánh có sẵn "chưa thể khôi phục… nhờ tổng đài viên".

## Kiểm thử

- Đỏ trước sửa: 11 failed / 6 passed trên `tests/test_checkpoint_consistency.py`.
- Sau sửa: 17 passed; lặp 5 lần với cảnh báo thread thành lỗi, đều pass.
- Nhóm hồi quy (checkpoint, dashboard store/API, production, agent resilience, request recovery, voice controller/streaming, handoff PR-03, SQLite PR-02, latency booking, booking suggestions): 252 passed.
- Toàn suite `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr04/full`: **637 passed, 0 failed, 0 skipped**. Node 5/5. SHA `data/` không đổi; không gọi provider live.
- Chưa chạy: LiveKit/Redis/VPS thật (BLOCKED).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không migration, không đổi schema, API HTTP, seed hay cấu hình. Outbox `booking.*` thêm khóa (bổ sung). Hành vi mới: request có thao tác operator trên booking không còn được mời "tiếp tục" trong 900 s; resume AI thông thường giữ nguyên. Khi dashboard tắt (không có `agent_requests`), code mới không chạy. Worker và Web nên cập nhật cùng image; image cũ đọc được dữ liệu mới (chỉ `generation` tăng).

## Hạn chế còn lại và cách hoàn tác

- Fail closed nghĩa là khách không được tóm tắt lại booking do operator sửa khi gọi lại; họ nhận lời mời đặt mới/hỗ trợ. Hiển thị booking canonical cho khách cần thiết kế lời thoại riêng.
- Nếu operator chỉ xử lý call mà không chạm booking (kết thúc `not_booked`), checkpoint AI vẫn được offer như trước.
- Runner AI bị fence sẽ trả "chưa lưu được" ở mỗi lượt sau; trong luồng chuẩn bot đã bị tách khi operator tiếp quản nên khách không nghe thấy.
- Chưa có test LiveKit end-to-end hai thiết bị.

Hoàn tác: `git checkout` các thay đổi PR-04 trong `src/services/dashboard_booking.py`, `src/db/sqlite_manager.py`; xóa `tests/test_checkpoint_consistency.py` và đoạn mới trong `docs/AGENT_RESILIENCE.md`. Không cần hoàn tác dữ liệu.
