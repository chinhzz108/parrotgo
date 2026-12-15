# Sửa chốt booking, địa chỉ gốc và phục vụ toàn quốc

Thời điểm: 16/10/2026 12:29, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Thực hiện kế hoạch sửa lời chốt booking bị mất, giữ kết quả/mã đơn khi ngắt cuộc gọi; giữ địa chỉ gốc riêng với truy vấn bản đồ; bỏ giới hạn bảy tỉnh; phân biệt lỗi setup và mục tiêu kiểm thử, chạy lại đúng 15 ca live đã audit. Bảo toàn thay đổi người dùng, không commit/push/deploy.

## Hành vi trước và sau

Trước: truy vấn bỏ số nhà làm `12 Cầu Giấy, Hà Nội` bị hiểu thành tên phường; thiếu tỉnh hoặc tỉnh ngoài danh sách cũ có thể bị loại. Worker chờ theo busy(), UI luôn về màn hình đầu sau disconnect và không có mã đơn trong lời chốt.

Sau: provider nhận địa chỉ gốc trước; có tối đa một fallback giản lược, phân loại luôn theo raw. Ứng viên hành chính không được dùng làm điểm đặt xe, kể cả selected candidate/AddressBridge. Ưu tiên tên/số nhà khớp đủ trước ứng viên có chi tiết khác; chỉ bỏ marker đường/phố khi so khớp, không bỏ số hoặc qualifier. Địa chỉ thiếu tỉnh được hỏi rõ nếu nhập nhằng, phạm vi là toàn Việt Nam với tọa độ và địa chỉ vẫn cần hợp lệ/xác nhận.

SQLite lưu mã booking và lời chốt đồng bộ với transcript/checkpoint trong giao dịch; chỉ phát/gửi thành công sau commit. Khôi phục dùng mã cũ. Worker theo dõi riêng lần phát lời chốt và ACK kết quả; input/VAD/watchdog muộn không được giữ hoặc pause lời chốt. Audio có tiến triển được gia hạn idle timeout. TTS lỗi giữ đơn và báo bằng chữ. UI giữ kết quả cùng nút sao chép/đặt mới sau disconnect, không tự tạo đơn lại khi mất mạng.

## File/module đã thay đổi

- Persistence/restore: `src/services/booking_outcome.py`, `src/db/sqlite_manager.py`, `src/core/nodes/persistence.py`, `src/cli/runner.py`.
- Voice/Web: `src/services/voice_controller.py`, `src/livekit_agent.py`, `src/web/static/js/app.js`, `index.html`, `css/ui-refresh.css`. Asset JS/CSS đổi version; router sessions/LiveKit đổi metadata service_area sang toàn quốc.
- Bản đồ/policy: `src/services/service_area.py`, `driver_address.py`, `map_resolver.py`, `vietmap_v4.py`, `qa_dispatcher.py`, prompt NLU và node map_service dùng chung request budget. Landing/CLI/offline replay và test catalog V14 đồng bộ phạm vi mới.
- Harness: engine/oracle/reporting trong `src/testing/robustness/`, `scripts/rerun_live_15.py`. Thêm setup_status, target_status, failure_categories và comparison.md/json, chặn target sai context; chỉ bổ sung địa chỉ từ dữ liệu tổng hợp khai báo trước.
- Hồi quy: `tests/test_booking_nationwide.py`, `tests/test_booking_result.cjs`; cập nhật các assertion chính sách vùng trong test_voice_upgrade, test_booking_suggestions, test_latency_optimization. Giữ assertion không đặt xe khi chưa xác nhận, không dùng tâm phường, không commit cũ/trùng.
- Tài liệu: [chốt booking](../BOOKING_COMPLETION.md), kiến trúc, repo guide, voice upgrade, agent resilience, text robustness và README.

## Quyết định kỹ thuật và lý do

Đọc trực tiếp SDK cài local: await SpeechHandle đã gọi wait_for_playout; không thêm sleep cố định để che lỗi. Theo dõi terminal tách biệt khỏi eligibility câu hỏi, gắn đúng playback và ACK nhận kết quả. Log terminal_delivery chỉ chứa stage/turn/result ID/reason. ACK không chứng minh khách nghe tại tai.

Kiểm tra VPS chỉ đọc qua docker ps và hash source: Web/Agent cùng image `parrotgo:addressbridge-20261016-v3`, SDK 1.8.6; bốn hash source khớp giữa hai container, frontend asset cũ contact_v1 và terminal wait vẫn dựa vào busy(). [Bằng chứng phiên bản](../../reports/booking-nationwide-deployed-signature.json). Không đọc transcript khách hoặc sửa VPS. Chưa có trace/capture của cuộc gọi khách bị lỗi để khẳng định duy nhất một nguyên nhân trên production.

Lần live đầu sau sửa raw có 5 PASS/10 FAIL: provider trả ứng viên đầu thêm `228 Tổ Dân Phố Số 24`; harness từ chối xác nhận là đúng. Sửa chọn ứng viên khớp đủ từ danh sách thay vì đổi oracle hoặc gán số nhà lên phường. Cả 15 scenario_hash của lần cuối khớp run gốc; giữ nguyên 35 PASS/15 FAIL lịch sử.

## Kiểm thử

Offline đặt trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, DASHBOARD_ENABLED=false, CUSTOMER_AUTH_ENABLED=false, NLU_ENGINE=legacy, ADDRESSBRIDGE_MODE=off; booking/admission SQLite riêng dưới `.tmp/booking-nationwide-20261016/`.

- `.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp .tmp/booking-nationwide-20261016/final-suite --tb=short --junitxml reports/booking-nationwide-final.xml`: **718 passed, 2 warnings, 74,72 giây**. [Log](../../reports/booking-nationwide-final.txt), [JUnit](../../reports/booking-nationwide-final.xml). Warnings deprecation Google/Chroma.
- Sau chỉnh vị trí khung kết quả trong HTML: `python -m pytest tests/test_public_ui.py ... --basetemp .tmp/booking-nationwide-20261016/public-ui-final`: **4 passed**; [log](../../reports/booking-nationwide-public-ui.txt).
- `node --check src/web/static/js/app.js`, `node tests/test_booking_result.cjs`, `node tests/test_customer_account.cjs`: đạt; test kết quả kiểm tra mã còn sau disconnect, thiếu commit/ID không hiện thành công, chèn nội dung qua textContent.
- `python -X utf8 scripts/rerun_live_15.py --run-id booking-nationwide-offline15-v1`: **15 PASS fixture offline**, 0 HTTP; không suy ra chất lượng model từ fixture.
- Live dùng provider/model gốc, model_v2/bridge on và DB riêng. Đợt v1 **5 PASS/10 FAIL, 80 attempt**; v2 **15 PASS, 100 attempt**; đợt cuối `python -X utf8 scripts/rerun_live_15.py --live --run-id booking-nationwide-live15-final --max-requests 820 --max-seconds 1400`: **15 PASS, 100 attempt**. Tổng ba đợt **280 HTTP attempt**, trong ngân sách 1.000; không có ca bị bỏ qua ở đợt cuối. [Bảng đủ 15 ID](../../reports/robustness/booking-nationwide-live15-final/comparison.md), [HTML](../../reports/robustness/booking-nationwide-live15-final/index.html).
- `python -X utf8 .tmp/booking-nationwide-20261016/replay_live15.py`: **15 PASS exact-request replay**, mạng bị chặn, 0 HTTP live. [Log](../../reports/booking-nationwide-replay15-final.txt). Không dùng cassette cũ cho truy vấn mới.
- Đối chiếu nền với ADDRESSBRIDGE_MODE=on riêng hai test legacy Ocean Park/alias: vẫn **2 failed**, cùng assertion nền đã biết; [log](../../reports/booking-nationwide-baseline-on.txt). Không bỏ assertion hoặc tuyên bố hai đường này đã được sửa. Suite 718 đạt ở cấu hình offline tường minh nêu trên; bridge on được kiểm thử riêng trong hồi quy và đủ 15 ca model/live.

Các vòng trung gian được giữ: focused1 198 passed/7 failed (hai lỗi nền cùng các assertion vùng cũ); focused2 184 passed/2 failed trong test mới (fixture thiếu checkpoint và trường hợp tên đường trùng phường); full1 706 passed/4 failed (hai setup test mới và hai kỳ vọng chính sách cũ); focused3 105 passed/1 failed do import deepcopy trong test mới; focused4 80 passed; full2 711 passed trước bổ sung test watchdog/clarification. Không skip/xóa assertion an toàn.

Chưa nghiệm thu STT/TTS/AEC/audio tại loa thật hoặc cuộc gọi production. Bộ 15 ca là văn bản/state/SQLite, không phải bằng chứng khách nghe được âm tiết cuối. Chưa chạy stress 100.000 ca vì phạm vi lần này tập trung các hồi quy và 15 ca yêu cầu. [Tổng hợp máy đọc](../../reports/booking-nationwide-delivery-summary.json).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP endpoint/schema, SQLite schema, seed vận hành, provider/model mặc định, timeout/retry/cooldown, admission hoặc import facade. Data channel thêm booking_result/booking_result_ack; turn_event.booking_state thêm booking_id/booking_status. Client cũ thiếu ACK chờ tới timeout, không bypass guard. Cần phát hành Web/worker và reload JS/CSS đồng bộ khi triển khai sau này.

Không sửa .env/.env.example của người dùng hoặc DB production. Tỉnh cũ tiếp tục chuẩn hóa; hằng NORTHERN_PROVINCES giữ tương thích import nhưng không còn điều khiển phạm vi. Catalog gợi ý/alias hiện có không đồng nghĩa phủ đủ POI toàn quốc. Không thêm thông tin khách vào localStorage hoặc log mới.

## Hạn chế còn lại và cách hoàn tác

Chưa deploy nên cuộc gọi trên VPS vẫn dùng bản cũ. Chưa xác nhận nghe tại loa thật, chưa kết luận mọi lỗi cũ hoặc 139 ID lịch sử đã hết. Hai assertion nền khi ép bridge on nêu trên vẫn cần đánh giá riêng. Kết quả mới không bảo đảm mọi địa chỉ toàn quốc đều được provider tìm đúng; nhập nhằng tiếp tục hỏi khách.

Hoàn tác riêng các hunk/file của tác vụ theo bản trước sửa tại `.tmp/booking-nationwide-20261016/before/` và initial-status.txt; không reset workspace hoặc xóa thay đổi có sẵn. Không cần migration/rollback DB. Khi đã phát hành, rollback đồng bộ Web/worker/client; giữ booking mới, không chép backup DB cũ đè lên. Giữ toàn bộ bằng chứng lịch sử và các đợt chưa đạt.
