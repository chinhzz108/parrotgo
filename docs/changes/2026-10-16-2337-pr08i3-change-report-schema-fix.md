# PR-08I.3 — Chuẩn hóa sáu báo cáo thay đổi theo schema CI

Thời điểm: 16/10/2026 23:37 (Việt Nam, UTC+7). Tên file: `2026-10-16-2337-pr08i3-change-report-schema-fix.md`.

## Yêu cầu và mục tiêu

Check `change-reports` trên nhánh `integration/pr08-main-b0a0d84` (base `b0a0d84`) báo sáu báo cáo cũ thiếu các mục bắt buộc. Mục tiêu là chuẩn hóa đúng sáu file đó theo `SECTIONS` trong `scripts/check_change_reports.py`, không sửa code, test hay workflow.

## Hành vi trước và sau

Trước: `check_change_reports.py --base b0a0d84` trả 35 lỗi thiếu mục ở sáu file. Sau: validator trả "Báo cáo thay đổi hợp lệ.".

## File/module đã thay đổi

- `docs/changes/2026-10-15-1552-bo-sung-bo-tai-lieu-thong-so-kien-truc-tinh-nang.md`
- `docs/changes/2026-10-16-0259-pr06c-eval-checkpoint.md`
- `docs/changes/2026-10-16-0300-pr06b-vietmap-evaluation.md`
- `docs/changes/2026-10-16-0315-pr06f-ai-assisted-label-review.md`
- `docs/changes/2026-10-16-0949-pr06i-provider-scoring.md`
- `docs/changes/2026-10-16-1510-pr08b-semantic-conflict-resolution.md`
- Báo cáo này.

## Quyết định kỹ thuật và lý do

Chỉ đổi tên heading hoặc tách đoạn có sẵn vào bảy mục bắt buộc; các câu bổ sung chỉ tóm tắt lại thông tin đã có trong chính báo cáo, tên file thay đổi có trong Git, hoặc cách hoàn tác bằng revert. Không thêm hay sửa số liệu kiểm thử. Validator chỉ kiểm tra file báo cáo nằm trong diff so với merge-base, nên các báo cáo cũ này bị kiểm tra lần đầu khi nhánh tích hợp mở PR vào `main`.

## Kiểm thử

- `python scripts/check_change_reports.py --base b0a0d84` trên commit tạm của tree đã sửa: hợp lệ.
- `validate_report` cho mọi báo cáo `2026-10-15/16`: 0 lỗi.
- `git diff --check`: đạt. Không chạy pytest vì chỉ đổi Markdown trong `docs/changes/`.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi code, API, schema, dữ liệu, cấu hình, test hoặc workflow.

## Hạn chế còn lại và cách hoàn tác

Validator chỉ kiểm tra cấu trúc; tính chính xác nội dung cần reviewer. Hoàn tác bằng cách revert commit chứa báo cáo này.
