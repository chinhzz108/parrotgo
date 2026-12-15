# Product readiness P2 — Vòng đời đơn do tổng đài viên xử lý

Thời điểm: 2026-10-18 14:14 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-1414-product-readiness-p2-operator-booking-lifecycle.md`.

## Yêu cầu và mục tiêu

Tổng đài viên có quyền phải xử lý được yêu cầu đổi, hủy và yêu cầu theo dõi của khách: sửa đơn, xác nhận hủy, hoặc từ chối yêu cầu. Kết quả task phải nhất quán với đơn trong cùng một giao dịch, và khách thấy trạng thái mới sau khi tải lại trang.

- Base: `origin/main` `00d8f81` (khớp SHA quan sát).
- Worktree `~/parrotgo-work/readiness-p2`, nhánh `feature/product-readiness-p2`.
- Chỉ kiểm thử offline.

## Hành vi trước và sau

| Tình huống | Trước | Sau |
|---|---|---|
| Khách xin đổi điểm đến sau khi đặt | Task follow-up được ghi; tổng đài viên chỉ đánh dấu "đã xử lý", đơn không đổi | Tổng đài viên sửa đơn ngay từ task. Địa chỉ được phân giải và kiểm tra vùng phục vụ ở server. Phải tích xác nhận và ghi lý do. Đơn tăng revision; task kết thúc `change_handled` |
| Khách xin hủy | Task follow-up; không có đường hủy đơn sau khi cuộc gọi kết thúc | "Xác nhận hủy đơn" (lý do và hộp xác nhận) chuyển đơn sang `canceled`; task kết thúc `cancel_completed`. Hoặc "Từ chối yêu cầu" có lý do: đơn giữ nguyên, task `declined` |
| Chỉ yêu cầu của khách | Không hủy | Vẫn không hủy; tóm tắt hiện "đang chờ" |
| Sửa trường không hỗ trợ, địa chỉ sai, giờ đã qua | — | 422, không thay đổi gì |
| Revision cũ, version task cũ, người khác đã nhận task | — | 409, không thay đổi gì; giao diện báo rõ và tự tải lại |
| Gửi lại cùng Idempotency-Key | — | Trả kết quả cũ, không sửa lần hai |
| Đơn đã hủy | — | Không sửa hay hủy lại được (409); không ghi follow-up mới. Bot trả lời "đơn đã được nhân viên hủy" |
| Tóm tắt cho khách | Mã PG, đang chờ, yêu cầu đang chờ | Thêm trạng thái hiện tại, các trường đã được cập nhật (không có lý do hay người sửa), kết quả yêu cầu hủy (`pending`/`declined`/`canceled`), và còn cần nhân viên xác nhận hay không |

Trạng thái đơn: `confirmed` → `canceled` (kết thúc). `dispatch_status` không bao giờ bị đổi.

## File/module đã thay đổi

- `src/services/booking_operations.py` (mới): `prepare_changes`, `modify`, `cancel`, `reject`; bảng audit `operator_booking_changes`.
- `src/db/operator_tasks.py`: chi tiết task trả thêm mã PG, giá trị đang sửa được, lịch sử thay đổi đơn và nội dung các yêu cầu liên quan.
- `src/db/sqlite_manager.py`: tạo bảng audit khi khởi tạo DB.
- `src/web/routes/dashboard.py`: thêm action `modify_booking`, `cancel_booking`, `reject_request` vào `POST /api/dashboard/tasks/{id}/{action}` sẵn có.
- `src/services/customer_booking.py`: tóm tắt mở rộng.
- `src/services/post_booking.py`: trả lời đúng khi đơn đã bị hủy.
- `src/web/static/js/dashboard_tasks.js`, `src/web/static/dashboard.html`:
  - Trạng thái đơn, mã PG, yêu cầu đang chờ, lịch sử thay đổi.
  - Biểu mẫu sửa đơn, nút hủy và từ chối.
  - Chống bấm hai lần và báo xung đột.
  - Tăng phiên bản cache script.
- Test mới: `tests/test_readiness_p2.py` (24 test), `tests/test_dashboard_booking_lifecycle.cjs`.
- `docs/REPO_GUIDE.md`, `reports/readiness-p2/`.

## Quyết định kỹ thuật và lý do

- Dùng lại hệ thống task, phiên tổng đài viên, CSRF/Origin, `store.idempotent` và `DashboardBooking.address`. Không tạo hệ thống đơn hay task song song.
- Một giao dịch `BEGIN IMMEDIATE` bao gồm idempotency, sửa đơn, audit và kết quả task. Lỗi ở bất kỳ bước nào thì không thay đổi gì, kể cả bản ghi idempotency, nên lần thử lại thực hiện đúng một lần.
- Phân giải địa chỉ chạy trước giao dịch ghi, để không giữ khóa ghi SQLite khi tra cứu.
- Hai lớp kiểm tra đồng thời: version của task và `booking_revision` của đơn. Câu `UPDATE` còn kèm điều kiện revision.
- Không sửa CHECK của bảng task, vì SQLite không đổi được CHECK trên bảng đã tồn tại. Kết quả dùng giá trị sẵn có: `change_handled`, `cancel_completed`, `declined`. Chi tiết trước/sau nằm trong bảng audit mới. Bảng `dashboard_booking_audit` cũ bắt buộc có `call_id`, nên không dùng được cho đơn đã kết thúc cuộc gọi.
- Chỉ task yêu cầu tương ứng được đóng. Sửa hay hủy từ task "đơn mới" không đóng task nào khác.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- Test mới chạy trên `main` chưa sửa: 22 failed, 2 passed. Hai test đạt là test tương thích. Test UI cũng fail (`reports/readiness-p2/red-on-main.log`).
- Test mới trên bản mới: 24 passed, ổn định qua 3 lần chạy. Test UI đạt; nó đã phát hiện một lỗi khiến thông báo xung đột bị xóa ngay, và lỗi này đã được sửa.
- Python 3.12.12, toàn bộ suite: 1619 passed.
- Node: 13/13.
- Robustness so với `00d8f81` (`compare --gate-safety`): 0 regression, 0 safety failure.
  - smoke: 100/100.
  - regression: 999/1, lỗi `correction_06` đã biết.
- Python 3.11.17 (Docker, tắt mạng):
  - Kết quả: 1595 passed, 13 failed, 11 errors. Main chạy cùng môi trường cũng có đúng tập lỗi này.
  - Không có lỗi nào chỉ xuất hiện ở bản mới. Nguyên nhân: RAG cần mạng, keychain cần macOS, test công cụ repo cần git checkout.
- Secret scan 0 finding; `git diff --check` sạch.
- Chưa chạy: trình duyệt thật, đăng nhập Google thật, tra cứu Vietmap thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Schema: thêm bảng `operator_booking_changes` và index. Tạo bằng `CREATE TABLE IF NOT EXISTS` khi khởi tạo DB hoặc khi có thao tác đầu tiên. Không sửa bảng cũ.
- API: thêm ba action vào endpoint task sẵn có; các action cũ không đổi.
- Tóm tắt khách: thêm các field `operator_confirmation_required`, `cancellation`, `accepted_changes`.
- Không đổi cấu hình hay `dispatch_status`.

## Hạn chế còn lại và cách hoàn tác

- Khi tổng đài viên sửa đơn, lời trả lời của bot trong một cuộc gọi đang mở không tự cập nhật. Bot vẫn đọc lại dữ liệu đơn từ DB khi khách hỏi.
- Không gửi thông báo chủ động cho khách; khách thấy thay đổi khi tải lại trang.
- Không có vai trò quản trị để thu hồi task từ tổng đài viên vắng mặt.
- Sửa điểm dừng chưa hỗ trợ.
- Hoàn tác: revert các file trên. Bảng audit có thể giữ lại vì không bảng cũ nào phụ thuộc vào nó.
