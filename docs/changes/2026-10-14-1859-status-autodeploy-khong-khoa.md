# Đọc status autodeploy không tranh khóa triển khai

Thời điểm: 2026-10-14 18:59, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Tiếp tục yêu cầu cập nhật hồ sơ CI/CD theo bằng chứng VPS. Người dùng xác nhận timer enabled/active, nhưng status báo Errno 11 Resource temporarily unavailable. Chẩn đoán và sửa lệnh quan sát trạng thái.

## Hành vi trước và sau

Trước status lấy cùng exclusive nonblocking lock với tick/resume, có thể lỗi khi timer đang chạy. Nay status đọc state.json được ghi bằng atomic replace mà không lock, không tạo state directory và không gọi Docker. Timer hoạt động đã được ghi nhận; phase/digest production chưa được cung cấp nên chưa khẳng định ready.

## File/module đã thay đổi

- deploy/autodeploy.py: status trả về trước import fcntl và khóa triển khai.
- tests/test_autodeploy.py: status khi không thể import fcntl và khi chưa có state.
- docs/AUTODEPLOY_AI20K.md, docs/VPS_AI20K_HANDOVER.md: trạng thái timer đã xác nhận, workaround đọc file và cập nhật host script riêng.

## Quyết định kỹ thuật và lý do

Snapshot atomic cho phép quan sát phase đang chạy mà không can thiệp deployment. Tick/resume vẫn giữ lock. Lỗi status không được dùng làm bằng chứng migration/deploy thất bại. Host copy /opt không thay đổi theo image nên bản sửa repo cần được cài vào host khi service idle.

## Kiểm thử

Đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/status-check/bookings.sqlite3, ADMISSION_DB_PATH=.tmp/status-check/admission.sqlite3 trước import. Lệnh `.venv/Scripts/python.exe -m pytest tests/test_autodeploy.py -q -p no:cacheprovider --basetemp=.tmp/status-check/pytest --junitxml=reports/autodeploy-status.xml`: 14 đạt, 0 lỗi, 0,30 giây. Không chạy full suite vì chỉ sửa đường đọc status độc lập ứng dụng; test autodeploy bao phủ luồng deploy và status. Validate report, liên kết local và git diff --check đã kiểm tra trước bàn giao. Không gọi Docker/systemd thật, không SSH.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi schema/config/HTTP hoặc quy trình deploy. Status JSON giữ nguyên định dạng. Bảo toàn các thay đổi frontend/offline, workflow và artifact có trước tác vụ. Timer VPS được xác nhận bằng ảnh người dùng; không tự claim release end-to-end đạt.

## Hạn chế còn lại và cách hoàn tác

Chưa đọc state production hoặc cập nhật script host. Người dùng có thể cat state ngay, không stop deployment. Hoàn tác riêng early-return status và hai test nếu cần, giữ tick/resume lock. Không commit/push/deploy hoặc thay dữ liệu VPS.
