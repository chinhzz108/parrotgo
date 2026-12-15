# Sửa hội thoại, ngắt lời và triển khai bản sửa trên VPS

Thời điểm: 15/10/2026 15:25 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu sửa ngay các lỗi đã phân tích: lời chào không được trả lời, ngắt lời kém ổn định, bổ sung địa chỉ nhưng vẫn nghe xác nhận cũ, “đi chơi” bị hiểu sai, Hồ Tây và giới hạn 100 km, lời thoại chưa nhất quán. Tiếp nối [báo cáo phân tích](2026-10-15-1500-ra-soat-loi-hoi-thoai-production.md); người dùng đã cho truy cập VPS và yêu cầu thực hiện sửa.

## Hành vi trước và sau

- Lời chào được nhận diện trước extraction địa chỉ và chuyển QA trả “Em nghe rõ ạ”, rồi nối câu hỏi còn chờ. Không còn bị guard unclear/chit_chat sau ngắt lời nuốt mất. Hỗ trợ “alo”, “a lô?”, “xin chào”, “chào em ạ”, “em ơi”; không cập nhật slot hay xác nhận booking. Planner giữ lời đáp chào cả khi đang hỏi bổ sung địa chỉ.
- LiveKit SDK trước còn được cấu hình interruption theo VAD và speech cho tự ngắt, song song controller. Hiện SDK interruption tắt, speech allow_interruptions=false, controller chủ động session.interrupt(force=true). Đặt discard_audio_if_uninterruptible=false để STT vẫn nhận audio khách trong lúc bot nói. Giữ final guard, lệnh dừng, duck/pause, token/version và delivery guard; không đổi VAD/endpoint/provider/model.
- Nhận thêm tiền tố bổ sung “tôi bổ sung là…”, “nói thêm…”, “địa chỉ đó ở…” khi làm sạch địa chỉ và quyết định carry. Ca controller với runner thật chứng minh ngắt câu xác nhận Vincom rồi bổ sung Ocean Park sẽ tra lại, tăng revision và chỉ phát kết quả Ocean Park cần xác nhận; không mang tên Bà Triệu từ kết quả bot vào query mới.
- “Đi chơi” luôn vào luồng hỏi hoạt động/khu vực, kể cả OUTING_ENABLED=false; không tra địa chỉ “chơi” hay xác nhận Vincom vì câu này. Cờ chỉ còn điều khiển catalog gợi ý POI. Khách nói điểm đến rõ sẽ rời luồng tư vấn. Catalog vẫn tắt trên production, nên sau khi hỏi hoạt động/khu vực, bot có thể xin điểm đến cụ thể thay vì đưa tên POI chưa nghiệm thu.
- “Đi Hồ Tây”, “đi đến Hồ Tây ở Hà Nội”, “tới Hồ Tây” được bỏ động từ, chọn destination và replace thay vì lấy focus điểm đón/augment địa điểm cũ. Hà Nội tiếp tục thuộc vùng phục vụ; câu hỏi “Hồ Tây ở Hà Nội có được không?” và giới hạn 100 km được trả từ policy hiện hành.
- FAQ trả nội dung bán kính/quanh Nhà Quốc hội bị thay bằng policy bảy tỉnh, tránh nguồn operator cũ ghi đè policy. Không sửa seed hoặc FAQ runtime. Kiểm tra thêm collection active trên VPS có 185 FAQ, không có ID chứa nội dung “100 km”, “100km” hoặc Nhà Quốc hội theo phép tìm đã chạy; chưa tìm ra nguồn lịch sử của câu trong ảnh. Không tuyên bố đã xác định root cause của câu ảnh.
- Thống nhất giới thiệu ParrotGo, lời chào Web/LiveKit hỏi điểm đón, bỏ Xanh SM trong QA danh tính. Rút gọn câu xác nhận địa chỉ tự ghép, support_choice và missing_reference để mỗi lượt hỏi một nội dung. Giữ thông báo đã lưu yêu cầu sau commit, không tự nói đã điều tài xế.

## File/module đã thay đổi

- `src/services/utterance.py`, `nlu/extractor.py`, `qa_dispatcher.py`, `response_planner.py`: nhận lời chào, trả lời theo ngữ cảnh, danh tính và chốt policy FAQ.
- `src/services/address_inputs.py`, `address_refinement.py`, `service_area.py`: điểm đến rõ, bổ sung địa chỉ và câu hỏi phạm vi.
- `src/services/outing.py`: tách luồng hỏi nhu cầu luôn có khỏi catalog còn được bật bằng cờ.
- `src/services/voice_controller.py`, `src/livekit_agent.py`: một controller sở hữu ngắt lời, giữ STT nhận audio, cải thiện carry và câu recovery.
- `src/services/templates.py`, `src/web/routes/sessions.py`: lời thoại ngắn, nhất quán.
- `tests/test_bot_conversation_fixes.py`, `tests/test_voice_controller.py`: hồi quy qua NLU/QA/planner, runner, map mock và controller.
- Cập nhật [hành vi hội thoại](../CONVERSATION_BEHAVIOR.md), [ngắt lời](../VOICE_INTERRUPTION.md), [rollout tính năng](../VOICE_UPGRADE.md). Giữ thay đổi OPERATIONS và báo cáo/bằng chứng phân tích có sẵn từ lượt trước.
- Bằng chứng tại [reports/bot-fixes-20261015](../../reports/bot-fixes-20261015/); file tạm và script đóng gói/rollout tại `.tmp/bot-fixes/`.

## Quyết định kỹ thuật và lý do

Reducer vẫn quyết định slots/revision/readiness. Service trả đề xuất; lời chào không được trở thành confirm. Không bỏ token/version guard để đổi lấy tốc độ ngắt. Không fallback provider live sang mock. Mặc định alias/map parallel/catalog vẫn tắt vì chưa có số đo audio/provider live; sửa câu “đi chơi” bằng luồng xác định độc lập với catalog.

Bản sửa VPS dùng image bổ sung từ đúng digest production cũ, COPY source src đã đối chiếu hash, compileall, không tải dependency hay build lại model. Không ghi file code trực tiếp vào container đang chạy; không commit/push khi người dùng chưa yêu cầu. Label hotfix phân biệt source có thay đổi chưa commit với revision base.

## Kiểm thử

Python `.venv/Scripts/python.exe`, PYTHONUTF8=1; LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, DB riêng dưới `.tmp/bot-fixes/`, đặt trước import. Pytest dùng `-q -p no:cacheprovider --basetemp=.tmp/bot-fixes/<vòng>`.

- Toàn suite sau sửa lần đầu: **446 đạt**, 2 dependency warnings, 52,60 giây; [full1.txt](../../reports/bot-fixes-20261015/full1.txt).
- Nhóm hồi quy mới/controller: **48 đạt**, 7,61 giây; [target1.txt](../../reports/bot-fixes-20261015/target1.txt).
- Toàn suite sau thêm hồi quy: **462 đạt**, 2 warnings, 54,09 giây; [full2.txt](../../reports/bot-fixes-20261015/full2.txt).
- Cuối cùng `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/bot-fixes/final`: **464 đạt, 0 lỗi**, 2 warnings google-genai/Chroma, 52,93 giây; [final.txt](../../reports/bot-fixes-20261015/final.txt). Không xóa/skip assertion cũ.
- `node --test tests/test_dashboard_refresh.cjs tests/test_dashboard_events.cjs tests/test_dashboard_customer.cjs tests/test_dashboard_actions.cjs tests/test_customer_account.cjs`: **5 đạt**, 0 lỗi; [frontend.txt](../../reports/bot-fixes-20261015/frontend.txt). `node --check src/web/static/js/app.js`: đạt.
- SDK AgentSession nhận đúng cấu hình manual với interruption=false/discard_audio=false trong local và image Linux. Kiểm tra image bằng container `--network none`, mode mock và DB tạm: 127 hash source khớp, greeting/outing/Hồ Tây/policy/SDK guard đạt. Lần preflight đầu bị PowerShell chuyển câu tiếng Việt qua stdin thành sai encoding nên thiếu outing_event; đặt OutputEncoding UTF-8 rồi chạy lại đạt, không sửa logic để né assertion.
- [Manifest source](../../reports/bot-fixes-20261015/source-manifest.json) vẫn khớp source sau test/build. `git diff --check`, kiểm tra báo cáo và liên kết tài liệu đạt trước bàn giao.
- Không gọi STT/TTS/LLM/Vietmap live để nghiệm thu; chưa đo waveform, p50/p95 tại loa hay nhiễu người bên cạnh. Worker registration/health không được coi là nghiệm thu thoại.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP/OpenAPI, schema SQLite, seed, provider/model hay lệnh chạy. Không migration. Cấu hình OUTING_ENABLED vẫn false nhưng ý nghĩa được thu hẹp thành catalog; luồng hỏi nhu cầu không còn bị cờ tắt. Không bật alias hoặc map parallel.

Triển khai thực tế hoàn tất lúc **15:25 ngày 15/10/2026**:

- Image cả Web/agent/RAG: `parrotgo-hotfix:conversation-20261015-63e3accb5bc3`, image ID rút gọn `f9bbdd753b28`. Base `ghcr.io/nvuoc/parrotgo@sha256:5cdbf6fb613698198555ad5eb0e394f4e57345478efbc8a06402234604c10f88`.
- Gói source riêng `/home/nvuoc/parrotgo-hotfix-20261015-63e3accb5bc3`; không sửa checkout host vốn có thay đổi của người dùng.
- Dùng khóa deploy chung, tạm dừng timer, maintenance tại Caddy kiểm tra HTTP 503, admission **0 lease** trước dừng writer. Backup SQLite bằng API sau dừng writer, verify integrity/FK đạt, không rollback DB.
- Backup mới `conversation-hotfix-20261015-082343-603834.sqlite3` trong backup volume hiện có. Snapshot Caddy `/var/lib/parrotgo-autodeploy/caddy-hotfix-20261015-082343-603834.txt`; backup cấu hình riêng giữ trên VPS quyền 600, không đưa nội dung vào repo/chat.
- Sau health và 30 giây kiểm tra ổn định: cập nhật duy nhất PARROTGO_IMAGE trong `.env` host để pin image mới, phục hồi Caddy, bật lại timer. HTTPS call trả 200; Web/RAG healthy, worker có log đăng ký LiveKit, chưa thấy traceback từ lúc khởi động. Kiểm tra rule thực trong worker cho chào/đi chơi/Hồ Tây/bổ sung Ocean Park đạt mà không gọi provider.
- State poller phase ready; giữ `image` là upstream digest làm con trỏ so sánh, ghi `manual_image`, `manual_base`, `manual_backup` riêng. Do đó tick cùng upstream không ghi đè hotfix; một digest upstream mới sẽ thay nó theo quy trình thông thường. Không đổi script autodeploy đã cài.

## Hạn chế còn lại và cách hoàn tác

Người dùng cần tải lại trang và bắt đầu cuộc gọi mới để nghe bản sửa. Chưa kiểm tra bằng micro/loa thật, chưa loại trừ worker đăng ký trên host LiveKit khác. Không có trace phiên ảnh nên nguồn câu 100 km lúc 14:49 còn chưa xác định; guard policy mới ngăn FAQ bán kính cũ đi qua đường QA đã sửa, không phải chứng minh mọi nguồn phát lịch sử đã được tìm thấy.

Catalog vui chơi/alias/map parallel vẫn chưa nghiệm thu live và vẫn tắt. Luồng cơ bản có thể hỏi hoạt động/khu vực rồi xin nơi đến cụ thể. Bộ nhận diện câu ngắn/bổ sung có phạm vi hữu hạn; không cam kết hiểu mọi câu hoặc phân biệt giọng người bên cạnh.

Source chưa commit/push theo yêu cầu repo. Cần đưa thay đổi này vào release tiếp theo để digest upstream mới không làm mất hotfix; manifest/label đã lưu để đối chiếu.

Hoàn tác runtime là một đợt maintenance/drain mới: giữ khóa deploy/timer, chờ hết lease, dừng writer, pin lại base image trên, khởi động và kiểm tra health/worker rồi mới mở Caddy. Chỉ đổi image, không phục hồi DB vì tác vụ không đổi schema; không chép đè `.env` bằng toàn bộ backup nếu có cấu hình mới độc lập. Hoàn tác local theo từng hunk của tác vụ; bảo toàn thay đổi/báo cáo trước đó, outputs chưa theo dõi và bằng chứng. Không reset toàn repo, không xóa volume/image/backup cũ.
