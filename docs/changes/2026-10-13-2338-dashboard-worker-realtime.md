# Dashboard: worker LiveKit và realtime

Thời điểm: 13/10/2026 23:38, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu triển khai toàn bộ kế hoạch dashboard tổng đài viên, giữ nền tảng v1 có sẵn và hỗ trợ demo offline/local thật/VPS. Báo cáo này ghi phần tương ứng của một tác vụ triển khai liên tục; các báo cáo cùng thời điểm ghi những phần còn lại.

## Hành vi trước và sau

Trước tác vụ mới có DAL v1, chưa có dashboard nối Web/worker. Đã nối hồ sơ/phòng với worker, invalidate/hủy bot trước takeover ACK, giữ STT riêng từng track và gaps, nhạc chờ, nối lại và đổi thiết bị. Redis publisher/consumer dùng outbox; SSE nhận bù từ SQLite. Worker đối chiếu lệnh bền vững và chỉ ACK Redis sau command completion. Transcript bot ghi theo playback, đoạn bị ngắt dùng synchronized transcript.

## File/module đã thay đổi

`src/services/dashboard_voice.py`, `src/services/dashboard_transport.py`, `src/livekit_agent.py`, `src/web/routes/livekit.py`, `src/web/runtime.py`, `tests/test_dashboard_api.py`.

## Quyết định kỹ thuật và lý do

Vòng đời phòng tách khỏi terminal graph. Token operator bắt đầu không publish/subscribe; worker xác minh đúng device mới cấp quyền. Thiết bị cũ bị thu hồi trước ACK mới. Operator không chiếm admission riêng; callback giữ reservation mới và trả khi lỗi. Luồng acceptance test cũ vẫn dùng DB riêng, không nối dashboard. Worker và Web reconciliation xử lý expiry/crash; Redis gián đoạn không làm mất command SQLite.

## Kiểm thử

Offline dùng Python `.venv`, đặt trước import `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/dashboard-complete/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/dashboard-complete/admission.sqlite3`; basetemp riêng trong .tmp.

Toàn suite: `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/dashboard-complete/full-final --junitxml=reports/dashboard-complete-20261013/full-final.xml`: **323 đạt, 0 lỗi, 2 cảnh báo deprecation dependency**, 42,07 giây. [JUnit toàn suite](../../reports/dashboard-complete-20261013/full-final.xml).

Nhóm dashboard/voice/admission/web: **96 đạt, 0 lỗi**, 12,67 giây; [JUnit chuyên biệt](../../reports/dashboard-complete-20261013/targeted-final.xml). Sau chỉnh retry idempotency trước provider: `python -m pytest tests/test_dashboard_api.py -q -p no:cacheprovider --basetemp=.tmp/dashboard-complete/api-final --junitxml=reports/dashboard-complete-20261013/api-final.xml`: **26 đạt, 0 lỗi**, 7,55 giây. [JUnit API cuối](../../reports/dashboard-complete-20261013/api-final.xml).

Sau rà soát CSV/search theo số điện thoại booking đã sửa và chặn đường dẫn demo `.tmp/../data`, nhóm API/DAL cuối: `python -m pytest tests/test_dashboard_api.py tests/test_dashboard_store.py -q -p no:cacheprovider --basetemp=.tmp/dashboard-complete/handoff-verified --junitxml=reports/dashboard-complete-20261013/handoff-verified.xml`: **45 đạt, 0 lỗi**. [JUnit bàn giao cuối](../../reports/dashboard-complete-20261013/handoff-verified.xml).

Demo HTTP local kiểm tra dashboard/login, khách restore/heartbeat, hết chờ, invitation/accept, phòng callback mới, takeover offline, finish và CSV: [bằng chứng không chứa secret](../../reports/dashboard-complete-20261013/demo-http.json). `node --check` cho dashboard.js/customer.js/app.js và compileall Python đạt. `docker compose -f docker-compose.yml -f docker-compose.dashboard.yml config --quiet` đạt; cảnh báo Docker config quyền đọc và version obsolete của compose cũ, không thay file compose cũ để dọn cảnh báo.

Các lần trung gian có lỗi fixture Mock thiếu room.name và address lookup manual; đã sửa fixture/implementation và chạy lại, không skip/xóa assertion. Một lệnh thăm dò ban đầu chưa khóa MAP_MODE trả provider 503, không dùng làm bằng chứng; mọi pytest và thăm dò tiếp theo đặt mock rõ ràng. Cài redis 6.4.0 vào .venv sau khi network sandbox chặn lần đầu; automatic approval đã cho phép cài. Định dạng các file UI mới bằng Prettier.

Chưa chạy browser desktop/mobile: inventory computer-use trả không có browser, IAB không khả dụng. Chưa chạy Google thật, audio/LiveKit/Azure, Redis/Caddy runtime hoặc VPS: chưa có domain/OAuth/staging/nhạc chờ/thiết bị live được cung cấp cho nghiệm thu. Mock SDK không chứng minh âm thanh hai chiều.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Dashboard mặc định tắt; OpenAPI/API cũ được test hồi quy và các entrypoint/import giữ nguyên. Khi bật dashboard bổ sung endpoint và các trường call_id/access_token vào token khách, dùng CORS origin cấu hình. Migration v2 chỉ mở rộng bảng dashboard, không đổi bảng legacy/seed. Dependency thêm Redis/Google auth/requests; không đưa key hay dữ liệu khách vào báo cáo. Các thay đổi có sẵn và outputs/reports cũ được bảo toàn. Không commit, push hoặc deploy production.

## Hạn chế còn lại và cách hoàn tác

Chưa được coi là nghiệm thu live hoàn chỉnh: cần chạy hai thiết bị trên local HTTPS hoặc VPS staging với Google/LiveKit/Azure và file WAV có quyền sử dụng; kiểm tra microphone, âm thanh, nhạc chờ, STT, chuyển thiết bị, callback/mất mạng và layout mobile. Không có SIP, ghi âm, Web Push, thanh toán hay điều phối tài xế. Worker process chết không nối lại phòng thoại đã mất; request chuyển gọi lại khi lease/deadline hết.

Hoàn tác theo hunk/phiên bản code trước, tắt DASHBOARD_ENABLED, giữ các thay đổi người dùng. Không drop bảng dashboard. Nếu restore DB: dừng writer, lưu bản DB hiện tại, dùng backup tương thích và giữ dữ liệu phát sinh. Chi tiết chạy và kiểm tra xem [DASHBOARD.md](../DASHBOARD.md).
