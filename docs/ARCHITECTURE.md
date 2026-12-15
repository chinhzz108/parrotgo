# Kiến trúc hiện trạng ParrotGo

Engine hiểu `model_v2` ngày 16/10/2026 là nhánh thử nghiệm cố định theo phiên, chọn bằng `NLU_ENGINE`; mặc định vẫn `legacy` cho tới nghiệm thu. Mọi lượt khách hợp lệ đi nguyên câu tới model, kết quả qua schema/source/reference validation rồi mới map/reducer/QA; không có parser dự phòng khi provider lỗi. Sự kiện nội bộ có loại riêng, không nhận từ chuỗi khách nhập. Xem [thiết kế, kiểm thử và điều kiện phát hành](MODEL_UNDERSTANDING.md). Các mô tả fast path bên dưới áp dụng engine legacy.

Kiểm thử văn bản ngày 16/10/2026: `src.testing.robustness` là adapter riêng gọi `SessionRunner`, graph, reducer và SQLite thật. Sandbox theo ca cô lập catalog/cache/settings; transport offline chặn mạng. Adapter delivery/ASR final không phát audio. Công cụ không thay HTTP, schema hoặc chính sách hội thoại. Xem [cách chạy, oracle và giới hạn độ phủ](TEXT_ROBUSTNESS.md).

Adapter AddressBridge tùy chọn ngày 16/10/2026 chạy trong map resolver, mode mặc định `off` và cố định theo phiên. Catalog Excel/tài nguyên hành chính có checksum đóng gói ngoài volume dữ liệu; gợi ý không tự xác nhận vị trí hoặc ghi booking. Reducer giữ yêu cầu sửa địa chỉ và tiến triển trong checkpoint JSON; không đổi schema SQLite/HTTP. Xem [pipeline, giới hạn request và rollback](ADDRESSBRIDGE.md).

Thay đổi Agent ngày 15/10/2026: [STT, delivery guard, deadline và checkpoint v4](AGENT_RESILIENCE.md). Tài liệu chuyên đề này mô tả phần mới hơn các mốc triển khai v3 ở dưới; migration vẫn tường minh, chưa áp dụng trên DB vận hành trong tác vụ sửa mã.

Tài liệu này mô tả code đang triển khai. [Bản đồ repo](REPO_GUIDE.md) cung cấp lệnh chạy và nơi sửa; [bộ sơ đồ cũ](../architecture_diagram.md) lưu thiết kế trước đây, có phần chưa được nối vào MVP và không thay thế mô tả này.

## Thành phần và ranh giới phụ thuộc

```mermaid
flowchart TD
    CLI[CLI] --> Runner[SessionRunner]
    Web[FastAPI routers] --> Runtime[WebRuntime: sessions, admission, TTS]
    Runtime --> Runner
    Voice[LiveKit: STT và voice controller] --> Runner
    Runner --> Graph[Core LangGraph]
    Graph --> NLU[NLU rules, mock, prompt, providers]
    Graph --> Map[Map resolver, maps client, Vietmap V4]
    Graph --> QA[QA: state, route, FAQ]
    Graph --> DB[SQLite manager]
    QA --> RAG[Chroma và embedding]
    Web --> Admission[Admission SQLite chung]
    Voice --> Admission
    Map --> Catalog[Catalog SQLite RAM]
```

Core định nghĩa state và hành vi hội thoại; service trả kết quả NLU/map/QA; adapter CLI/Web/voice quản lý cách nhận/gửi lượt. Module domain không import facade để xử lý nghiệp vụ. Router Web không import `server`; runtime được lấy từ request. Provider transport pool và cache vẫn dùng các service chung.

## Graph tám node, ba nhánh điều kiện

```mermaid
flowchart TD
    START --> Init[session_init]
    Init --> Extract[extractor]
    Extract --> NeedMap{route_after_extractor}
    NeedMap -->|cần bản đồ| Map[map_service]
    NeedMap -->|không cần| Reduce[state_reducer]
    Map --> Reduce
    Reduce --> NeedQA{route_after_reducer}
    NeedQA -->|ask_question| QA[qa_dispatcher]
    NeedQA -->|khác| Policy[action_policy]
    QA --> Policy
    Policy --> Speech[response_synthesizer]
    Speech --> Persist[persistence]
    Persist --> Outcome{route_turn_outcome}
    Outcome -->|end_turn| END
    Outcome -->|terminate_session| END
```

`state.py` là schema chuẩn. Session init đặt ngữ cảnh lượt và CRM; extractor lấy intent/slot; map giải địa chỉ; reducer hợp nhất kết quả, xử lý confirm/deny và readiness; QA trả lời theo state/route/FAQ; policy chọn hành động; synthesizer render lời thoại TTS; persistence lưu giao dịch. Hai kết quả cuối graph cùng đến END nhưng state phân biệt lượt tiếp theo và phiên terminal.

Reducer là nơi quyết định slots/revision/readiness. Policy chỉ đọc state. Các node trả partial update cho graph; không tự ý sửa state được chia sẻ giữa phiên.

Xác nhận địa chỉ nhiều ý ở engine legacy có binding nội bộ theo lượt `turn_address_confirmation` (target, booking_revision, response_id), tách khỏi danh sách slot được cập nhật. Binding chỉ được tạo sau extraction nguyên lượt khi có mệnh đề đồng ý rõ ràng và câu hỏi phù hợp; session init/extractor đặt lại mỗi lượt, checkpoint cũ thiếu trường được đọc như không có binding. Reducer kiểm tra binding với câu hỏi hiện hành; engine model_v2 tiếp tục dùng references. Không thêm trường HTTP hoặc cột SQLite. Xem [hành vi hội thoại](CONVERSATION_BEHAVIOR.md).

## Một lượt CLI, Web và voice

- CLI gọi `SessionRunner.handle_turn`, chạy graph và persistence rồi trả lời. `stdout` dành cho lời thoại; log/debug của runner dùng `stderr`.
- Web tạo runner riêng mỗi phiên, lưu history và khóa trong runtime. Handler turns khóa theo phiên, kiểm tra lease/terminal, chạy runner qua thread rồi trả booking state và latency.
- Voice dùng STT và voice controller, chuẩn bị lượt với graph không persistence trước khi commit. Version/turn guard và khóa runner ngăn lượt bị hủy hoặc executor muộn ghi đè state/booking. Worker chỉ nhận room có reservation hợp lệ.
- Booking chỉ thành `booked` sau commit. Khi commit lỗi, node phản ánh lỗi và giữ đường thử lại; không gửi xác nhận thành công trước giao dịch.

`SessionRunner` gắn DB riêng; không dùng một manager mutable toàn cục để chuyển database giữa phiên. Test và công cụ nghiệm thu có DB tách khỏi vận hành.

## NLU và bản đồ

NLU xử lý điều khiển hội thoại và ngữ cảnh câu hỏi đã trình bày trước suggestion, câu hỏi thông tin, address dialogue và fast path. Câu nhiều ý đi qua extraction toàn lượt; live giữ nguyên lời khách và gọi provider một lần theo chính sách retry hiện có. Nhánh live xác thực cấu hình trước focused-address fallback, giữ cooldown và validate response/source. Lỗi timeout/rate limit/provider/JSON được chuyển thành mã lỗi ổn định, không lộ response chứa thông tin riêng.

QA trả từng câu hỏi theo thứ tự trên state sau reducer. Response planner tách việc đặt xe còn chờ khỏi câu hỏi đã trình bày; response_plan có các đoạn đáp án và tối đa một đoạn hỏi. Đề xuất chưa được mời chọn được hoãn riêng. Voice/Web Speech theo dõi câu hỏi đã phát, response_id và revision; tốc độ phiên mặc định 1.0, hỗ trợ 0.85 khi khách yêu cầu. Xem [hành vi hội thoại và API bổ sung](CONVERSATION_BEHAVIOR.md).

Package maps chia fixture, normalization, candidates và client. Client chọn mock/live; live giữ adapter Vietmap V4. Catalog địa danh được tra trước provider. Provider nhận nguyên địa chỉ trước, tối đa một truy vấn giản lược khi không tìm thấy hoặc chỉ thấy hành chính; phân loại đầu vào luôn dùng địa chỉ gốc. Ưu tiên ứng viên khớp đủ tên/số nhà, giữ thứ tự provider khi cùng mức; nhiều tỉnh/thành chưa rõ phải hỏi lại. Không dùng tâm phường làm địa chỉ đặt xe. Cache dùng query/cấu hình phù hợp. Các facade cũ xuất lại cùng class/hàm/singleton, không sở hữu state thứ hai.

## Phiên, admission và vòng đời Web

`create_app(runtime=None)` nhận runtime tiêm vào hoặc tạo runtime mới. Session dict, TTS cache/ticket và HTTP client thuộc runtime; admission mặc định dùng store chung để Web/voice cùng đếm chỗ.

- Web giữ lease khi tạo phiên, heartbeat/lượt gia hạn, kết thúc trả lease; lỗi khởi tạo phải trả chỗ.
- Token LiveKit giữ reservation `pending_voice` trong 60 giây; lỗi ký token trả reservation. Worker claim/gia hạn voice, rồi trả chỗ khi job kết thúc.
- Hủy reservation ghi lifecycle `ended` cả khi worker đã claim `voice`; Web chỉ trả chỗ `pending_voice`, còn worker tự dừng và trả chỗ voice. Response giữ `status` và bổ sung `released` để frontend chờ cleanup trước lần gọi tiếp. Worker theo dõi lifecycle khi chờ khách đầu tiên và nhận ngắt kết nối từ giai đoạn khởi động, tránh giữ chỗ khi khách kết thúc ngay.
- Heartbeat worker mặc định mỗi 30 giây; lease voice hết hạn khi không được gia hạn trong 120 giây. Lease Web hết hạn sau 10 phút không gia hạn.
- Lifespan tạo HTTP client TTS dùng lại, chạy dọn phiên mỗi 30 giây. Không dọn phiên đang giữ khóa lượt. Shutdown hủy task dọn và đóng client.
- Ticket TTS là token ngẫu nhiên, TTL 60 giây, dùng một lần. URL không chứa lời thoại. Cache audio chỉ áp dụng lời thoại tĩnh theo điều kiện hiện có; upstream được đóng sau streaming/lỗi/hủy.

Web session nằm trong RAM, không khôi phục sau restart và không chia sẻ giữa nhiều Uvicorn worker. Admission SQLite yêu cầu volume chung và cùng đường dẫn trên một VPS.

Khách chỉ đăng nhập bằng tên và số điện thoại qua `POST /api/customer-auth/contact`. Unicode NFC, khoảng trắng và chữ hoa/thường của tên được chuẩn hóa nhưng giữ dấu; số `+84` tương đương `0`. Cặp chuẩn hóa có khóa duy nhất, được tìm/tạo trong giao dịch; mỗi đăng nhập cấp cookie HttpOnly/CSRF riêng 12 giờ. Không có OTP: ai biết cặp thông tin có thể đăng nhập; đổi tên với cùng số tạo tài khoản khác. Giới hạn đăng nhập 60 lần/IP và 20 lần/cặp trong 5 phút; vượt ngưỡng trả 429. Google chỉ còn cho operator; OAuth khách và sửa hồ sơ trả 410.

Migration v5 bổ sung định danh contact mới, khóa tài khoản, metadata kết nối, audit quản trị, quan sát và phiên nghe. Phiên khách cũ bị thu hồi; hồ sơ/lịch sử cũ giữ nguyên, không tự gộp hoặc cấp quyền theo tên/số trùng. Cột `google_sub` còn để tương thích dữ liệu cũ, contact mới dùng `contact-v2:<uuid>`. Admission SQLite giữ ánh xạ tài khoản duy nhất với lease trong cùng giao dịch kiểm tra sức chứa, áp dụng cả reservation/callback. Worker kiểm tra tài khoản sở hữu lease; hết hạn/release không cho worker cũ gia hạn. Quyền điều khiển/restore cuộc gọi còn gắn với hash phiên đăng nhập đã tạo cuộc gọi.

`dashboard_admin.py` sở hữu truy vấn tài khoản, chỉ số, IP/thiết bị và grant nghe; `routes/admin.py` kiểm tra operator/Origin/CSRF/idempotency. Khóa tài khoản chặn đăng nhập và cấp chỗ gọi mới, giữ cuộc gọi hiện tại. Metadata kết nối giữ 30 ngày, dọn định kỳ. `TRUSTED_PROXY_NETWORKS` mặc định rỗng; launcher/Compose tắt xử lý proxy của Uvicorn, chỉ service metadata đọc X-Forwarded-For từ peer tin cậy. Không dùng IP làm danh tính.

Nghe trực tiếp dùng participant `monitor-<uuid>`: JWT ban đầu không publish/subscribe/data; worker xác minh DB và phiên operator trước khi mở quyền subscribe. Lease nghe 30 giây, giao diện gia hạn 10 giây; worker và Web đối chiếu tối đa mỗi 5 giây để thu hồi khi hết hạn, dừng nghe, logout hoặc kết thúc cuộc gọi. API LiveKit lỗi được retry độc lập với outbox/booking. Không ghi audio; nghe không đổi claim hoặc tắt bot. Chỉ số lấy từ dashboard, audit_trail, presence và admission; latency chưa có mẫu trả null. Heartbeat worker hiện theo phòng đang xử lý, chưa phải probe worker idle.


## Persistence, FAQ và deployment

Quy trình CI mới chạy test offline trước build/publish; image main đã qua kiểm tra nhạc chờ được quảng bá tag `deploy-main`. Poller VPS tùy chọn chạy bằng systemd, pin digest, maintenance Caddy, drain admission, dừng writer, backup/migration tường minh và kiểm tra health trước mở lại. Không startup migration trong ứng dụng, không rollback DB tự động; lỗi triển khai giữ maintenance và trạng thái chặn. Xem [tự động triển khai ai20k](AUTODEPLOY_AI20K.md). Thiết lập host chưa được thực hiện trong repo.

Tài khoản khách dùng `customer_accounts.account_id` tách khỏi số liên hệ. DAL legacy vẫn giữ khóa nội bộ `google:<account_id>` trong `customer_phone` để tương thích CRM/favorites; tên prefix không còn biểu thị phương thức đăng nhập. `contact_phone` trong session/booking giữ số thực tại thời điểm gọi/đặt xe. Không tự gán account cho lịch sử legacy. Xem [triển khai VPS](DEPLOYMENT_VPS.md) và [quản trị](DASHBOARD.md).


Văn bản được ghi vào inbox/transcript SQLite trước ACK HTTP. Worker đưa từng tin khi bot phụ trách vào cùng VoiceController và guard SessionRunner; khi tiếp quản, văn bản chỉ hiện cho operator. SSE chỉ thông báo invalidation, transcript đọc qua API được cấp quyền. Worker không phục hồi audio/lượt đang xử lý khi process chết; dữ liệu đã commit còn nguyên.

Dashboard tùy chọn nối DAL SQLite qua service đăng nhập/booking và router vào `WebRuntime`. Migration tường minh v2 bổ sung phiên, lời mời callback, presence, command completion và idempotency. Outbox được phát sang Redis Streams; worker đối chiếu command/version/token trong SQLite trước đổi quyền âm thanh và ACK. SSE nhận bù từ DB. Adapter dashboard voice tách vòng đời phòng khỏi graph, invalidate bot trước tiếp quản, giữ STT từng track và tạo phòng callback liên kết cùng hồ sơ. Khi dashboard tắt, runtime giữ hành vi cũ. Xem [cách chạy, migration và giới hạn nghiệm thu dashboard](DASHBOARD.md).

SQLite lưu session, message, booking, audit và CRM bằng giao dịch; Chroma lưu FAQ với manifest embedding. FAQ cần approved, nguồn/phiên bản, scope phù hợp và mức liên quan đủ; câu trả lời không được tạo ra từ thiết kế chưa triển khai.

Docker Compose chạy service RAG nội bộ một process trước Web/voice và chờ `/ready`. Service giữ model/index nóng, theo dõi JSON operator trong `data/rag/policy_faqs.json`, xây và warm collection theo revision trước khi đổi active atomic. Web/voice dùng adapter HTTP; local không có RAG_SERVICE_URL giữ adapter Chroma cũ. Xem [quy trình chuyển đổi, cập nhật và rollback](RAG_SERVICE.md). Seed image ở `/opt/parrotgo/policy_faqs.json` chỉ dùng khi chuẩn bị nguồn, không ghi đè file operator.

Tài liệu chuyên đề: [tư vấn đặt xe](BOOKING_ADVICE.md), [độ trễ](VOICE_LATENCY.md), [ngắt lời](VOICE_INTERRUPTION.md), [nghiệm thu](ACCEPTANCE_TESTING.md). Các quy tắc dịch vụ trong [rag.md](../rag.md) là tài liệu chính sách; dữ liệu retrieval thực tế nằm ở FAQ seed/index, không tự nạp từ mọi file Markdown.

SSE dashboard/khách mới đồng bộ bằng checkpoint trước khi tải view, tránh phát lại toàn outbox cũ; reconnect giữ replay theo Last-Event-ID. Frontend gộp invalidation, giữ DOM theo ID và tải transcript tăng dần có đọc lại interim. Các route truy vấn view/presence/auth realtime chạy DB trong thread để tránh chờ khóa SQLite trên event loop. FAQ bootstrap giữ kho cũ và báo policy lệch seed; cập nhật chọn lọc là thao tác CLI tường minh, xem [OPERATIONS.md](OPERATIONS.md).

Trang `/gioi-thieu` là HTML/CSS tĩnh do pages router phục vụ, không tạo phiên, gọi OAuth hay tải LiveKit. Caddy rewrite domain `c4-app-t016.parrotgo.me` gốc tới landing này; CTA mở `call.parrotgo.me`. Backend `/` vẫn là trang gọi để giữ tương thích local; dashboard ở domain riêng. Trang gọi dùng biểu mẫu tên/số và một nút bắt đầu: frontend tự nhận diện contact trước khi cấp token, micro bật mặc định, có nút chuyển sang nhập chữ nếu micro lỗi. Phiên hiện có điền sẵn biểu mẫu; đổi thông tin nhận diện lại qua API contact, không sửa hồ sơ cũ. Hỗ trợ tổng đài ở cuối vùng gọi/khung chuẩn bị. Cookie khách giữ host-only; cơ chế admission, quyền truy cập và giao dịch booking không đổi.

Phục vụ toàn quốc Việt Nam, chỉ đặt ô tô bốn/bảy chỗ. Kết quả thành công có mã booking cùng giao dịch; worker theo dõi riêng lời chốt và ACK kết quả, UI giữ kết quả khi ngắt phòng. Xem [chốt booking](BOOKING_COMPLETION.md). Ngắt lời, executor map ba worker và cơ chế gốc/alias có xác nhận vẫn giữ tại [VOICE_UPGRADE](VOICE_UPGRADE.md). Source ứng dụng đã được hợp nhất vào main và phát hành qua GHCR lên VPS ngày 17/10/2026; autodeploy được bật lại sau xác minh, xem [báo cáo](changes/2026-10-17-1458-deploy-main-autodeploy.md).
