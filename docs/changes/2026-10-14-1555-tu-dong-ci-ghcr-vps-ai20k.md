# Tự động CI, GHCR và triển khai VPS ai20k

Thời điểm: 2026-10-14 15:55, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng muốn push main là tự test, đóng gói GitHub Packages rồi VPS tự pull/deploy, không SSH cho từng release. Triển khai code/workflow và hướng dẫn bootstrap một lần dựa trên hồ sơ ai20k; không có kết nối để thực hiện cài đặt VPS thật.

## Hành vi trước và sau

Trước workflow build trực tiếp, nâng cấp cần lệnh thủ công. Nay tests là dependency của build/publish; kiểm tra Python offline, JavaScript, change reports. Sau build và kiểm tra hold.wav trong image, chỉ commit vẫn là HEAD main mới quảng bá deploy-main. PR chỉ test, master/tag/manual vẫn build theo trigger cũ nhưng không quảng bá nếu không phải main.

VPS poller dùng digest bất biến, lock chống trùng, preflight, maintenance Caddy và kiểm chứng public 503. Drain admission tối đa 900 giây; hết hạn hoãn, không cắt cuộc gọi. Khi admission trống, dừng writer, backup/migrate/import history, verify, up services, kiểm tra Web health/agent stability/network Caddy rồi persist digest và mở lại. Lỗi sau maintenance hoặc process bị ngắt chặn retry; không tự rollback DB.

## File/module đã thay đổi

- .github/workflows/docker-publish.yml: test gate, evidence artifact, serialized release, promote deploy-main sau kiểm tra.
- deploy/autodeploy.py: orchestrator Python standard library chạy trên host Linux.
- deploy/autodeploy.ai20k.json: đường dẫn/domain/container/tag theo VPS đã kiểm kê.
- deploy/install-autodeploy.sh, parrotgo-autodeploy.service, parrotgo-autodeploy.timer: cài host copy tin cậy, service root và timer mỗi phút.
- tests/test_autodeploy.py: test luồng thành công và lỗi bằng Docker/network giả lập.
- docs/AUTODEPLOY_AI20K.md, ARCHITECTURE.md, REPO_GUIDE.md, VPS_AI20K_HANDOVER.md: thiết lập, điểm tiếp tục, giới hạn và phục hồi.

## Quyết định kỹ thuật và lý do

Polling GHCR loại bỏ SSH key GitHub và webhook public. deploy-main tách image đã qua test/build/audio khỏi main/latest. Workflow concurrency không cancel đang chạy và kiểm tra HEAD tránh quảng bá release cũ khi có commit mới. Systemd copy script đã review ra /opt, không tự thực thi script tùy ý từ checkout/image mới. Host giữ Compose/Caddy/provider/secret, chỉ cập nhật code qua image; thay đổi hạ tầng cần bootstrap/review riêng.

Maintenance được ghi vào Caddyfile thật để tồn tại sau restart, giữ inode mount và site khác. Admission đọc read-only từ schema đã xác minh, không thêm bộ đếm. Backup SQLite dùng CLI hiện có. Snapshot Caddy và state riêng quyền 700/600; journal chỉ in phase/lỗi tóm tắt, không dump Compose env/provider output. Health agent hiện chỉ xác nhận process ổn định; không tuyên bố đã thử thoại LiveKit.

## Kiểm thử

Đặt trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/autodeploy/bookings.sqlite3, ADMISSION_DB_PATH=.tmp/autodeploy/admission.sqlite3. Python .venv, basetemp riêng, no cacheprovider, provider/network/Docker trong tests mới giả lập.

Lệnh toàn suite: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/autodeploy/full --junitxml=reports/autodeploy-full.xml`: **350 đạt, 0 lỗi, 2 cảnh báo dependency**, 47,79 giây. Sau đó chỉ thêm hai test, không đổi implementation; targeted cuối `.venv/Scripts/python.exe -m pytest tests/test_autodeploy.py -q -p no:cacheprovider --basetemp=.tmp/autodeploy/final-targeted --junitxml=reports/autodeploy-final-targeted.xml`: **11 đạt, 0 lỗi**, 0,26 giây. Không mô tả full suite đã chạy với hai test bổ sung.

Sau bổ sung guard Caddy bind mount cũ và test tương ứng, full cuối: `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/autodeploy/final-full --junitxml=reports/autodeploy-final-full.xml`: **353 đạt, 0 lỗi, 2 cảnh báo dependency**, 46,71 giây.

Sau chỉnh inspect chỉ đọc Docker State, targeted cuối: `.venv/Scripts/python.exe -m pytest tests/test_autodeploy.py -q -p no:cacheprovider --basetemp=.tmp/autodeploy/final-state-inspect --junitxml=reports/autodeploy-final-state-inspect.xml`: **12 đạt, 0 lỗi**, 0,25 giây.

`node tests/test_dashboard_events.cjs`: 7 kiểm tra đạt; node --check bốn file app/dashboard/dashboard_customer/customer_account đạt. Parse workflow bằng yaml.BaseLoader và assert dependency tests, main-only promotion/audio và concurrency đạt; Python syntax compile đạt; Git Bash `bash -n deploy/install-autodeploy.sh` đạt. Chưa dùng actionlint hay chạy workflow Ubuntu thật. Kiểm tra validate_report, liên kết local và git diff --check đạt: báo cáo hợp lệ và 0 liên kết local thiếu.

Không baseline trước sửa vì tác vụ mở rộng workflow/deployment và repo có tài liệu chưa commit từ tác vụ trước. Không SSH, gọi provider thật, publish GHCR, cài timer hoặc thay runtime production; test không chứng minh LiveKit đăng ký/STT/TTS, Caddy/systemd/Docker runtime hoặc sức tải VPS. Bootstrap CI có thể tải dependency/model embedding; không gọi provider ứng dụng live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay HTTP API, schema, seed, provider hoặc cấu hình Compose hiện hành. Migration tường minh được orchestrator gọi sau dừng writer, không đưa vào app startup. PR thêm test workflow, publish cũ nay yêu cầu test đạt. Thiếu audio vẫn có thể build review nhưng không promote auto release. Cần cài root service một lần và GHCR read credentials trên VPS nếu package private. Không yêu cầu secret ứng dụng trong GitHub.

## Hạn chế còn lại và cách hoàn tác

Cài đặt VPS và CI live chưa thực hiện. Production thủ công phải hoàn tất trước bật poller. Không tự đổi infrastructure/config/secret hay orchestration script; không tự chữa mọi sự cố hoặc gửi cảnh báo bên ngoài. Agent readiness chưa chứng minh LiveKit connected. Admin không sửa Caddy đồng thời với deploy; backup autodeploy giữ lại nên cần quản lý dung lượng/offsite backup.

Để tắt: disable timer, chờ service hiện hành kết thúc; không hủy migration. Giữ DB/backup và snapshot Caddy, phục hồi bằng image tương thích sau kiểm tra, không restore tự động hoặc bật gọi ẩn danh. Hoàn tác repo theo riêng file/hunk của tác vụ, bảo toàn hồ sơ/báo cáo trước đó và outputs chưa theo dõi. Chưa commit/push hoặc đổi branch protection.
