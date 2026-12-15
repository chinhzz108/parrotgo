# Sửa hủy cuộc gọi ngay khi kết nối

Thời điểm: 17/10/2026 04:02, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng báo kết thúc ngay khi vừa vào cuộc gọi khiến lần gọi sau nhận HTTP 409 tài khoản đang có cuộc gọi ở phiên khác. Sửa vòng đời hủy/kết nối và giải phóng admission, giữ ownership và các guard xử lý thoại hiện có.

## Hành vi trước và sau

Trước DELETE reservation chỉ ghi ended nếu chỗ vẫn pending_voice. Worker có thể đã claim voice trước khi khách tham gia; lúc đó worker chờ khách vô hạn hoặc chưa kịp gắn listener ngắt kết nối, trong khi trình duyệt đã xóa tham chiếu reservation và không đợi cleanup. Chỗ theo tài khoản vẫn giữ, chặn lần gọi sau.

Sau DELETE luôn ghi ended cho cuộc gọi được xác minh quyền sở hữu, dù worker đã claim. Web chỉ release pending_voice; chỗ voice vẫn do worker trả sau dừng. Response bổ sung released để trình duyệt biết đã hoàn tất hay còn đang đóng. Worker theo dõi lifecycle trong lúc chờ khách đầu tiên, hủy waiter khi ended và trả lease; đăng ký listener ngắt kết nối trước khởi tạo runner/STT/TTS, kiểm tra ended sau khởi tạo runner để không tiếp tục phiên đã hủy.

Frontend gom cleanup trùng vào một promise, giữ room_name đến khi xác nhận giải phóng; nếu còn voice, thử lại DELETE mỗi 250 ms trong tối đa 15 giây, mỗi request timeout 5 giây. Lỗi giữ tham chiếu để thử lại. Lần gọi mới đợi cleanup trước nhận diện/cấp token. Token trả muộn sau khi người dùng đã kết thúc cũng đi qua cùng cleanup, không restore cuộc gọi đã hủy. Kết thúc UI vẫn diễn ra ngay; không nới hoặc bỏ chốt một cuộc gọi trên mỗi tài khoản.

## File/module đã thay đổi

- `src/web/routes/livekit.py`: ghi ended cho cả pending/claimed và trả trạng thái released.
- `src/services/dashboard_voice.py`: helper wait_for_customer quan sát hủy trong lúc đợi participant.
- `src/livekit_agent.py`: dùng helper, listener ngắt kết nối sớm, thu dọn task ghi disconnect và kiểm tra hủy khi khởi tạo.
- `src/web/static/js/app.js`: cleanup tuần tự/có xác nhận, giữ room khi lỗi và xử lý token đến muộn.
- `src/web/static/index.html`: cache version app.js thành 20261017_early_hangup, bảo toàn nội dung/định dạng HTML có sẵn.
- `tests/test_account_admin.py`, `tests/test_voice_startup_cancel.py`, `tests/test_call_start.cjs`: hồi quy hủy trước/sau claim, ownership, không mở chỗ sớm, waiter bị hủy, join/hủy đồng thời, cleanup trùng, retry và token muộn.
- `docs/ARCHITECTURE.md`: hợp đồng hủy và vòng đời lease; `docs/REPO_GUIDE.md`: sửa số liệu thời lượng chuyển cảnh về 420–480 ms đã phát hành. Bằng chứng `reports/early-hangup-targeted.xml`, `reports/early-hangup-full.xml`.

## Quyết định kỹ thuật và lý do

Không release voice từ HTTP handler vì worker có thể còn xử lý turn; ghi ended là tín hiệu dừng, worker sở hữu bước trả chỗ cuối. Không thay thuật toán admission, TTL, schema hoặc account/session ownership. Trường released bổ sung tương thích với status success cũ; client mới đọc released=false để chờ, giữ đường tương thích response cũ. Để sửa đầy đủ phải phát hành Web và worker cùng thay đổi; không chỉ overlay JS.

## Kiểm thử

Môi trường trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local, CUSTOMER_AUTH_ENABLED=false, DASHBOARD_ENABLED=false; SQLite riêng trong `.tmp/early-hangup/`. Full suite thêm ADDRESSBRIDGE_MODE=off. Fixture tự bật auth/dashboard khi kiểm thử cần thiết, SDK/provider được mock; RAG test dùng kho riêng và cache có sẵn.

- `.venv\Scripts\python.exe -m pytest tests/test_voice_startup_cancel.py tests/test_account_admin.py tests/test_production_features.py tests/test_web_contract.py tests/test_admission.py -q -p no:cacheprovider --basetemp=.tmp/early-hangup/targeted --junitxml=reports/early-hangup-targeted.xml`: **57 passed**, 0 lỗi, 32.25 giây.
- `.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/early-hangup/full --junitxml=reports/early-hangup-full.xml`: **743 passed**, 0 lỗi, 2 cảnh báo deprecation từ Google SDK/Chroma, 121.81 giây.
- `node tests/test_call_start.cjs`: đạt các nhóm trước và bổ sung cleanup chia sẻ, chờ worker released=false rồi true, giữ room khi lỗi mạng, retry và token đến sau khi kết thúc không restore/khởi tạo room.
- `node tests/test_customer_account.cjs`: đạt các nhóm nhận diện, validate, lỗi, offline, guard và text lifecycle.
- `node tests/test_dashboard_customer.cjs`: 14 kiểm tra đạt.
- `node tests/test_booking_result.cjs`: đạt kết quả chỉ từ booking commit và giữ sau disconnect.
- `node tests/test_page_transition.cjs`: 7 routing checks và 4 geometry/arrival checks đạt.
- `node --check src/web/static/js/app.js`, `.venv\Scripts\python.exe -m py_compile src/livekit_agent.py src/services/dashboard_voice.py src/web/routes/livekit.py`, `git diff --check`: đạt; Git chỉ cảnh báo LF/CRLF.

Không gọi LiveKit/provider thật hoặc tạo cuộc gọi khách trên production. Chưa tái hiện bằng trình duyệt/micro thực; hồi quy mô phỏng chính xác các thứ tự hủy/claim/token/join nêu trên, không coi đó là nghiệm thu thiết bị thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

DELETE cùng URL, quyền Origin/CSRF/account/session không đổi; response giữ status và thêm boolean released. Không migration, DB/schema/seed, provider hoặc thay thuật toán admission. Không sửa reducer, persistence hay guard của SessionRunner/VoiceController. Bảo toàn thay đổi và artifact có sẵn của người dùng, không đọc/sửa env hoặc dữ liệu khách hàng. Chưa commit/push/deploy, production vẫn smooth-call-20261017-0355.

## Hạn chế còn lại và cách hoàn tác

Nếu mạng hoặc worker không phản hồi, frontend báo chưa kết thúc được cuộc gọi và giữ room để lần thử sau cleanup; không tự gỡ khóa tài khoản đang có worker sống. Khi triển khai cần maintenance/drain và phát hành cả backend Web lẫn worker, giữ provider/env hiện tại, kiểm tra thao tác vào-rồi-kết-thúc bằng thiết bị thật. Hoàn tác riêng các đoạn thay đổi của tác vụ, đồng bộ Web/worker; không reset workspace hoặc restore DB đè dữ liệu mới. Giữ báo cáo và bằng chứng kiểm thử.
