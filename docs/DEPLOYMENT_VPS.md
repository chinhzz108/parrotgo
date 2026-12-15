# Nâng cấp VPS GHCR: tài khoản tên/số, dashboard và nhập bằng tay

VPS mục tiêu: Ubuntu Azure 2 core/4 GB RAM/64 GB SSD; tất cả service Docker;
LiveKit Cloud. Không chạy overlay tạo Caddy mới. Dùng
[Compose production](../docker-compose.production.yml) độc lập và
[Caddy production](../deploy/Caddyfile.production) để sửa container Caddy hiện có.
Không dùng chung cả Compose production và Compose cũ để tạo hai backend.

## 1. Kiểm kê và chuẩn bị

Với VPS ai20k, mở PowerShell trên máy Windows và kết nối bằng lệnh đã được
người dùng cung cấp:

```powershell
ssh -i "C:\Users\vanuo\.ssh\ai20k_key.pem" nvuoc@4.193.178.251
```

Khóa nằm trên máy Windows; không sao chép nội dung khóa vào repo hoặc chat.
Agent cần quyền đọc khóa và kết nối mạng để mở phiên SSH riêng; phiên terminal
VS Code đang mở không tự được chia sẻ. Kiểm tra không tương tác, chỉ đọc:

```powershell
ssh -i "C:\Users\vanuo\.ssh\ai20k_key.pem" -o BatchMode=yes -o ConnectTimeout=15 -o StrictHostKeyChecking=yes nvuoc@4.193.178.251 "whoami; hostname; pwd; uptime; free -h"
```

Giữ kiểm tra host key; nếu host chưa được tin cậy, xác minh fingerprint qua
kênh tin cậy trước khi thêm vào `known_hosts`. Kết nối đã được kiểm tra trực tiếp
ngày 14/10/2026 lúc 21:42 (UTC+7), trả về user `nvuoc`, host `ai20k` và thư mục
`/home/nvuoc`. Đây là xác nhận truy cập SSH, chưa xác nhận health ứng dụng hoặc
quyền `sudo`. Xem [hồ sơ VPS ai20k](VPS_AI20K_HANDOVER.md) trước khi thao tác dịch vụ.

SSH vào VPS. Chạy `sh deploy/inventory.sh` nếu đã có file, hoặc các lệnh trong
[inventory.sh](../deploy/inventory.sh). Lưu kết quả riêng, không công khai địa chỉ
nội bộ nếu không cần. Không dùng `docker inspect` toàn bộ hoặc `docker compose
config` không có `--quiet`: chúng có thể in secret.

Ghi nhận thư mục triển khai, Compose cũ, Caddy container, file cấu hình mount,
network Caddy, tên image GHCR và digest đang chạy. Ghi mount DB/Chroma/admission
thực tế từ container; không giả định dữ liệu nằm ở `/srv/parrotgo/data`.
Nếu là named volume, dùng tên volume đó trong bản Compose đã chỉnh và khai báo
external volume; không copy DB đang có writer bằng `cp`.

Các đường dẫn `/app/data/parrotgo.db`, `/app/data/admission.sqlite3` và
`/app/data/chroma_data` là mặc định của bản mẫu. Nếu VPS dùng tên/đường dẫn khác,
đổi đồng bộ Web, worker, RAG init và lệnh maintenance trước nâng cấp. Không đổi
provider/model của VPS trong tác vụ này.

Chọn network Caddy hiện có cho `CADDY_NETWORK`; Compose sẽ gắn Web vào đó với
alias `parrotgo-backend`. Nếu Caddy không dùng network do người dùng tạo, tạo
bridge network rồi gắn Caddy vào, đồng thời cập nhật Compose sở hữu Caddy để lần
recreate sau vẫn giữ network. Giữ nguyên mount `/data`, `/config`, cổng 80/443
và các domain khác của Caddy.

Sao lưu Compose/Caddyfile và `.env` vào thư mục riêng quyền 700. Đặt quyền `.env`
600. Các bản sao có secret không đưa vào Git/GHCR hay báo cáo.

## 2. DNS và Google OAuth

Trong nhà cung cấp DNS, tạo bản ghi A `dashboard.parrotgo.me` trỏ đến public IPv4
của VPS. Chỉ tạo AAAA khi VPS có IPv6 hoạt động; giữ nguyên domain khách. Azure
NSG/firewall cho 80/443 và SSH theo cấu hình hiện tại; không mở 8000/6379.
Kiểm tra `dig +short dashboard.parrotgo.me A` và `dig +short dashboard.parrotgo.me AAAA`.

Trong Google Cloud Console:

1. Tạo/chọn project, mở Google Auth Platform. Cấu hình Branding với tên ParrotGo,
   email hỗ trợ và email liên hệ; khai báo domain `parrotgo.me` và quyền sở hữu
   domain theo yêu cầu Console.
2. OAuth chỉ phục vụ tổng đài viên trong danh sách email được phép. Khách dùng tên và số điện thoại, không qua Google.
3. Data Access chỉ dùng `openid`, `email`, `profile`; không xin phone, Drive/Gmail
   hoặc offline refresh token.
4. Tạo OAuth client loại Web application. Authorized JavaScript origins:
   `https://dashboard.parrotgo.me`.
5. Authorized redirect URIs phải khớp chính xác:
   `https://dashboard.parrotgo.me/api/auth/callback`; gỡ callback Google khách cũ.
6. Nhập client ID/secret vào `.env` VPS. Điền `DASHBOARD_ALLOWED_EMAILS` bằng đúng
   4 email Google khác nhau, phân tách dấu phẩy. Không gửi secret trong chat.

Chuẩn bị trang giới thiệu và chính sách quyền riêng tư bằng nội dung thực được
chủ dịch vụ duyệt: thu tên/số khách tự khai, email quản trị, transcript và booking;
IP/thiết bị mới giữ 30 ngày, audio chỉ nghe trực tiếp không ghi âm. Nêu rõ ai
được đọc, mục đích, chính sách giữ dữ liệu còn lại và cách yêu cầu xóa/liên hệ hỗ trợ.
Host các trang này qua Caddy hoặc website thông tin hiện có; cung cấp URL thật
trong Branding. Không tự công bố điều khoản hoặc thông tin liên hệ giả.
Google có thể yêu cầu các bước xác minh bổ sung trong Console.

Tham khảo chính thức: [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect),
[OAuth production readiness](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview).

## 3. Phát hành image và file cấu hình

Chủ repo thêm `assets/audio/hold.wav` có quyền sử dụng, WAV mono hoặc stereo PCM16 không rỗng.
Kiểm tra `python -m src.cli.production check-audio --path assets/audio/hold.wav`.
CI kiểm tra file khi có; nếu thiếu, image vẫn có thể build để review nhưng không
đủ điều kiện chạy dashboard live. Worker từ chối file thiếu/sai.

Sau khi review/test và push được chủ repo thực hiện, workflow hiện có xuất image
GHCR. Chọn tag SHA từ trang package hoặc digest `ghcr.io/owner/repo@sha256:...`.
Không dùng `latest` làm phiên bản triển khai. VPS chỉ pull, không build image.
Nếu package private, dùng token chỉ đọc package để `docker login ghcr.io` qua
stdin; không đặt token trong lệnh lưu history hoặc `.env` ứng dụng.

Lấy `docker-compose.production.yml`, `deploy/Caddyfile.production`,
`deploy/backup.sh` từ đúng commit. Có thể lấy từ image đã pull bằng container
tạm không chạy:

```sh
docker create --name parrotgo-release-files "$PARROTGO_IMAGE"
docker cp parrotgo-release-files:/app/docker-compose.production.yml ./docker-compose.production.yml
docker cp parrotgo-release-files:/app/deploy ./deploy
docker rm parrotgo-release-files
```

Biến shell `PARROTGO_IMAGE` phải được gán bằng tag/digest đã chọn trước lệnh trên.
Soạn `.env` dựa trên cấu hình provider cũ và
[các biến bổ sung](../deploy/production.env.example). Điền đường dẫn dữ liệu cũ,
backup riêng và network thực; không copy các giá trị mẫu như thể đã kiểm kê.
Staging dùng [mẫu staging](../deploy/staging.env.example): `APP_ENV=production`, pilot Hà Nội,
xác minh địa chỉ bật, dữ liệu/OAuth/origin riêng. `docker-compose.production.yml` ghim
`CUSTOMER_ORIGIN` cho web/agent nên staging cần override origin riêng.

```sh
docker compose -f docker-compose.production.yml config --quiet
docker compose -f docker-compose.production.yml pull
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.production check-audio --path /app/assets/audio/hold.wav
```

## 4. Cửa sổ bảo trì và migration

Pull image và kiểm tra file trước khi ngừng dịch vụ. Trong Caddy hiện có, tạm trả
503 cho `POST /api/livekit/token`, `POST /api/sessions` và callback accept
`POST /api/customer/answer`; giữ các cuộc gọi/heartbeat hiện tại. Validate và
reload Caddy. Dashboard cũ chưa có thì theo dõi admission SQLite bằng truy vấn
read-only theo schema thực, chờ không còn lease Web/voice đang hoạt động. Nếu
khách không kết thúc, thống nhất thời điểm ngắt trước khi dừng; không migration
trong lúc writer còn chạy.

Dừng riêng Web/worker từ Compose cũ, giữ Caddy và các ứng dụng khác. Chọn project
name `parrotgo-production` cho Compose mới bằng `COMPOSE_PROJECT_NAME` trong
`.env`, tránh vô tình quản lý Caddy của project cũ. Xác nhận không còn writer.

```sh
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.dashboard --db /app/data/parrotgo.db \
  --backup /backups/before-dashboard-v5-YYYYMMDD-HHMM.sqlite3 \
  --admission-db /app/data/admission.sqlite3 \
  --admission-backup /backups/before-admission-v5-YYYYMMDD-HHMM.sqlite3 --import-history
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.production verify-backup --path /backups/before-dashboard-v5-YYYYMMDD-HHMM.sqlite3
docker compose -f docker-compose.production.yml up -d redis parrotgo-rag parrotgo-web parrotgo-agent
```

Thay `YYYYMMDD-HHMM` bằng thời điểm thật, mỗi backup phải có tên mới. CLI backup
SQLite gồm WAL đã commit, rồi migration v5 dưới write lock. Import legacy chạy
trong giao dịch, theo `session_id`, chạy lại không trùng. DB mới chỉ được khởi
tạo có chủ đích bằng `SQLiteManager` trước migration; không khởi tạo DB mới để
che lỗi đường dẫn DB cũ.

Ghép các block trong `Caddyfile.production` vào cấu hình hiện tại, giữ các site
khác. Chạy `docker exec CADDY_CONTAINER caddy validate --config /etc/caddy/Caddyfile`
rồi `docker exec CADDY_CONTAINER caddy reload --config /etc/caddy/Caddyfile` sau khi
đã thay `CADDY_CONTAINER` bằng tên thật. Reload giữ container và certificate volume.
Mở route cấp token sau khi backend và cấu hình đã sẵn sàng.

## 5. Nghiệm thu và theo dõi

Kiểm tra HTTPS hai domain, đăng nhập tên/số của khách và cả 4 email operator; email khác bị
chặn. Khách chưa hoàn tất hồ sơ không được gọi; sửa hồ sơ không đổi lịch sử cũ.
Chạy desktop và điện thoại với hai trình duyệt riêng: mic, chỉ gõ, bật/tắt mic,
bot trả lời, tiếp quản, trả lời chữ, nhạc chờ, callback không mic, đổi thiết bị,
mất mạng và hết hạn đăng nhập. Xác nhận booking chỉ báo thành công sau commit.

Dashboard `/api/dashboard/readiness` cần cookie operator; theo dõi
`transport_ok`, `pending_outbox`, lệnh chưa hoàn thành, text chưa dispatch,
transcript gaps. Lịch sử bot/không booking phải xuất hiện; thử ZIP theo bộ lọc và
từng cuộc gọi. Legacy chỉ gồm lời đã lưu; gap chỉ rõ không có audio/lượt chưa commit.

`docker stats --no-stream`, `df -h`, health container và log đã giới hạn dung
lượng. Giữ 4 phiên mặc định, không tăng số Uvicorn worker. Với VPS 4 GB, đo tải
RAG và worker thực trước tăng tải; không coi offline mock là nghiệm thu tài nguyên.
Không gửi log có transcript/secret; truy vấn số lượng thay vì in payload.

## 6. Backup và rollback

Chạy hằng ngày bằng cron dưới người dùng triển khai, ví dụ 02:00 theo timezone
VPS (đổi giờ nếu VPS đang UTC):

```cron
0 2 * * * PARROTGO_DEPLOY_DIR=/srv/parrotgo /bin/sh /srv/parrotgo/deploy/backup.sh >>/srv/parrotgo-backups/backup.log 2>&1
```

Thay đường dẫn bằng thư mục thật. Backup giữ 7 bản ngày và 4 bản tuần, chỉ xoay
file `daily-*.sqlite3`/`weekly-*.sqlite3` do công cụ tạo; không xóa backup migration.
Phân quyền thư mục 700. Backup này giữ booking/transcript/tài khoản; Redis AOF,
Chroma, cấu hình và secret có quy trình sao lưu riêng. Chưa có backup ngoài VPS:
đây vẫn là hạn chế khi mất toàn bộ đĩa/VM.

Thử restore vào thư mục/volume riêng, không chạm DB đang chạy: backup bản backup
sang DB thử bằng API SQLite, chạy `verify-backup`, kiểm tra schema và số lượng
dữ liệu. Không chỉ dựa vào tồn tại file backup.

Khi rollback: ngừng nhận gọi mới, dừng writer, lưu DB hiện tại và cấu hình mới.
Giữ image SHA/digest cũ. Image legacy dùng phone-key không hiểu khách Google mới,
vì vậy **không coi rollback image đơn thuần là tương thích với dữ liệu v3**.
Chỉ bật image cũ sau khi đã thử trên bản sao DB và vẫn có cổng bảo vệ Google;
nếu không đáp ứng, giữ maintenance và sửa tiến. Không mở lại gọi ẩn danh.
Nếu phải restore backup trước migration, dùng thư mục dữ liệu riêng sau khi
dừng writer; giữ nguyên DB mới để đối chiếu/khôi phục dữ liệu phát sinh, không
drop bảng dashboard hay ghi đè bản duy nhất.

## Trạng thái bàn giao

Repo chứa implementation và runbook; không tự commit/push/SSH/deploy. Cấu hình
VPS hiện tại, DNS/OAuth thật, nhạc chờ của chủ repo và nghiệm thu audio live vẫn
phải được cung cấp/thực hiện trước mở dịch vụ. Không có SIP, SMS OTP, ghi âm,
điều phối tài xế production hoặc chính sách pháp lý tự công bố.

## Nâng cấp sửa giá và dashboard gốc

Đọc mục FAQ cũ trong [OPERATIONS.md](OPERATIONS.md) trước release: image mới không tự cập nhật FAQ đã có trong volume. Sau backup và đối chiếu policy, dùng `upsert-faq --only-id faq_fares_and_pricing` để nhận metadata v3. Mẫu [Caddyfile.production](../deploy/Caddyfile.production) mới phục vụ dashboard tại domain gốc bằng rewrite; áp dụng vào block domain hiện có, giữ các domain khác, validate rồi reload. Không dùng `redir /dashboard 302` vì `/dashboard` có thể bị diễn giải là path matcher. Test domain gốc phải nhận HTML dashboard có nội dung và OAuth quay về `/`; `/dashboard` vẫn hoạt động.

## Lưu ý nâng cấp v5

Thực hiện [quy trình booking + admission v5](DASHBOARD.md#nâng-cấp-tài-khoản-contact-và-admission-v5) sau drain và dừng writer. Không khôi phục phiên khách cũ hoặc gộp lịch sử theo tên/số. Xác minh `TRUSTED_PROXY_NETWORKS` cho peer Caddy và giữ `--no-proxy-headers`; mặc định không tin X-Forwarded-For. Nâng Caddy host để cho phép `/static/js/motion.js`, kiểm tra HTTP asset qua domain landing. Nghiệm thu hai trình duyệt cùng tài khoản: chỉ một cuộc gọi được nhận; operator nghe nhưng không phát audio, dừng nghe/logout phải bị thu hồi. Không có ghi âm.

Rollback image cũ không hiểu schema v5: giữ maintenance, dừng writer, lưu bản sao cả hai DB hiện tại, thử image/DB tương thích trong môi trường riêng trước khi phục hồi backup. Không drop cột/bảng mới hoặc ghi đè dữ liệu phát sinh. Poller trên VPS cần được cập nhật riêng từ `deploy/autodeploy.py` vì thay image không thay script host; phiên bản mới sao lưu/nâng cấp cả admission.
