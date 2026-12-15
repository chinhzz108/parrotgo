# PR-08D — An toàn phạm vi nhận booking

## 1. Hợp đồng cấu hình mới

| `SERVICE_AREA_MODE` | `SERVICE_AREA_PROVINCES` | Kết quả |
|---|---|---|
| `nationwide` (mặc định) | rỗng | Nhận booking toàn quốc. **Giống hệt main**; câu chữ không đổi |
| `nationwide` | có giá trị | **Từ chối khởi động**: `SERVICE_AREA_PROVINCES is only valid with SERVICE_AREA_MODE=pilot` |
| `pilot` | rỗng, chỉ có khoảng trắng hoặc dấu phẩy | **Từ chối khởi động** |
| `pilot` | có ít nhất một tên tỉnh không hợp lệ | **Từ chối khởi động** (ví dụ "Hai Phongg") |
| `pilot` | toàn tên hợp lệ | Chỉ nhận booking ở các tỉnh trong danh sách |
| giá trị khác (ví dụ `all`) | — | Từ chối (`Literal`) |

- **Lớp dự phòng khi chạy:** nếu validation bị vượt qua (ví dụ monkeypatch), chế độ pilot với danh sách rỗng sẽ không nhận booking ở đâu cả. Tên không hợp lệ bị bỏ qua và không bao giờ mở rộng thành toàn quốc.
- **Thay đổi so với PR-08C:** trước đây chỉ cần đặt danh sách tỉnh là bật giới hạn. Nay phải đặt chế độ `pilot` tường minh, vì `APP_ENV` chỉ có `local`/`production` và không có giá trị staging để tự suy ra pilot.
- **Giới hạn còn lại:** nếu staging/pilot **quên** đặt `SERVICE_AREA_MODE=pilot`, hệ thống chạy toàn quốc như main. Không thể phân biệt trường hợp này mà không đổi mặc định của môi trường khác, và việc đổi mặc định chưa được phê duyệt. Phải đưa vào checklist triển khai pilot (xem release-gate).
- `province_key` / `parse_service_area` được chuyển sang `admin_normalizer`, một module thuần không import config, để config tự validate được. `service_area.province_key` vẫn được re-export như cũ.

## 2. Tìm kiếm và điều kiện nhận booking

| Yêu cầu | Cách đảm bảo | Test |
|---|---|---|
| Tìm địa chỉ toàn quốc | `vietmap_v4` lọc theo `VIETNAM_PROVINCES`, không theo phạm vi pilot | `test_q1_nationwide_*`, `test_booking_nationwide` |
| Điều kiện nhận booking theo cấu hình | `in_service_area` dùng `serviceable_provinces()` | `test_q1_pilot_*`, `test_verified_place_outside_pilot_is_out_of_area` |
| Địa chỉ chưa xác minh không bị coi là `out_of_area` | `vietmap_v4` trả `out_of_area` kèm đủ trường của provider (`location_resolved=True`). `map_resolver` chạy `verify_result` **trước**: bị loại → `not_found`; chưa xác minh → `unverified_detail`; chỉ khi đã xác minh mới trả `out_of_area` | `test_unverified_place_outside_pilot_is_not_reported_out_of_area` |
| Không tạo booking ngoài vùng | Guard mới trong `persistence_node`: ở chế độ pilot, mọi địa chỉ `confirmed` phải có tọa độ và tỉnh nằm trong phạm vi. Nếu không chứng minh được → `collecting`, câu `out_of_area`, không ghi booking. Chế độ `nationwide` không đổi | `test_pilot_never_books_outside_or_unprovable_scope` (HCM / thiếu tỉnh / thiếu tọa độ → 0 booking), `test_pilot_books_inside_scope`, `test_nationwide_default_books_a_southern_address` |
| Không tự chọn tỉnh | Không có danh sách mặc định nào; danh sách 7 tỉnh chỉ có trong test | — |

## 3. Câu `out_of_area` (chỉ ở chế độ pilot)

> Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này. Anh/chị vui lòng kiểm tra lại {điểm đón/điểm đến/điểm dừng}, hoặc để em chuyển yêu cầu cho tổng đài viên hỗ trợ ạ.

- Vế "chuyển tổng đài viên" chỉ xuất hiện khi `DASHBOARD_ENABLED=true` (có hàng đợi handoff). Nếu không, câu kết bằng "… kiểm tra lại {…} giúp em ạ."
- Câu chữ gần như nguyên văn đề xuất của chủ dự án. Chỗ khác duy nhất: thay "điểm đón" bằng đúng vai trò của địa chỉ (đón/đến/dừng).
- Chế độ `nationwide` giữ câu của main (địa chỉ chưa xác định được trong Việt Nam).

## 4. Rà nội dung phạm vi cũ

| Vị trí | Trạng thái |
|---|---|
| FAQ seed `data/seed_data/policy_faqs.json` | Trung tính ("tùy thuộc phạm vi phục vụ"); không cần sửa |
| `qa_dispatcher` (FAQ cũ có "miền Bắc", "7 tỉnh", "bán kính") | Đã có override; câu trả lời liệt kê `service_province_names()` theo cấu hình |
| `coverage_answer` | Theo cấu hình (PR-08C) |
| Prompt LiveKit/Web (`service_area`) | `service_label()` (PR-08C) |
| CLI banner `src/cli/runner.py` | **Đã sửa ở PR-08D**: `service_label()` |
| `src/web/static/landing.html:43` ("Tổng đài hỗ trợ toàn quốc Việt Nam") | **Chưa sửa.** HTML tĩnh; muốn thay cần render phía server hoặc câu chữ mới, là quyết định của chủ dự án |
| `src/web/static/js/app.js:158` ("Tổng đài toàn quốc") | **Chưa sửa**, cùng lý do |
| `src/testing/catalog.py`, `offline.py` | Kịch bản test của main cho chế độ toàn quốc; giữ nguyên |
