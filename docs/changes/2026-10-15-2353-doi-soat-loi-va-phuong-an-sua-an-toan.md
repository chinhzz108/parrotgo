# Đối soát lỗi và phương án sửa an toàn

Thời điểm: 15/10/2026 23:53, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Phân tích parrotgo_data_user, giải thích nguyên nhân gây khó chịu và cản trở đặt xe; đề xuất sửa có giới hạn hồi quy.

## Hành vi trước và sau

Bổ sung bản tổng hợp phân biệt bằng chứng, giả thuyết và thứ tự sửa. Chưa thay đổi hành vi ứng dụng.

## File/module đã thay đổi

- [Phân tích và phương án](../../outputs/call-analysis-20261015/safe-remediation.md): nguyên nhân, phạm vi bản vá, bất biến và tiêu chí nghiệm thu.
- Báo cáo mới này. Kết quả probe chạy lại ở .tmp/call-causes-recheck-20261015.json là file tạm, không thay bằng chứng cũ.

## Quyết định kỹ thuật và lý do

Tái sử dụng phân tích có sẵn sau khi xác minh hash nguồn; đối soát code và probe tổng hợp. Tách lưu booking khỏi điều xe thực tế. Đề xuất sửa từng cơ chế trước thay engine lớn; không chép transcript hoặc thông tin cá nhân vào tài liệu.

## Kiểm thử

Dùng .venv/Scripts/python.exe -X utf8 - qua PowerShell để đọc csv/json/hashlib: 7 hash và số dòng khớp, 90 phiên, 1.127 transcript, 260 audit, 7 booking. Đối soát 6 snapshot. Chạy lại nội dung reports/call-causes-probe-20261015.py bằng exec với duy nhất đường output đổi trong bộ nhớ sang .tmp/: 11 quan sát đạt, 0 lỗi. Script đặt mock/RAG false và SQLite riêng trước import; ca live dùng provider mock. Chưa chạy pytest/live/audio/A-B model vì chỉ viết phân tích, không sửa logic. Kiểm tra trực tiếp validate_report và liên kết nội bộ trước bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi source ứng dụng, API, schema, seed, cấu hình hay CSV nguồn. Bảo toàn thay đổi sẵn có, không commit/push. File kết quả probe cũ không bị ghi đè.

## Hạn chế còn lại và cách hoàn tác

Thiếu audio, delivery trace, request model và phiên bản vận hành nên không quy nguyên nhân lịch sử tuyệt đối. Chưa cam kết không hồi quy khi chưa triển khai và chạy bộ test đề xuất. Hoàn tác bằng cách xóa riêng hai tài liệu mới và file tạm của lần đối soát này; giữ nguyên artifact, báo cáo và dữ liệu có sẵn.
