# PR-06B — Controlled Vietmap live evaluation

Thời điểm: 16/10/2026 03:00 (UTC+7). Tên file: `2026-10-16-0300-pr06b-vietmap-evaluation.md`.

## Yêu cầu và mục tiêu

Chạy đúng một lần Vietmap live trên staging-local sau khi chứng minh cap 20 request, không tác động production và không gọi provider khác.

## Hành vi trước và sau

Trước: chưa có đánh giá Vietmap live có kiểm soát. Sau: có một lần chạy live giới hạn 20 request trên staging-local; hành vi ứng dụng và `MAP_MODE` mặc định không đổi.

## File/module đã thay đổi

Không đổi code ứng dụng hoặc cấu hình. Output và SQLite của lần chạy nằm dưới `.tmp`; kết quả ghi trong báo cáo này.

## Quyết định kỹ thuật và lý do

Chỉ chạy live sau khi chứng minh cap 20 request và offline gate đạt, để giới hạn chi phí và không tác động production.

## Kiểm thử

Offline gate đạt: targeted 52 passed; full pytest **681 passed, 0 failed, 0 skipped**. Key có trong `.env` một dòng, không in giá trị. Endpoint rõ: Autocomplete V4 và Place V4. Live run dùng 10 ca synthetic development, 20 HTTP requests thực tế, 11 autocomplete và 9 place, tất cả HTTP 200; dừng trước request 21. Retry, fallback và timeout đều 0. Latency p50 70.50 ms, p95 260.82 ms.

Kết quả evaluator: 3 correct resolution, 6 false confident match, 1 retrieval miss. Recall/ranking top-1 đều 3/9. Đây là đánh giá provider trên synthetic fixtures, không phải accuracy thực tế; không có ground truth người duyệt/real-call.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi `MAP_MODE` mặc định, không đọc booking production, không gọi Google/Azure/Soniox/provider khác, không ghi secret hoặc dữ liệu cá nhân. Output và SQLite nằm dưới `.tmp`; request usage và report không chứa key.

## Hạn chế còn lại và cách hoàn tác

Không xác định được chi phí/quota từ repo hoặc environment tài khoản; chủ sở hữu cần kiểm tra Vietmap billing/quota thủ công. Cần review sáu false-confident cases và một retrieval miss, bổ sung ground truth được xác minh, rồi mới quyết định tuning/holdout. Hoàn tác: xem mục Quyết định (bỏ cờ live, `MAP_MODE=mock`).

## Quyết định

**NO-GO** cho production rollout và không chạy thêm live tự động. Giữ `ADDRESS_VERIFICATION_ENABLED=false` ở production. Dừng khẩn/rollback: bỏ cờ live, đặt `MAP_MODE=mock`, không bật billing/deploy.
