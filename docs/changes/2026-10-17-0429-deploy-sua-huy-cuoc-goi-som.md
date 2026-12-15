# Deploy sửa hủy cuộc gọi sớm

Thời điểm: 17/10/2026 04:29, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu deploy bản sửa lỗi HTTP 409 sau thao tác vào cuộc gọi rồi kết thúc ngay. Phát hành đồng bộ Web và worker, bảo toàn giao diện đã phát hành cùng provider/env/data hiện có.

## Hành vi trước và sau

Trước Web smooth-call và worker accounts-admin có khoảng hở hủy sau khi worker claim voice, hoặc khách ngắt trước khi worker gắn listener. Sau Web và worker cùng chạy `parrotgo:early-hangup-20261017-0430`, ID `sha256:caa680f80890974d568d63cd6d856795a672484ca96ade95bf59761f6f4bec8a`. Hủy ghi ended bất kể pending/claimed, worker ngừng đợi khách khi bị hủy và trả lease sau dừng, frontend giữ tham chiếu và đợi cleanup trước token mới. Chi tiết mã nguồn ở báo cáo 2026-10-17-0402.

## File/module đã thay đổi

Image kế thừa Web smooth-call-20261017-0355, chỉ COPY `src/livekit_agent.py`, `src/services/dashboard_voice.py`, `src/web/routes/livekit.py`, `src/web/static/js/app.js`, `src/web/static/index.html`. HTML lấy từ release đang chạy, chỉ đổi query app.js sang 20261017_early_hangup, không mang định dạng HTML local có sẵn của người dùng vào deploy.

Gói local `.tmp/early-hangup-deploy/` có Dockerfile, manifest, previous-manifest, script và năm file test/fixture; release `/home/nvuoc/parrotgo-early-hangup-20261017-0430`. Local thêm báo cáo này, cập nhật VPS handover, lưu `reports/early-hangup-deploy-result.json` và `reports/early-hangup-image-tests.xml`.

## Quyết định kỹ thuật và lý do

Trước build xác nhận Web/worker đang chạy đúng base và toàn bộ Python source hai image cũ có hash giống nhau, nên kế thừa Web image không đưa khác biệt backend ngoài bản vá vào worker. So sánh năm file với base đã review sau chuẩn hóa xuống dòng; runtime không có source sửa ngoài image. Build không mạng và compileall source, chạy hồi quy trong container network none, không mount data/env production.

Sau test mới bật maintenance trên POST tạo token/session/answer, xác minh 503, admission 0 trước recreate Web/worker. Backup SQLite booking/admission bằng SQLite backup API và integrity_check trên host; backup env/Caddy giữ private. Không migration. Script có nhánh rollback Web/worker về hai image ban đầu bằng compose override, không restore DB. Chỉ mở lại sau Web healthy, worker registered và ổn định 15 giây, runtime hash và env khớp. Giữ RAG/Redis/app khác bằng no-deps.

## Kiểm thử

- Bản mã trước deploy đã đạt 743 test Python, bằng chứng `reports/early-hangup-full.xml`, cùng các test Node liên quan tại báo cáo sửa lỗi.
- `node tests/test_call_start.cjs` chạy lại trước đóng gói: đạt, gồm cleanup chia sẻ, retry, token muộn và quyền micro.
- `.venv\Scripts\python.exe -m py_compile .tmp/early-hangup-deploy/deploy.py`: đạt trước chỉnh bổ sung ghi evidence; script cuối chạy thực tế thành công.
- Trong image mới: `docker run --rm --network none --entrypoint python` với LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false; SQLite test trong /tmp, chỉ mount release tests read-only và thư mục evidence. Chạy pytest cho test_voice_startup_cancel, test_account_admin, test_production_features, test_web_contract, test_admission: **57 passed**, 0 lỗi/skip, 13.919 giây. XML lưu [image tests](../../reports/early-hangup-image-tests.xml).
- Maintenance HTTP 503 đạt; drain admission 0, backup hai DB integrity_check ok; Web/worker recreate thành công. Web healthy, worker registered, restart 0 và ổn định trước mở lại. Năm file runtime cả hai container hash khớp manifest. Env hai service so sánh bằng giá trị trong script, không in secret; chỉ bỏ qua PARROTGO_IMAGE đã đổi. RAG/Redis/app khác giữ container ID.
- Public HTML và app.js HTTP 200/hash đúng manifest; landing/dashboard HTTP 200. Sau deploy cmp Caddy với backup exit 0; token unauth HTTP 401 và call `/dashboard` 404, xác nhận không còn maintenance và giữ bảo vệ route. Docker ps xác nhận Web healthy, worker chạy và các dịch vụ khác giữ uptime. Bằng chứng [result](../../reports/early-hangup-deploy-result.json).

Một phép kiểm tra số lease bằng lệnh SSH lồng quote ban đầu lỗi PowerShell trước khi chạy remote; đã dùng truy vấn trong script triển khai thay thế, không sửa cấu hình để né lỗi. Không chạy lại toàn suite trong image vì bản mã đã có full suite local và image đã qua 57 hồi quy. Không tạo cuộc gọi khách giả hoặc booking trên production; chưa nghiệm thu micro/thiết bị thật, không coi health/hash là xác nhận âm thanh hoặc trải nghiệm end-to-end.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

DELETE reservation giữ URL/status và thêm released như bản sửa đã review. Không schema/data seed/provider/model/admission algorithm change; không migration. Chỉ PARROTGO_IMAGE trong env host thay đổi, Caddy cuối nguyên bản. Worker nay dùng cùng image Web mới, thay accounts-admin cũ. Autodeploy tiếp tục inactive; không commit/push/pull GitHub. Không in, tải hoặc đưa secret/database khách vào repo; backup private chỉ trên host.

## Hạn chế còn lại và cách hoàn tác

Cần tải lại trang để nhận JavaScript mới và kiểm tra thao tác vào-rồi-kết-thúc trên thiết bị thật. Không xóa cưỡng bức lease voice của worker đang sống; nếu cleanup mạng/worker chậm, frontend báo chờ/thử lại thay vì bỏ chốt tài khoản.

Backup `/home/nvuoc/parrotgo-backups/early-hangup-20261017-0430` có rollback.json chứa Web base `sha256:f55b634f8a4a8632c2e10248ebe75d7da8f5fc9b5f95e48fba23e65edba453bb` và agent base `sha256:c73189b415feccb841812e1c96c571506bae4b3e6501415c91bee92f12778e5d`. Nếu cần rollback, bật maintenance/drain 0, khôi phục env từ backup, dùng Compose production cộng rollback.json để recreate cả hai service, chờ healthy/registered rồi khôi phục Caddy; không restore DB cũ đè dữ liệu phát sinh. Giữ release và bằng chứng.
