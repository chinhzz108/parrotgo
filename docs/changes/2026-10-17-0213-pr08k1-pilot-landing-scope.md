# PR-08K.1 — Đồng bộ nhánh và sửa thông điệp phạm vi pilot trên trang khách

Thời điểm: 17/10/2026 02:13 (Việt Nam, UTC+7). Tên file: `2026-10-17-0213-pr08k1-pilot-landing-scope.md`.

## Yêu cầu và mục tiêu

Đưa patch PR-08K lên base mới `3692c21` (đã merge main `da21a14`) và sửa regression khiến CI fail: `test_landing_page_advertises_the_pilot_scope_not_nationwide`.

## Hành vi trước và sau

Trước: main `da21a14` thêm nhãn "Hỗ trợ toàn quốc Việt Nam" vào dải lợi ích của `landing.html` và ghi chú chào mừng của `index.html`; ở chế độ pilot, `/gioi-thieu` chỉ thay câu FAQ nên vẫn quảng cáo toàn quốc, còn `/` trả nguyên file. Sau: ở chế độ pilot, cả hai trang thay nhãn này bằng "Đặt xe trong khu vực {phạm vi cấu hình}" (Hà Nội trong pilot). Chế độ nationwide trả file như cũ.

## File/module đã thay đổi

- `src/web/routes/pages.py`: hằng `NATIONWIDE_BADGE`, helper `_pilot_scope` dùng `service_label()`; `serve_landing` và `serve_index` áp dụng helper khi `SERVICE_AREA_MODE=pilot`.
- `tests/test_pr08k1_pilot_pages.py`: 3 test (index pilot, nhãn landing pilot, index nationwide không đổi).

## Quyết định kỹ thuật và lý do

Sửa ở route tạo trang, theo đúng pattern PR-08E, thay vì sửa HTML của main: file tĩnh giữ nội dung nationwide mặc định và pilot chỉ đổi phần hiển thị. Không đổi logic service area, assertion hiện có, workflow hoặc robustness baseline. Không sửa tài liệu lịch sử.

## Kiểm thử

Xem báo cáo bàn giao PR-08K.1: Python 3.12 và 3.11 (targeted và full), Node, validator báo cáo với base main `da21a14`, secret scan, `git diff --check`.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema hoặc cấu hình. `/` ở chế độ pilot trả `HTMLResponse` thay vì `FileResponse`, với cùng header cache.

## Hạn chế còn lại và cách hoàn tác

`/static/index.html` và `/static/landing.html` vẫn phục vụ file gốc qua StaticFiles (có từ trước, PR-08E cũng vậy). Hoàn tác bằng cách revert `src/web/routes/pages.py`, xóa `tests/test_pr08k1_pilot_pages.py` và báo cáo này.
