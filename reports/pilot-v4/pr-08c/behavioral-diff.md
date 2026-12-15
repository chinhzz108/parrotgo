# PR-08C — Khác biệt hành vi

So sánh bản tích hợp (tree `ed95b51`) với feature `c83a540` và main `37dc65a`.

## Với cấu hình mặc định (`SERVICE_AREA_PROVINCES` rỗng, cờ `ADDRESS_VERIFICATION_ENABLED` như hiện tại)

| Tình huống | Feature | Main | Tích hợp |
|---|---|---|---|
| Địa chỉ ngoài 7 tỉnh miền Bắc (ví dụ HCM) | `out_of_area` | tìm kiếm, nhận | tìm kiếm, nhận (giống main) |
| Khách nêu thành phố khác cho một địa điểm có thật ("sân bay Nội Bài, TP.HCM") | probe → `confirm_place` + `city_conflict` | không tìm thấy trong HCM → hỏi lại | tìm trong HCM trước. Không thấy → probe tên địa điểm một lần (dùng chung ngân sách) → `confirm_place` + `city_conflict` |
| Mâu thuẫn số nhà hoặc ngõ/ngách | `verify_result` chặn; đọc lại có thể dùng tên khách | có thể thay bằng tên khách khi anchor khớp | `verify_result` chặn. Đọc lại **không** thay bên nào (Q2) |
| Chuỗi nhiều chi nhánh, khác tỉnh, không nêu tỉnh | `distinguish` | `city` | `city` (Q3) |
| Chuỗi nhiều chi nhánh, cùng tỉnh | `distinguish` | chọn ứng viên đầu | `distinguish` (Q3) |
| Nêu tỉnh, hoặc có chi tiết phân biệt | chọn | chọn | chọn, không hỏi |
| Hết ngân sách request (6 / địa chỉ) | không có ngân sách | `TimeoutError` → `map_service` bắt → `API_ERROR` | `API_ERROR` + `clarification_kind=request_budget_exhausted`, giữ `raw` (Q4) |
| Metric `handoff_intent_persisted` | mỗi commit `operator_required` | không có | mỗi lần **chuyển sang** `operator_required` (Q5) |
| Địa chỉ chưa xác minh khi `booking_pending` | `operator_required`, không ghi booking | không có guard | giữ guard, kể cả khi có `booking_outcome` |
| Kết quả booking | `{booking_id}` | `{**booking_outcome, booking_id}` | như main |
| Văn bản phạm vi (`service_area`, FAQ, `out_of_area`) | 7 tỉnh | "toàn quốc Việt Nam" | như main |

## Khi pilot đặt `SERVICE_AREA_PROVINCES` (ví dụ 7 tỉnh)

- Tìm kiếm vẫn toàn quốc. Địa điểm ngoài phạm vi đã định vị → `out_of_area`, `service_area_allowed=False`. Kết quả provider có `location_resolved=True`.
- Lời thoại `out_of_area`: "Dạ {điểm đón/đến} này nằm ngoài khu vực tổng đài đang nhận đặt xe ({danh sách}). Mình cho em địa chỉ khác trong khu vực này nhé?" **Đây là câu chữ mới, cần chủ dự án duyệt.**
- `coverage_answer`, FAQ và trường `service_area` gửi cho LLM/LiveKit liệt kê đúng các tỉnh đã cấu hình.
- Tên tỉnh sai bị bỏ qua (fail closed). Nếu không tên nào hợp lệ, không nhận booking ở đâu cả, và lời thoại ghi "chưa cấu hình tỉnh nào".

## Không đổi

- Schema DB, migration, dữ liệu seed.
- Hình dạng HTTP API (chỉ giá trị `service_area` phụ thuộc cấu hình).
- Busy timeout và WAL opt-in của SQLite, admission, reservation/heartbeat.
- Fencing của checkpoint/operator, guard version/turn.
- Phân loại lỗi provider của evaluator (`PROVIDER_*`, `NOT_SCORED`). `map_budget` không hoạt động trong evaluator, vì evaluator dùng `_EVAL_REQUEST_BUDGET` riêng; trong `_fetch_json`, `map_budget.consume()` chạy trước bước reserve của eval.
- `raw`, số nhà, ngõ/ngách, cổng: chỉ ghi vào ghi chú (note), không ghi đè.

## Chưa đổi (giới hạn)

Văn bản tĩnh vẫn ghi "toàn quốc" dù pilot đã cấu hình phạm vi hẹp hơn:
- `src/web/static/landing.html` (FAQ);
- `src/web/static/js/app.js` ("Tổng đài toàn quốc");
- `src/cli/runner.py` (banner CLI);
- `src/testing/*` (kịch bản test).
