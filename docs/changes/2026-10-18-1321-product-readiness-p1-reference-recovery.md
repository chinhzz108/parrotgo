# Product readiness P1 — Mã PG, khôi phục đơn sau tải lại, hỏi đáp bằng tin nhắn

Thời điểm: 2026-10-18 13:21 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-1321-product-readiness-p1-reference-recovery.md`.

## Yêu cầu và mục tiêu

- Khách chỉ thấy và sao chép mã `customer_reference` (`PG-…`) đã lưu, không bao giờ thấy UUID nội bộ của đơn.
- Chủ tài khoản đã đăng nhập xem lại được tóm tắt đơn sau khi tải lại trang.
- Khách hỏi sau khi đặt xe bằng tin nhắn, dùng chung `post_booking_turn()`.
- Base `origin/main` `40e0066`, worktree `~/parrotgo-work/readiness-p1`, nhánh `feature/product-readiness-p1`. Chỉ kiểm thử offline.

## Hành vi trước và sau

| Tình huống | Trước | Sau |
|---|---|---|
| Câu trả lời sau đặt xe (voice/tin nhắn) | Đọc UUID nội bộ của đơn | Đọc mã `PG-…` đã lưu |
| Nút "Sao chép mã đơn" | Sao chép UUID nội bộ | Sao chép mã `PG-…` |
| Thiếu mã PG ở kết quả | Hiển thị UUID thay thế | Không hiển thị kết quả; chỉ chấp nhận mã đúng dạng `PG-` + 12 ký tự hex |
| Dữ liệu gửi xuống trình duyệt (`booking_result`, ACK, `turn_event`, `booking_state`) | Có `booking_id` | Chỉ có `booking_reference`. ACK được chặn theo `result_id` ngẫu nhiên kèm mã PG |
| Tải lại trang sau khi đặt xe | Mất kết quả | Chủ tài khoản thấy lại tóm tắt chỉ đọc: mã PG, đang chờ nhân viên xác nhận, chưa có tài xế/ETA/giá, yêu cầu đang chờ |
| Người khác, khách vãng lai, chỉ có mã PG hoặc link cuộc gọi | — | 404/401, không lộ thông tin |
| "Xe tới chưa?" gõ trong cuộc gọi sau khi đặt | Đi được qua chế độ hỗ trợ nhưng hết thời gian sau 15 giây im lặng | Trả lời trung thực; chờ tới 60 giây khi khách gõ, vẫn trong hạn 180 giây |

## File/module đã thay đổi

- `src/services/post_booking.py`: câu trả lời dùng `customer_reference`; thiếu mã thì chuyển nhân viên.
- `src/services/voice_controller.py`:
  - Sự kiện `booking_result`, `post_booking_support` và `turn_event` gửi mã PG.
  - ACK so khớp `result_id` và mã PG.
  - Thời gian chờ khi khách gõ ở chế độ hỗ trợ.
- `src/livekit_agent.py`, `src/web/presentation.py`: `booking_state` trả `booking_reference` thay cho `booking_id`.
- `src/services/customer_booking.py` (mới): tóm tắt đơn an toàn cho khách.
- `src/web/routes/dashboard.py`: `GET /api/customer/booking`.
- `src/web/static/js/app.js`, `src/web/static/js/dashboard_customer.js`, `src/web/static/index.html`: chỉ dùng mã PG; khôi phục tóm tắt khi tải lại; tăng phiên bản cache của script.
- `src/config.py`, `.env.example`: `VOICE_POST_BOOKING_TEXT_IDLE_SECONDS=60`.
- Test:
  - Mới: `tests/test_readiness_p1.py` (10 test), `tests/test_booking_reference_ui.cjs`.
  - Cập nhật: `tests/test_prod03_journeys.py`, `tests/test_prod03_voice_support.py`, `tests/test_booking_result.cjs`. Assertion cũ yêu cầu có UUID; nay yêu cầu có mã PG và không có UUID.
- `reports/readiness-p1/`: log kiểm thử.

## Quyết định kỹ thuật và lý do

- Endpoint tóm tắt dùng lại kiểm tra quyền sẵn có. Cookie cuộc gọi phải hợp lệ, và `own_call` phải xác nhận đúng tài khoản cùng đúng phiên đăng nhập đã bắt đầu cuộc gọi (`owner_auth_hash`). Cuộc gọi khách vãng lai và môi trường không có hệ thống tài khoản luôn trả 404, theo nguyên tắc AUTH-01. Mã PG hay số điện thoại không phải khóa truy cập.
- Tóm tắt chỉ đọc, chỉ nói điều DB ghi: đơn đã lưu, chờ nhân viên xác nhận. Không có tài xế, ETA hay giá. Yêu cầu hủy đang chờ không bao giờ được hiển thị là đã hủy.
- Không thay đổi schema: `customer_reference` đã có sẵn, kèm migration và index unique.
- Tin nhắn gõ dùng đúng đường sẵn có: `/api/customer/text` → `dispatch_one_async` → chế độ hỗ trợ → `post_booking_turn()`. Không tạo luồng mới. Message ID và segment ID tiếp tục chống trùng.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`.

- Test mới trên `origin/main` không đổi: 10 test Python fail, test UI fail (`reports/readiness-p1/red-on-main.log`). Trên bản mới: tất cả passed, ổn định qua 3 lần chạy.
- Python 3.12.12, toàn bộ suite: 1595 passed.
- Node: 12/12.
- Robustness so với `40e0066` (`compare --gate-safety`): 0 regression, 0 safety failure.
  - smoke: 100/100.
  - regression: 999/1, lỗi `correction_06` đã biết.
- Python 3.11.17 (Docker, tắt mạng):
  - Kết quả: 1571 passed, 13 failed, 11 errors. Main chạy cùng môi trường cũng có đúng tập lỗi này.
  - Không có lỗi nào chỉ xuất hiện ở bản mới. Nguyên nhân: RAG cần mạng, keychain cần macOS, test công cụ repo cần git checkout.
- Secret scan 0 finding; `git diff --check` sạch.
- Chưa chạy: trình duyệt thật, LiveKit hay Azure thật, đăng nhập Google thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Thêm endpoint `GET /api/customer/booking`; không đổi endpoint cũ.
- `booking_state` của API web/LiveKit đổi key `booking_id` thành `booking_reference`. Không consumer nào trong repo đọc key cũ.
- ACK `booking_result` từ client cũ (gửi `booking_id`) sẽ không được chấp nhận. Script đã tăng phiên bản cache để trình duyệt tải bản mới. Nếu một client cũ vẫn chạy, kết quả đặt xe vẫn được lưu, nhưng cuộc gọi kết thúc thay vì vào chế độ hỗ trợ.
- Thêm cấu hình `VOICE_POST_BOOKING_TEXT_IDLE_SECONDS` (mặc định 60).
- Không đổi schema hay `dispatch_status`.

## Hạn chế còn lại và cách hoàn tác

- Sau khi cuộc gọi kết thúc, khách chỉ xem được tóm tắt; không gửi tin hỏi tiếp được, vì `enqueue` từ chối cuộc gọi đã kết thúc.
- Khách vãng lai không khôi phục được tóm tắt, theo đúng thiết kế.
- Hoàn tác: revert các file trên và xóa hai file test mới.
