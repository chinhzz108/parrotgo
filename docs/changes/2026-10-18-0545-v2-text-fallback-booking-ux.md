# PARROTGO V2 — Text fallback and booking UX

## Yêu cầu và mục tiêu

Thêm Voice/Text fallback dùng chung state và cải thiện booking UX trên nền hotfix `9e3e8f42e4d1fc705a26055349a16ded18951502`, với `origin/main` tại `dc3f562277f01827924211e4df1e12dd903e31c5` làm parent.

## Hành vi trước và sau

Sau khi chọn nhập chữ, final STT đến muộn bị loại bỏ; voice chỉ trở lại khi UI gửi chuyển voice rõ ràng. UI giữ text-only mode sau khi chuyển kênh. Lời xác nhận booking dùng mã tham chiếu ổn định dạng `PG-XXXXXXXXXXXX`; `booking_id` UUID vẫn được giữ trong state/persistence và không đọc nguyên dạng cho khách.

## File/module đã thay đổi

- `src/core/state.py`
- `src/db/sqlite_manager.py`
- `src/livekit_agent.py`
- `src/services/booking_outcome.py`
- `src/services/dashboard_text.py`
- `src/services/language.py`
- `src/services/voice_controller.py`
- `src/web/static/index.html`
- `src/web/static/js/app.js`
- `tests/test_booking_nationwide.py`
- `tests/test_prod03_journeys.py`
- `tests/test_v2_text_fallback.py`
- `docs/changes/2026-10-18-0545-v2-text-fallback-booking-ux.md`

## Quyết định kỹ thuật và lý do

`/api/customer/text` tiếp tục dùng chung dashboard queue và `SessionRunner`; controller cũ không có setter vẫn được hỗ trợ trong test doubles. Reference được lưu trong SQLite với unique partial index và có retry collision trong transaction. Không thêm fare, ETA, driver assignment hoặc provider call.

## Kiểm thử

- Targeted V2, voice hotfix, booking, Sprint 04: `64 passed`.
- Full Python suite trên môi trường host: `1571 passed, 10 failed`.
- 9 lỗi wrapper Vietmap/live-safety do worktree không có `.venv/bin/python`; không có live provider call.
- 1 lỗi OpenAPI contract hiện hữu ngoài phạm vi V2; chưa sửa snapshot.
- `node --check src/web/static/js/app.js`: đạt.
- `git diff --check`: đạt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Schema booking được mở rộng tương thích bằng cột nullable `customer_reference`; dữ liệu booking cũ được backfill và reference được unique trong storage. Không tích hợp dispatch. Chưa có provider-side cost cap; các giới hạn hiện tại là application-level.

## Hạn chế còn lại và cách hoàn tác

Chưa chứng minh client nghe âm thanh thật từ LiveKit/Azure; acceptance voice thật vẫn cần staging cô lập. Không commit trong tác vụ này; nếu cần hoàn tác, review riêng các path đã thay đổi trước khi tạo local commit.
