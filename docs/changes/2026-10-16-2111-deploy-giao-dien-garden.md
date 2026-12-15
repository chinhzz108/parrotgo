# Phát hành giao diện Garden lên landing và call

Thời điểm: 16/10/2026 21:11, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy giao diện vừa triển khai lên c4-app-t016.parrotgo.me và call.parrotgo.me. Phạm vi chỉ giao diện; bảo toàn backend/provider/data và thay đổi local chưa commit. Không commit/push hoặc bật lại autodeploy.

## Hành vi trước và sau

Trước: VPS chạy image `parrotgo:addressbridge-20261016-v3`, Web healthy, agent/RAG/Redis ổn định, autodeploy inactive; hai domain chưa phục vụ Garden. Sau: Web dùng image `parrotgo:garden-ui-20261016-2107`, landing và call cùng CSS Garden được phục vụ công khai, hash bốn file khớp source local. Dashboard và các giới hạn route riêng tư vẫn hoạt động. Caddy đã được khôi phục nguyên bản sau maintenance.

Image Garden ID: `sha256:92f5eff865a2d68208c40c59c4bec4bddf0eea62fa086347a4ee5444dae4fa5f`. Base ID: `sha256:8abb36ced53b92c88febfeb28cfb928e2343b70a4c3ab35a8fb2b9b634ed724e`. Agent vẫn giữ base cũ, không restart; RAG/Redis và ứng dụng khác không thay đổi.

## File/module đã thay đổi

- VPS: image kế thừa base đang chạy, chỉ COPY `src/web/static/landing.html`, `index.html`, `css/landing.css`, `css/ui-refresh.css` đã hoàn thành trong tác vụ trước.
- VPS `/home/nvuoc/parrotgo/.env`: chỉ thay PARROTGO_IMAGE để giữ giao diện sau recreate; cấu hình khác giữ nguyên. Caddy có maintenance tạm và đã phục hồi đúng bytes ban đầu.
- Release trên host: `/home/nvuoc/parrotgo-garden-ui-20261016-2107` giữ Dockerfile, manifest.json, bốn file source, deploy_ui.py và result.json. File tạm chuẩn bị local nằm dưới `.tmp/garden-deploy/`, không thêm vào source ứng dụng.
- `docs/VPS_AI20K_HANDOVER.md`: bổ sung trạng thái image, backup và phạm vi frontend thực sự đã phát hành.
- `reports/garden-ui-deploy-result.json`, `reports/garden-ui-deploy-public.json`: bằng chứng image/health/hash và HTTP public, không chứa dữ liệu khách hoặc secret.

## Quyết định kỹ thuật và lý do

Không phát hành toàn checkout: production đang dùng image riêng và JavaScript app.js khác bản local; customer_account.js/dashboard_customer.js khớp nội dung sau chuẩn hóa CRLF. Production app.js chưa có saveBookingResult. Giữ JavaScript/backend production để không vô tình phát hành các thay đổi nghiệp vụ/voice ngoài yêu cầu. Các ID DOM cũ tiếp tục tồn tại trong HTML Garden; không coi khung kết quả mới là bằng chứng backend production đã nhận tính năng chốt booking mới.

Trước khi tạo image, xác minh base tag và running image trùng ID; docker diff không có thay đổi dưới /app/src. Đóng gói chỉ bốn file HTML/CSS với SHA256, build trên VPS `--network=none`, không gửi .env/data. Backup cấu hình và static cũ trong directory riêng quyền 0700, file env 0600, không sao chép secret về máy local.

Tạm chặn POST /api/livekit/token, /api/sessions, /api/customer/answer tại call bằng Caddy; validate/reload và kiểm tra 503. Đọc admission SQLite bằng mode=ro: **0 lease đang hoạt động**, rồi recreate riêng `parrotgo-web` bằng Compose `up -d --no-deps`. Không migration nên không dừng writer agent hay restore DB. Đợi Docker health và truy cập health từ Caddy trước khi mở lại. Script có đường hoàn tác về image/env cũ nếu lỗi và giữ không cắt phiên khi drain hết hạn. Đợt này không cần hoàn tác.

## Kiểm thử

- SSH theo khóa/host đã ghi trong DEPLOYMENT_VPS, dùng StrictHostKeyChecking=yes. Lần đầu alias ai20k không phân giải DNS; chuyển đúng IP trong runbook. Sandbox không đọc được khóa, sau escalation đã truy cập thành công; không tắt kiểm tra host key.
- Preflight: Compose config --quiet đạt; Web healthy; autodeploy timer/service không active; base tag khớp running image; manifest bốn file khớp.
- Build image Garden thành công; maintenance HTTP **503**, admission **0** trước khi thay Web. Docker health sau recreate **healthy**, Caddy truy cập được backend /api/health.
- SHA256 JavaScript trước/sau trùng nguyên trạng, bốn file static trong container trùng manifest.
- Hai HTML và hai CSS qua HTTPS public: **4/4 HTTP 200**, SHA256 khớp source local; dashboard **200**. Bằng chứng [deploy result](../../reports/garden-ui-deploy-result.json).
- `.venv\Scripts\python.exe .tmp/garden-deploy/verify_public.py`: **19 kiểm tra đạt**, gồm hai trang, các ảnh/CSS/JS nội bộ được tham chiếu, health production/auth enabled, dashboard, call /dashboard trả 404 và landing /api/health trả 404. Bằng chứng [public checks](../../reports/garden-ui-deploy-public.json).
- Kiểm tra cuối: Web healthy; agent uptime 19 giờ, RAG/Redis healthy; Caddy và ứng dụng khác vẫn chạy; timer inactive. `cmp` file Caddy đang dùng với backup trả thành công.
- Kiểm thử frontend local trước phát hành: 27 Python tests đạt, cả 6 bộ JavaScript đạt; xem [báo cáo triển khai giao diện](2026-10-16-2052-thiet-ke-lai-landing-va-call.md). Không chạy lại suite không đổi source trong tác vụ deployment này.

Chưa kiểm tra hình ảnh bằng browser (môi trường browser không khả dụng ở tác vụ giao diện), Lighthouse, zoom/mobile keyboard, OAuth thực, STT/TTS hoặc đặt xe thật. HTTP/health/hash không chứng minh trải nghiệm âm thanh hay bố cục trên thiết bị thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, seed, provider, JS, admission policy hoặc dữ liệu khách. Không đọc transcript hoặc tải DB. Không bật autodeploy, không GHCR/push Git. `.env` chỉ đổi tham chiếu image; image mới dùng base backend cũ nên các service khác được recreate trong tương lai vẫn cùng backend với image AddressBridge. Không coi thay đổi UI là đã phát hành các sửa booking/voice local khác.

Backup tại `/home/nvuoc/parrotgo-backups/garden-ui-20261016-2107`; báo cáo không chứa nội dung env. Caddy giữ nguyên allowlist/domain sau hoàn tất. HTML/CSS dùng version `20261016_garden_v1`. Nội dung và bốn file ứng dụng local không bị sửa thêm trong tác vụ deploy; giữ tất cả file chưa theo dõi có sẵn.

## Hạn chế còn lại và cách hoàn tác

Cần nghiệm thu hình ảnh, quyền micro và cuộc gọi thực. Production backend chưa chứa những thay đổi local ngoài giao diện; khung kết quả booking chỉ hoạt động khi controller/backend tương ứng được phát hành trong tác vụ riêng. Timer tiếp tục inactive để tránh GHCR cũ ghi đè image riêng.

Hoàn tác UI có kiểm soát: chặn tạo phiên mới qua maintenance và validate/reload; chờ admission về 0; khôi phục riêng dòng PARROTGO_IMAGE về `parrotgo:addressbridge-20261016-v3` từ thông tin before.json, bảo toàn thay đổi env độc lập; chạy Compose `up -d --no-deps parrotgo-web`; đợi healthy rồi gỡ maintenance bằng khôi phục Caddy có đối chiếu thay đổi độc lập. Không chạy down -v, restore DB, rollback schema hay dừng các service khác. Không chép đè toàn env/Caddy nếu chúng đã được sửa độc lập sau lần phát hành này. Giữ image, backup và bằng chứng lịch sử.
