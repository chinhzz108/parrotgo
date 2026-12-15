# Triển khai tài khoản tên/số và quản trị lên VPS ai20k

Thời điểm bàn giao: 16/10/2026 22:25, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu triển khai bản nâng cấp đã hoàn thành lên VPS, gồm migration booking/admission và cấu hình proxy tin cậy. Thực hiện qua SSH ai20k, không commit/push hoặc bật lại autodeploy. Bảo toàn DB, provider, FAQ và ứng dụng khác.

## Hành vi trước và sau

Trước triển khai, Web chạy Garden `92f5eff865a2...`, worker chạy AddressBridge `8abb36ced53b...`, schema booking v4, chưa có admission theo tài khoản. Sau triển khai, cả Web và worker dùng `parrotgo:accounts-admin-20261016-2223`, image ID `sha256:c73189b415feccb841812e1c96c571506bae4b3e6501415c91bee92f12778e5d`, schema v5, admission_accounts và proxy tin cậy đã có hiệu lực. Google khách trả 410; dashboard vẫn giữ Google operator.

Web healthy; worker đã đăng ký LiveKit; restart count cả hai bằng 0. RAG/Redis, Caddy container và ứng dụng khác được giữ, không recreate. Maintenance đã gỡ; landing/call/dashboard công khai hoạt động. Chưa khẳng định audio hai chiều/nghe thật chỉ từ worker đăng ký thành công.

## File/module đã thay đổi

- Phát hành 319 file source/test/support được liệt kê bằng manifest, build kế thừa image đang có trên VPS, không cài dependency hoặc gửi env/DB. Đây là source hiện tại đã kiểm thử, có backend/JS và phụ thuộc booking/voice; không phải overlay UI riêng như đợt Garden trước.
- VPS env chỉ đổi PARROTGO_IMAGE và thêm TRUSTED_PROXY_NETWORKS; Compose chỉ thêm `--no-proxy-headers` cho Web. Caddy host thêm allowlist motion.js, dùng maintenance tạm khi drain rồi gỡ. Poller `/opt/parrotgo-autodeploy/autodeploy.py` được backup/cập nhật riêng cho hai DB; timer tiếp tục inactive.
- Bổ sung guard readiness trong `src/services/dashboard_admin.py` cùng test: start nghe chỉ được khi heartbeat worker đúng phòng còn mới trong 30 giây. Không tạo participant/grant cho phòng chưa sẵn sàng.
- Cập nhật DASHBOARD/REPO_GUIDE/VPS_AI20K_HANDOVER và các artifact `reports/accounts-v2-vps-*`, `accounts-v2-listen-ready.xml`. Giữ mọi sửa đổi và artifact có trước của người dùng.

## Quyết định kỹ thuật và lý do

Image dependency manifest được đối chiếu sau chuẩn hóa CRLF/LF và khớp; build `--network=none --pull=false`, dùng model/audio asset có sẵn. Giữ `/opt` FAQ bootstrap và data volume, không seed/upsert dữ liệu. Đối chiếu 16 trường provider/model/secret bằng fingerprint, không đưa giá trị bí mật vào repo/chat. Giữ Cerebras/live maps/RAG/AddressBridge on; engine mới chọn legacy, không bật model_v2.

Preflight ban đầu lỗi vì bản cũ không có NLU_ENGINE. Automatic approval review từ chối cách thử lại có gán giá trị mặc định cho trường thiếu, do nguy cơ che cấu hình khác biệt. Chưa có downtime hoặc migration ở thời điểm đó. Sau kiểm tra chỉ đọc, xác minh chỉ thiếu NLU_ENGINE, runner cũ không có model_v2/bộ chọn engine và bản mới chọn legacy. Script dùng gate riêng cho khác biệt phiên bản này, giữ đối chiếu chặt các trường khác; lượt triển khai tiếp theo được duyệt. Không bypass bằng giá trị mặc định chung.

Triển khai đầu tag 2210: chặn POST tạo phiên/gọi/answer ở Caddy, xác minh 503, admission 0, dừng cả Web/worker, backup và migration hai DB, integrity_check, khởi động đồng bộ, chờ healthy/ổn định rồi mở lại. Không có cuộc gọi bị ngắt.

Rà soát sau rollout phát hiện monitor có thể tạo phòng trước khách nếu phòng chưa có worker. Bản vá chỉ kiểm tra heartbeat và thêm assertion 409 trước khi cấp grant; test local và image đạt. Tag cuối 2223 được phát hành sau drain 0, backup mới và dừng writer; **không chạy lại migration**, schema giữ v5. Gỡ maintenance sau health/hash/settings/routing đạt.

Proxy chỉ tin Caddy trực tiếp hiện tại `172.18.0.3/32`; cần cập nhật nếu recreate Caddy làm đổi IP. Không dùng trust toàn subnet/Internet. Các dòng env ngoài hai khóa cho phép được đối chiếu giữ nguyên. Source runtime/public được xác minh bằng SHA256.

## Kiểm thử

- Nền local trước triển khai: 737 test đạt với cấu hình CI offline, các bộ Node đạt; xem [báo cáo mã nguồn](2026-10-16-2200-toi-uu-giao-dien-tai-khoan-quan-tri.md). Không chạy lại toàn suite sau guard nhỏ; chạy đúng vùng tài khoản/monitor và bộ image như dưới.
- Image 2210 trên VPS: **117 passed**, 0 errors/failures/skips, 42.03 giây. Image cuối 2223: **117 passed**, 0 errors/failures/skips, 22.96 giây. Chạy `python -m pytest` cho account_admin, production_features, admission, dashboard_store, dashboard_api, request_recovery, public_ui và autodeploy; `.tmp` DB riêng trong container `--network none`, không mount dữ liệu vận hành, LLM/maps mock, RAG tắt, AddressBridge off.
- Sau guard: `.venv\Scripts\python.exe -m pytest tests/test_account_admin.py -q -p no:cacheprovider --basetemp=.tmp/accounts-v2/listen-ready --junitxml=reports/accounts-v2-listen-ready.xml`: **16 passed**, 4.23 giây, có assertion phòng chưa có heartbeat trả 409 và grant chỉ tạo sau heartbeat.
- Migration đầu dùng `src.cli.dashboard` với booking DB và admission DB cùng hai backup tách biệt. Integrity_check cả DB vận hành và cả hai backup trả `ok`; schema booking đúng {1,2,3,4,5}. Đợt vá cuối chỉ dùng SQLite backup API, không migration; integrity_check bốn file tiếp tục đạt.
- Web health healthy, worker running trên cùng image; sau chờ ổn định và kiểm tra cuối restart count 0. Log worker được kiểm tra thành boolean registered, không tải transcript/log provider về repo. RAG/Redis giữ nguyên container ID, đều healthy.
- Caddy validate/reload đạt, chỉ còn warning định dạng Caddyfile có sẵn. Maintenance tạo cuộc gọi trả 503 trước stop; HTTP công khai cuối: 3 trang + 7 JS/CSS trả **200/hash khớp**. Google khách 410, session khách unauth 401, metrics quản trị unauth 401, route quản trị trên domain call 404. Contact dữ liệu rỗng trả 422 và Origin sai trả 403; không tạo tài khoản khách thử trên DB vận hành.
- Truy vấn AdminService.metrics trên DB thật thành công; chưa có latency sample thì null. Runtime xác nhận proxy đúng peer và NLU legacy; env ngoài PARROTGO_IMAGE/TRUSTED_PROXY_NETWORKS giữ nguyên.
- Bằng chứng đầu: `reports/accounts-v2-vps-result.json`, `accounts-v2-vps-verification.json`, `accounts-v2-vps-tests.xml`. Bằng chứng cuối: `reports/accounts-v2-vps-final-result.json`, `accounts-v2-vps-final-verification.json`, `accounts-v2-vps-final-tests.xml`. JSON cuối ready, worker_registered true; XML cuối 117/0/0. `git diff --check`, validate_report và liên kết tài liệu được kiểm tra trước bàn giao.

Chưa có browser trong môi trường để kiểm tra hình ảnh/mobile/zoom. Không đăng nhập tài khoản operator thật, gọi thử bằng micro, nghe trực tiếp hai thiết bị hoặc đặt booking live. Offline/HTTP/registration không thay cho nghiệm thu các luồng này. Các lỗi nền AddressBridge on và RAG không ổn định đã ghi trong báo cáo mã nguồn không được sửa trong tác vụ phát hành.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Migration v5 thu hồi cookie khách cũ có chủ đích; khách đăng nhập lại bằng tên/số. Giữ hồ sơ và liên kết lịch sử cũ, không tự gộp. Admission dùng cùng DB hiện hữu, không thêm bộ đếm riêng. Provider/model/secret không đổi; không khởi động lại RAG, Redis hoặc app khác. Checkout Git trên VPS không được pull/reset; bản phát hành nằm trong image và thư mục release riêng.

Source/manifest/script/result/XML cuối: `/home/nvuoc/parrotgo-accounts-release-20261016-2223`. Backup **trước v5**: `/home/nvuoc/parrotgo-backups/accounts-20261016-2210`; backup **v5 trước bản vá**: `/home/nvuoc/parrotgo-backups/accounts-20261016-2223`. Backup env/Caddy/Compose/poller và DB chỉ ở VPS, directory 0700, không tải về repo. Autodeploy chưa bật vì GHCR chưa chứa release tương ứng; script host đã tương thích hai DB.

## Hạn chế còn lại và cách hoàn tác

Cần nghiệm thu khách/operator và audio thật, khả năng nghe chỉ đọc/thu hồi thực tế và hình ảnh mobile. Cần theo dõi tài nguyên VPS và backup dung lượng; không có benchmark tải live. Peer proxy /32 phải kiểm tra khi đổi mạng/Caddy.

Nếu chỉ hoàn tác guard 2223 về 2210, giữ schema v5, chặn gọi mới, drain, dừng Web/worker, đổi cả hai về image 2210, kiểm tra rồi mở lại; không restore DB. Không rollback về Garden/AddressBridge v4 trực tiếp vì check_schema cũ không hiểu v5. Muốn quay về trước v5 phải maintenance, dừng writer, lưu DB hiện tại và thử snapshot trước v5 trong môi trường riêng, tránh ghi đè dữ liệu phát sinh. Giữ image, cấu hình, report và backup lịch sử; không prune/down -v hoặc reset workspace. Không commit/push trong tác vụ này.
