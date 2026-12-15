# Chuẩn bị triển khai VPS: Google khách, nhập chữ và dashboard dữ liệu thật

Thời điểm: 2026-10-14 14:02, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Triển khai phần mã nguồn của kế hoạch nâng VPS Docker/GHCR hiện tại, giữ Caddy Docker và LiveKit Cloud, thêm Google khách/100 hồ sơ, đúng 4 email dashboard, hội thoại bằng chữ, dữ liệu đầy đủ và công cụ vận hành. Không commit, push hoặc triển khai production. Bảo toàn thay đổi và artifact có sẵn trước tác vụ.

## Hành vi trước và sau

Trang khách trước còn nhập tên/số và có fallback Web Speech; nay dùng Google, hồ sơ số liên hệ tự khai, khởi đầu không mic và ô gõ trong cùng hồ sơ LiveKit. Backend lấy tên/số từ account, không tin payload khách, kiểm tra origin/CSRF và quyền sở hữu. Chỉ 100 hồ sơ hoàn tất được nhận dưới khóa SQLite; hồ sơ đã nhận vẫn đăng nhập/cập nhật khi đủ giới hạn. Tài khoản operator không tự chiếm suất khách. Phiên 12 giờ, cookie host-only HttpOnly, Secure trên HTTPS.

Dashboard production tắt demo từ màn hình đăng nhập, yêu cầu đúng 4 email và Google khách. Tin chữ được lưu trước ACK HTTP, dùng message ID/idempotency để chống gửi lại. Bot nhận inbox từng tin qua VoiceController, giữ guard runner; tin lúc chờ/tiếp quản chỉ dành cho tổng đài viên. Operator gửi chữ dưới khóa sở hữu. Callback đưa lại màn hình gọi/ô gõ; chế độ gõ không nhắc im lặng, nói lại khôi phục chế độ thoại.

Dashboard tải hết transcript theo trang. ZIP có calls, bookings, transcripts, audit, booking_audit, transcript_gaps, text_messages CSV UTF-8 BOM, escape công thức, áp dụng bộ lọc/toàn bộ tab hoặc từng call. Xuất dùng snapshot SQLite và tempfile disk-backed, không xuất auth/claim/access token. Công cụ import lịch sử theo session_id chạy lại không trùng, không gán Google qua số trùng, đánh dấu dữ liệu legacy chỉ gồm lượt đã lưu. Tin chưa dispatch khi kết thúc vẫn còn transcript và gap rõ ràng.

## File/module đã thay đổi

- Tài khoản/migration/persistence: src/services/customer_auth.py, src/web/routes/customer_auth.py, src/db/dashboard_migrations.py, dashboard_store.py, sqlite_manager.py, src/cli/runner.py, src/config.py.
- Hội thoại và API/UI: dashboard_auth.py, dashboard_booking.py, dashboard_text.py, dashboard_voice.py, src/services/voice_controller.py, src/livekit_agent.py, src/web/runtime.py, application.py, schemas.py, routes livekit/sessions/tts/dashboard/health; static index/dashboard, CSS và JavaScript khách/operator/account.
- Dữ liệu/vận hành: dashboard_export.py, dashboard_history.py, src/cli/dashboard.py, src/cli/production.py, dashboard_demo.py; docker-compose.production.yml, overlay dashboard, deploy/Caddyfile.production, production.env.example, inventory.sh, backup.sh, assets/audio/README.md, workflow GHCR và .env.example.
- Tài liệu hiện trạng/runbook: docs/DEPLOYMENT_VPS.md, DASHBOARD.md, ARCHITECTURE.md, OPERATIONS.md, REPO_GUIDE.md; test production features, dashboard schema/API và hợp đồng Web.

## Quyết định kỹ thuật và lý do

Migration v3 mở rộng tường minh, không startup migration. Giữ FK legacy customer_phone nhưng dùng khóa google:<account_id> cho CRM khách Google; contact_phone trong session/booking là số liên hệ thực, account_id là liên kết định danh. Không gộp CRM theo số và không đổi số booking cũ khi sửa hồ sơ. Manual booking dùng danh sách cột tường minh để tương thích cột mới.

Production fail closed khi thiếu dashboard persistence/Google khách, sai 4 email, thiếu OAuth credentials hoặc DEBUG=true. API Web Speech local giữ import/route cũ; production từ chối tạo phiên này để tránh dữ liệu tách khỏi dashboard. Testing/demo/OpenAPI tools bị chặn trong production. Caddy tách domain và origin.

Compose riêng dùng cùng image GHCR ghim SHA/digest, một Uvicorn worker, volume DB/admission chung, Redis nội bộ AOF và external network Caddy hiện có; không mở backend/Redis hoặc tạo Caddy mới. Runbook yêu cầu kiểm kê mount/network thực trước điền mẫu. Nhạc chờ nằm ngoài volume data; không tạo audio giả thay file chủ repo. CLI backup dùng SQLite API, kiểm tra integrity/FK và giữ 7 bản ngày/4 bản tuần.

## Kiểm thử

Đặt trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/deploy-check/bookings.sqlite3, ADMISSION_DB_PATH=.tmp/deploy-check/admission.sqlite3. Dùng Python .venv, --basetemp riêng và -p no:cacheprovider. Provider SDK/OAuth HTTP được mock, không gọi provider live.

Lệnh toàn suite cuối:
` .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/deploy-check/full-handoff --junitxml=reports/deployment-20261014/full-handoff.xml `
**335 đạt, 0 lỗi, 2 cảnh báo deprecation dependency**, 95,72 giây. [JUnit đầy đủ](../../reports/deployment-20261014/full-handoff.xml).

Sau chỉnh chế độ nhập chuyển về voice khi speech bắt đầu, chạy:
` .venv/Scripts/python.exe -m pytest tests/test_production_features.py tests/test_voice_controller.py -q -p no:cacheprovider --basetemp=.tmp/deploy-check/voice-final --junitxml=reports/deployment-20261014/voice-final.xml `
**41 đạt, 0 lỗi**, 9,90 giây. [JUnit sau chỉnh cuối](../../reports/deployment-20261014/voice-final.xml).

Kiểm tra gồm giới hạn 100 với hai giao dịch tranh suất thứ 100, đăng nhập lại/restart, số dùng chung/đổi số, CRM riêng và contact snapshot, OAuth state/nonce/verifier, CSRF/quyền sở hữu/cấp token từ hồ sơ, production 4 email/fail closed, inbox text/idempotency/handoff, gap khi kết thúc, hơn 1.000 transcript, ZIP, lịch sử chạy lại và backup/restore/rotation.

`node --check` cho app.js/dashboard.js/dashboard_customer.js/customer_account.js đạt. `node tests/test_dashboard_events.cjs`: **7 kiểm tra đạt**. `docker compose -f docker-compose.production.yml config --quiet` với image/path/network mẫu đạt; Docker cảnh báo không đọc được config.json của host, không ảnh hưởng parser. `git diff --check` đạt. Kiểm tra liên kết tài liệu mới/hiện trạng: 0 link local thiếu. Quét bằng giá trị secret cục bộ đối với evidence sinh trong tác vụ: 0 khớp; không in giá trị secret.

Các lần đầu có lỗi thư mục cha basetemp chưa tạo, fixture còn kỳ vọng schema v2/thiếu timestamp/cookie SSE và thứ tự thông báo validation demo. Đã sửa nguyên nhân và chạy lại; không xóa/skip assertion để làm xanh. Các lượt full trung gian 330 và 334 đạt; chỉ kết quả cuối dùng làm bàn giao. Không chạy baseline trước sửa vì repo đang có nhiều thay đổi chưa commit; không suy diễn baseline từ báo cáo lịch sử.

Chưa kiểm tra browser/layout/click trực tiếp: computer-use inventory trả apps=[]/browsers=[]. Chưa chạy Google OAuth/HTTPS/LiveKit/Azure/Vietmap/LLM/Redis/Caddy runtime/GHCR build thật hoặc SSH VPS: chưa có cấu hình/kết nối runtime, DNS/OAuth và file hold.wav được cung cấp. Mock không chứng minh audio hai chiều hay sức tải VPS.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Entrypoint/import/package cũ giữ nguyên. Request CreateSessionRequest thêm start_typed=false; hợp đồng OpenAPI test kiểm tra riêng trường mới rồi giữ assertion cho mọi trường/route cũ khi dashboard tắt. Thêm customer-auth/profile, text/messages, ZIP và readiness counts. Migration v3 mở rộng bảng, không đổi seed/provider/model. Dữ liệu legacy không tự liên kết Google bằng phone; liên kết account đã có trong session được giữ khi nhập.

Production cần các biến trong deploy/production.env.example và đúng đường dẫn volume đã kiểm kê. Startup production không cho tắt xác thực để dùng bot ẩn danh. Nhạc chờ chưa được chủ repo thêm; CI cảnh báo khi thiếu, kiểm tra khi có và worker từ chối thiếu/sai file. Không có thay đổi .env thật, commit/push/branch protection hoặc thao tác production.

## Hạn chế còn lại và cách hoàn tác

VPS/DNS/OAuth/4 email thực/nhạc chờ và nghiệm thu live vẫn là bước bắt buộc trước mở dịch vụ. Runbook là mẫu cụ thể cho kiểu VPS đã mô tả, chưa là cấu hình được kiểm kê trên VPS thật. Chính sách quyền riêng tư/trang thông tin dịch vụ cần nội dung thực được chủ dịch vụ duyệt, không tự công bố nội dung pháp lý.

Không SMS OTP, SIP, ghi âm hoặc điều phối tài xế production. Transcript chỉ có dữ liệu STT/text đã thu; legacy không tái tạo audio/lượt chưa commit. Worker chết không phục hồi audio hoặc lượt đang xử lý; tin chữ đã lưu còn trong DB để đối chiếu. Backup đang đặt cùng VPS, chưa có bản sao ngoài máy chống mất toàn bộ VM/đĩa.

Rollback phải dừng writer/lưu DB hiện tại và giữ image/cấu hình cũ. Image legacy không hiểu khách Google và schema-check v3; không đổi tag rồi mở lại gọi ẩn danh. Thử tương thích trên bản sao hoặc giữ maintenance để sửa tiến. Nếu restore backup trước migration, dùng volume riêng và giữ DB mới để không mất dữ liệu phát sinh. Hoàn tác theo hunk riêng tác vụ, giữ các thay đổi người dùng và artifact có trước; không drop bảng production.

