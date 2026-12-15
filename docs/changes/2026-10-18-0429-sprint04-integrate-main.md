# Tích hợp Sprint 04 (hộp công việc tổng đài viên) vào main mới nhất

Thời điểm: 2026-10-18 04:29 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0429-sprint04-integrate-main.md`.

## Yêu cầu và mục tiêu

Đưa Sprint 04 (cây đã review `ab9700b`, base PROD-03 `2badf99`) vào nhánh `feature/parrotgo-main-20261018` tại `7f1dc45`. Không ghi đè code mới của main. Chỉ làm local, không commit.

## Hành vi trước và sau

- Trước: main `7f1dc45` có PROD-03 (PR #12) và hai commit mới "sửa lỗi vòng lặp":
  - Câu xác nhận chuyển tiếp địa chỉ trong `response_planner.py`.
  - Gọi rõ vai trò địa chỉ trong `templates.py`.
  - Chưa có hộp công việc hay follow-up bền vững.
- Sau:
  - Mỗi đơn có một task tổng đài viên, commit cùng giao dịch với đơn.
  - Yêu cầu đổi, hủy hoặc gặp nhân viên sau khi đặt xe được lưu trước khi bot xác nhận.
  - Dashboard có mục "Công việc cần xử lý".
  - Hai thay đổi mới của main được giữ nguyên.

## File/module đã thay đổi

Áp dụng nguyên diff `2badf99 → ab9700b` (16 đường dẫn); không có xung đột:

- `src/db/operator_tasks.py`, `src/web/static/js/dashboard_tasks.js` (mới).
- `src/cli/runner.py`, `src/db/sqlite_manager.py`, `src/services/dashboard_booking.py`, `src/services/post_booking.py`, `src/web/routes/dashboard.py`, `src/web/static/dashboard.html`.
- `tests/test_sprint04_operator_tasks.py`, `tests/test_dashboard_tasks.cjs` (mới), `tests/test_prod03_voice_support.py`.
- `docs/REPO_GUIDE.md`, `docs/changes/2026-10-18-0315-sprint04-operator-task-inbox.md`, `reports/sprint04/`.

Thêm cho bước tích hợp:

- `docs/changes/2026-10-18-0429-sprint04-integrate-main.md`.
- `reports/sprint04-main/` (log kiểm thử trên main).

## Quyết định kỹ thuật và lý do

- Không đường dẫn nào trong 16 file bị main sửa sau `2badf99`. Hai commit mới của main chỉ chạm `response_planner.py`, `templates.py`, tài liệu và một test, nên diff áp dụng sạch.
- Đã đọc diff của main: các thay đổi mới chỉ thêm câu chuyển tiếp lúc thu thập địa chỉ, không chạm luồng đặt xe, sau đặt xe, dashboard hay lưu trữ.
- Không sửa code của main, kể cả hai lỗi có sẵn dưới đây.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`, Python 3.12.

- Sprint 04 và các test liên quan (PROD-03, dashboard, watchdog, admission): 131 passed. Node 10/10.
- Toàn bộ suite: 1549 passed, 1 failed, bỏ qua `tests/test_bot_conversation_fixes.py` vì file này không import được.
  - Test lỗi: `test_U_english_guest_stays_in_english_for_following_questions`.
  - Main nguyên bản chạy cùng cách lỗi đúng test này, cộng 9 test công cụ repo lỗi trong worktree.
  - Không có lỗi nào chỉ xuất hiện ở bản tích hợp.
- Robustness so với main `7f1dc45` (`compare --gate-safety`): 0 regression, 0 safety failure.
  - smoke: 100/100.
  - regression: 999/1, lỗi `correction_06` đã biết.
- Kiểm tra DB thật: sau một lượt đặt xe và hai lần "Hủy đơn giúp tôi":
  - 1 đơn `confirmed`/`not_integrated`.
  - 1 task `new_booking` và 1 task follow-up `cancel`.
  - Sự kiện audit cho cả hai task.
- Secret scan 0 finding; `git diff --check` sạch.
- Chưa chạy: Python 3.11, trình duyệt thật, cuộc gọi thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Giống Sprint 04:

- Thêm hai bảng bằng `CREATE TABLE IF NOT EXISTS`.
- Thêm endpoint `/api/dashboard/tasks*`.
- Không đổi API cũ, cấu hình hay `dispatch_status`.

## Hạn chế còn lại và cách hoàn tác

Lỗi có sẵn trên main, không do Sprint 04:

1. `tests/test_bot_conversation_fixes.py` tại `7f1dc45` còn dấu xung đột merge (`<<<<<<< HEAD` … `>>>>>>> 1904d16`). Pytest lỗi khi thu thập test, nên CI chạy toàn bộ suite sẽ đỏ.
   - Đã thử trên bản sao: giữ nhánh HEAD (test mới của main) thì cả 25 test của file đều passed.
2. Câu chuyển tiếp địa chỉ mới của main là tiếng Việt cố định, nên khách nói tiếng Anh nghe một câu tiếng Việt trước câu trả lời tiếng Anh. Đây là lỗi của `test_U_english_guest…`.

Hoàn tác: đảo ngược diff `2badf99 → ab9700b` và xóa hai đường dẫn tích hợp mới.
