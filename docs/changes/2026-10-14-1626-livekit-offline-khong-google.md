# LiveKit local không yêu cầu Google

Thời điểm: 2026-10-14 16:26, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Sửa launcher run_livekit.ps1 để chạy thử offline không yêu cầu đăng nhập Google.

## Hành vi trước và sau

Trước đây launcher kế thừa auth từ môi trường/.env. Nay thêm tùy chọn `-Offline`, ép môi trường local, tắt customer auth/dashboard trước khi chạy cả worker và Web. Chỉ chấp nhận HostIP loopback. Không truyền tùy chọn thì giữ cấu hình hiện có.

## File/module đã thay đổi

- `run_livekit.ps1`: thêm tùy chọn, mock LLM/maps, tắt RAG, SQLite riêng trong .tmp/livekit-offline, khôi phục môi trường trong finally. Tiến trình nền chạy với cửa sổ Hidden.
- `docs/REPO_GUIDE.md`: hướng dẫn lệnh và giới hạn offline.
- Báo cáo mới này ghi kết quả và phạm vi kiểm chứng.

## Quyết định kỹ thuật và lý do

Dùng biến môi trường ghi đè .env cho các tiến trình con thay vì sửa auth backend hoặc cấu hình production. APP_ENV local là cần thiết vì production luôn bắt buộc Google. Tắt dashboard tránh yêu cầu persistence/Redis của dashboard trong phiên test. Tách cả booking và admission SQLite khỏi dữ liệu vận hành, vẫn dùng admission chung cho Web/worker. Khôi phục các biến override khi kết thúc để không mang mock sang lần chạy sau.

## Kiểm thử

PowerShell Language.Parser.ParseFile kiểm tra run_livekit.ps1: đạt, không lỗi cú pháp. Đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false và hai đường dẫn SQLite riêng trong .tmp/livekit-launcher-check trước import.

`.venv/Scripts/python.exe -m pytest tests/test_production_features.py tests/test_web_contract.py -q -p no:cacheprovider --basetemp=.tmp/livekit-launcher-check/pytest --junitxml=reports/livekit-offline-targeted.xml`: 22 đạt, 0 lỗi, 7,59 giây. Không chạy toàn suite vì chỉ đổi launcher và tài liệu. Không khởi động worker, gọi Google hoặc provider thật; chưa nghiệm thu cuộc gọi micro/trình duyệt. Kiểm tra diff và validate_report trước bàn giao.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không sửa .env, HTTP API, auth backend, schema, seed hoặc cấu hình production. Thêm switch tùy chọn vào launcher. Dữ liệu test giữ trong .tmp/livekit-offline giữa các lần chạy; không tự xóa. Bảo toàn các thay đổi và artifact có trước tác vụ.

## Hạn chế còn lại và cách hoàn tác

STT/TTS LiveKit vẫn dùng provider giọng nói và có thể cần mạng/credentials; tùy chọn không tạo pipeline thoại hoàn toàn ngắt mạng. Worker nền giữ môi trường offline đã kế thừa cho đến khi dừng tiến trình; cần dừng worker thử nghiệm trước khi chạy phiên khác. Bỏ -Offline để dùng cấu hình cũ; hoàn tác các hunk launcher/hướng dẫn của tác vụ nếu cần. Không commit/push/deploy.
