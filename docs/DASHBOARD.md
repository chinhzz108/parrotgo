# Dashboard tổng đài viên ParrotGo

Dashboard được bật có chủ đích; các API khách và lệnh chạy cũ vẫn hoạt động khi `DASHBOARD_ENABLED=false`. SQLite giữ hồ sơ, booking, quyền sở hữu và outbox. Redis Streams truyền thông báo giữa Web/worker; worker đối chiếu SQLite và xác nhận lệnh bền vững. SSE nhận bù theo sequence từ DB.

## Tổng quan dành cho tổng đài viên

Mặc định hiển thị bốn chỉ số: Đang chờ hỗ trợ, Đang hỗ trợ, Cần gọi lại và Chờ lâu nhất. Hàng đợi/gọi lại có số lớn hơn 0 được nhấn màu; thời gian chờ hiển thị theo giây/phút/giờ để dễ đọc. Đang hỗ trợ là số cuộc gọi có tổng đài viên đang trao đổi, không gộp bot hoặc đang kết nối.

Thống kê và bộ lọc mặc định thu gọn, chứa khoảng ngày, tổng cuộc gọi, tỷ lệ đặt xe và các chỉ số còn lại. Chẩn đoán kỹ thuật nằm trong phần mở rộng riêng. Chọn ngày rồi bấm Làm mới để áp dụng; số cần gọi lại và thống kê lịch sử theo khoảng đã chọn, còn hàng đợi/hỗ trợ/thời gian chờ là trạng thái hiện tại. Không thay định nghĩa chỉ số hoặc API metrics.

## Chạy demo offline

```powershell
.\.venv\Scripts\python.exe -m src.cli.dashboard_demo --port 8000
```

Mở `http://127.0.0.1:8000/dashboard`, chọn **Đăng nhập demo offline**, **Tạo cuộc gọi demo**, rồi **Nhận cuộc gọi**. Xác minh hai địa chỉ gợi ý trước khi confirm booking. Demo ghi DB riêng trong `.tmp/dashboard-demo`, sao lưu DB đã có trước migration; không gọi Google/LiveKit/Azure và không có âm thanh thật. Launcher tạo file WAV mẫu trong .tmp để xem trước nhạc chờ trên dashboard, không giả lập audio hai chiều.

Mở `/dashboard-demo-customer` ở trình duyệt/phiên khách riêng, dán mã truy cập vừa được tạo. Dùng kịch bản **Hết chờ → gọi lại**, chuyển tab Gọi lại và mời khách; nhận/từ chối trên trang khách. Kịch bản còn có mất kết nối, hết grace, lời mời hết hạn và STT lỗi. UI hiển thị rõ Demo offline. Launcher chỉ bind loopback; production từ chối chế độ demo.

## Migration và cấu hình thật

Schema v1 được giữ nguyên; v2 thêm phiên đăng nhập, OAuth state/nonce/PKCE, presence, invitation, command completion, idempotency và kết quả cuộc gọi. V3 thêm tài khoản Google khách, hồ sơ/số liên hệ, liên kết account với session/booking và inbox văn bản bền vững. V4 thêm checkpoint request; v5 thêm tài khoản contact ổn định, khóa, IP/thiết bị, audit và phiên nghe. Startup yêu cầu schema v5, không tự migration. Nâng VPS GHCR bằng [runbook production](DEPLOYMENT_VPS.md); overlay cũ tạo Caddy riêng không phù hợp VPS đã có Caddy Docker.

Dùng đúng `PERSISTENT_DB_PATH`, không dùng admission DB. Nếu DB mới, khởi tạo legacy schema bằng `SQLiteManager` trước. Sao lưu trước nâng cấp:

```powershell
.\.venv\Scripts\python.exe -m src.cli.dashboard --db data/parrotgo.db --backup data/backups/parrotgo-before-dashboard-v2.sqlite3
```

Đường dẫn backup phải mới. Backup API SQLite bao gồm WAL đã commit. CLI không nạp provider/key. Nếu có writer đang chạy, dừng Web/worker trước migration để tránh nâng schema giữa tác vụ.

Cấu hình trong môi trường máy chạy, không đưa secret vào Git:

- `DASHBOARD_ENABLED=true`, `DASHBOARD_MODE=live`, `APP_ENV=local` hoặc `production`.
- `DASHBOARD_ORIGIN`, `CUSTOMER_ORIGIN`: origin đầy đủ, không có dấu `/` cuối; production bắt buộc HTTPS.
- `DASHBOARD_ALLOWED_EMAILS`: email Google được phép, phân tách dấu phẩy.
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`; đăng ký redirect URI `${DASHBOARD_ORIGIN}/api/auth/callback`.
- `REDIS_URL`; cấu hình LiveKit/Azure và provider hiện có.
- `HOLD_MUSIC_PATH`: file WAV mono hoặc stereo PCM16 không rỗng, được phép sử dụng, nằm trong volume worker truy cập được. Worker từ chối cấu hình thiếu/sai file.

Google callback xác minh chữ ký ID token bằng thư viện Google chính thức, audience/issuer/expiry, nonce và verified email; dùng state cookie và PKCE. Phiên 12 giờ, cookie HttpOnly/SameSite, Secure trên HTTPS; API ghi kiểm tra origin và CSRF. API không lưu token Google. Tài liệu tham khảo: [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect).

Local thật: chạy Redis bằng `docker run --rm -p 127.0.0.1:6379:6379 redis:7-alpine`, cấu hình origin/redirect URI theo cổng dùng, chạy `python -m src.cli.dashboard_live`, rồi worker trong shell cũng có `DASHBOARD_ENABLED=true`, `DASHBOARD_MODE=live`. Localhost hỗ trợ microphone; thử điện thoại qua mạng cần HTTPS. Không có fallback mock khi provider thật lỗi.

## API và vòng đời

- `/api/auth/login`, `/callback`, `/session`, `/logout`; `/demo` chỉ có trong demo.
- `/api/dashboard/calls`: `tab=waiting|active|callback|history`, `query`, `since/until` Unix seconds, `limit` (mặc định 20), `offset`.
- `/api/dashboard/calls/{id}`: snapshot, nháp/revision, transcript, gaps, booking và audit. `/api/dashboard/transcripts/{id}` có `after_id`/`limit`.
- `/api/dashboard/calls/{id}/{action}`: claim, release, token, draft, confirm/modify/cancel, finish, transfer, invite, close. Gửi `device`; thao tác sở hữu gửi `claim_token`; nháp/booking gửi `revision` và `payload`; sửa/hủy gửi `reason`, finish gửi `outcome`, transfer gửi `confirmed=true`.
- API ghi tổng đài viên dùng cookie đăng nhập + `X-CSRF-Token`, origin đúng. Thao tác có side effect dùng `Idempotency-Key`; cùng key khác nội dung trả 409. Kết quả và dữ liệu được lưu cùng giao dịch để gửi lại không tạo đơn/lệnh trùng.
- `/api/customer/restore`: POST mã truy cập trong body, đổi thành cookie HttpOnly; `/status`, `/events`; POST `/heartbeat`, `/handoff`, `/cancel`, `/answer`. Ghi cần origin khách và `X-Customer-Request: 1`; ngoài heartbeat/restore cần idempotency key. Trang khách giữ mã ngẫu nhiên trong localStorage để khôi phục cùng trình duyệt. Số điện thoại không chứng minh quyền truy cập.
- SSE `/api/dashboard/events` và `/api/customer/events`, hỗ trợ `Last-Event-ID`. Payload chỉ là thông báo invalidation; UI đọc lại view được cấp quyền. Cookie/claim secret/transcript không phát ra Redis.
- `/api/dashboard/export.csv` áp dụng bộ lọc, không chứa transcript, escape ô có nguy cơ công thức bảng tính.
- `/api/dashboard/export.zip`: theo bộ lọc hoặc `call_id`, chứa calls/booking/transcript/audit/gaps đầy đủ bằng CSV UTF-8 BOM; thêm booking_audit và text_messages để đối chiếu thay đổi đơn và trạng thái gửi chữ. UI tải transcript theo trang đến hết. `/api/customer/messages` đọc tin chữ; action `text` gửi `text`/`message_id` và idempotency key. Tổng đài viên dùng action `text` cùng quyền sở hữu/CSRF hiện có.
- `/api/customer-auth/contact`: tên/số tự khai, Origin và `X-Customer-Request: 1`; tìm/tạo cùng tài khoản theo cặp chuẩn hóa. `/session`, `/logout` giữ cookie/CSRF 12 giờ. `/login`, `/callback`, `/profile` trả 410; Google chỉ dùng cho operator. Production vẫn yêu cầu 4 email operator được phép, không có Web Speech fallback.
- `/api/dashboard/accounts?query=&limit=20&offset=0`, `/accounts/{id}?limit=20&offset=0`: hồ sơ, lịch sử, kết nối 30 ngày và audit có phân trang; không trả hash phiên hoặc khóa định danh. `POST /accounts/{id}/block` nhận `{"blocked":true|false}`, kiểm tra CSRF/Origin/idempotency. Khóa chặn login/cuộc gọi mới, không ngắt cuộc gọi cũ.
- `/api/dashboard/metrics?since=&until=`: mặc định 24 giờ, tối đa 366 ngày. Tổng/lịch sử theo thời gian tạo cuộc gọi; trạng thái active và sức chứa là hiện tại. Thời lượng là tổng vòng đời các phòng đã đóng của cuộc gọi kết thúc, gồm chờ/kết nối, không phải thời lượng khách nói. Latency lấy từ `audit_trail.latency_ms`, chưa có mẫu trả null; lỗi NLU từ audit đã commit. Heartbeat theo phòng worker đang xử lý; chưa kết luận worker idle lỗi khi không có mẫu.
- `POST /api/dashboard/monitor/start/{call_id}` tạo grant nghe; `/monitor/{id}/token|renew|stop` dùng operator session + CSRF/Origin; start/stop cần idempotency key. JWT không có quyền nghe/phát ban đầu; worker kiểm tra grant và mở subscribe, không publish/data. Grant 30 giây, renew mỗi 10 giây, reconcile mỗi 5 giây. Stop/logout/hết hạn/kết thúc phòng thu hồi participant và có audit; không có ghi âm/tải audio. Nghe không chiếm admission khách hoặc claim cuộc gọi.

Start nghe yêu cầu heartbeat worker của chính phòng còn mới trong 30 giây; phòng khách chưa kết nối hoặc worker không sẵn sàng trả 409, không tạo grant. Điều này tránh participant giám sát khởi tạo phòng trước khách.

- `/api/dashboard/readiness` cần đăng nhập, báo transport và số outbox chưa phát.

Hết chờ 120 giây chuyển gọi lại, lời mời 30 giây, yêu cầu 24 giờ, nối lại tổng đài viên 60 giây. Presence heartbeat 10 giây, online TTL 30 giây. Web và worker đối chiếu deadline; thao tác nhận/xác nhận vẫn kiểm tra dưới khóa DB.

Claim chỉ giữ quyền. Worker invalidate runner, hủy controller và TTS trước ACK. Token tổng đài viên ban đầu không được publish/subscribe; worker kiểm tra participant đúng thiết bị rồi cấp quyền. Chuyển thiết bị thu hồi participant cũ trước ACK mới. STT độc lập từng audio track sau tiếp quản, không gọi lại graph bot. Tham khảo [LiveKit STT](https://docs.livekit.io/agents/models/stt/).

Phục hồi handoff (PR-03): ý định chuyển tổng đài là `call_sessions.booking_status='operator_required'`, ghi cùng giao dịch với lượt hội thoại. Worker còn sống tự đưa vào hàng chờ sau khi đọc xong lời chuyển máy. Nếu worker chết, khách cúp máy hoặc job tắt trước bước đó, vòng `lifecycle` của Web (đang chạy mỗi giây, không thêm polling mới) gọi `DashboardStore.recover_handoffs`. Hàm này chỉ chạy khi room không còn lease admission (`voice`/`pending_voice`) hoặc call đã `ended`, và tạo đúng một request `callback` với lý do `recovered:<lý do gốc>` cùng event `handoff.recovered`, trong một giao dịch `BEGIN IMMEDIATE`. Không hồi sinh request đã có (kể cả canceled/closed/claimed), bỏ qua booking đã commit và session đã bị generation mới tiếp quản. Thời gian phát hiện tối đa bằng hạn lease voice (120 giây) khi worker bị kill. `/api/dashboard/readiness` có thêm khóa `handoff` (số ý định chưa vào hàng chờ, tuổi lâu nhất, số đang chờ và counter process Web). Không cần migration.

Worker xử lý lệnh từ SQLite, consumer Redis đánh thức reconciliation và ACK sau command completion. ID/version/token chống replay; Redis gián đoạn giữ outbox, reconciliation vẫn đọc DB. Bot hoặc worker crash không khôi phục âm thanh đã mất; deadline đưa yêu cầu sang gọi lại, dữ liệu đã commit còn nguyên.

## VPS

Cần Docker Compose hỗ trợ `!override` (v2.24.4 trở lên), DNS domain khách/dashboard và LiveKit đã cấu hình. Đặt `CUSTOMER_DOMAIN=call.parrotgo.me`, `DASHBOARD_DOMAIN=dashboard.parrotgo.me`, `LANDING_DOMAIN=c4-app-t016.parrotgo.me`; hai biến origin phải trùng HTTPS domain khách/dashboard tương ứng. Chuẩn bị JSON nguồn theo [RAG service](RAG_SERVICE.md). Chạy migration tường minh trước bật dashboard lần đầu.

```sh
docker compose -f docker-compose.yml -f docker-compose.dashboard.yml config --quiet
docker compose -f docker-compose.yml -f docker-compose.dashboard.yml up -d --build
```

Overlay thêm Redis nội bộ với AOF, Caddy HTTPS và ràng buộc cổng backend về loopback. Volume `data/` giữ DB/admission/nhạc chờ. Caddy chặn API operator và công cụ testing ở domain khách, chỉ phục vụ dashboard/auth/static ở domain operator. SSE tắt buffering. LiveKit vẫn dùng endpoint đã cấu hình; overlay không cài SIP hoặc tự tạo LiveKit server.

Theo dõi log worker, readiness, outbox pending, command chưa hoàn thành, STT gaps và thời gian chuyển máy. Redis lỗi không báo tiếp quản thành công trước worker ACK. Không log secret, payload transcript hoặc dữ liệu khách.

Rollback: tắt dashboard và dùng image trước để giữ bot cũ; không drop bảng dashboard. Nếu cần restore DB, dừng writer, lưu DB hiện tại và dùng backup tương thích; không ghi đè dữ liệu phát sinh mà chưa lưu lại. Không có commit/push hoặc triển khai production tự động.

## Trạng thái nghiệm thu

Test offline kiểm tra SQLite, quyền/API, retry/rollback, callback, token, SSE và fencing. Demo HTTP và syntax JavaScript được kiểm tra riêng. Không coi test mock là bằng chứng âm thanh hai chiều.

Nghiệm thu live cần Google/OAuth, domain/DNS, VPS/LiveKit/Azure, nhạc chờ và hai thiết bị. Phải thử desktop/mobile, microphone, audio, chuyển máy, chuyển thiết bị, callback và mất mạng. Công cụ browser trong phiên triển khai này chưa có browser kết nối nên chưa xác minh layout/click bằng trình duyệt; xem báo cáo mới trong `docs/changes/` để biết kết quả và giới hạn thực tế.

## Cập nhật realtime và domain gốc (14/10/2026)

Mẫu Caddy mới rewrite nội bộ domain operator `/` tới `/dashboard`; URL giữ `/`, đường `/dashboard` chuyển 302 về `/` để cả callback của image cũ cũng quay về domain gốc. VPS ai20k đã áp dụng và kiểm tra HTTPS lúc 22:44 ngày 14/10/2026. Máy triển khai khác vẫn cần cập nhật Caddy host, validate và reload; thay image không tự áp dụng mẫu này. OAuth production quay về `/`, local/demo vẫn về `/dashboard`.

SSE mới gửi event `sync` kèm ID checkpoint; client đọc lại view rồi xử lý event mới. Reconnect có `Last-Event-ID` vẫn replay từ cursor. Dashboard gộp invalidation, dùng một request list đang chạy, loại response của tab/filter cũ và giữ DOM của hàng không đổi. Detail nhận tùy chọn `after_id`; client đọc lại từ interim cũ nhất hoặc dòng cuối và hợp nhất theo ID để không bỏ finalization. Hợp đồng mặc định detail/transcript được giữ.

Chạy thêm `node tests/test_dashboard_refresh.cjs` để kiểm tra response cũ và DOM ổn định. Nghiệm thu hai operator/bốn room thật vẫn cần tài khoản thử và dịch vụ audio; test offline không chứng minh sức tải VPS.

## Nâng cấp tài khoản contact và admission v5

Drain cuộc gọi và dừng Web/worker trước khi chạy. Sao lưu **cả booking và admission**, dùng đường dẫn backup mới:

```powershell
.\.venv\Scripts\python.exe -m src.cli.dashboard --db data/parrotgo.db --backup data/backups/before-v5-booking.sqlite3 --admission-db data/admission.sqlite3 --admission-backup data/backups/before-v5-admission.sqlite3
```

Nếu admission chưa tồn tại trên bản cài mới, runtime khởi tạo store mới với ánh xạ tài khoản; không truyền đường dẫn DB chưa có vào CLI backup. Store admission cũ chưa nâng cấp từ chối cấp chỗ cho tài khoản bằng HTTP 503. Không startup migration vào store cũ. Migration v5 thu hồi toàn bộ cookie khách cũ, giữ hồ sơ/lịch sử và không tự gộp; tên/số mới không cấp quyền đọc hồ sơ Google/contact cũ.

Đặt `TRUSTED_PROXY_NETWORKS` bằng CIDR của **peer Caddy trực tiếp đã xác minh**; mặc định rỗng chỉ ghi IP kết nối backend. Không dùng `0.0.0.0/0`; backend phải giữ private/loopback theo Compose production. Các launcher/Compose đã thêm `proxy_headers=False`/`--no-proxy-headers` để Uvicorn không thay peer trước kiểm tra của ứng dụng. Sau đổi asset landing cần cập nhật allowlist `/static/js/motion.js` trong Caddy host rồi validate/reload, thay image không tự cập nhật Caddy.

Giới hạn đăng nhập: 60 lần/IP và 20 lần/cặp chuẩn hóa trong 300 giây, trả 429 và Retry-After 300. Tên không phân biệt hoa/thường, gộp khoảng trắng/NFC nhưng vẫn phân biệt dấu; số bỏ khoảng trắng/dấu phân cách và đổi +84 sang 0. Mỗi cặp khác là tài khoản khác: cùng số khác tên có thể gọi riêng. Quyền restore/hủy cuộc gọi chỉ thuộc cookie phiên đã tạo nó, kể cả khi hai trình duyệt đăng nhập cùng tài khoản.
