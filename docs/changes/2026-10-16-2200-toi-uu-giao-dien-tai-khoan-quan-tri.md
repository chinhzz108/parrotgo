# Tối ưu giao diện, tài khoản khách và quản trị

Thời điểm: 16/10/2026 22:00, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Triển khai kế hoạch đã chốt: bỏ Google phía khách, dùng lại tài khoản theo cặp tên/số, ngăn gọi đồng thời trên cùng tài khoản; bổ sung dashboard tài khoản/chỉ số/IP và nghe trực tiếp. Giữ Google cho quản trị, Garden cho giao diện và không ghi âm. Chỉ triển khai mã nguồn local, không commit/push/deploy hoặc migration DB vận hành.

## Hành vi trước và sau

- Trước đây contact login tạo tài khoản mới mỗi lần. Nay tên chuẩn hóa NFC/khoảng trắng/hoa thường, giữ dấu; số bỏ dấu phân cách, +84 tương đương 0. SQLite tìm/tạo cùng tài khoản theo cặp duy nhất, mỗi đăng nhập vẫn có cookie/CSRF riêng. Google khách và sửa hồ sơ trả 410; Google operator giữ nguyên.
- Admission giữ account_id duy nhất cùng lease, kiểm tra trùng tài khoản và sức chứa trong một giao dịch chung Web/voice. Reservation và callback đều chiếm quyền; cuộc gọi thứ hai trả 409/account_call_active. Chỉ cookie đăng nhập đã tạo cuộc gọi được restore/hủy. Khóa khách chặn login và cuộc gọi mới, không ngắt cuộc gọi hiện tại.
- Dashboard có tìm kiếm/phân trang tài khoản, lịch sử/IP/thiết bị, khóa/mở khóa và audit. Chỉ số gồm trạng thái, lượt gọi, tài khoản duy nhất, booking rate, vòng đời phòng, chờ hiện tại, admission, lỗi NLU đã commit, transcript gaps, outbox/commands/text, heartbeat theo phòng worker và latency p50/p95 khi có mẫu.
- Nghe trực tiếp là participant riêng, không claim/tiếp quản, không phát micro/data và không chiếm admission khách. JWT ban đầu chưa được subscribe; worker kiểm tra grant/phiên quản trị rồi mở quyền nghe. Lease 30 giây, renew 10 giây; Web/worker thu hồi theo chu kỳ 5 giây khi dừng/logout/hết hạn/kết thúc cuộc gọi. Có audit, không lưu audio.
- Landing thêm logo/chuyển động minh họa và scroll reveal có fallback. Biểu mẫu tên/số là luồng chính; loading có thời hạn, xử lý lỗi micro và kết nối muộn. Chuyển động dừng khi tab ẩn, tôn trọng reduced-motion. Giao diện nghe ngăn token muộn kết nối lại sau Stop; danh sách tài khoản và metrics bỏ response cũ.

## File/module đã thay đổi

- `src/services/customer_auth.py`, `admission.py`, `request_metadata.py`: định danh, giới hạn đăng nhập, cấp chỗ theo tài khoản và IP từ proxy tin cậy.
- `src/db/dashboard_migrations.py`, `dashboard_store.py`, `src/cli/dashboard.py`: migration v5, migration admission tường minh, Unicode search, bảo toàn lịch sử và backup hai DB.
- `src/services/dashboard_admin.py`, `dashboard_voice.py`, `dashboard_transport.py`, `src/web/routes/admin.py`, các route customer_auth/dashboard/livekit, WebRuntime/application và worker LiveKit: quản trị, chỉ số, metadata, quyền nghe, quyền phiên và reconciliation.
- HTML/CSS/JS landing/call/dashboard, các file mới `dashboard_admin.js`, `motion.js`; Caddy allowlist asset landing; Compose/launcher tắt proxy-header middleware của Uvicorn.
- `deploy/autodeploy.py`, `.env.example`, CI, test mới/cập nhật, tài liệu ARCHITECTURE/DASHBOARD/DEPLOYMENT_VPS/AUTODEPLOY_AI20K/REPO_GUIDE. Giữ nguyên các sửa đổi Garden, hồ sơ VPS, báo cáo và artifact có sẵn của người dùng; không reset workspace.

## Quyết định kỹ thuật và lý do

Không dùng OTP theo lựa chọn đã chốt: biết tên/số là đủ đăng nhập, cùng số khác tên vẫn là tài khoản khác. Khóa định danh mới không backfill từ hồ sơ cũ; migration thu hồi phiên khách cũ nhưng giữ hồ sơ, booking và liên kết lịch sử. Không tự cấp lịch sử cũ chỉ vì trùng tên/số.

Admission dùng bảng ánh xạ phụ trong cùng DB/giao dịch sức chứa, giữ cấu trúc lease cũ và heartbeat/expiry/release. Store admission mới được khởi tạo đầy đủ; store cũ thiếu nâng cấp từ chối cấp chỗ khách với 503. CLI migration không cần import cấu hình/provider. Việc khóa tài khoản được tuần tự với acquisition; release nhầm kind hoặc worker cũ không thu hồi lease mới.

IP/thiết bị giữ 30 ngày, dọn định kỳ; heartbeat/restore ghi thay đổi IP/agent, không coi IP là danh tính. `TRUSTED_PROXY_NETWORKS` mặc định rỗng, cần cấu hình peer Caddy đã xác minh để thấy IP khách. Tắt xử lý X-Forwarded-For của Uvicorn để ứng dụng còn biết peer trực tiếp. Không dùng mạng tin cậy toàn Internet.

Nghe dùng quyền subscribe riêng và fencing bằng monitor_id/auth hash; thu hồi LiveKit lỗi được retry độc lập, không chặn outbox hoặc booking. Không có ghi âm/download. Thời lượng chỉ số là tổng vòng đời phòng đã đóng, gồm kết nối/chờ; heartbeat chỉ theo phòng worker hoạt động, không suy ra worker idle khỏe/hỏng. Giữ reducer, commit guard, ASGI entrypoint, seed và provider.

## Kiểm thử

Python dùng `.venv\Scripts\python.exe`. Trước import đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, `DASHBOARD_ENABLED=false`, `CUSTOMER_AUTH_ENABLED=false`, booking/admission riêng dưới `.tmp/accounts-v2/`. Fixture tự bật dashboard/auth khi cần; SDK được mock, không gọi provider live.

- Toàn suite cuối theo cấu hình CI: thêm `ADDRESSBRIDGE_MODE=off`, `STT_ALIAS_ENABLED=false`, `NLU_ENGINE=legacy`, `OUTING_ENABLED=false`; chạy `-m pytest -q -p no:cacheprovider --basetemp=.tmp/accounts-v2/full-ci --junitxml=reports/accounts-v2-full-ci.xml`: **737 passed**, 0 lỗi, 2 cảnh báo deprecation, 80.77 giây.
- Sau chỉnh cuối bộ đếm callback/response muộn: `tests/test_account_admin.py tests/test_dashboard_api.py`, basetemp `final-delta`, XML tương ứng: **45 passed**, 13.61 giây. Sau tách migration admission khỏi cấu hình/provider: `test_account_admin.py test_admission.py test_autodeploy.py test_dashboard_store.py`, basetemp `migration-final`: **61 passed**, 10.82 giây. Không chạy lại toàn suite sau hai chỉnh nhỏ này; đã kiểm tra các vùng bị tác động.
- Nhóm chức năng trước đó: production_features/admission/dashboard_store/dashboard_api/request_recovery/public_ui/account_admin: **102 passed**. Nhóm admin/autodeploy bổ sung callback: **30 passed**.
- Node: `test_dashboard_actions.cjs` 5 nhóm, `test_dashboard_customer.cjs` 11, `test_dashboard_events.cjs` 7, `test_dashboard_refresh.cjs` 8, `test_customer_account.cjs` 10 nhóm, `test_dashboard_admin.cjs` 5 nhóm; `test_booking_result.cjs` đạt. Syntax app/dashboard/customer_account/dashboard_admin/motion đều đạt. CI bổ sung test và syntax cho script mới.
- CLI trên hai DB thử: `-m src.cli.dashboard --db .tmp/accounts-v2/cli-bookings.sqlite3 --backup .tmp/accounts-v2/cli-before-bookings.sqlite3 --admission-db .tmp/accounts-v2/cli-admission.sqlite3 --admission-backup .tmp/accounts-v2/cli-before-admission.sqlite3`: version 5; integrity_check cả DB mới và cả hai backup đều `ok`.
- Compose production/local `config --quiet`: exit 0 cả hai, dùng bản copy trong `.tmp/accounts-v2/compose-check`, `.env.example`, image giả và Docker config trống; không kết nối engine/pull/up. Compose local còn cảnh báo `version` obsolete có sẵn. Lần đầu Docker không đọc được config cá nhân nhưng validate vẫn exit 0; thử Docker config trống qua CLI không tìm thấy plugin (exit 125), sau đó gọi trực tiếp `docker-compose.exe` đã cài để kiểm tra thành công.
- Đợt đầu chức năng: **85 passed, 2 failed** do fixture có hai cookie cùng tên khác domain và hồ sơ legacy chưa hoàn tất trả 403 trước kiểm tra sở hữu 404; đã sửa fixture theo hợp đồng mới, không bỏ assertion. Các test kỳ vọng contact tạo tài khoản mới/profile sửa được cũng được cập nhật cho hành vi mới. Node từng lỗi harness chưa có window/ngoặc sửa test; các lần cuối đạt.
- Toàn suite với `ADDRESSBRIDGE_MODE=on` lấy từ cấu hình local: đợt đầu **733 passed, 3 failed**. Ba lỗi outing Hồ Tây, interrupted address detail và map pool alias đã tái hiện giống nhau trên bản HEAD độc lập trong `.tmp/accounts-v2/baseline-head`; không sửa NLU/maps để làm xanh tác vụ UI/auth. Đợt on kế tiếp **733 passed, 4 failed**, thêm `test_concurrent_queries_pin_old_revision_until_finished` của RAG; lỗi RAG không tái hiện ở lần full CI, chưa sửa hoặc kết luận nguyên nhân. Baseline lần đầu có hai setup errors do thư mục pytest; lần cuối chạy đúng cả ba ca và tái hiện ba lỗi.
- Bằng chứng XML/JSON mới: `reports/accounts-v2-*`; không xóa các đợt lỗi. `git diff --check` đạt; Git chỉ cảnh báo LF/CRLF của script host. Báo cáo được kiểm tra bằng `validate_report`, liên kết tài liệu được rà trước bàn giao.

Computer-use trả apps/browsers rỗng; tạo tab IAB báo `Browser is not available: iab`. Không có screenshot hoặc kiểm tra thực ở 320/375/768/1024/1440 px, Safari iOS/Chrome Android, zoom 200%, bàn phím ảo, contrast/hiệu năng. Test DOM/HTTP/CSS không thay cho nghiệm thu hình ảnh. Audio nghe/thu hồi thật cần LiveKit, hai trình duyệt khách và một phiên operator; chưa chạy vì không dùng dịch vụ live trong tác vụ này.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API contact/session/logout giữ đường dẫn; OAuth/profile khách đổi sang 410 và session thêm blocked. Thêm API accounts/block/metrics/monitor. HTTP 409 trùng cuộc gọi có mã `account_call_active`; tài khoản không được chiếm lại cuộc gọi của cookie khác. Schema booking yêu cầu v5; admission cũ cần migration riêng. Migration v5 thu hồi phiên cũ là thay đổi có chủ đích; không đổi DB vận hành trong tác vụ này.

Trước phát hành cần drain, dừng writer, sao lưu/nâng cấp cả hai DB theo `docs/DASHBOARD.md`, cấu hình proxy tin cậy và phát hành đồng bộ Web/worker. Poller host cần cập nhật riêng để truyền admission backup/migration; image không thay script host. Caddy host cần allowlist `motion.js`, validate/reload và kiểm tra asset qua domain thật. Không sửa `.env`, key, branch protection hoặc triển khai VPS.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu browser/audio thật hoặc tải LiveKit/VPS; không hứa audio hoạt động production chỉ từ SDK mock. Không có probe worker idle, giá cước/cost, biểu đồ CPU/RAM hoặc ghi âm. Metadata IP chính xác phụ thuộc cấu hình peer proxy khi triển khai. Xác thực tự khai và giới hạn theo cặp không chống mạo danh hoặc đổi tên.

Hoàn tác code theo diff riêng, bảo toàn sửa đổi có trước và bằng chứng; không reset toàn workspace. Image cũ không hiểu v5: giữ maintenance, dừng writer, sao lưu hai DB hiện tại và thử rollback bằng snapshot tương thích trong môi trường riêng. Không drop bảng/cột hoặc ghi đè dữ liệu phát sinh mà chưa lưu. Chưa commit/push/deploy nên không có phiên production nào cần hoàn tác ở thời điểm bàn giao.
