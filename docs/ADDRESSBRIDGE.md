# AddressBridge Hà Nội

Module `src.addressbridge` chuyển địa chỉ hành chính Hà Nội trước ngày 01/07/2025 thành tập ứng viên đơn vị hiện nay. Kết quả giữ quan hệ nhiều-nhiều, nguồn pháp lý và trạng thái chưa xác minh vị trí vật lý.

## Dữ liệu runtime

- `data/processed/hanoi_old_units.csv`: 526 xã/phường trước sắp xếp, hiệu lực đến 30/06/2025.
- `data/processed/hanoi_new_units.csv`: 126 xã/phường từ 01/07/2025.
- `data/processed/hanoi_crosswalk.csv`: 795 quan hệ chuyển đổi từ workbook NSO.
- `data/processed/hanoi_legal_crosswalk_verified.csv`: các cặp đã gắn bằng chứng Nghị quyết 1656.
- `data/evaluation/legal_evidence_packets.csv`: con trỏ điều khoản đã đối soát cho tập review hiện có.
- `data/raw/official/1656-nq.html.txt`: văn bản nguồn dùng nhận diện quan hệ "phần còn lại".
- `data/addressbridge_source_manifest.json`: nguồn gốc và checksum của dữ liệu dự án AddressBridge.

Mã hành chính cũ và mới thuộc hai snapshot khác nhau; không suy ra quan hệ kế thừa chỉ vì mã giống nhau.

## Gọi từ backend

```python
from src.services.addressbridge import resolve_hanoi_address

result = resolve_hanoi_address(
    "22 phố Báo Khánh, Hàng Trống, Hoàn Kiếm, Hà Nội",
)
```

Để sử dụng VietMap như tín hiệu ứng viên bổ sung, cấu hình `VIETMAP_API_KEY` ở môi trường server và truyền `use_vietmap=True`. Không đưa key xuống frontend.

## Ranh giới an toàn

- `successors` luôn là ứng viên sau sắp xếp, không phải địa chỉ đón đã xác nhận.
- Quan hệ chuyển một phần có thể trả nhiều đơn vị hiện nay.
- `house_level_verified` luôn `false`; module không xác nhận số nhà hoặc tọa độ.
- Provider không thay thế bằng chứng pháp lý và không được tự động chọn booking address.
- Adapter đặt xe tùy chọn chạy trong map resolver dùng chung cho CLI, Web và LiveKit; không tự ghi booking.

## Pipeline đặt xe (16/10/2026)

`ADDRESSBRIDGE_MODE=off|shadow|on`, mặc định `off`. Mode và checksum catalog được cố định trong state của phiên mới, rồi lưu cùng checkpoint JSON hiện có. Checkpoint cũ thiếu trường mới mặc định `off`. Thay biến môi trường chỉ ảnh hưởng phiên mới; khởi động lại process để nhận tài nguyên mới.

- `off`: giữ resolver hiện tại. Các bản vá nhận số chọn xe, đồng ý/phủ nhận, sửa đúng slot và khôi phục kèm nội dung vẫn hoạt động.
- `shadow`: chỉ phân tích dữ liệu cục bộ, không đổi kết quả, không gọi thêm bản đồ. Log chỉ có số ứng viên và trạng thái.
- `on`: giữ kết quả gốc khớp chắc chắn; dùng catalog/fuzzy cho trường hợp cần gợi ý. Hỏi xác nhận khi sửa tên; không chọn booking address từ crosswalk. Tối đa ba ứng viên trong state, đọc tối đa hai, lựa chọn gắn với target/revision và câu hỏi đã trình bày. Nhiều hơn ba khả năng phải hỏi khu vực, không cắt lấy một địa điểm.

Facade `resolve_hanoi_address` giữ chữ ký cũ. Adapter đặt xe không bật `use_vietmap=True`: phân tích cục bộ, rồi dùng transport, cache, singleflight, semaphore và deadline của maps hiện tại. Tổng tối đa sáu HTTP request/target/lượt, dùng chung giữa các truy vấn. Cache hit và singleflight chờ không tạo request mới. Không gọi geocode/migration mở rộng trong pipeline này. Executor song song truyền ContextVar deadline; không tạo executor lồng nhau.

Tên hành chính Hà Nội cũ–mới chỉ cung cấp nguồn và khả năng đối chiếu; không xác minh số nhà, không lấy tâm phường làm tọa độ đón. Ngoài Hà Nội tiếp tục dùng đường xử lý hiện tại. Ngữ cảnh thuộc từng địa chỉ, không dùng bộ lọc thành phố toàn phiên.

## Excel, catalog và tài nguyên đóng gói

Nguồn `src/addressbridge/parrotgo_doc_sai_ten.xlsx` được giữ nguyên. Công cụ chuẩn bị dữ liệu:

```powershell
.\.venv\Scripts\python.exe scripts/build_addressbridge_catalog.py
```

Lệnh sinh `src/addressbridge/resources/`: catalog 213 dòng và bản sao các nguồn hành chính cần ở runtime, kèm manifest SHA-256. Catalog có 1.042 biến thể khác nhau và tám biến thể dùng cho nhiều tên chuẩn. ID dựa trên tên/địa chỉ/dòng nguồn, ổn định khi chạy lại cùng workbook; không phải định danh POI toàn quốc. Dòng nguồn và checksum cho phép truy ngược, kể cả các dòng lặp hoàn toàn.

Mỗi địa điểm là `candidate_only`; địa chỉ Excel là gợi ý truy vấn, không phải địa chỉ xác minh. Alias trùng giữ mọi khả năng, tên chuẩn dài hơn ưu tiên alias ngắn; các từ bên ngoài span tên không bị thay đổi. Alias cũ và mới dùng chung nhánh gợi ý khi mode `on`; không chạy thêm nhánh STT alias độc lập.

Runtime đọc JSON, không đọc Excel và không cần thư viện Excel. Tài nguyên nằm dưới package, ngoài `/app/data` nên không bị volume dữ liệu che. Package data đã khai báo cho bản đóng gói Python. Không sửa bảng seed hoặc nguồn hành chính để thêm alias.

Thiếu file/checksum sai làm phiên mới trở về `off`, log cảnh báo không chứa nội dung khách. Phiên đã bật nhưng không đọc được tài nguyên trở về kết quả resolver gốc có cảnh báo; lỗi provider sau khi truy vấn vẫn là lỗi, không chuyển mock. Không sửa tài nguyên của process đang chạy.

## Hội thoại và nghiệm thu

Reducer lưu `pending_address_edits` để chặn xác nhận chuyến cũ khi sửa địa chỉ còn chờ. `address_progress` đếm việc cùng vấn đề địa chỉ vẫn chưa giải quyết dù raw thay đổi; sau hai lần đổi cách hỏi, sau ba lần đề nghị hỗ trợ. FAQ, yêu cầu đọc lại và lỗi provider không tăng bộ đếm này. Giữ cơ chế hỗ trợ hiện có cho các dạng không hiểu khác.

Đặt mới/tiếp tục kèm nội dung chỉ chuyển phần còn lại vào lượt mới sau khi lựa chọn thành công; restore lỗi không xử lý phần đó trên state sai. Đồng ý ngập ngừng dùng chung nhận diện và vẫn qua delivery guard. Hỏi tổng cước được trả rõ chưa có giá tổng; vali được định tuyến về FAQ hành lý đã duyệt. Trạng thái chờ/kết nối/callback tiếp tục lấy từ dashboard hiện có; lời handoff không tuyên bố đã kết nối.

Test mới: `tests/test_addressbridge_booking.py`; chạy cùng các test AddressBridge, hội thoại, voice, admission và toàn suite. Mục tiêu nghiệm thu đầy đủ gồm staging container có volume, tài khoản thử và audio thật ở tải một/bốn phiên. Theo yêu cầu triển khai riêng ngày 16/10, đã bật `on` sau kiểm chứng image/text bên dưới; phần audio chưa nghiệm thu. Mục tiêu giảm 20% số lượt trung vị nhóm ca khó, p95 audio hữu ích tăng không quá 10%; không có booking từ lượt hủy/xác nhận lỗi thời.

Rollback mode cho phiên mới về `off`; giữ phiên đang chạy và checkpoint. Không rollback DB bằng bản sao cũ. Kiểm thử văn bản không chứng minh chất lượng audio hoặc đạt mục tiêu giảm lượt/p95.

## Trạng thái vận hành đã xác minh 16/10/2026, khoảng 02:04 UTC+7

Local `.env` đặt `ADDRESSBRIDGE_MODE=on`, phiên mới từ process mới đã nhận đúng mode/checksum; không khẳng định đã restart server local đang mở. Mặc định code và `.env.example` vẫn `off`.

VPS Web và worker dùng image riêng `parrotgo:addressbridge-20261016-v3`, mode `on`, catalog 213 mục, version `88dc207c7ba61d6a24e87b7634551d110ab9e45bab29d0733564971d813b681c`. Đã kiểm chứng bằng `SessionRunner` mới trong cả hai container với DB thử riêng; image QA đạt 637 test offline. Web healthy, worker running, RAG/Redis healthy; trang call HTTP 200 sau gỡ maintenance. Không phát âm thanh hoặc tạo booking khách.

`parrotgo-autodeploy.timer` đang **disabled/inactive** nhằm giữ image riêng. Chỉ bật lại khi image đích chính thức chứa tích hợp tương thích; không chạy installer/tick mù để ghi đè bản này. Backup cấu hình và SQLite trước triển khai nằm riêng trên host ở `/home/nvuoc/parrotgo-backups/addressbridge-20261016-v3/`; không tải dữ liệu vận hành vào repo. Không đổi provider hoặc chạy migration.

Hoàn tác: dùng quy trình drain trong [AUTODEPLOY_AI20K](AUTODEPLOY_AI20K.md), đặt mode `off` rồi recreate Web/worker để phiên mới nhận cấu hình, hoặc dùng image tương thích đã lưu. Giữ database hiện tại; không chép `bookings.before.sqlite3` đè đơn mới. Không tự bật lại timer khi rollback về image riêng.
