# Tạo nhật ký tuần dự án ParrotGo

Thời điểm: 2026-10-18 18:50 (giờ Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Đọc bảng phân công Excel và tạo Markdown ghi lại quá trình làm việc của nhóm theo tuần; cân đối tiến trình trình bày do thời gian làm thực tế trên repo khác lịch trong bảng.

## Hành vi trước và sau

Trước: có bảng phân công nhưng chưa có nhật ký tuần trong artifact của tác vụ. Sau: có nhật ký tiếng Việt cho 5 tuần liên tục từ 14/09 đến 18/10/2026, gồm mục tiêu, công việc, phân công, kết quả tổng hợp, vấn đề và bước tiếp theo.

## File/module đã thay đổi

- `outputs/nhat-ky-tuan-parrotgo.md`: artifact bàn giao.
- `docs/changes/2026-10-18-1850-nhat-ky-tuan-parrotgo.md`: báo cáo mới cho tác vụ này.

## Quyết định kỹ thuật và lý do

Đọc XLSX bằng `zipfile` và `xml.etree.ElementTree` trong Python của `.venv` vì môi trường không có `openpyxl`; không cài dependency hay sửa file nguồn. Chuyển serial ngày Excel theo mốc 1899-12-30 và chia thành 5 tuần thứ Hai–Chủ nhật. Đối chiếu kiến trúc, Git log và báo cáo P1/P2 để diễn giải kỹ thuật. Ghi rõ tuần là cách phân bổ hồi cứu, phân công chi tiết diễn giải theo vai trò chứ không xác nhận tác giả commit. Giữ trạng thái đang thực hiện ở các mục cuối kỳ; không suy diễn số liệu tổng hợp bất thường trong workbook thành tỷ lệ hoàn thành.

## Kiểm thử

- Đọc toàn bộ dòng có dữ liệu của sheet `Trang tính1` bằng thư viện chuẩn: thành công; xác định khoảng 14/09–18/10/2026.
- Lần đọc thử bằng `openpyxl` không thực hiện được do `ModuleNotFoundError`; đã thay bằng đọc XML, không sửa môi trường.
- Kiểm tra trực tiếp bằng Python: 5 mục tuần, 5 khoảng tuần liên tục, 4 thành viên, liên kết tương đối đều tồn tại, nội dung UTF-8 đọc được và không có ký tự thay thế: đạt.
- Gọi `validate_report` trực tiếp cho báo cáo mới: không có lỗi. `git diff --check`: đạt; kiểm tra thêm khoảng trắng cuối dòng cho hai file mới: đạt (Markdown dùng hai khoảng trắng có chủ đích để xuống dòng ở phần thông tin đầu).
- Không chạy suite ứng dụng hoặc gọi provider live vì chỉ thêm tài liệu; không có thay đổi runtime. Không dùng chế độ `--base` của script vì tác vụ chưa commit.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ thêm Markdown. Không đổi XLSX, code, API, database, seed, cấu hình hoặc lệnh chạy. Bảo toàn các file chưa theo dõi có sẵn. Không commit/push.

## Hạn chế còn lại và cách hoàn tác

Không có biên bản họp hay bằng chứng đầy đủ về thời điểm từng thành viên thực hiện từng việc; nhật ký là bản tổng hợp đã cân đối, không phải chứng thực lịch sử theo ngày. Feedback và nghiệm thu cuối kỳ chưa được xác nhận hoàn tất. Hoàn tác bằng cách xóa đúng hai file mới của tác vụ; giữ nguyên file Excel và artifact khác.
