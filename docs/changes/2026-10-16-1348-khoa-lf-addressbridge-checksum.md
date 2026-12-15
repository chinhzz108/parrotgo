# Khóa LF cho tài nguyên AddressBridge

Thời điểm: 2026-10-16 13:48 Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Sửa lỗi CI sau khi push báo `AddressBridge resource checksum mismatch` tại `resources_data.py`.

## Hành vi trước và sau

Trước đây các file tài nguyên AddressBridge có thể bị Git đổi CRLF/LF tùy môi trường checkout, làm byte thực tế khác SHA-256 trong manifest. Sau thay đổi, các JSON/CSV/TXT và manifest được checkout với LF ổn định trên Windows và Linux.

## File/module đã thay đổi

- `.gitattributes`: thêm quy tắc `eol=lf` cho tài nguyên AddressBridge.

## Quyết định kỹ thuật và lý do

Giữ nguyên dữ liệu và checksum hiện có; chỉ cố định biểu diễn byte để kiểm tra toàn vẹn hoạt động nhất quán trong CI và package. Không nới lỏng hoặc bỏ qua checksum.

## Kiểm thử

- `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/ci/pytest tests/test_addressbridge_booking.py::test_packaged_facade_imports_with_empty_external_data tests/test_addressbridge_booking.py::test_corrupt_checksum_disables_bridge_without_affecting_legacy` — **2 passed**.
- Import và kiểm tra catalog — **213 entries**, checksum hợp lệ.
- Chưa chạy toàn bộ suite; thay đổi chỉ là quy tắc line ending.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, dữ liệu catalog, manifest checksum, cấu hình provider hoặc lệnh chạy. `.gitattributes` chỉ ảnh hưởng line ending khi checkout các tài nguyên đã nêu.

## Hạn chế còn lại và cách hoàn tác

Nếu CI vẫn báo lỗi, cần lấy log chỉ rõ tên file lệch để kiểm tra artifact/package cụ thể. Hoàn tác bằng cách xóa quy tắc mới trong `.gitattributes`.
