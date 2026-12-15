# Sửa công cụ cập nhật giá, giao diện gọi và realtime dashboard

Thời điểm: 2026-10-14 22:20, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu thực hiện sửa mã nguồn theo [kế hoạch đã kiểm tra VPS](2026-10-14-2157-kiem-tra-vps-va-ke-hoach-khac-phuc.md). Phạm vi gồm FAQ giá cũ, panel gọi điện và SVG Google, dashboard tại domain gốc, giật/nháy và race lịch sử, kiểm tra đồng thời offline. Chưa triển khai production, chưa commit/push hoặc sửa dữ liệu VPS.

## Hành vi trước và sau

### Giá và dữ liệu FAQ

VPS đã được xác nhận có FAQ giá v2 thiếu metadata đáp án riêng cho xe 4/7 chỗ. Bootstrap trước chỉ thông báo giữ kho cũ. Nay bootstrap đối chiếu seed theo ID câu hỏi, version/approved/canonical answer và metadata `answer_*`, báo danh sách policy lệch để xử lý rõ ràng. Bootstrap vẫn không tự ghi đè chính sách operator.

CLI `upsert-faq` có tùy chọn lặp `--only-id`, cập nhật đúng các FAQ được chọn; ID không tồn tại làm lệnh lỗi trước ghi. Test tái hiện FAQ giá v2 không trả lời theo loại xe, nâng riêng FAQ giá lên v3 và xác nhận trả lời đúng giá 4/7 chỗ, không trả giá xe khác, không sửa policy operator không liên quan. Không bỏ strict scope, approved hoặc ngưỡng truy xuất.

Để lỗi giá biến mất trên VPS, release còn cần backup Chroma nhất quán, đối chiếu policy và chạy lệnh cập nhật riêng trong [OPERATIONS.md](../OPERATIONS.md). Thay image một mình chưa cập nhật collection cũ. Không công bố production đã trả lời đúng khi chưa áp dụng bước dữ liệu này.

### Domain dashboard gốc

Hai mẫu Caddy rewrite nội bộ `/` tới `/dashboard` rồi proxy backend, giữ URL domain gốc và alias `/dashboard`. OAuth production quay về `/`, local/demo giữ `/dashboard`. Mẫu trong hồ sơ VPS được đồng bộ nhưng file host chưa được sửa/reload. Đọc mẫu qua Caddy VPS `adapt --config - --adapter caddyfile` xác nhận route `/` có rewrite URI `/dashboard` trước reverse proxy, không còn redirect bị diễn giải sai.

### Giao diện gọi và logo

Panel hỗ trợ trở thành section định sẵn trong khung gọi thay vì append vào body flex ngang; dùng CSS chung thay inline style rời rạc. Khi màn hình gọi đóng, panel được chuyển vào khung chuẩn bị gọi để khách vẫn thấy lời mời callback. Giữ node/control không đổi khi heartbeat, cập nhật lại nút khi trạng thái request hoặc invitation thay đổi. Trang demo có section tương ứng.

Copy SVG Google người dùng cung cấp thành asset static `google-logo.svg`, dùng trong nút Google khách và dashboard. Giữ file gốc chưa theo dõi. Bump version JS/CSS để browser nhận asset mới.

### Realtime, lịch sử và thread DB

- Kết nối SSE mới gửi `sync` với checkpoint trước khi client đọc lại view, không phát lại toàn bộ outbox cũ. Sự kiện commit sau checkpoint vẫn được replay; reconnect với Last-Event-ID giữ cách nhận bù.
- Gộp invalidation trong cửa sổ 250 ms và một lượt refresh đang chạy; transcript/draft/command event không tải lại list không liên quan. List chỉ có một fetch đang chạy, response bộ lọc/tab cũ bị loại, yêu cầu mới được đọc tiếp.
- DOM list tái sử dụng theo call ID; hàng không đổi giữ children/focus. Transcript tái sử dụng theo row ID, không xóa toàn bộ mỗi lần update.
- Detail nhận `after_id` tùy chọn, đọc lại dòng cuối/interim và hợp nhất theo ID. Client chọn interim cũ nhất làm cursor để không bỏ bản final có cùng ID; phân trang đến hết vẫn giữ. Guard request detail/token ngăn response muộn của selection cũ tác động cuộc đang xem. Nháp không dirty và không đổi nội dung không bị fill lại.
- Các thao tác auth/view/presence thuộc đường realtime và customer heartbeat được chuyển sang thread, giảm việc chờ SQLite trên event loop. Transaction, thread-local connection, claim/revision/idempotency giữ nguyên.
- Không di chuyển hoặc xóa lịch sử. History vẫn loại hồ sơ callback theo quy tắc cũ; hai operator trong test cùng đọc được cuộc ended sau khi operator thứ hai kết thúc cuộc riêng.

### Đồng thời

Giữ giới hạn 4 phiên, admission SQLite chung và một Uvicorn worker. Bổ sung test bốn room voice claim song song, room thứ năm bị từ chối, release một room mở lại capacity mà không ảnh hưởng room còn lại. Test API hai phiên operator nhận hai cuộc riêng và tranh quyền cuộc đã nhận trả 409; suite hiện có kiểm tra fencing, cancellation và booking commit. Không tăng giới hạn hoặc tạo bộ đếm dashboard riêng.

## File/module đã thay đổi

- `src/cli/bootstrap_faq.py`, `src/cli/data.py`, `src/db/chroma_client.py`: báo drift và cập nhật policy chọn lọc.
- `src/db/dashboard_store.py`, `src/web/routes/dashboard.py`: checkpoint SSE, transcript tăng dần, route DB realtime chạy thread, OAuth landing production.
- `src/web/static/js/dashboard.js`, `dashboard_customer.js`: refresh tuần tự/gộp, guard response, keyed DOM, callback panel.
- HTML/CSS trong `src/web/static/` và asset `images/google-logo.svg`: bố cục/logo/cache version, trang demo tương thích.
- `deploy/Caddyfile`, `deploy/Caddyfile.production`: dashboard domain gốc.
- Test Python dashboard/admission/RAG; test mới `test_faq_update.py`, `test_dashboard_refresh.cjs`, `test_dashboard_customer.cjs`; workflow Docker chạy thêm hai script JS mới.
- `docs/ARCHITECTURE.md`, `DASHBOARD.md`, `OPERATIONS.md`, `DEPLOYMENT_VPS.md`, `VPS_AI20K_HANDOVER.md`: hành vi mới và bước release; báo cáo này và bằng chứng JUnit trong `reports/`.

Bảo toàn thay đổi SSH có trước trong DEPLOYMENT_VPS/VPS_AI20K_HANDOVER, các báo cáo chưa theo dõi, SVG gốc và artifact `outputs/review-cache-template-20261012/`. Không sửa báo cáo lịch sử.

## Quyết định kỹ thuật và lý do

Nguyên nhân giá nằm ở kho dữ liệu giữ phiên bản cũ; công cụ cập nhật tường minh giải quyết mà không tự thay chính sách operator. SSE checkpoint kết hợp tải view sau sync tránh cả burst lịch sử và khoảng trống đồng bộ. Keyed DOM và request guard xử lý hai nguyên nhân riêng: nháy do dựng lại và lịch sử bị response cũ ghi đè. Transcript interim có ID ổn định nên phải đọc lại từ interim cũ nhất, không chỉ lấy ID lớn hơn dòng cuối.

Không đổi schema/index trong tác vụ này, không dùng test offline để chứng minh sức tải live. Panel callback được kiểm tra cả trạng thái setup để không làm mất khả năng nhận gọi lại khi sửa bố cục.

## Kiểm thử

Các shell test đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/fix-review/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/fix-review/admission.sqlite3` trước import. Test RAG bật bằng fixture, dùng kho riêng và cache embedding hiện có; không gọi provider live.

- Đợt liên quan: `.venv/Scripts/python.exe -m pytest tests/test_dashboard_api.py tests/test_dashboard_store.py tests/test_admission.py tests/test_faq_update.py tests/test_rag_retrieval.py -q -p no:cacheprovider --basetemp=.tmp/fix-review/targeted --junitxml=reports/fix-dashboard-targeted.xml`: 74 đạt, 0 lỗi, 24,48 giây.
- Full suite lần đầu: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/fix-review/full --junitxml=reports/fix-dashboard-full.xml`: 362 đạt, 0 lỗi, 54,85 giây.
- Full suite cuối sau bổ sung bootstrap/four-room test: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/fix-review/final --junitxml=reports/fix-dashboard-final.xml`: 364 đạt, 0 lỗi, 50,68 giây; 2 warning deprecation của dependency.
- `node tests/test_dashboard_refresh.cjs`: 8 kiểm tra đạt, gồm 100 invalidation gộp thành một refresh và stale response khi đổi tab.
- `node tests/test_dashboard_customer.cjs`: 8 kiểm tra đạt, gồm placement setup/call, callback sau hangup, nút không bị dựng lại và request đóng loại nút cancel.
- `node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt. `node tests/test_customer_account.cjs`: 10 nhóm đạt.
- `node --check` cho dashboard.js/dashboard_customer.js/app.js đạt; SVG parse và Python AST kiểm tra bằng UTF-8-sig đạt.
- Caddy adapt trên VPS qua stdin exit 0, output đúng rewrite/proxy. Chỉ cảnh báo format; không lưu cấu hình hoặc reload.
- Harness JS mới lần đầu thiếu global URLSearchParams; đã sửa fixture và chạy lại đạt. Phép AST lần đầu đọc BOM bằng UTF-8 báo lỗi đọc; kiểm tra UTF-8-sig đạt, pytest không lỗi cú pháp. Text Unicode truyền qua PowerShell stdin từng bị thay dấu; đã sửa bằng patch và rà nội dung/encoding trước bàn giao.
- `git diff --check`, validate_report và liên kết tài liệu kiểm tra trước bàn giao. JUnit là bằng chứng kết quả, không chứa transcript khách.

Không có browser kết nối trong inventory công cụ nên chưa render/screenshot desktop/mobile thực; DOM test không thay thế kiểm tra hình ảnh. Không chạy Google OAuth thật, STT/TTS live, load test bốn cuộc hoặc hai browser production. Không cập nhật FAQ/Caddy trên VPS.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

HTTP endpoint cũ, schema DB, seed và provider config giữ nguyên. Detail thêm query `after_id` tùy chọn; mặc định trả như cũ. SSE thêm `sync` cho kết nối mới, reconnect có cursor vẫn replay. Frontend đi kèm phải được phát hành cùng server; cache version đã bump. `upsert-faq` không có `--only-id` vẫn hỗ trợ lệnh cũ. Caddy giữ alias `/dashboard`, domain khách và các domain khác cần giữ theo runbook.

Production chưa nhận thay đổi. Release cần build image đã kiểm thử, áp dụng block Caddy mới sau backup/validate, cập nhật FAQ giá có chủ đích và nghiệm thu. Không commit/push, đổi branch protection, restart container hoặc thay dữ liệu production trong tác vụ này.

## Hạn chế còn lại và cách hoàn tác

Chưa xác minh layout bằng browser thực, OAuth live hoặc sức tải 4 room trên VPS. Không khẳng định vấn đề production đã hết trước deployment và bước cập nhật FAQ. Nếu interim cũ bị treo không final, client tiếp tục đọc lại từ interim đó để ưu tiên đầy đủ dữ liệu; có thể cần chính sách transcript gap/retention trong tác vụ riêng khi đo tải lớn.

Hoàn tác riêng diff thuộc tác vụ và asset/test mới, giữ sửa SSH/báo cáo/artifact có trước. Không có migration schema cần rollback. Nếu release sau này cập nhật Chroma hoặc Caddy, dùng backup riêng đã tạo trong cửa sổ bảo trì, giữ dữ liệu phát sinh; không tự restore DB sau rollback image. Báo cáo lịch sử giữ nguyên.
