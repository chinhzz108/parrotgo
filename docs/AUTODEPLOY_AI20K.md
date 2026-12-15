# Tự động phát hành và triển khai trên VPS ai20k

Ngày 17/10/2026 14:58 UTC+7: đã triển khai main hợp nhất từ PR #10 qua GHCR/poller, xác minh phase ready, Web/RAG healthy, worker registered, hai backup SQLite và public source; timer đã enabled/active. SERVICE_AREA_MODE=nationwide giữ phạm vi vận hành cũ. Xem [báo cáo phát hành](changes/2026-10-17-1458-deploy-main-autodeploy.md) và [handover](VPS_AI20K_HANDOVER.md); các trạng thái chưa xác minh bên dưới thuộc mốc lịch sử 14/10.

Đọc [hồ sơ VPS](VPS_AI20K_HANDOVER.md) để biết cấu hình host. Ngày 14/10/2026, người dùng đã cung cấp log service chạy định kỳ thành công và kết quả timer `enabled`, `active`. Chưa đọc được phase/digest trên VPS hoặc nghiệm thu release mới sau push; không suy ra `ready` chỉ từ timer active.

## Chuỗi tự động

1. Push `main` → GitHub Actions tạo `.venv`, chạy toàn bộ pytest offline, kiểm tra JavaScript và báo cáo thay đổi.
2. Test đạt → build Linux amd64 và publish GHCR với các tag hiện có.
3. Riêng commit vẫn là HEAD của `main`: kiểm tra nhạc chờ trong image rồi quảng bá digest thành `ghcr.io/nvuoc/parrotgo:deploy-main`.
4. Timer VPS kiểm tra tag này mỗi phút sau khi lần chạy trước kết thúc, pin digest, preflight audio/Compose.
5. Chèn rule maintenance vào Caddyfile host, validate/reload và xác nhận HTTP 503. Chờ admission về 0 tối đa 15 phút. Không cắt cuộc gọi nếu hết thời gian; bỏ maintenance và hoãn sang lần sau.
6. Dừng Web/agent/RAG production, backup booking/admission SQLite và migration v5/import lịch sử idempotent, verify backup, chạy service mới. File FAQ operator được giữ; RAG không tự ghi đè từ seed image.
7. Chờ Web và RAG healthy/agent chạy, ổn định thêm 30 giây và Caddy truy cập được health backend; ghi digest vào `.env`, bỏ maintenance trên `call.parrotgo.me`, ghi trạng thái `ready`.

VPS chủ động pull; không mở webhook hay SSH inbound cho Actions, không dùng SSH key trong GitHub. Thời gian deploy gồm thời gian CI/build, tối đa một phút polling khi idle và thời gian chờ cuộc gọi/health. Không hứa triển khai tức thì hoặc không gián đoạn: Web session ở RAM và SQLite cần dừng writer trước migration.

## Cài một lần trên VPS — terminal Ubuntu

Trước cài, hoàn tất triển khai production thủ công lần đầu: Caddy trỏ `parrotgo-backend:8000`, OAuth/DNS hoạt động, rule maintenance thủ công đã bỏ, Web/RAG healthy, agent chạy, hai container legacy đã dừng. Cấu hình `customer_host` là `call.parrotgo.me`; chuẩn bị JSON nguồn theo [RAG service](RAG_SERVICE.md) trước khi nâng poller. Chương trình từ chối tự chuyển từ deployment cũ chưa hoàn thành. Khi đang chạy image local thử nghiệm, giữ timer dừng đến khi GHCR deploy-main có bản tương ứng.

Push các thay đổi của tác vụ này lên `main` theo quy trình review của repo. Đợi workflow thành công đến bước Promote; tag `deploy-main` phải tồn tại trước khi bắt đầu installer.

Trên VPS:

```sh
cd /home/nvuoc/parrotgo
git status --short
```

Nếu chỉ còn `.gitignore` thêm `compose.parrotgo.yml`, xem [hồ sơ Git](VPS_AI20K_HANDOVER.md) để bảo toàn trước pull; không reset hard. Khi checkout sạch/đã bảo toàn:

```sh
git pull --ff-only origin main
docker compose -f docker-compose.production.yml ps -a
docker exec parrotgo-caddy-1 wget -qO- http://parrotgo-backend:8000/api/health
```

Nếu package private, đăng nhập GHCR một lần dưới tài khoản `nvuoc` bằng token chỉ đọc package (nhập kín; Bash):

```sh
read -r -s -p 'GHCR read token: ' GHCR_TOKEN
printf '\n'
printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u nvuoc --password-stdin
unset GHCR_TOKEN
```

Không lưu token ứng dụng vào GitHub hoặc `.env`. Systemd sử dụng `DOCKER_CONFIG=/home/nvuoc/.docker`; nếu đang dùng credential helper, helper phải dùng được khi service chạy root. Package public không cần token. Token hết hạn cần cập nhật credential một lần, không tắt xác thực để khắc phục.

Đảm bảo `.env` có các đường dẫn trong hồ sơ VPS và digest hiện tại. Kiểm tra config không in secret:

```sh
docker compose -f docker-compose.production.yml config --quiet
```

Review `deploy/autodeploy.py` và cấu hình `deploy/autodeploy.ai20k.json`, rồi cài:

```sh
sudo sh deploy/install-autodeploy.sh
```

Installer cần root để viết Caddyfile và cài systemd; service có quyền Docker tương đương quản trị host. Chỉ chạy từ checkout được tin cậy. Installer copy script vào `/opt/parrotgo-autodeploy`, config `/etc/parrotgo-autodeploy.json`, trạng thái `/var/lib/parrotgo-autodeploy`; không chạy script thay đổi tùy ý từ Git checkout trong mỗi tick. Installer chạy một lần deploy trước, chỉ enable timer khi thành công. Nếu lần này thất bại sau maintenance, giữ rule và dùng quy trình phục hồi bên dưới.

Kiểm tra:

```sh
sudo systemctl status parrotgo-autodeploy.timer --no-pager
sudo journalctl -u parrotgo-autodeploy.service -n 40 --no-pager
sudo python3 /opt/parrotgo-autodeploy/autodeploy.py status
```

Sau thiết lập thành công, cập nhật code thường chỉ cần commit có báo cáo thay đổi và push main. Không cần Git pull/SSH cho mỗi release; VPS dùng Compose và `.env` host cố định, pull code qua image.

## Phạm vi cấu hình được tự động hóa

Mỗi release tự cập nhật code trong image, backup/migration SQLite và service ứng dụng. Giữ Compose/Caddy/provider/secret host hiện có; không copy đè file host từ image. Thay đổi Compose, domain, đường dẫn DB, Redis, secret hay orchestration script là thay đổi hạ tầng, cần review/cập nhật thiết lập một lần; không coi chúng là tương thích chỉ vì test code xanh. Nếu cập nhật script cài trên host, chạy installer lại sau review.

Giữ một Uvicorn worker và admission chung. Không xóa volume, không prune image/backup tự động. Backup deploy tên `autodeploy-*.sqlite3` không bị rotation ngày/tuần xóa, cần theo dõi dung lượng. Cron backup hằng ngày hiện có vẫn là quy trình riêng.

## Lỗi và phục hồi

Phiên bản poller ban đầu khóa cả lệnh `status`, nên status chạy đúng lúc service giữ lock báo `[Errno 11] Resource temporarily unavailable`. Đây là xung đột khóa, không phải bằng chứng deploy thất bại. Bản repo mới cho status đọc snapshot atomic không cần lock; tick/resume vẫn giữ khóa. Trước khi cập nhật host copy, xem trực tiếp bằng `sudo cat /var/lib/parrotgo-autodeploy/state.json` (chỉ phase/digest/path, không secret). Image tự cập nhật không thay script host đã cài; để áp dụng sửa status, chờ service kết thúc rồi dùng `sudo install -m 600 deploy/autodeploy.py /opt/parrotgo-autodeploy/autodeploy.py` từ checkout đã cập nhật. Không cần chạy installer lại chỉ để sửa status.

Nếu lỗi mạng/pull/preflight trước maintenance, lần timer sau thử lại; ứng dụng hiện tại tiếp tục chạy. Nếu còn cuộc gọi sau 15 phút, restore Caddy và hoãn; không ép ngắt.

Nếu lỗi hoặc process bị gián đoạn từ lúc chèn maintenance trở đi, timer không tự chạy lại migration. Trạng thái `blocked` hoặc phase chưa hoàn thành ngăn triển khai tiếp. Không tự rollback image/DB vì schema Google v3 và dữ liệu mới có thể không tương thích. Việc xử lý sự cố vẫn có thể cần quản trị VPS; không có cam kết mọi lỗi được tự sửa mà không truy cập máy.

Tạm dừng polling:

```sh
sudo systemctl disable --now parrotgo-autodeploy.timer
sudo python3 /opt/parrotgo-autodeploy/autodeploy.py status
```

Lệnh disable timer không hủy một deploy đang chạy. Không stop service đang migration để “thử lại”. Trạng thái in backup name, target digest và đường dẫn Caddy snapshot, không in secret. Xem log service; chương trình không in stderr/Compose env để tránh lộ dữ liệu. Nếu cần chẩn đoán chi tiết, chạy kiểm tra cụ thể ngay trên VPS và che dữ liệu trước chia sẻ.

Sửa nguyên nhân, xác minh DB/backup và khởi động image tương thích. Khôi phục Caddy từ `caddy_snapshot` ghi trong status bằng **ghi vào file hiện có** để giữ inode bind mount; đọc/review snapshot trước, không copy đè nếu đã có thay đổi Caddy độc lập. Validate/reload. Khi production đã healthy và rule autodeploy đã bỏ:

```sh
sudo python3 /opt/parrotgo-autodeploy/autodeploy.py resume
sudo systemctl enable --now parrotgo-autodeploy.timer
```

Chỉ resume sau khi đã sửa lỗi. Migration lại tạo backup tên mới; không ghi đè backup cũ. Không thay `.env` về image legacy rồi mở gọi ẩn danh.

## Giới hạn kiểm tra sức khỏe

Web health/container stability và network Caddy được kiểm tra tự động. Agent chưa có readiness báo đã đăng ký LiveKit; `Running` 30 giây không chứng minh STT/TTS/âm thanh hai chiều. Không tạo cuộc gọi khách giả trong mỗi deploy. Cần nghiệm thu thoại khi đổi provider/voice và monitoring dịch vụ thật. DNS/OAuth readiness không được giả định từ HTTP health.

Nếu admin sửa/reload Caddy cùng lúc auto deploy, có thể xung đột; dừng timer và chờ service kết thúc trước thao tác Caddy. Service giữ lock chống hai lần deploy, snapshot để phục hồi và ghi rule vào file host để maintenance tồn tại sau restart Caddy.

## Tham khảo chính thức

- [GitHub Actions concurrency](https://docs.github.com/en/actions/concepts/workflows-and-actions/concurrency): không hủy run đang chạy; commit cũ không quảng bá tag nếu main đã tiến lên.
- [Caddy command line](https://caddyserver.com/docs/command-line): validate và reload là hai thao tác khác nhau.
- [Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/recreate service; chương trình kiểm tra health riêng sau up.

Với v5, cần cập nhật poller host từ `deploy/autodeploy.py` trước phát hành; image mới không tự thay script trên host. Lệnh maintenance mới nhận `--admission-db` và `--admission-backup` ngoài booking DB. Xem [migration v5](DASHBOARD.md#nâng-cấp-tài-khoản-contact-và-admission-v5).
