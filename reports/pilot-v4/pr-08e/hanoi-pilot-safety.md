# PR-08E — An toàn pilot Hà Nội

## 1. Cấu hình cuối cùng

Trong `deploy/production.env.example`; `.env` thật trên VPS không bị sửa:

```env
APP_ENV=production
SERVICE_AREA_MODE=pilot
SERVICE_AREA_PROVINCES=Hà Nội
ADDRESS_VERIFICATION_ENABLED=true
```

- Parser chấp nhận các dạng `Hà Nội`, `Ha Noi`, `TP Hà Nội` (đều thành khóa `ha noi`). Dạng `Hanoi` **không** hợp lệ, nên ứng dụng từ chối khởi động.
- Mở rộng phạm vi chỉ cần sửa cấu hình, không sửa code. Ví dụ `SERVICE_AREA_PROVINCES=Hà Nội, Bắc Ninh` (đã có test).

## 2. Quy tắc khi khởi động (fail closed)

| Điều kiện | Kết quả |
|---|---|
| `APP_ENV=local`, không đặt mode | Chạy như toàn quốc (giữ nguyên môi trường dev) |
| `APP_ENV=production` (staging cũng chạy với giá trị này), không đặt mode | **Từ chối khởi động** |
| `pilot`, danh sách thiếu, rỗng hoặc có tên không hợp lệ | **Từ chối khởi động** |
| `pilot` + `ADDRESS_VERIFICATION_ENABLED=false` | **Từ chối khởi động**: pilot chỉ nhận địa chỉ đã xác minh |
| Có danh sách tỉnh nhưng mode không phải `pilot` | **Từ chối khởi động** |
| Validation bị vượt qua khi chạy | `pilot` với danh sách rỗng: không nhận booking ở đâu |

Các kiểm tra phạm vi chạy **sau** các kiểm tra production sẵn có của main, nên các lỗi cũ vẫn được báo trước.

**Lưu ý:** `APP_ENV` chỉ có `local`/`production`. Staging bắt buộc phải chạy với `APP_ENV=production` thì mới được kiểm tra. Validator production của main vốn đã đòi dashboard, Google OAuth và 4 email, nên staging thực tế cũng phải dùng `production`.

## 3. Booking ngoài Hà Nội bị chặn như thế nào

Có 4 lớp:
1. **Tìm kiếm** toàn quốc; resolver không tự thêm "Hà Nội". Có test chứng minh query provider không có "Hà Nội", và địa điểm có ở nhiều tỉnh thì hỏi tỉnh.
2. **Resolver:** địa điểm đã xác minh nhưng ngoài phạm vi → `out_of_area`, `service_area_allowed=False`. Địa điểm chưa xác minh → hỏi lại (`unverified_detail`/`not_found`), không bao giờ thành `out_of_area`.
3. **Persistence (lớp cuối):** ở chế độ pilot, mọi địa chỉ `confirmed` (đón, đến, điểm dừng) phải:
   - có tọa độ và tỉnh nằm trong phạm vi; nếu không → `collecting`, câu `out_of_area`, **không ghi booking**;
   - có bản ghi xác minh mới nhất là `verified` (mới ở PR-08E); thiếu bản ghi (ví dụ địa chỉ lưu sẵn trong CRM) hoặc chưa xác minh → không booking.
4. **Thiếu tỉnh:** không được coi là Hà Nội, kể cả khi tọa độ nằm ở Hà Nội.

**Bảng tuyến (`test_hanoi_pilot_route_matrix`):**

| Đón → Đến | Kết quả |
|---|---|
| HN → HN | booked |
| HN → Bắc Ninh | không booking, câu `out_of_area` |
| Bắc Ninh → HN | không booking, câu `out_of_area` |
| Bắc Ninh → Bắc Ninh | không booking |

Thêm các trường hợp: đón thiếu bản ghi xác minh, đến thiếu bản ghi xác minh, đón chưa xác minh, đón thiếu tỉnh → đều 0 booking.

**Handoff:**
- Câu "chuyển tổng đài viên" (ở `out_of_area` và ở guard địa chỉ chưa xác minh của PR-06M) chỉ xuất hiện khi `DASHBOARD_ENABLED=true`.
- Khi không có dashboard, guard PR-06M trả `collecting` kèm "kiểm tra lại địa chỉ", **không** ghi `operator_required`.
- Production của main bắt buộc bật dashboard, nên ở đó handoff vẫn hoạt động như trước.

## 4. Không hard-code Hà Nội

- Code dùng chung (`service_area`, `vietmap_v4`, `validators`, `persistence`) không có chuỗi "Hà Nội"; có test kiểm tra.
- **Có sẵn từ main (không sửa):** AddressBridge là module dành riêng cho Hà Nội:
  - `addressbridge/street_search.py`, `resolver.py`, `addressbridge_runtime.py`, và `Lookup.street_candidates` trong `map_resolver.py` đều nối "Hà Nội" vào query;
  - `addressbridge_runtime` coi thiếu tỉnh là Hà Nội khi mọi alias đều thuộc Hà Nội.
- Module này mặc định **tắt** (`ADDRESSBRIDGE_MODE=off`). Nếu bật `on` trong pilot, nó có thể đề xuất ứng viên Hà Nội cho địa chỉ thiếu tỉnh (vẫn phải qua xác nhận). Lớp 3 vẫn chặn booking nếu thiếu bản ghi `verified` hoặc thiếu tỉnh.
- **Đề xuất:** giữ `off`/`shadow` trong pilot. Đây là quyết định của chủ dự án.

## 5. Nội dung sản phẩm

| Vị trí | Pilot | Toàn quốc / local |
|---|---|---|
| `landing.html` (`/gioi-thieu`) | Server thay câu toàn quốc bằng: "ParrotGo hiện hỗ trợ đặt xe trong khu vực Hà Nội. Chúng tôi sẽ từng bước mở rộng sang các tỉnh, thành khác." (lấy từ `service_label()`) | File tĩnh giữ nguyên |
| `app.js` (màn hình cuộc gọi) | "Tổng đài ParrotGo" | như cột Pilot (bỏ chữ "toàn quốc") |
| FAQ seed | Trung tính | — |
| Override FAQ / `coverage_answer` | "Tổng đài có/chưa hỗ trợ tại …" theo cấu hình | toàn quốc |
| Prompt LiveKit/Web `service_area` | "Hà Nội" | "toàn quốc Việt Nam" |
| Banner CLI | "Phục vụ: Hà Nội" | "toàn quốc Việt Nam" |
| Dashboard operator | Không có câu chữ về phạm vi; hiển thị theo `service_area_allowed` | — |
| `out_of_area` | "Dạ, hiện tại tổng đài chưa hỗ trợ đặt xe tại khu vực này. Anh/chị vui lòng kiểm tra lại địa điểm hoặc để em chuyển tổng đài viên hỗ trợ ạ." (bỏ vế cuối nếu không có dashboard, kết bằng "… giúp em ạ.") | Câu của main |
