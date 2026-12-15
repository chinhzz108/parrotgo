# VPS ai20k — cấu hình thực tế và bàn giao cho coding agent

## Đồng bộ GitHub main và bật autodeploy — 17/10/2026 14:58 UTC+7

PR [#10](https://github.com/nvuoc/parrotgo/pull/10) đã merge phần local với main cộng tác viên; source ứng dụng tại `ab11efdf8ad53a818d080fe11160df8a0dfbef62`. Local và checkout VPS đã fast-forward tới commit này; giữ `.gitignore` riêng và `deploy/deploy/` có sẵn trên VPS. Web/agent/RAG đã chuyển chung sang `ghcr.io/nvuoc/parrotgo@sha256:416c194c900bd5647f357097a1ecd0f15539e43e4590bf9ae48dce364a16e095`, poller ready, Web/RAG healthy, worker registered, restart count 0. Timer đã enabled/active; các đoạn ghi inactive bên dưới là lịch sử. Các commit tài liệu sau mốc này tiếp tục đi qua CI/GHCR/poller nên digest cần đọc từ status để biết bản mới nhất.

Thêm `SERVICE_AREA_MODE=nationwide` để giữ phạm vi toàn quốc với validation mới trên main; AddressBridge vẫn on, engine legacy, provider/secret giữ nguyên. RAG nhận hai cờ shared host ADDRESSBRIDGE_MODE/TRUSTED_PROXY_NETWORKS đã có trên Web; không thay giá trị host. Compose không đổi nội dung; Caddy khớp backup. Backup cấu hình/private before-after tại `/home/nvuoc/parrotgo-backups/github-sync-20261017`; backup booking/admission `autodeploy-20261017-075439-713179.sqlite3` và `autodeploy-20261017-075439-713179-admission.sqlite3` tại thư mục backup cấu hình trong env, cả hai qua integrity/foreign-key check. Không tải DB/secret về repo.

PR CI Linux 1120 test đạt; main test/build/promotion đạt. Kiểm tra 9 public source và 4 health/auth/routing endpoint đạt. Chưa nghiệm thu mic/STT/TTS trên thiết bị thật. Đọc [báo cáo đồng bộ và autodeploy](changes/2026-10-17-1458-deploy-main-autodeploy.md) trước triển khai/rollback. Không quay về image cũ hoặc restore DB tự động; giữ maintenance/drain/backup theo runbook.

## Tổng quan tổng đài viên thu gọn — 17/10/2026 04:44 UTC+7

Web hiện dùng `parrotgo:operator-overview-20261017-0445`, ID `sha256:ad247a4bab8622c033358b26a7040a987cad2b5175040df1dd3195a72ecb1eca`, kế thừa early-hangup-20261017-0430. Chỉ thay dashboard.html, css/dashboard-refresh.css và js/dashboard_admin.js. Tổng quan mặc định bốn chỉ số (đang chờ, đang hỗ trợ, cần gọi lại, chờ lâu nhất), thống kê/bộ lọc và chẩn đoán mặc định thu gọn. Worker giữ early-hangup-20261017-0430, không recreate; RAG/Redis/app khác giữ container ID. Web healthy, maintenance đã gỡ, Caddy cmp backup đạt, drain 0 trước cập nhật. Dashboard HTML/CSS/JS HTTPS HTTP 200/hash khớp; call/landing 200, token và metrics chưa đăng nhập 401. Env Web giữ nguyên trừ PARROTGO_IMAGE; không API/DB/provider change hoặc migration, autodeploy giữ inactive. Release `/home/nvuoc/parrotgo-operator-overview-20261017-0445`, backup `/home/nvuoc/parrotgo-backups/operator-overview-20261017-0445`. Rollback riêng Web về early-hangup-20261017-0430 sau maintenance/drain, không restore DB. Chưa nghiệm thu browser/thiết bị thật. Xem [báo cáo](changes/2026-10-17-0444-deploy-tong-quan-tong-dai-vien.md).

## Sửa kết thúc ngay khi vào cuộc gọi — 17/10/2026 04:29 UTC+7

Web và worker hiện cùng dùng `parrotgo:early-hangup-20261017-0430`, ID `sha256:caa680f80890974d568d63cd6d856795a672484ca96ade95bf59761f6f4bec8a`. Kế thừa smooth-call-20261017-0355; đối chiếu toàn bộ Python source Web/worker cũ giống nhau trước build. Chỉ overlay livekit_agent.py, services/dashboard_voice.py, web/routes/livekit.py, static/js/app.js và query cache app.js trong HTML hiện hành. Hủy cuộc gọi ghi ended cả khi worker đã claim; worker ngừng chờ khách khi bị hủy và tự trả chỗ; frontend chờ cleanup trước lần gọi tiếp.

57 test hồi quy trong image không mạng đạt, 0 lỗi/skip; local trước deploy 743 test đạt. Maintenance 503 và admission 0 trước recreate hai service. Web healthy, worker registered và ổn định; runtime hash cả hai khớp manifest, env hai service giữ nguyên trừ PARROTGO_IMAGE. RAG/Redis/app khác không recreate. Public HTML/JS hash khớp HTTP 200; landing/dashboard 200, token unauth 401, call `/dashboard` 404; Caddy cuối cmp backup đạt. Chưa thử thao tác bằng micro trên thiết bị thật. Autodeploy giữ inactive, không commit/push/pull GitHub hoặc migration/provider change.

Release `/home/nvuoc/parrotgo-early-hangup-20261017-0430`; backup private `/home/nvuoc/parrotgo-backups/early-hangup-20261017-0430` có env/Caddy, SQLite booking/admission đã integrity_check và rollback.json. Rollback sau maintenance/drain: Web về smooth-call-20261017-0355, worker về accounts-admin-20261016-2223 bằng override đã chuẩn bị; không restore DB. Xem [báo cáo](changes/2026-10-17-0429-deploy-sua-huy-cuoc-goi-som.md).

## Chuyển cảnh gọi chậm hơn — 17/10/2026 03:53 UTC+7

Web hiện dùng `parrotgo:smooth-call-20261017-0355`, ID `sha256:f55b634f8a4a8632c2e10248ebe75d7da8f5fc9b5f95e48fba23e65edba453bb`, kế thừa compact-notes-20261017-0345. Chỉ thay hai tham số duration/easing trong app.js (420/480 ms) và query cache app.js ở index.html; nội dung giao diện giữ bản compact đã phát hành. Web healthy, public HTML/JS HTTP 200 và hash khớp; dashboard 200, token unauth 401. Maintenance đã gỡ, Caddy cmp backup đạt, drain 0 trước recreate riêng Web. Account/dashboard JS đối chiếu không đổi, worker/RAG/Redis không restart. Release `/home/nvuoc/parrotgo-smooth-call-20261017-0355`, backup `/home/nvuoc/parrotgo-backups/smooth-call-20261017-0355`. Rollback riêng Web về `parrotgo:compact-notes-20261017-0345` sau maintenance/drain, không restore DB. Không migration, provider hoặc commit/push; autodeploy không bật lại. Chưa kiểm tra độ mượt trên thiết bị thật. Xem [báo cáo](changes/2026-10-17-0353-deploy-chuyen-canh-cham.md).

## Biểu mẫu bắt đầu gọi một bước — 17/10/2026 03:38 UTC+7

Web hiện dùng `parrotgo:quick-call-20261017-0345`, ID `sha256:0004a008104c6a1ddaa6ee6960868a2f6a71fe2ecdee5cce1bd86c4fe5fa54d1`, kế thừa favicon-transparent-20261016-2325. Chỉ thay `index.html`, `css/ui-refresh.css`, `js/app.js`, `js/customer_account.js`; nhận diện tên/số và bắt đầu gọi qua một nút, micro mặc định, có nhập chữ khi micro lỗi. Web healthy, maintenance đã gỡ và Caddy khớp backup; bốn URL public trả 200/hash khớp. Landing/dashboard 200, call `/dashboard` 404, token unauth 401. Drain admission 0 trước recreate riêng Web; agent/RAG/Redis không restart, autodeploy giữ inactive. Không đổi schema/provider hoặc chạy migration; chỉ PARROTGO_IMAGE trong env thay đổi. Release `/home/nvuoc/parrotgo-quick-call-20261017-0345`; backup `/home/nvuoc/parrotgo-backups/quick-call-20261017-0345`. Rollback riêng Web về `parrotgo:favicon-transparent-20261016-2325` sau maintenance/drain, không restore DB. SSH/SCP trực tiếp, không commit/push/pull GitHub. Chưa nghiệm thu hình ảnh/mobile/audio thật. Xem [báo cáo](changes/2026-10-17-0338-deploy-bat-dau-cuoc-goi.md).

## Favicon trong suốt — 16/10/2026 23:32 UTC+7

Web hiện dùng `parrotgo:favicon-transparent-20261016-2325`, ID `sha256:8fd4d666e0c474a2c7db7cddd3da09925c27876635c5a55c8fbfea90bc9af893`, kế thừa transition-mobile-20261016-v3. Chỉ thay ICO trong suốt và query phiên bản favicon ở ba HTML; SVG giữ nguyên. Web healthy, drain 0 trước recreate, maintenance đã gỡ; public HTTPS/hash đạt. Worker giữ accounts-admin-20261016-2223. Deploy SSH/SCP trực tiếp, không GitHub; autodeploy vẫn inactive. Release/backup `favicon-transparent-20261016-2325` dưới các thư mục `/home/nvuoc/parrotgo-` và `/home/nvuoc/parrotgo-backups/` tương ứng. Rollback riêng Web về transition-mobile-20261016-v3 sau drain, không restore DB. Xem [báo cáo](changes/2026-10-16-2332-deploy-favicon-trong-suot.md).

## Tài khoản tên/số và quản trị đã phát hành — 16/10/2026, 22:25 UTC+7

Web và agent cùng dùng `parrotgo:accounts-admin-20261016-2223`, ID `sha256:c73189b415feccb841812e1c96c571506bae4b3e6501415c91bee92f12778e5d`. Web healthy, agent đã registered worker với LiveKit, restart count cả hai bằng 0. RAG/Redis và ứng dụng khác không recreate. Đây là phát hành source hiện tại đã kiểm thử, gồm backend/JS cần cho tài khoản/quản trị và các phụ thuộc booking/voice trong checkout; không còn giới hạn bốn file HTML/CSS của đợt Garden bên dưới. Provider/secret/model được đối chiếu fingerprint 16 trường, giữ nguyên; AddressBridge vẫn on, NLU dùng legacy, không bật model_v2.

Migration booking v5 và bảng admission_accounts đã chạy sau drain về 0, dừng Web/worker và backup cả hai DB. Snapshot **trước v5** cùng cấu hình nằm ở `/home/nvuoc/parrotgo-backups/accounts-20261016-2210`; snapshot **v5 trước bản vá nghe** ở `/home/nvuoc/parrotgo-backups/accounts-20261016-2223`. Cả bốn DB mỗi đợt qua integrity_check. Khách phải đăng nhập lại; hồ sơ/lịch sử cũ không tự gộp theo tên/số. Chỉ cho bắt đầu nghe sau heartbeat worker của phòng trong 30 giây để không khởi tạo phòng giám sát trước khách.

Đã thêm TRUSTED_PROXY_NETWORKS cho đúng peer Caddy hiện tại `172.18.0.3/32`, tắt proxy-header middleware của Uvicorn và thêm motion.js vào allowlist landing của Caddy host. Caddy validate/reload đạt, maintenance đã bỏ. Nếu recreate Caddy đổi IP, phải kiểm tra/cập nhật peer này. Chỉ thay PARROTGO_IMAGE và TRUSTED_PROXY_NETWORKS trong env; các dòng khác đã đối chiếu giữ nguyên.

Release cuối `/home/nvuoc/parrotgo-accounts-release-20261016-2223` giữ manifest, source, Dockerfile, script, result/verification và XML. Image chạy 117 test offline trong container không mạng, không mount DB vận hành, 0 lỗi/skip. Public HTML/JS/CSS 10 URL trả 200 và hash khớp; Google khách 410, API quản trị unauth 401, route quản trị trên domain call 404. Metrics đọc được trên DB thật, chưa có latency sample thì trả null. Chưa nghiệm thu cuộc gọi/audio/nghe trực tiếp bằng thiết bị thật hoặc hình ảnh mobile/OAuth operator end-to-end.

Poller host đã cập nhật riêng để backup/migrate cả hai DB, nhưng **autodeploy vẫn inactive**, không bật lại khi GHCR chưa chứa release tương ứng. Không commit/push/pull Git. Không restore DB cũ đè dữ liệu phát sinh; v5 không tương thích image cũ kiểm tra schema v4. Xem [báo cáo triển khai](changes/2026-10-16-2225-trien-khai-tai-khoan-va-quan-tri-vps.md) và các JSON/XML `reports/accounts-v2-vps-final-*`.

## Giao diện Garden đã phát hành — 16/10/2026, 21:11 UTC+7

Web hiện dùng `parrotgo:garden-ui-20261016-2107`, image ID `sha256:92f5eff865a2d68208c40c59c4bec4bddf0eea62fa086347a4ee5444dae4fa5f`. Image này kế thừa chính xác `parrotgo:addressbridge-20261016-v3` (ID `8abb36ced53b...`) và chỉ thay `landing.html`, `index.html`, `css/landing.css`, `css/ui-refresh.css`. Không mang backend/JavaScript mới từ checkout local lên. Agent vẫn chạy image AddressBridge cũ; RAG/Redis không recreate. Web healthy, cả hai domain và hai CSS mới trả 200, hash khớp source; dashboard vẫn 200. Đã kiểm tra thêm tổng cộng 19 URL public/asset/health/routing từ máy local.

Thư mục release `/home/nvuoc/parrotgo-garden-ui-20261016-2107` giữ Dockerfile, manifest hash, script deploy và result.json. Backup riêng quyền hạn chế tại `/home/nvuoc/parrotgo-backups/garden-ui-20261016-2107` có `env`, `Caddyfile`, static cũ và before.json; không tải cấu hình bí mật về repo. `.env` host chỉ đổi PARROTGO_IMAGE sang image Garden để lần recreate tiếp theo vẫn giữ UI. Autodeploy tiếp tục inactive; không bật lại vì GHCR chưa chứa bản tương ứng.

Đã chặn POST tạo phiên/gọi mới, xác minh 503 và admission còn 0 trước khi recreate riêng Web; sau healthy đã khôi phục Caddy đúng nguyên bản (cmp đạt). Không đổi DB/schema/provider, không chạy migration hoặc dừng agent. Backend production vẫn ở bản AddressBridge: không suy ra các sửa booking/voice mới trong checkout local đã được phát hành chỉ từ UI Garden. Chưa nghiệm thu hình ảnh/browser, OAuth hoặc âm thanh thật. Bằng chứng và hoàn tác: [báo cáo deploy Garden](changes/2026-10-16-2111-deploy-giao-dien-garden.md).

## Trạng thái mới nhất — 16/10/2026, khoảng 02:04 UTC+7

AddressBridge đã bật `on` trên Web/worker bằng image riêng `parrotgo:addressbridge-20261016-v3` (ID bắt đầu `8abb36ced53b`). Catalog 213 mục; version `88dc207c7ba61d6a24e87b7634551d110ab9e45bab29d0733564971d813b681c`. Phiên văn bản mới trong cả hai container đã nhận mode/version; Web healthy, worker running, RAG và Redis healthy. Đã gỡ maintenance sau drain admission về 0; domain call trả 200. Chưa nghiệm thu audio/LiveKit thực tế.

**Autodeploy đang disabled/inactive.** Chỉ bật lại `parrotgo-autodeploy.timer` khi release chính thức chứa AddressBridge tương thích, tránh ghi đè image riêng. Không commit/push. Không đổi provider/schema hoặc chạy migration. Backup `.env`, Caddy và SQLite chỉ lưu trên host tại `/home/nvuoc/parrotgo-backups/addressbridge-20261016-v3/`, quyền riêng; source overlay tại `/home/nvuoc/parrotgo-addressbridge-release-20261016-v3`. Hoàn tác theo [AddressBridge](ADDRESSBRIDGE.md), không phục hồi DB cũ đè dữ liệu mới.

Container stress riêng `parrotgo-robustness-slice-v3` đã kết thúc, không mạng, không mount dữ liệu vận hành; bằng chứng tổng hợp tách khỏi backup. Những mục 14/10 bên dưới là lịch sử khi khác trạng thái này.

Cập nhật: 14/10/2026, giờ Việt Nam (UTC+7). Nguồn triển khai: kết quả terminal và ảnh do người dùng cung cấp. Lúc 21:42, agent đã SSH trực tiếp và xác nhận user `nvuoc`, host `ai20k`, thư mục `/home/nvuoc`; RAM tổng 3,8 GiB, khả dụng khoảng 2,2 GiB. Phép kiểm tra chỉ đọc này chưa xác minh trạng thái dịch vụ triển khai bên dưới. Lệnh SSH từ Windows được lưu trong [DEPLOYMENT_VPS.md](DEPLOYMENT_VPS.md). Đây là hồ sơ VPS cụ thể; các bằng chứng triển khai trước đó vẫn là lịch sử.

## Đọc ngay khi tiếp tục tác vụ VPS

### Trạng thái đã kiểm tra trực tiếp — 14/10/2026 23:56 UTC+7

Đã chuyển domain và service RAG theo [runbook](RAG_SERVICE.md), không commit/push. `c4-app-t016.parrotgo.me` gốc là landing, CTA sang `call.parrotgo.me`; domain call là trang gọi. Dashboard gốc vẫn 200, `/dashboard` trả 302 về `/`. Các domain `parrotgo.me`/`www` và ứng dụng khác được giữ. Caddy validate/reload đạt; không còn maintenance của lượt chuyển đổi này.

- Image local đang chạy: `parrotgo:rag-call-20261014`, ID `sha256:298c931387f9874bc616ba3b8219e0569d54fd78fe8faccfad0d04f176445333`. Context riêng `/home/nvuoc/parrotgo-rag-release-20261014`; source checkout VPS chưa được pull theo thay đổi local này. Compose host và `.env` đã cập nhật riêng, giữ backup.
- Web/RAG healthy, agent chạy ổn định hơn 6 phút; Redis healthy. RAG chỉ mạng backend, không publish cổng. RAM khả dụng cuối kiểm tra 1593 MiB trên tổng 3912 MiB, không swap.
- JSON nguồn 30 FAQ tại `/home/nvuoc/parrotgo/data/rag/policy_faqs.json`. Sửa bằng `sudo nano` hoặc cập nhật atomic; watcher build/warm trước đổi revision. Có thể dùng CLI trong Web container theo runbook. Đã cập nhật riêng FAQ giá từ v2 sang v3 sau xác nhận canonical_answer/approved/source trùng seed; FAQ khác giữ nguyên. Giá chung/4/7 chỗ đạt, truy vấn đầu sau reload 84 ms, không restart Web/agent.
- `CUSTOMER_ORIGIN=https://call.parrotgo.me`; người dùng xác nhận đã thêm Google origin và callback. Kiểm tra route login trả 303 với redirect_uri đúng `https://call.parrotgo.me/api/customer-auth/callback`; chưa hoàn tất đăng nhập Google thực hoặc gọi mic/STT/TTS.
- Backup trước chuyển đổi: `/home/nvuoc/parrotgo-backups/rag-call-20261014-234859`, gồm Chroma nhất quán sau dừng reader/writer, SQLite backup kiểm tra integrity, `.env`, Compose, Caddy, poller/config/state và `.gitignore`. Backup chứa secret chỉ trên host với directory 0700; không đưa nội dung vào repo. `.gitignore` host được bổ sung riêng `data/rag/`, giữ các dòng đang có.
- Poller host đã cập nhật, `customer_host=call.parrotgo.me`. **Timer autodeploy hiện inactive có chủ đích** vì image local chưa ở GHCR; không bật lại để deploy-main cũ ghi đè bản mới. Sau khi người dùng review/commit/push và GHCR promote bản chứa service RAG, kiểm tra tag rồi bật lại timer theo AUTODEPLOY_AI20K.md. Không tự commit/push ở phiên này.

Bằng chứng local: `reports/rag-service-vps-checks.json`, `reports/rag-service-vps-host.json`, `reports/rag-service-image-tests.xml`. Xem [báo cáo](changes/2026-10-14-2356-nap-nong-rag-va-chuyen-domain-call.md). Các mục bên dưới là lịch sử hoặc cấu hình cũ nếu khác trạng thái này.

Tự động test/build/GHCR và polling triển khai: xem [AUTODEPLOY_AI20K.md](AUTODEPLOY_AI20K.md). Đã có bằng chứng VPS cài service, chạy định kỳ thành công và timer `enabled`/`active` ngày 14/10/2026. Chưa xác nhận phase/digest hoặc rollout sau push mới. Cấu hình polling cố định cho host này tại `deploy/autodeploy.ai20k.json`.

Không hỏi lại thông tin đã xác nhận trong tài liệu này. Trạng thái runtime có thể thay đổi: dùng lệnh chỉ đọc bên dưới để xác minh khi cần, không coi ảnh lịch sử là trạng thái live. Chỉ hỏi thông tin thật sự còn thiếu và cần cho bước tiếp theo. Không yêu cầu người dùng gửi `.env`, secret, transcript hay database.

Người dùng cần chỉ dẫn từng thao tác cụ thể: ghi rõ lệnh chạy trong terminal Ubuntu hay nội dung dán vào Nano. Không đưa đường dẫn file đứng riêng như thể đó là lệnh. Với Caddy, phải chỉ đường dẫn host, vị trí chèn, cách lưu, validate, reload và kết quả mong đợi. Chỉ validate không áp dụng cấu hình.

## Thông tin đã xác nhận

| Mục | Giá trị |
|---|---|
| Tài khoản / hostname terminal | `nvuoc@ai20k` |
| Thư mục triển khai / Git checkout | `/home/nvuoc/parrotgo` |
| Repo GitHub | `https://github.com/nvuoc/parrotgo` |
| Nhánh VPS | `main`; pull đã thành công sau xử lý conflict |
| Commit được thấy trong ảnh | `db86212` (không dùng làm bảo đảm phiên bản hiện tại) |
| Compose cũ quản lý Web | `/home/nvuoc/parrotgo/compose.parrotgo.yml` |
| Compose production mới | `/home/nvuoc/parrotgo/docker-compose.production.yml` |
| Mount dữ liệu | `/home/nvuoc/parrotgo/data` → `/app/data`, bind mount RW |
| Booking DB cũ | Settings in `data/parrotgo.db`; host có `data/parrotgo.db` |
| Admission DB | Host có `/home/nvuoc/parrotgo/data/admission.sqlite3` |
| Chroma | Host có `/home/nvuoc/parrotgo/data/chroma_data` |
| Snapshot POI | Host có `/home/nvuoc/parrotgo/data/snapshot_places.json` |
| Caddy container | `parrotgo-caddy-1`, image lúc kiểm kê `caddy:alpine` |
| Caddyfile host | `/opt/parrotgo/Caddyfile` |
| Caddyfile container | `/etc/caddy/Caddyfile` |
| Network Caddy | `parrotgo_default` |
| Caddy certificate volume | `parrotgo_caddy_data` → `/data` |
| Caddy config volume | `parrotgo_caddy_config` → `/config` |
| Cổng public Caddy | TCP 80/443; ảnh cũng hiển thị IPv6 bindings |
| Web cũ | `parrotgo-web`, image `ghcr.io/nvuoc/parrotgo:main`; port host `127.0.0.1:8001` → container 8000 |
| Worker cũ | `parrotgo-voice-agent`, cùng image `:main` |
| Ứng dụng khác phải giữ | `parrotgo-app-1`, image lúc kiểm kê `ghcr.io/nvuoc/ai20k-test:latest` |
| Domain website khác | `parrotgo.me`, `www.parrotgo.me` → `app:8000` trong Caddyfile |
| Domain khách | `call.parrotgo.me` (đã chuyển 23:49 ngày 14/10) |
| Domain landing | `c4-app-t016.parrotgo.me` |
| Domain dashboard | `dashboard.parrotgo.me` |

File DB trong ảnh thuộc root và group docker; không tự đổi quyền toàn bộ data. Container có thể tạo file root-owned. Xác minh quyền cụ thể nếu gặp lỗi.

## Trạng thái cuối phiên — điểm tiếp tục

### Timer đã bật và lỗi status do khóa — 14/10/2026

Ảnh log có nhiều lượt `parrotgo-autodeploy.service: Deactivated successfully` và `Finished`; timer kiểm tra release định kỳ. Ảnh mới xác nhận `systemctl is-enabled` → `enabled`, `systemctl is-active` → `active`. Lệnh status bản host cũ báo `Autodeploy failed: [Errno 11] Resource temporarily unavailable` vì cũng lấy exclusive nonblocking lock như tick; service đang giữ lock có thể làm status lỗi. Không diễn giải dòng này thành deploy blocked hoặc migration lỗi khi chưa đọc state.

Lệnh đọc không cạnh tranh khóa để tiếp tục: `sudo cat /var/lib/parrotgo-autodeploy/state.json`. Chưa nhận nội dung file nên chưa khẳng định phase ready/digest. Repo đã sửa status thành đọc atomic snapshot; script host cần cập nhật riêng sau khi service idle, vì polling image không thay bản script tại /opt. Không stop service đang migration, không chạy installer trùng để chữa lỗi status.

### Chẩn đoán token sau khởi động — 14/10/2026

Người dùng xác nhận request public `POST /api/livekit/token` trả HTTP/2 503, `content-type: text/plain`, `server: Caddy`, body `Bao tri, vui long thu lai sau.`. **Nguyên nhân đã xác nhận: rule maintenance thủ công của Caddy còn bật**, không phải bằng chứng LiveKit credentials sai. Request bị chặn trước backend. Chưa có bằng chứng rule đã được bỏ/reload thành công hoặc cuộc gọi sau sửa đã kết nối.

Sau khi xác nhận Web/Redis healthy, RAG init Exited (0), agent chạy và proxy là `parrotgo-backend:8000`, mở `sudo nano /opt/parrotgo/Caddyfile`, xóa block `@parrotgo_maintenance { ... }` và dòng `respond @parrotgo_maintenance ...`. Giữ proxy/rule private/domain khác. Validate rồi reload bằng các lệnh trong tài liệu. Curl unauthenticated với JSON `{}` sau sửa dự kiến 401 yêu cầu Google; không gửi cookie/token. 401 trong phép kiểm tra này là bình thường, không phải cuộc gọi khách được cấp token. Sau đó thử gọi khi đã đăng nhập/hoàn tất hồ sơ. Nếu vẫn 503 với body khác, chẩn đoán nguồn lỗi mới; không xóa rule autodeploy khi trạng thái deploy đang blocked/migrating.

Giao diện tài khoản và thông báo lỗi HTTP đã được sửa trong repo để nút Google/lưu/đăng xuất rõ ràng, cache version mới và lỗi 503 hiện inline. Chưa có bằng chứng image chứa bản sửa đã được triển khai.

Đã thấy `OK: verify-backup` và lệnh `up -d` production thành công:

- Network `parrotgo-production_backend` được tạo.
- Volume `parrotgo-production_redis-data` được tạo.
- `parrotgo-production-redis-1`: Healthy.
- `parrotgo-production-parrotgo-rag-init-1`: Exited; ảnh chưa hiển thị exit code.
- `parrotgo-production-parrotgo-web-1`: Started; chưa có bằng chứng health sau startup.
- `parrotgo-production-parrotgo-agent-1`: Started; chưa có bằng chứng hoạt động thoại.

Migration được hướng dẫn và sau đó có backup verify thành công; chưa có ảnh in schema version. Không chạy lại migration chỉ vì chưa thấy ảnh; kiểm tra khi cần. Tên/timestamp backup cụ thể chưa được cung cấp. Việc dừng container cũ chưa có ảnh độc lập xác nhận; kiểm tra chúng trước khi để hai backend dùng chung DB.

Ảnh Caddyfile cuối cùng vẫn có domain khách proxy tới `parrotgo-web:8000` và rule maintenance. Đã hướng dẫn thay bằng cấu hình mục dưới, nhưng chưa thấy bằng chứng người dùng lưu/reload bản mới. **Việc còn lại: kiểm tra service/network, cập nhật Caddy tới backend mới, kiểm tra DNS/OAuth và đăng nhập, rồi bỏ maintenance và thử cuộc gọi thật.**

## Cấu hình production cho VPS này

Đây là bảng tham chiếu, không phải `.env` hoàn chỉnh. Giữ cấu hình provider hiện có. Không copy chuỗi `CHUA_GHI_NHAN` vào runtime.

```dotenv
COMPOSE_PROJECT_NAME=parrotgo-production
PARROTGO_IMAGE=CHUA_GHI_NHAN_DIGEST_DA_TRIEN_KHAI
PARROTGO_DATA_DIR=/home/nvuoc/parrotgo/data
PARROTGO_BACKUP_DIR=/home/nvuoc/parrotgo-backups
CADDY_NETWORK=parrotgo_default
APP_ENV=production
DEBUG=false
DASHBOARD_ENABLED=true
DASHBOARD_MODE=live
CUSTOMER_AUTH_ENABLED=true
CUSTOMER_ACCOUNT_LIMIT=100
CUSTOMER_ORIGIN=https://call.parrotgo.me
DASHBOARD_ORIGIN=https://dashboard.parrotgo.me
DASHBOARD_ALLOWED_EMAILS=CHUA_GHI_NHAN_4_EMAIL_THAT
GOOGLE_CLIENT_ID=GIA_TRI_CHI_LUU_TREN_VPS
GOOGLE_CLIENT_SECRET=GIA_TRI_CHI_LUU_TREN_VPS
PERSISTENT_DB_PATH=/app/data/parrotgo.db
ADMISSION_DB_PATH=/app/data/admission.sqlite3
CHROMA_DATA_DIR=/app/data/chroma_data
HOLD_MUSIC_PATH=/app/assets/audio/hold.wav
MAX_CONCURRENT_USERS=4
REDIS_URL=redis://redis:6379/0
```

Backup directory trên là lựa chọn đã hướng dẫn, chưa có inventory độc lập; kiểm tra biến này tại VPS nếu cần. Compose đặt đường dẫn DB/admission/Chroma trong `environment`, ghi đè `.env`; thay đường dẫn phải đồng bộ Web, worker, RAG init và maintenance. Web giữ một Uvicorn worker. Redis không mở public. Web mới truy cập từ Caddy bằng alias `parrotgo-backend` trên `parrotgo_default`.

Provider cần giữ từ `.env` VPS: LiveKit Cloud URL/key/secret, Azure Speech key/region/endpoint, LLM mode/key/model, Vietmap mode/key, RAG/embedding. Giá trị thật chưa được cung cấp trong chat. Không suy đoán provider/model hoặc chuyển sang mock để che lỗi live.

OAuth callback dự kiến, phải khớp cấu hình Google:

```text
https://call.parrotgo.me/api/customer-auth/callback
https://dashboard.parrotgo.me/api/auth/callback
```

Origins là hai domain HTTPS tương ứng. Dashboard yêu cầu đúng 4 email Google khác nhau. DNS dashboard, OAuth và email thực chưa có bằng chứng nghiệm thu; không yêu cầu secret để xác minh.

## Lệnh kiểm tra để tiếp tục ngay

Chạy trong terminal Ubuntu, không sửa runtime:

```sh
cd /home/nvuoc/parrotgo
docker compose -f docker-compose.production.yml ps -a
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker exec parrotgo-caddy-1 wget -qO- http://parrotgo-backend:8000/api/health
```

RAG init cần `Exited (0)`, Redis/Web healthy, agent không restarting. Nếu wget chưa có hoặc lỗi, phân biệt lỗi công cụ, DNS/network và backend health; không suy ra tất cả đều lỗi ứng dụng.

Lấy log giới hạn khi cần; không đưa transcript/secret vào hồ sơ:

```sh
docker compose -f docker-compose.production.yml logs --tail=80 parrotgo-rag-init parrotgo-web parrotgo-agent
```

Xác định image thực tế đang chạy, không lấy `:main` mới pull làm bằng chứng phiên bản container:

```sh
docker inspect --format 'reference={{.Config.Image}} image_id={{.Image}}' parrotgo-production-parrotgo-web-1 parrotgo-production-parrotgo-agent-1
```

## Caddyfile đích trong lúc bảo trì

Trước khi sửa, sao lưu và mở **file host** bằng các lệnh terminal:

```sh
sudo cp -p /opt/parrotgo/Caddyfile /opt/parrotgo/Caddyfile.backup-$(date +%Y%m%d-%H%M%S)
sudo nano /opt/parrotgo/Caddyfile
```

Nội dung sau dán **trong Nano**, không chạy trong Bash. Đây là ba block đã biết của VPS. Nếu file thực tế có thêm domain/config, giữ chúng. Không tạo block trùng domain.

```caddyfile
parrotgo.me, www.parrotgo.me {
    reverse_proxy app:8000
}

c4-app-t016.parrotgo.me {
    @parrotgo_maintenance {
        method POST
        path /api/livekit/token /api/sessions /api/customer/answer
    }
    respond @parrotgo_maintenance "Bao tri, vui long thu lai sau." 503

    @private path /dashboard* /api/dashboard* /api/auth* /testing* /api/testing* /docs* /redoc* /openapi.json /api/latency
    respond @private 404

    reverse_proxy parrotgo-backend:8000 {
        flush_interval -1
    }
}

dashboard.parrotgo.me {
    @demo path /api/auth/demo* /api/dashboard/demo* /dashboard-demo*
    respond @demo 404
    @allowed path /api/dashboard/* /api/auth/* /static/*
    handle @allowed {
        reverse_proxy parrotgo-backend:8000 {
            flush_interval -1
        }
    }
    handle / {
        rewrite * /dashboard
        reverse_proxy parrotgo-backend:8000 {
            flush_interval -1
        }
    }
    handle /dashboard {
        redir * / 302
    }
    handle {
        respond 404
    }
}
```

Lưu `Ctrl+O`, Enter; thoát `Ctrl+X`. Sau đó chạy terminal:

```sh
docker exec parrotgo-caddy-1 caddy validate --config /etc/caddy/Caddyfile
```

Chỉ khi validate thành công mới chạy:

```sh
docker exec parrotgo-caddy-1 caddy reload --config /etc/caddy/Caddyfile
curl -s -o /dev/null -w '%{http_code}\n' -X POST https://c4-app-t016.parrotgo.me/api/livekit/token
```

Trong maintenance, curl phải trả 503. Trước đó đã gặp 422 do request tới backend khi chưa áp dụng rule; 422 không phải xác nhận bảo trì. Cảnh báo file chưa format không đồng nghĩa cấu hình invalid. Nếu reload không thấy nội dung vừa sửa, so sánh file host và mount container trước khi recreate Caddy.

## Mở lại dịch vụ và nghiệm thu

Kiểm tra HTTPS hai domain; đăng nhập Google khách, hoàn tất hồ sơ; đăng nhập operator tại domain gốc và kiểm tra email ngoài allowlist bị chặn. Lúc 22:44 ngày 14/10/2026 đã áp dụng Caddy host: `/` rewrite nội bộ tới dashboard, `/dashboard` trả 302 về `/`. Validate/reload đạt; HTTPS domain gốc trả 200 với HTML 9737 byte. Backup: `/opt/parrotgo/Caddyfile.backup-dashboard-root-20261014-224405`. Chưa nghiệm thu đăng nhập Google thực trong lượt cập nhật này.

Khi backend, OAuth và dashboard sẵn sàng, mở Nano và xóa đúng block `@parrotgo_maintenance { ... }` cùng dòng `respond @parrotgo_maintenance ...`. Giữ rule private, proxy và domain khác. Validate rồi reload như trên.

Thử gõ chữ, mic/STT/TTS, operator tiếp quản, nhạc chờ, callback, booking sau commit, lịch sử và ZIP trên desktop/điện thoại. `/api/dashboard/readiness` yêu cầu cookie operator. Health HTTP không chứng minh thoại hoạt động.

Nhạc chờ hiện hỗ trợ mono/stereo PCM16; file local đã kiểm tra stereo 44100 Hz. Image VPS cần chứa đúng bản này. Không cần downmix chỉ vì stereo; các định dạng ngoài PCM16 vẫn bị từ chối.

## Backup, migration và cập nhật lần sau

Không chạy lại đoạn migration trong lần tiếp tục hiện tại nếu chưa có lý do. Quy trình lần nâng cấp có migration: pull/check trước, maintenance, chờ phiên kết thúc, dừng mọi writer, backup/migrate, verify backup, start mới, Caddy, nghiệm thu. Không chạy Web/worker cũ và mới cùng ghi DB.

Lệnh dừng đúng container cũ khi cần:

```sh
docker stop parrotgo-web parrotgo-voice-agent
```

Không dừng Caddy hoặc `parrotgo-app-1`; không dùng `down -v`. Không tự tạo DB trống khi không tìm thấy DB cũ.

Tham chiếu migration (DB đã được xác nhận):

```sh
cd /home/nvuoc/parrotgo
BACKUP_STAMP=$(TZ=Asia/Ho_Chi_Minh date +%Y%m%d-%H%M%S)
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.dashboard --db /app/data/parrotgo.db \
  --backup "/backups/before-dashboard-v3-${BACKUP_STAMP}.sqlite3" --import-history
docker compose -f docker-compose.production.yml run --rm --no-deps maintenance \
  -m src.cli.production verify-backup --path "/backups/before-dashboard-v3-${BACKUP_STAMP}.sqlite3"
```

Migration backup phải có tên mới và timestamp giữ trong cùng shell. Backup SQLite bằng API, không `cp` DB đang có writer. Rollback image legacy không mặc nhiên tương thích schema v3/tài khoản Google; thử trên bản sao, giữ DB mới và không mở lại gọi ẩn danh.

Backup hằng ngày có thể chạy:

```sh
PARROTGO_DEPLOY_DIR=/home/nvuoc/parrotgo /bin/sh /home/nvuoc/parrotgo/deploy/backup.sh
```

Cron dự kiến (chưa xác nhận đã cài), theo timezone VPS:

```cron
0 2 * * * PARROTGO_DEPLOY_DIR=/home/nvuoc/parrotgo /bin/sh /home/nvuoc/parrotgo/deploy/backup.sh >>/home/nvuoc/parrotgo-backups/backup.log 2>&1
```

Giữ 7 bản ngày/4 bản tuần; backup migration không thuộc rotation. Redis/Chroma/config/secret cần backup riêng; chưa có bằng chứng backup ngoài VPS hoặc thử restore.

## Git và phát hành — những vướng mắc đã xử lý

Nhánh phát triển đã push là `feature/voice-latency-optimization`, sau đó người dùng cập nhật `main`. Push nhánh feature không tự build theo workflow hiện tại; push main/master, tag `v*.*.*` hoặc workflow thủ công mới build. Hai workflow cùng commit là `Change reports` và build Docker, không phải build Docker hai lần.

VPS từng chỉ sửa `.gitignore` thêm `compose.parrotgo.yml`. Pull bị chặn; stash riêng file rồi pull thành công; stash apply conflict. Đã hướng dẫn lấy `.gitignore` từ HEAD, thêm lại dòng ignore, `git add` rồi `git restore --staged` để kết thúc conflict mà không commit. Trạng thái sạch sau xử lý chưa có ảnh xác nhận; stash có thể còn. Không reset hard hoặc xóa stash vô cớ.

Lần cập nhật tiếp theo, kiểm tra `git status --short` trước pull; bảo toàn Compose riêng và `.env`. Deploy dùng image ghim SHA/digest; push/pull Git không thay container đang chạy. Không đưa cấu hình có secret vào Git hoặc image.

## Thông tin chưa ghi nhận — chỉ xác minh khi cần

- Public IP, phiên bản Ubuntu, cấu hình CPU/RAM/đĩa và Azure NSG chưa có inventory trong phiên này; tài liệu tổng quát mô tả VPS mục tiêu Azure 2 core/4 GB/64 GB, chưa coi là thông số thực đo.
- Digest production mới và digest image cũ, tên backup migration, schema/readiness sau startup.
- DNS dashboard, Google OAuth thực, danh sách 4 operator, provider/model thực và kết quả nghe LiveKit.
- Bản Caddyfile cuối đã lưu/reload, maintenance còn bật hay đã bỏ, trạng thái các container cũ.
- Cron, backup ngoài VPS, restore drill, sức tải live.

Ưu tiên dùng dữ liệu đã xác nhận và kiểm tra trạng thái bằng lệnh cụ thể. Không hỏi lại toàn bộ quá trình triển khai để giải quyết một lỗi nhỏ.

## Cập nhật chuyển cảnh landing/call — 16/10/2026 22:45 UTC+7

Web hiện dùng `parrotgo:transition-ui-20261016-2245`, ID `sha256:14adfe74380687fa0715e11fe98731c7211d2fd3f053b89c9699b6174e24b6de`; kế thừa backend accounts-admin-20261016-2223. Worker giữ accounts-admin-20261016-2223, không restart. Chỉ thêm hai asset page-transition CSS/JS và hai dòng tích hợp trong mỗi HTML. Caddy host thêm allowlist hai asset landing, validate/reload đạt; maintenance đã gỡ sau drain 0/health. Env chỉ đổi PARROTGO_IMAGE, không migration hoặc thay provider. Backup `/home/nvuoc/parrotgo-backups/transition-ui-20261016-2245`; release `/home/nvuoc/parrotgo-transition-ui-20261016-2245`. Timer inactive. Hai trang và asset HTTPS hash khớp, dashboard 200, route riêng tư giữ 404. Chưa nghiệm thu hoạt ảnh/micro bằng browser. Rollback riêng Web về accounts-admin-20261016-2223 sau maintenance/drain, không restore DB. Xem [báo cáo deploy](changes/2026-10-16-2245-deploy-chuyen-canh-logo.md).

## Bổ sung chuyển cảnh hai chiều — 16/10/2026

Web hiện chạy parrotgo:transition-both-20261016-2300 (sha256:791acd4c5ed39e0eaee1e87bbf48a0942899d1d7ca291a02851bd3b23add97c7). Logo/tìm hiểu/hướng dẫn từ call về landing cũng chạy chuyển cảnh; query pg-transition=arrive giữ hash hướng dẫn, JS version v2. Worker giữ accounts-admin-20261016-2223. Không đổi cấu hình Caddy cuối, DB/provider hoặc JS nghiệp vụ. Maintenance đã gỡ sau drain 0 và Web healthy; HTTPS/hash hai domain đạt. Release/backup tương ứng transition-both-20261016-2300. Rollback riêng Web về transition-ui-20261016-2245 sau drain, không restore DB. Xem [báo cáo](changes/2026-10-16-2256-chuyen-canh-hai-chieu.md).

## Bỏ đường kẻ thừa landing — 16/10/2026

Web hiện dùng parrotgo:single-divider-20261016-2305, ID sha256:d1b2efa7297f89e1fd58f4f7f4ffa6b620288b3928bc57bfe259de3ccaa00ee4. Chỉ thay landing CSS (border-top:0 ở steps liền kề benefit-strip) và version CSS trong landing HTML. Chuyển cảnh/JS nghiệp vụ giữ nguyên; worker giữ accounts-admin-20261016-2223. Drain 0, Web healthy, HTTPS/hash đạt, maintenance đã gỡ. Backup/release single-divider-20261016-2305; rollback riêng Web về transition-both-20261016-2300 sau drain, không restore DB. Xem [báo cáo](changes/2026-10-16-2304-bo-gach-thua-landing.md).

## Sửa chuyển cảnh mobile — 16/10/2026

Web hiện chạy parrotgo:transition-mobile-20261016-v3, ID sha256:37d843100641158179acb0dfa3022d8bc1d360ee8e97b18d8babd854e85a7e1d. Overlay root, xe absolute/transform thay fixed trong grid; tọa độ theo lớp overlay, không innerWidth/client rect xe đang animate. Asset CSS/JS v3. Drain 0, Web healthy, HTTPS/hash đạt, maintenance đã gỡ; worker giữ nguyên accounts-admin-20261016-2223. Backup/release transition-mobile-20261016-v3. Rollback riêng Web về single-divider-20261016-2305 sau drain, không restore DB. Chưa nghiệm thu trên mobile thật. Xem [báo cáo](changes/2026-10-16-2309-sua-chuyen-canh-mobile.md).
