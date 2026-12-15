# Sprint 04 — Hộp công việc cho tổng đài viên

Thời điểm: 2026-10-18 03:15 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0315-sprint04-operator-task-inbox.md`.

## Yêu cầu và mục tiêu

Mỗi yêu cầu đặt xe đã lưu thành công phải trở thành một công việc tổng đài viên xử lý được. Mỗi yêu cầu đổi, hủy hoặc gặp nhân viên sau khi đặt xe phải được lưu bền vững và gắn với đơn.

- Base: commit PROD-03 `2badf99`. CI của PR `release/prod03-journeys` đã xanh (Change reports, Build/tests).
- Worktree riêng `~/parrotgo-work/sprint04`, nhánh `feature/sprint04-operator-ops`.
- Chỉ kiểm thử offline.

## Hành vi trước và sau

| Hành trình | Trước | Sau |
|---|---|---|
| Bot lưu đơn | Đơn chỉ nằm trong tab "Lịch sử"; không có hàng đợi, người xử lý, trạng thái hay ghi chú | Có task `new_booking`, commit trong cùng giao dịch với đơn; hiện ở mục "Công việc cần xử lý" |
| Tổng đài viên xử lý | Không có thao tác cho đơn bot đã lưu | Xem chi tiết → nhận xử lý → đang xử lý → ghi chú → hoàn tất với kết quả; mỗi bước có lịch sử |
| Khách đổi, hủy hoặc gặp nhân viên sau đặt xe | Bot nói "chưa chuyển máy được", không lưu gì | Lưu task `follow_up` trước; chỉ khi commit xong bot mới nói "đã ghi nhận… đơn chưa thay đổi/chưa bị hủy cho tới khi nhân viên xử lý" |
| STT final trùng, khách nhắc lại | — | Dùng lại task đang mở, không tạo trùng |
| Lỗi lưu follow-up | — | Không nói "đã ghi nhận"; dùng câu cũ (gọi lại để gặp nhân viên) |
| Hoàn tất với kết quả "đã hủy đơn" | — | Bị từ chối (409) nếu đơn chưa thực sự bị hủy bởi quy trình hủy có thẩm quyền |

## File/module đã thay đổi

- `src/db/operator_tasks.py` (mới):
  - Bảng `operator_tasks` và `operator_task_events`.
  - Tạo task đơn mới (tối đa một task cho mỗi đơn) và đối chiếu bù cho đơn chưa có task.
  - Follow-up không trùng: index unique theo đơn và loại yêu cầu khi task chưa xong.
  - Nhận, trả lại, đổi trạng thái, ghi chú, hoàn tất theo version; che số điện thoại trong danh sách.
- `src/db/sqlite_manager.py`: tạo bảng task khi khởi tạo DB; tạo task trong giao dịch `persist_turn`.
- `src/services/dashboard_booking.py`: tạo task khi tổng đài viên tạo đơn mới.
- `src/cli/runner.py`: `post_booking_turn` lưu follow-up trước khi trả lời (`_record_follow_up`).
- `src/services/post_booking.py`: câu "đã ghi nhận" chỉ dùng khi `recorded=True`.
- `src/web/routes/dashboard.py`: `GET /api/dashboard/tasks`, `GET /api/dashboard/tasks/{id}`, `POST /api/dashboard/tasks/{id}/{assign|release|status|note|resolve}`.
- `src/web/static/dashboard.html`, `src/web/static/js/dashboard_tasks.js` (mới): mục "Công việc cần xử lý".
- `tests/test_sprint04_operator_tasks.py` (mới, 10 test), `tests/test_dashboard_tasks.cjs` (mới).
- `tests/test_prod03_voice_support.py`: đổi một assertion về câu trả lời hủy, từ "không tự hủy" sang "chưa bị hủy" (hợp đồng mới, vẫn kiểm đơn không bị hủy).
- `docs/REPO_GUIDE.md`: thêm dòng bản đồ module.
- `reports/sprint04/`: log kiểm thử.

## Quyết định kỹ thuật và lý do

- Dùng lại phiên đăng nhập, allowlist, CSRF, Origin và idempotency của dashboard. Mọi thao tác ghi chạy trong `BEGIN IMMEDIATE` với kiểm tra version.
- Không có vai trò quản trị: mọi tổng đài viên trong allowlist được xem và nhận việc; chỉ người nhận mới đổi trạng thái hoặc hoàn tất.
- Task commit cùng đơn: lỗi tạo task thì đơn cũng rollback, và lượt xác nhận sau vẫn đặt đúng một lần. Đối chiếu khi mở hộp việc bù cho đơn tạo từ đường khác.
- Không thay đổi `bookings` hay `dispatch_status`. Kết quả xử lý là của task, không phải trạng thái điều phối.
- Danh sách che số điện thoại; chi tiết hiện đủ cho tổng đài viên đã đăng nhập. Nội dung khách nói được cắt 300 ký tự và hiển thị dạng văn bản.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- `tests/test_sprint04_operator_tasks.py`: 10 passed. Kiểm các trường hợp sau:
  - Luồng đơn → hộp việc → nhận → xử lý → ghi chú → hoàn tất.
  - Follow-up được lưu, không trùng và được hoàn tất.
  - Chặn kết quả "đã hủy đơn" giả.
  - Không báo "đã ghi nhận" khi lưu lỗi.
  - Booking và task commit cùng nhau; thử lại vẫn đặt đúng một lần.
  - Đối chiếu bù task.
  - Truy cập trái phép: thiếu đăng nhập, sai CSRF hoặc Origin, việc của người khác, version cũ, kết quả không hợp lệ, email bị gỡ khỏi allowlist.
  - 4 thao tác nhận việc đồng thời chỉ một thành công.
  - Retry cùng Idempotency-Key không áp dụng hai lần.
  - Voice: STT final trùng 3 lần chỉ tạo 1 follow-up.
- Node: 10/10 (thêm `test_dashboard_tasks.cjs`).
- Python 3.12, toàn bộ suite: 1574 passed.
- Robustness so với `2badf99` (`compare --gate-safety`): 0 regression, 0 safety failure.
  - smoke: 100/100.
  - regression: 999/1, lỗi `correction_06` đã biết.
- Python 3.11 (Docker, tắt mạng):
  - 1550 passed, 13 failed, 11 errors; nền chạy cùng môi trường cũng 13 failed, 11 errors.
  - Không có lỗi nào chỉ xuất hiện ở mã mới.
  - Nguyên nhân: test RAG cần mạng; keychain cần macOS; test công cụ repo không chạy được trong git worktree.
- Secret scan 0 finding; `git diff --check` sạch.
- Chưa chạy: trình duyệt thật, OAuth Google thật, cuộc gọi thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Thêm hai bảng bằng `CREATE TABLE IF NOT EXISTS`. Không sửa bảng hay dữ liệu cũ.
- Đơn cũ nhận task khi hộp việc được mở lần đầu.
- Không đổi API cũ hay cấu hình. Chỉ thêm endpoint `/api/dashboard/tasks*`.

## Hạn chế còn lại và cách hoàn tác

- Hủy hoặc đổi đơn đã kết thúc cuộc gọi vẫn chưa có quy trình có thẩm quyền: luồng `confirm/modify/cancel` hiện tại cần sở hữu một cuộc gọi đang mở.
- Chưa có thông báo đẩy hay chuông cho task mới; danh sách tự làm mới mỗi 15 giây.
- Chưa có vai trò quản trị để gỡ người nhận việc khi họ vắng.
- Hoàn tác: revert các file trên. Hai bảng mới có thể giữ lại hoặc xóa vì không bảng cũ nào phụ thuộc.
