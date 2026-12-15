# Đợt 4 — Checkpoint và lựa chọn gọi lại

Thời điểm: 15/10/2026 19:01, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Khôi phục từ giao dịch đã commit trong 15 phút, sau lựa chọn của khách; fencing worker và kết thúc phiên giải phóng admission.

## Hành vi trước và sau

Migration v4 tường minh thêm request/checkpoint version/generation và liên kết physical session; checkpoint và booking cùng SQLite transaction. Resume theo account hoặc quyền call backend xác thực, không theo điện thoại/địa chỉ. Bot/UI hỏi tiếp tục/đặt mới; tiếp tục nạp checkpoint, đổi response ID và phát lại, không mang eligibility cũ. Reducer kiểm tra giờ đón hết hạn. Booking đã commit chỉ thông báo lại. Generation cũ không ghi được. Lease call đã ended và có quyền hợp lệ được thay trong bảng admission chung; giữ call đang hoạt động. Chờ lời kết phát hết, đóng khi không tiến triển output tối đa 10 giây; handoff giữ chính sách chờ/callback cũ.

## File/module đã thay đổi

`dashboard_migrations.py`, `sqlite_manager.py`, runner, reducer, dashboard_store, admission, WebRuntime/livekit route, voice controller/worker và app.js. Tests/test_request_recovery.py kiểm tra scope, hết hạn, generation, booking/checkpoint cùng commit và không đặt lần nữa; test admission kiểm tra thay lease ở tải bốn.

## Quyết định kỹ thuật và lý do

BEGIN IMMEDIATE phân định claim/commit. Khôi phục không replay graph/transcript lịch sử. Quyền legacy resume lấy từ cookie backend rồi lưu scope trong DB, không tin participant metadata. Không migrate DB vận hành lúc startup.

## Kiểm thử

Toàn suite cuối: `499 passed, 2 warnings in 112.42s (0:01:52)`. Lệnh: `.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp=.tmp/agent-implementation/final-suite`. Môi trường đặt trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, dashboard/auth tắt; SQLite riêng `.tmp/agent-implementation/bookings.db`, admission riêng `.tmp/agent-implementation/admission.db`. Log: `reports/agent-implementation-20261015/final-suite.txt`. Nhóm voice/recovery/acceptance cuối riêng **76 passed**, log `final-focused.txt`; mốc toàn suite trước đó **497 passed**, log `full5.txt`. Không skip/xóa assertion bảo vệ booking. Hai warning deprecation SDK/Chroma không là lỗi test. `node --check src/web/static/js/app.js` và compileall đã chạy thành công trước bàn giao. Các vòng đầu có lỗi kỳ vọng focus/carry cũ, test callback đồng bộ và hồi phục overlap; log được giữ, sửa hành vi/test đúng contract rồi chạy lại. Xem [chi tiết và giới hạn](../AGENT_RESILIENCE.md).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Schema mới nhất v4; DashboardStore yêu cầu v4. CLI backup/migrate cũ giữ cách chạy. Legacy DB không có checkpoint vẫn đọc qua SQLiteManager; không suy diễn checkpoint từ transcript. API chỉ bổ sung metadata/data channel, endpoint giữ nguyên. Không commit/push/deploy; không sửa báo cáo kiểm toán hoặc artifact có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Chỉ thử migration/backup/DDL rollback trên DB riêng trong pytest, chưa drain/migrate production hoặc thử worker chết/mạng thật. Khôi phục luồng đang có operator tiếp quản/callback và đối soát booking do operator sửa cần nghiệm thu tích hợp riêng; không coi test core là bằng chứng toàn luồng human đã đạt. Rollback code phải hiểu v4; không chép backup cũ đè booking mới.
