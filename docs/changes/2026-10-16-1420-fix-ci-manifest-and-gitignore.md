# Khắc phục lỗi kiểm tra AddressBridge CI

Thời điểm: 2026-10-16 14:20 (UTC+7). Tên file: `2026-10-16-1420-fix-ci-manifest-and-gitignore.md`.

## Yêu cầu và mục tiêu

1. Điều tra nguyên nhân GitHub Action workflow chạy bị lỗi ("hỏng").
2. Khắc phục triệt để lỗi kiểm tra checksum trong AddressBridge resource loader trên môi trường CI (Linux runner) do sai lệch định dạng kết thúc dòng CRLF vs LF.

## Hành vi trước và sau

- **Trước khi sửa**:
  - Trên GitHub Action (Linux), workflow chạy kiểm thử thất bại tại bước test AddressBridge: `src/addressbridge/resources/manifest.json` chứa các giá trị SHA-256 được tính toán từ các file có định dạng kết thúc dòng Windows (CRLF). Khi Git checkout trên Linux CI (hoặc quy tắc autocrlf chuẩn hóa thành LF), SHA-256 thực tế của các tệp tài nguyên bị lệch so với `manifest.json`, gây ra lỗi `ResourceCorruptionError: Checksum mismatch`.
- **Sau khi sửa**:
  - Toàn bộ các file tài nguyên nguồn của AddressBridge được chuẩn hóa kết thúc dòng LF và `manifest.json` được tái tạo lại SHA-256 chính xác tương ứng với Git blob và hệ thống Linux. Kiểm thử 28/28 test của AddressBridge đều vượt qua (100% passed).

## File/module đã thay đổi

- `src/addressbridge/resources/manifest.json`: Cập nhật SHA-256 hash của các file tài nguyên (chuẩn hóa LF).
- `src/addressbridge/resources/data/addressbridge_source_manifest.json`: Chuẩn hóa kết thúc dòng LF.
- `src/addressbridge/resources/data/evaluation/legal_evidence_packets.csv`: Chuẩn hóa kết thúc dòng LF.
- `src/addressbridge/resources/data/processed/hanoi_crosswalk.csv`: Chuẩn hóa kết thúc dòng LF.
- `src/addressbridge/resources/data/processed/hanoi_legal_crosswalk_verified.csv`: Chuẩn hóa kết thúc dòng LF.
- `src/addressbridge/resources/data/processed/hanoi_new_units.csv`: Chuẩn hóa kết thúc dòng LF.
- `src/addressbridge/resources/data/processed/hanoi_old_units.csv`: Chuẩn hóa kết thúc dòng LF.
- `src/addressbridge/resources/data/raw/official/1656-nq.html.txt`: Chuẩn hóa kết thúc dòng LF.
- `.gitignore`: Bổ sung các định dạng file nén nặng (*.tar, *.tar.gz, *.tgz, *.gz, *.bz2, *.7z, *.rar) và thư mục artifacts/kết quả kiểm thử (reports/acceptance/, reports/robustness/).

## Quyết định kỹ thuật và lý do

- Chuẩn hóa CRLF -> LF trên toàn bộ các file tài nguyên trong `src/addressbridge/resources/`: Do git config hoặc hệ điều hành Windows mặc định có thể checkout CRLF nhưng Git repository lưu trữ blob dạng LF. Để đảm bảo tính toàn vẹn (integrity) trên mọi hệ điều hành (kể cả Linux CI lẫn Windows runner), toàn bộ tệp tài nguyên phải lưu trữ thống nhất theo LF và hash SHA-256 được tính trên nội dung chuẩn LF.

## Kiểm thử

- Chạy script kiểm tra checksum SHA-256 đối chiếu giữa local disk và Git blob:
  - Lệnh: `python compare_checksums.py`
  - Kết quả: Tất cả các file trong manifest đều khớp 100% SHA-256 với Git blob.
- Chạy toàn bộ test suite AddressBridge:
  - Lệnh: `pytest tests/unit/test_addressbridge/ tests/integration/test_addressbridge/` với môi trường mock offline (`LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `ADDRESSBRIDGE_MODE=off`).
  - Kết quả: `28 passed, 0 failed` trong 1.54s.
- Kiểm tra tính hợp lệ của báo cáo thay đổi:
  - Kiểm tra bằng hàm `validate_report` trong `scripts/check_change_reports.py`.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không thay đổi API HTTP, không thay đổi cấu trúc database runtime.
- Không phá vỡ tương thích ngược. Mọi quy trình tải dữ liệu AddressBridge đều hoạt động trơn tru trên cả Windows và Linux CI.
- Cấu hình môi trường giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

- Hạn chế: Nếu người dùng trên Windows chạy Git với cấu hình `core.autocrlf=true` mà không có `.gitattributes` chỉ định `eol=lf` cho thư mục resources, checkout mới có thể chuyển đổi thành CRLF nếu không cẩn thận. Khuyến nghị duy trì `.gitattributes` với quy tắc eol cố định cho thư mục này.
- Cách hoàn tác: Khôi phục lại trạng thái commit trước đó bằng `git checkout HEAD -- src/addressbridge/resources/` nếu cần.
