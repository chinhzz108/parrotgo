# Kiểm toán AI Agent: code không tham gia runtime và độ bền cuộc gọi thực tế

Thời điểm: 15/10/2026, bắt đầu tổng hợp lúc 15:51, Việt Nam (UTC+7).
Mốc source được kiểm tra: `9685ee208f1947bca9bcec9af8acb18599a52018`.

## Yêu cầu và mục tiêu

Đọc và phân tích phần AI Agent để tìm code thừa/chưa kích hoạt và các điểm ảnh hưởng cuộc gọi có tiếng ồn, nhiều người nói, nói nhỏ/chậm/ngắt quãng, mạng chập chờn, gọi lại, phản hồi chậm hoặc audio thiếu liền mạch. Đây là tác vụ phân tích; không triển khai sửa nghiệp vụ, đổi cấu hình hoặc deploy.

Phạm vi: kiểm tra cấu trúc AST và quan hệ import của **106 file Python / 14.924 dòng** trong `src/`; đối chiếu sâu nhóm AI gồm **65 file / 10.502 dòng** (core/state/graph/nodes, NLU, maps, QA/RAG, lời thoại, controller, worker, runner, persistence/cache), cộng adapter Web/LiveKit, dashboard voice/text và `app.js`. Các con số là kích thước source, không phải coverage. [Danh mục toàn src](../../reports/agent-audit-20261015/static-scan.json), [phạm vi AI và adapter](../../reports/agent-audit-20261015/scope.json).

Đọc kiến trúc, tài liệu thoại/hội thoại và báo cáo ngày 13–15/10 liên quan để không ghi lại lỗi đã sửa như lỗi hiện hành. Đối chiếu SDK cài local: LiveKit Agents/Azure/Silero **1.8.6**, gồm ngữ nghĩa chờ playout, pause và sự kiện STT. Không đọc `.env`, database khách hoặc transcript khách; mọi probe dùng dữ liệu tổng hợp và DB riêng.

## Hành vi trước và sau

Hành vi runtime trước/sau tác vụ **giữ nguyên**. Kết quả là danh sách phát hiện có vị trí code, kịch bản, bằng chứng và hướng xử lý. Bộ test hiện có đạt **464/464**, nhưng 13 probe Python bổ sung và một probe handler JavaScript cho thấy test hiện tại chưa bao phủ nhiều điều kiện thực tế.

Phân biệt bằng chứng:

- **Tái hiện offline:** đã chạy trực tiếp code hiện tại, SDK được stub nếu cần; có assertion ghi nhận khoảng trống đang tồn tại. Không phải test chứng minh hành vi mong muốn đã được sửa.
- **Đường code:** chuỗi gọi/điều kiện được đối chiếu trong repo, chưa chạy E2E với phòng LiveKit thật.
- **Rủi ro thực địa:** có thiếu sót thiết kế liên quan, nhưng tần suất/mức độ trên micro, loa, mạng và giọng thật chưa đo.

### Kết luận chính và ưu tiên

Chưa đủ bằng chứng nghiệm thu Agent cho môi trường cuộc gọi thực tế. Phần kiểm soát state/commit đã có nhiều bảo vệ tốt; rủi ro lớn còn nằm ở nhận lượt, xác định khách đã nghe, vòng đời cuộc gọi và thời gian chờ. Không phát hiện bằng chứng mới cho phép kết luận lượt bị hủy chắc chắn ghi đè booking; các guard hiện có phải được giữ.

| ID | Ưu tiên | Phát hiện | Bằng chứng |
|---|---|---|---|
| F01 | P1 | STT chỉ có partial có thể làm bot im lặng không hồi phục | Tái hiện offline |
| F02 | P1 | Tắt loa LiveKit không vô hiệu delivery guard phía worker | Python + handler JS |
| F03 | P1 | SQLite đồng bộ chặn event loop đang xử lý âm thanh | Code + mô phỏng commit chậm |
| F04 | P1 | Nói tiếp lúc core chưa commit có thể mất nửa đầu yêu cầu | Tái hiện offline |
| F05 | P1 | NLU live xóa số khách thực khi cùng lượt có câu hỏi | SDK stub, chạy postfilter thật |
| F06 | P1 | Gọi lại không khôi phục checkpoint; idempotency chỉ trong phiên | Tái hiện runner + đường token/DB |
| F07 | P1 | Phiên booked/canceled chưa tự kết thúc phòng và trả admission | Controller + đường worker/UI |
| F08 | P1 | Chưa phân biệt giọng khách và người nói nền trên cùng micro | Rủi ro thực địa, thiếu cơ chế |
| F09 | P2 | Chưa có deadline toàn lượt; filler chỉ che được một phần thời gian chờ | Đường code |
| F10 | P2 | TTS từng đoạn tuần tự tạo điểm chờ mới giữa các đoạn | Đường code, chưa đo tại loa |
| F11 | P2 | Im lặng lặp dẫn đến hỏi hỗ trợ lặp, không có ngân sách escalation | Tái hiện 5 timeout |
| F12 | P2 | Lời chào hỏi điểm đón nhưng checkpoint chưa có focus đó | Tái hiện offline |
| F13 | P2 | Địa điểm local chưa verified vẫn có thể được dùng trước live map | Tái hiện catalog tổng hợp |
| F14 | P2 | Confidence NLU không tham gia quyết định; value chưa được ràng buộc đủ với source | Tái hiện validator |
| F15 | P2 | Callback audio không mang guard response/handle tại controller | Callback tiêm trễ mô phỏng |
| F16 | P2 | Metric useful_audio đếm nhiều đoạn của cùng lượt | Tái hiện offline |

P1: nên xử lý trước nghiệm thu rộng vì có thể làm mất thông tin, nhận sai xác nhận, treo hội thoại hoặc chiếm hết chỗ gọi. P2: ảnh hưởng độ tự nhiên, khả năng phục hồi, chất lượng dữ liệu hoặc phép đo. Đây là ưu tiên kỹ thuật trong repo, không phải thống kê sự cố production.

### F01 — Partial không có final có thể làm bot im lặng vô hạn

Vị trí: [on_transcript](../../src/services/voice_controller.py#L208), [on_speech_end](../../src/services/voice_controller.py#L194), [_schedule_endpoint](../../src/services/voice_controller.py#L262), [arm_answer_wait](../../src/services/voice_controller.py#L523), [worker transcript handler](../../src/livekit_agent.py#L264).

`on_speech_start` hủy answer timer; partial tiếp tục hủy endpoint. Khi khách dừng nói mà không có final, `_schedule_endpoint` không tạo task vì `final_parts` trống. Recovery chỉ được lên lịch nếu đang overlapping/interrupted. `arm_answer_wait` cũng không chạy khi `partial` còn dữ liệu. Worker chưa nối sự kiện `user_transcription_timeout` vào một hành vi phục hồi ứng dụng.

Probe giảm answer timeout xuống 40 ms, chờ 120 ms: partial còn nguyên, không answer/recovery timer hoạt động, không gọi core, không audio. Đây là trạng thái không có đường timer tự thoát; khách phải phát sinh thêm sự kiện mới. SDK có cơ chế xử lý lỗi/retry riêng, vì vậy không kết luận SDK hoàn toàn không retry; khoảng trống nằm ở state và UX của controller sau khi transcript không hoàn tất.

Hướng sửa: watchdog cho mỗi utterance/STT generation, hết hạn thì giải phóng partial có kiểm soát, giữ slots, phát lời xin nhắc lại hoặc đưa sang nhập/chuyển người. Không tự commit partial. Test mất final, final đến sau timeout và reconnect STT.

### F02 — Server phát xong không đồng nghĩa khách nghe được câu xác nhận

Vị trí: [đánh dấu question_delivered](../../src/services/voice_controller.py#L479), [nút tắt loa](../../src/web/static/js/app.js#L1064), [data handler phía worker](../../src/livekit_agent.py#L288), [voice prepare guard](../../src/cli/runner.py#L147).

LiveKit dùng `await SpeechHandle` rồi đặt `question_delivered=True`. Nút loa chỉ đặt `remoteAudio.muted`, gọi `stopBotSpeaking()` cho trạng thái local; không báo mute/delivery cho worker. Worker chỉ nhận clock ping và input_mode. Tương tự, autoplay bị chặn chỉ hiện thông báo local.

Probe chạy nguyên body handler JS: audio đã muted, **0 message** báo worker. Probe server cho playout handle hoàn tất trong trạng thái client muted mô phỏng: worker vẫn coi câu hỏi đã delivered và phân loại “vâng” là nội dung xác nhận. Chưa chạy booking E2E trên trình duyệt thật; bằng chứng cho thấy giả định đầu vào của guard không bao phủ mute/autoplay.

Hướng sửa: đồng bộ trạng thái output khả dụng và ACK delivery theo response/revision; mute, autoplay lỗi hoặc mất remote track phải vô hiệu ACK. Giữ guard SQLite/revision hiện tại. ACK trình duyệt vẫn không chứng minh vật lý người nghe đã nghe, nhưng phải chặn được các trạng thái ứng dụng biết chắc là không phát.

### F03 — DB đồng bộ có thể làm giật âm thanh và chậm ngắt lời

Vị trí: [commit trực tiếp trong coroutine](../../src/services/voice_controller.py#L374), [runner commit dưới lock](../../src/cli/runner.py#L165), [SQLite connection](../../src/db/sqlite_manager.py#L109), [lưu transcript trong callback](../../src/livekit_agent.py#L230), [dashboard poll](../../src/services/dashboard_voice.py#L194).

Chuẩn bị graph đã chạy qua thread, nhưng commit, một số snapshot/admission và nhiều thao tác dashboard/transcript vẫn chạy đồng bộ trên event loop. SQLite booking dùng timeout mặc định của `sqlite3.connect`; dashboard dùng timeout 10 giây. Khi chờ writer lock, audio feed, VAD/STT callbacks, duck/pause, filler và heartbeat trong cùng job process đều bị chậm.

Probe thay commit bằng thao tác đồng bộ chậm 120 ms: timer hẹn 10 ms thực chạy khoảng 130–140 ms. Đây là mô phỏng I/O chậm, không phải số đo SQLite production hay độ giật audio thật.

Hướng sửa: đưa I/O đồng bộ khỏi audio loop bằng worker/thread có thứ tự; giữ việc kiểm tra epoch/version và persist trong cùng vùng khóa runner. Đặc biệt không chỉ `to_thread` rồi bỏ fencing/cancellation, vì thread cũ vẫn sống. Kiểm thử thật với SQLite writer lock, transcript dày và cuộc gọi đang ngắt lời.

### F04 — Mất phần đầu khi khách nghỉ rồi nói tiếp

Vị trí: [continuation](../../src/services/voice_controller.py#L67), [giữ current_input lúc ngắt](../../src/services/voice_controller.py#L245), [ghép carry_input](../../src/services/voice_controller.py#L297), [xóa carry sau commit](../../src/services/voice_controller.py#L378).

Khi lượt cũ đang prepare, lời mới làm hủy token và giữ input cũ. Tuy nhiên chỉ ghép nếu câu mới khớp danh sách tiền tố trong `continuation()`. Câu tiếp tự nhiên “đến Lăng Bác” không khớp. Probe: input chưa commit “đón tôi ở Ga Hà Nội”, sau đó “đến Lăng Bác”; core chỉ nhận câu sau. Nếu commit lượt mới thành công, carry bị xóa. Điểm đón của phần đầu chưa từng được lưu.

Đây là tình huống khách nói chậm hoặc STT chia câu. Endpoint thường 650 ms và chỉ kéo 2,5 giây với vài từ kết thúc đặc biệt, không phải hiểu ngữ nghĩa mọi câu dang dở. Hướng sửa: quản lý utterance/continuation bằng trạng thái và phân biệt thêm ý/sửa/thay toàn bộ, giữ dữ liệu chưa commit đến khi quyết định rõ; bổ sung test tiếp câu không có “nhưng/thêm/đổi”.

### F05 — Mất số khách trên nhánh live dù provider trả đúng

Vị trí: [postfilter live](../../src/services/nlu/providers.py#L213), [prompt toàn lượt](../../src/services/nlu/prompt.py#L59), [test hiện có chủ yếu mock ở ca này](../../tests/test_conversation_experience.py#L122).

Nếu `_has_question` đúng và cả lượt không có cụm “ghi nhận”, code xóa mọi update `passengers`, kể cả thuộc một mệnh đề khẳng định độc lập. Probe “Tôi đi 5 người, xe nào phù hợp?”: SDK stub trả `passengers=5` và câu hỏi chính xác, sau postfilter `extracted_slots=[]`. Điều này trái với hướng dẫn ngay trong prompt. Mock theo từng clause có thể đạt trong khi live vẫn lỗi.

Hậu quả: bot tư vấn hoặc kiểm tra sức chứa trên state thiếu/sai số người. Hướng sửa: phân biệt giả định và dữ liệu thực theo source clause, không xóa toàn slot theo một dấu hỏi bất kỳ trong lượt; thêm provider-mocked test cho cùng kịch bản mock/live.

### F06 — Gọi lại mất tiến trình; có nguy cơ đặt lặp sau đứt kết nối sát commit

Vị trí: [token tạo call/room mới](../../src/web/routes/livekit.py#L42), [runner mới](../../src/livekit_agent.py#L186), [session UUID mới](../../src/cli/runner.py#L79), [InMemorySaver](../../src/core/graph.py#L81), [end_customer khi disconnect](../../src/services/dashboard_voice.py#L300), [booking unique theo session](../../src/db/sqlite_manager.py#L50).

Probe hai runner cùng khách/cùng DB: session_id khác nhau, runner sau có checkpoint rỗng. SQLite còn transcript/booking và dashboard có snapshot/callback, nhưng không có đường hydrate chúng trở lại graph của cuộc gọi AI mới. Callback operator không đồng nghĩa resume AI.

Nếu mạng chỉ gián đoạn ngắn mà SDK reconnect thành công trong cùng room/process, state RAM có thể còn; không khẳng định mọi chập chờn đều xóa state. Nếu cuộc gọi kết thúc rồi gọi lại hoặc worker chết, tiến trình AI không được khôi phục. Booking đã commit trước khi khách nghe thành công có thể bị đặt lại vì idempotency hiện chỉ bảo vệ cùng session/turn.

Hướng sửa: resume token được cấp quyền theo account/call, checkpoint bền, khoảng grace cho khách reconnect, đối soát booking đã commit trước tạo mới; không tự gộp theo số điện thoại và không tự bỏ chuyến giống nhau chỉ vì trùng địa chỉ.

### F07 — Core terminal nhưng phòng có thể giữ chỗ gọi mãi

Vị trí: [keep_slot](../../src/livekit_agent.py#L127), [release chỉ khi shutdown](../../src/livekit_agent.py#L140), [controller dừng answer timer ở terminal](../../src/services/voice_controller.py#L523), [UI nhận terminal](../../src/web/static/js/app.js#L383), [dashboard poll](../../src/services/dashboard_voice.py#L201).

Sau booked/canceled, controller ngừng nhận lượt và ngừng hỏi timeout, UI tắt micro; chưa có nhánh chờ phát xong lời kết rồi đóng room/ctx. Dashboard poll chỉ tự chuyển với `operator_required` hoặc lifecycle ended, không tự end vì booked/canceled. Heartbeat vẫn gia hạn admission. Probe terminal cho thấy controller chưa closed và không còn answer timer; chuỗi room/admission là kết luận từ code, chưa đo E2E.

Nếu khách để trang mở sau khi xong, các chỗ của giới hạn bốn cuộc gọi có thể bị giữ. Cần tách hoàn tất nghiệp vụ và hoàn tất media: lời kết phát hết, có grace hữu hạn, đóng job/phòng và release đúng một lần. Human handoff phải giữ lifecycle riêng, không đóng nhầm cuộc gọi đang chờ người.

### F08 — AEC/noise suppression chưa giải quyết người bên cạnh nói rõ

Vị trí: [audio capture browser](../../src/web/static/js/app.js#L281), [Silero](../../src/livekit_agent.py#L345), [STT](../../src/livekit_agent.py#L210), [echo heuristic](../../src/services/voice_controller.py#L71), [phân loại transcript](../../src/services/voice_controller.py#L208).

Có bật AEC, noise suppression, AGC và VAD; không phải audio hoàn toàn không được xử lý. Tuy nhiên cùng một micro/track có thể thu nhiều người, còn controller xử lý transcript như lời khách. Echo heuristic chỉ bỏ cụm dài nguyên văn bắt đầu “dạ/em”; không nhận dạng speaker, TV hay giọng nền. Chờ final giảm một nhóm ngắt nhầm, không chứng minh final đúng người nói. Sau câu hỏi đã phát, “vâng/đúng rồi” của người khác có thể được nhận như xác nhận; câu mang địa chỉ có thể ngắt thật.

Với giọng nhỏ hoặc nhiều tiếng nền, chưa có cơ chế chất lượng audio/thích nghi mic/kiểm tra nghe rõ để phân biệt không nghe được, khách im lặng và STT lỗi. SDK Azure local đang gán confidence final=1.0, nên không thể chỉ lấy số đó làm bằng chứng nhận dạng chắc chắn.

Đây là rủi ro thiết kế, chưa đo false acceptance/rejection bằng audio. Cần corpus tổng hợp có nhãn, kiểm tra loa ngoài/tai nghe, TV/người cạnh bên/xe/ho, giọng vùng miền và âm lượng thấp; đánh giá cơ chế lọc giọng nền/giữ speaker phù hợp. Không tăng ngưỡng VAD hoặc bật dịch vụ tính phí theo suy đoán.

### F09 — Deadline toàn lượt và lời trấn an chưa đủ cho provider chậm

Vị trí: [timeout mặc định](../../src/config.py#L31), [NLU](../../src/config.py#L50), [map tuần tự](../../src/services/map_execution.py#L8), [Vietmap hai bước](../../src/services/vietmap_v4.py#L119), [filler](../../src/services/voice_controller.py#L453), [RAG remote](../../src/services/rag_client.py#L17).

NLU mặc định có thể chờ 20 giây; map timeout 5 giây/request, một địa chỉ thường có autocomplete rồi place, nhiều slot đang chạy tuần tự vì cờ parallel mặc định false. Semaphore/singleflight và executor chờ không có deadline tổng lượt. QA nhiều câu hỏi và truy vấn RAG cũng tuần tự; remote RAG dùng `httpx.post` mới cho từng lần thay vì client dùng lại. Không cộng các giá trị này thành p95 thực tế, nhưng có nhiều điểm chờ có thể nối tiếp.

Có filler sau 650 ms, nhưng chỉ một câu đã cache, không phát nếu cache chưa sẵn sàng, đang phát audio/khách đang nói hoặc speech_rate khác 1.0. Khách yêu cầu nói chậm có thể mất toàn bộ filler. Hệ thống chưa có watchdog/trạng thái bằng lời cho khoảng chờ kéo dài hoặc provider audio suy giảm. Production chủ động không tự chuyển sang Web Speech khi LiveKit lỗi; nhập/chuyển người cần được trình bày rõ trong quá trình lỗi.

Hướng sửa: deadline theo giai đoạn và toàn lượt, backpressure, hủy bỏ kết quả quá hạn theo guard; filler phù hợp tốc độ và thông báo tiến độ có giới hạn. Chỉ bật map parallel sau đo tải; bật cờ không giải quyết mọi timeout.

### F10 — Có streaming nhưng giữa các đoạn vẫn phải chờ TTS mới

Vị trí: [vòng phát response_plan](../../src/services/voice_controller.py#L398), [ready_audio](../../src/services/voice_controller.py#L428), [speak](../../src/services/voice_controller.py#L462), [chia đoạn](../../src/services/response_planner.py#L17).

TTS đầu tiên có streaming, không chờ tải cả câu. Tuy nhiên đoạn kế tiếp chỉ bắt đầu `ready_audio()` sau khi `await speak()` của đoạn trước kết thúc. Mỗi đoạn động có thêm một lần chờ byte đầu; filler đã phát xong không che điểm chờ giữa các đoạn. Đây là nguồn có thể gây cảm giác nói ngắt quãng, chưa phải bằng chứng mọi cuộc gọi đang bị giật.

Hướng sửa: prefetch có giới hạn một đoạn kế tiếp, nối/pacing audio và hủy cả prefetch theo response/turn; không đọc lại toàn đáp án khi chỉ TTS lỗi cuối câu. Cần lỗi audio midstream và phép đo khoảng lặng tại loa; unit test streaming hiện chưa thay thế nghiệm thu này.

### F11 — Timeout lặp không tiến tới kết thúc/chuyển người có kiểm soát

Vị trí: [TIMEOUT_MESSAGE](../../src/services/address_dialogue.py#L10), [unknown](../../src/services/address_dialogue.py#L56), [fallback_count](../../src/core/nodes/extractor.py#L58), [support state](../../src/core/nodes/state_reducer.py#L188), [support policy](../../src/core/nodes/action_policy.py#L72).

Probe sau lời chào gửi năm timeout: vẫn collecting, không terminal, fallback_count=0 và vẫn hỏi support_choice. `slot_retry_counts` hiện chỉ giữ/reset, không tăng thành ngân sách retry. Khách im lặng/nghe kém có thể bị hỏi cùng một lựa chọn mãi và tiếp tục chiếm admission. Cần chính sách nhắc lại/ngắn hơn/kiểm tra kết nối/chuyển người hoặc kết thúc lịch sự theo số lần và thời lượng; phân biệt mute/typed mode để không thúc khách khi chủ động nhập.

### F12 — Lời chào và state hội thoại chưa cùng một nguồn

Vị trí: [greeting worker](../../src/livekit_agent.py#L338), [greeting HTTP](../../src/web/routes/sessions.py#L53), [create_initial_state](../../src/core/state.py#L269), [short_address](../../src/services/address_inputs.py#L28).

Lời chào hỏi “Xe đón mình ở đâu” được phát ngoài graph. Initial state chưa có last_bot_action/presented_question/focus tương ứng. Probe ngay đầu gọi trả “Hồ Tây”: pickup không được điền, bot hỏi lại muốn đón hay đến. Khi khách không nói logic hoặc chỉ đáp tên địa điểm, đây là một lượt thừa dễ làm khách nghĩ bot không nghe.

Hướng sửa: khởi tạo câu hỏi đầu và metadata bằng cùng đường response plan/delivery, không chỉ thêm heuristic cho vài tên riêng. Greeting nhận “alo” đã được sửa trước đó, không ghi lại nó thành lỗi chưa hiểu lời chào.

### F13 — `verified=false` chưa ngăn local address trở thành SUCCESS

Vị trí: [lookup_address](../../src/db/in_memory_cache.py#L569), [_local_candidate](../../src/services/map_resolver.py#L68), [ưu tiên local](../../src/services/map_resolver.py#L156).

`lookup_address` chủ động dùng `allow_unverified=True`; `_local_candidate` không mang cờ verified vào quyết định. Nếu bản ghi có tọa độ hợp lệ và tỉnh được hỗ trợ, resolver dùng trước live map. Probe điểm tổng hợp verified=false trả SUCCESS, không gọi provider. Vẫn cần khách xác nhận, nên không kết luận địa chỉ được tự động chốt không hỏi.

Hướng sửa: làm rõ verified là tiêu chí vận hành hay chỉ metadata; nếu là cổng chất lượng thì enforce hoặc tái xác minh và giữ provenance. Không sửa/xóa catalog/seed hiện tại trong tác vụ audit.

### F14 — Validation hình dạng chưa đủ để bảo vệ dữ liệu LLM sai

Vị trí: [source_text check](../../src/core/validators.py#L295), [confidence](../../src/core/validators.py#L343), [node bỏ confidence](../../src/core/nodes/extractor.py#L59), [reducer nhận vehicle/passengers](../../src/core/nodes/state_reducer.py#L124).

Probe validator nhận source_text “4 chỗ”, value `oto_7_cho`, confidence=0; update vẫn được giữ. Source_text hiện có kiểm tra substring, không chứng minh value hoặc metadata raw_full đúng với nguồn. Confidence được chuẩn hóa rồi không đưa vào state/policy. Trích xuất thiếu/nhầm có thể tạo câu xác nhận sai; xác nhận tổng chuyến giảm rủi ro nhưng khách nghe kém có thể bỏ sót.

Đây là probe provider output sai, không chứng minh provider thực đã trả như vậy. Cần kiểm chứng chéo những slot có ánh xạ xác định, bảo toàn source span cho dữ liệu khác và xử lý xung đột. Không coi điểm tự đánh giá của LLM là thước đo độ tin cậy đã hiệu chuẩn.

### F15 — Callback playback chưa được ràng buộc với response sở hữu nó

Vị trí: [đăng ký callback](../../src/livekit_agent.py#L316), [on_playback_finished](../../src/services/voice_controller.py#L511), [record_bot_playback dùng current response](../../src/livekit_agent.py#L321).

`speak()` có guard response_id khi await hoàn tất, nhưng callback progress/finished lại dùng các field current playback/remaining_parts/active_text, không kiểm tra handle/response của event. `_interrupt()` cũng không chờ Future ngắt hoàn tất. Probe tiêm callback interrupted cũ khi state đang là response mới làm cắt phần đáp án mới nếu prefix trùng.

Đây là mô phỏng callback đến sai thời điểm; chưa chứng minh SDK 1.8.6 phát thứ tự đó trong production. Cần test lịch sự kiện thật khi interrupt/TTS stall/reconnect và gắn generation/handle vào adapter callback. Không gọi đây là lỗi ghi đè SQLite: ảnh hưởng đang thấy là recovery text, delivery bookkeeping và transcript.

### F16 — Phân bố độ trễ useful audio không phải một mẫu mỗi lượt

Vị trí: [on_playback_started](../../src/services/voice_controller.py#L493), [metrics process-local](../../src/services/latency.py#L16), [HTTP latency endpoint](../../src/web/routes/health.py#L53).

`first_audio_turns` chống lặp first_audio, nhưng mọi đoạn `kind=response` đều ghi `voice_useful_audio` từ cùng response_origin. Probe một lượt/hai đoạn tạo 1 mẫu first_audio và 2 mẫu useful_audio. Nếu lấy p50/p95 này làm “thời gian tới đáp án hữu ích đầu tiên mỗi lượt”, lượt nhiều đoạn bị đếm nặng hơn và các mẫu sau chứa cả thời gian đọc đoạn trước.

`voice_final_to_interrupt` chỉ đo thời gian gọi xử lý server, không chờ output thực dừng; `/api/latency` chỉ xem process web, không tổng hợp worker. Những giới hạn server/loa đã được docs ghi nhận. Cần metric đầu tiên riêng theo turn, metric từng đoạn riêng và thu worker/browser với nhãn rõ. Chưa có số đo thực để kết luận đạt hoặc không đạt một SLA mili giây tại tai khách.

### Code không tham gia runtime, tác dụng bị bỏ và tính năng chưa bật

Không đánh đồng “không có caller” với “có thể xóa ngay”. Kết quả AST được kiểm tra lại bằng tìm tham chiếu trong src/tests/scripts; route được decorator đăng ký, callback và import động được loại khỏi kết luận code chết.

| Nhóm | Vị trí | Kết luận và hướng xử lý |
|---|---|---|
| Helper không thấy nơi gọi | [mixed_request_part](../../src/services/vehicle_advice.py#L19), [join_speech](../../src/services/templates.py#L56), [_render_candidate_choices](../../src/services/templates.py#L100) | Ứng viên dọn code sau kiểm tra caller ngoài repo; planner/utterance đã thay phần việc tương ứng. Không tự bật lại A/B trái chính sách hiện tại. |
| API cache địa lý không nối vào Agent | [lookup_sub_poi](../../src/db/in_memory_cache.py#L585), [lookup_default_gate](../../src/db/in_memory_cache.py#L616), [fuzzy_street_match](../../src/db/in_memory_cache.py#L647) | Có schema/ingestion/export cho gates/streets nhưng Agent hiện không gọi các hàm này. Có dữ liệu cổng/fuzzy không đồng nghĩa đang giúp phục hồi STT. Cần quyết định giữ API tương thích, tích hợp có kiểm soát hoặc dọn sau. |
| Helper V4 cũ chỉ còn facade | [_candidate/_components](../../src/services/maps/candidates.py#L45), [_deduplicate_destination_branches](../../src/services/maps/candidates.py#L166) | Không thấy call runtime; live hiện dùng candidate/components/deduplicate ở vietmap_v4. _components còn được _candidate gọi nội bộ. Được export qua facade nên không xóa chỉ vì ít caller. _match_score vẫn dùng trong QA, không phải toàn candidates.py đều chết. |
| Policy bán kính đã nghỉ | [service_center](../../src/services/service_area.py#L43), [distance_from_center_meters](../../src/services/service_area.py#L62), [search_area_params](../../src/services/service_area.py#L75), [SERVICE_RADIUS_METERS](../../src/config.py#L22) | Không tham gia kiểm tra phạm vi hiện tại. Center lat/lng chỉ phục vụ helper cũ; radius được nhận/validate vì tương thích. Chỉnh radius không thay vùng phục vụ. Không phục hồi bán kính như một tối ưu. |
| Cấu hình xe máy cũ | [MAX_PASSENGERS_XE_MAY](../../src/config.py#L67) | Không còn trong capacity policy đặt mới; lịch sử vẫn đọc được xe máy. Chỉnh biến không làm bot nhận xe máy. |
| Counter/state không có tác dụng dự kiến | [slot_retry_counts](../../src/core/nodes/state_reducer.py#L94), [distance_km/duration_minutes](../../src/core/nodes/state_reducer.py#L141) | Retry count không tăng; distance/duration được khởi tạo/xóa/đọc ra API nhưng Agent không cập nhật sau route QA. Không coi các field này là feature retry/route hoàn chỉnh. |
| Confidence bị bỏ | [node extractor](../../src/core/nodes/extractor.py#L59) | NLU confidence không được sử dụng cho điều khiển hội thoại; khác với score retrieval FAQ vốn có threshold thật. Xem F14. |
| DB API không có caller | [get_turn_outcome](../../src/db/sqlite_manager.py#L247), [set_default_db_manager](../../src/db/sqlite_manager.py#L482) | Không thấy dùng trong repo. Idempotency thật vẫn nằm trong persist_turn, nên không kết luận thiếu idempotency vì helper này chưa gọi. |
| Instance không được dùng | [embedding_adapter singleton](../../src/services/embedding_adapter.py#L94) | Class EmbeddingAdapter được Chroma/RagRuntime dùng; instance module-level này không có nơi đọc. Không gọi cả embedding subsystem là thừa. |
| Tính năng đã code nhưng mặc định tắt | [MAP_PARALLEL_ENABLED/STT_ALIAS_ENABLED/OUTING_ENABLED](../../src/config.py#L34) | Map executor song song, alias phát âm, lựa chọn từ catalog outing chưa hoạt động theo mặc định repo/.env.example. Đây là feature flag chờ nghiệm thu, không phải code chết. Câu “đi chơi” cơ bản vẫn hỏi nhu cầu khi outing catalog tắt. |
| Phụ thuộc cấu hình | [RAG_ENABLED](../../src/config.py#L72) | Settings mặc định false nhưng .env.example true. Hiệu lực môi trường phụ thuộc cấu hình thực; không khẳng định RAG production đang tắt. |
| Facade bắt buộc giữ | [llm_extractor.py](../../src/services/llm_extractor.py), [vietmap_client.py](../../src/services/vietmap_client.py) | Giữ import cũ theo AGENTS.md; có tác dụng tương thích, không phải bản triển khai/state nhân đôi. |

Ngoài ra, `extract_booking_state` bị lặp giữa worker và web presentation, dễ lệch payload khi sửa; [worker](../../src/livekit_agent.py#L43) và [web](../../src/web/presentation.py#L8) vẫn thực sự được gọi. Đây là trùng trách nhiệm để cân nhắc refactor riêng, không phải dead code.

### Những bảo vệ và giới hạn nghiệp vụ đã có

- Reducer giữ quyền cập nhật slots/revision/readiness. Voice prepare chạy graph riêng với persist=false; commit có epoch/version/session guard dưới lock. Test hủy/executor đến muộn/commit lặp đang đạt.
- Chỉ trả booked sau SQLite commit; lỗi commit thay response plan và lời xác nhận retry. Không phát hiện bằng chứng cho nhận định hệ thống đang báo thành công trước commit.
- Có one-question response plan, nghe lại/nói chậm, giữ câu hỏi chưa nghe và phục hồi khi ngắt nhầm. Natural speech chủ yếu là template và bỏ “Dạ” lặp; không có mô hình riêng tạo phản hồi thích nghi cảm xúc/phong cách. Không nên dùng LLM sinh tự do để thay các guard giao dịch.
- STT/TTS vẫn phụ thuộc Azure và kết nối. Lỗi NLU live không âm thầm fallback parser mock; fast path/cooldown vẫn có tác dụng.
- **Lưu yêu cầu không đồng nghĩa xe đã được điều phối.** [DAL ghi dispatch_status=not_integrated](../../src/db/sqlite_manager.py#L414), [QA chưa có ETA tài xế](../../src/services/qa_dispatcher.py#L128). Đây là giới hạn MVP đã công bố; nếu định nghĩa thành công ngoài đời gồm có tài xế nhận chuyến thì còn thiếu tích hợp dispatch/ack/ETA. Route hiện là ước lượng khoảng cách đường chim bay ×1,3/tốc độ 25 km/h, chưa dùng tuyến đường/giao thông hay các điểm dừng thực để tính ETA.

## File/module đã thay đổi

- Báo cáo mới này trong `docs/changes/`.
- Bằng chứng mới trong [reports/agent-audit-20261015](../../reports/agent-audit-20261015/): inventory/import scan, phạm vi, kết quả pytest, probe JSON/log và script tái hiện. Script làm việc/tạm và SQLite thử ở `.tmp/agent-audit-20261015/`.
- Không sửa source runtime, test hiện có, schema, seed, provider, cấu hình hoặc tài liệu kiến trúc. Thư mục chưa theo dõi có sẵn `outputs/review-cache-template-20261012/` được bảo toàn.

## Quyết định kỹ thuật và lý do

Ưu tiên chứng minh đường chạy và các khoảng trống phục hồi trước dọn helper. AST chỉ tạo danh sách ứng viên; import facade, decorator và `getattr(settings, f'...')` có thể làm công cụ tìm tham chiếu đơn giản báo sai. Vì vậy GROQ/CEREBRAS key/model và LLM_MODEL không được liệt kê là cấu hình vô dụng: provider lấy động và Settings truyền override.

Đề xuất thứ tự sửa, chưa thực hiện:

1. F01/F02/F03/F04/F05: watchdog STT, delivery/mute, I/O khỏi audio loop, bảo toàn câu ngắt quãng và postfilter nhiều ý; khóa bằng test hồi quy provider/controller/browser.
2. F06/F07/F11: resume/reconcile booking, media lifecycle/giải phóng admission, ngân sách hỏi lại; giữ ranh giới customer/operator và quyền theo account.
3. F09/F10/F15/F16: deadline, prefetch TTS có hủy, guard callback và đo đúng từng lượt. Sau đó đo tải 1/4 phiên cold/warm, không dùng filler thay cho đáp án hữu ích.
4. F08/F13/F14: kiểm thử audio nhiễu/nguồn dữ liệu, kiểm chứng chất lượng extraction và xác nhận. Chỉ bật feature flag/giải pháp lọc giọng sau nghiệm thu.
5. Dọn helper/API/field thừa có chủ đích trong thay đổi riêng, bảo toàn facade và dữ liệu lịch sử.

Các sửa đổi liên quan guard/state/commit phải được review cùng nhau; không đánh đổi đúng booking để giảm vài trăm mili giây. Không sửa toàn bộ danh sách một lượt trước khi có test tái hiện riêng.

## Kiểm thử

Môi trường đặt trước import: `PYTHONUTF8=1`, `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, `DASHBOARD_ENABLED=false`, `CUSTOMER_AUTH_ENABLED=false`; `PERSISTENT_DB_PATH` và `ADMISSION_DB_PATH` dưới `.tmp/agent-audit-20261015/`. Probe script thêm `PYTHONPATH=E:/ParrotGo`. Test RAG dùng fixture/cache riêng có sẵn; provider được SDK mock, không gọi STT/TTS/LLM/Vietmap live.

| Lệnh | Kết quả |
|---|---|
| `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/agent-audit-20261015/pytest-full` | Lần đầu **300 passed, 164 setup errors**, do parent basetemp chưa được tạo; lỗi thiết lập lần chạy audit, không quy thành bug sản phẩm. Giữ [log lần đầu](../../reports/agent-audit-20261015/pytest-full.txt). |
| Tạo parent `.tmp/agent-audit-20261015`, chạy lại cùng suite với `--basetemp=.tmp/agent-audit-20261015/pytest-rerun` | **464 passed, 0 failed, 2 dependency deprecation warnings, 119,91 giây**. [Log](../../reports/agent-audit-20261015/pytest-rerun.txt). Không sửa/skip assertion. |
| `.\.venv\Scripts\python.exe .tmp/agent-audit-20261015/static_scan.py` | Parse **106 file**, xuất inventory/import và ứng viên thiếu caller. Đã kiểm tra thủ công false positive của route và cấu hình động. |
| `.\.venv\Scripts\python.exe .tmp/agent-audit-20261015/probes.py` | **13 probe ghi nhận hành vi hiện tại đạt assertion**, không có assertion lỗi. [JSON](../../reports/agent-audit-20261015/probes.json), [log](../../reports/agent-audit-20261015/probes.txt). |
| `node .tmp/agent-audit-20261015/browser-probe.cjs` | **1 probe đạt**: chạy handler mute lấy trực tiếp từ app.js, audio local muted nhưng không gửi message worker. [JSON](../../reports/agent-audit-20261015/browser-probe.json). |
| `node --check src/web/static/js/app.js` | Mã thoát 0, cú pháp đạt. |

Script đã được giữ trong thư mục bằng chứng để chạy lại; chúng chỉ tạo dữ liệu tổng hợp dưới `.tmp/agent-audit-20261015/` và kết quả audit dưới `reports/agent-audit-20261015/`. Những chỉ số timer 120 ms là mô phỏng có chủ đích, không phải latency live. Assertion của probe xác nhận lỗi còn tồn tại, không phải test chấp nhận sản phẩm.

Chưa chạy phòng LiveKit thật, micro/loa, packet loss/jitter, reconnect E2E, background voice, p50/p95 tại loa, chi phí provider hoặc SSH kiểm tra production. Không có ngân sách/đầu vào audio live cho tác vụ này; không dùng báo cáo triển khai lịch sử làm bằng chứng cấu hình production hiện tại. Không build Docker vì chỉ thêm báo cáo/bằng chứng. Kiểm tra format báo cáo, liên kết và diff thực hiện trước bàn giao, kết quả trong [validation.json](../../reports/agent-audit-20261015/validation.json).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API HTTP, import/lệnh chạy, schema SQLite, checkpoint schema, seed hay cấu hình provider. Không đổi `.env`, bật alias/parallel/outing hoặc gọi dịch vụ tính phí. Không commit/push/deploy. Inventory không chứa giá trị biến môi trường, key hay dữ liệu khách. Các phát hiện về feature flag chỉ dựa mặc định repo/cấu hình mẫu, không xác nhận trạng thái live hiện tại.

## Hạn chế còn lại và cách hoàn tác

Các phát hiện chưa được sửa trong tác vụ phân tích. Static analysis không chứng minh không có caller từ ứng dụng ngoài repo, plugin hoặc code động; đặc biệt API/facade công khai cần kiểm tra tương thích trước xóa. Probe mô phỏng không đo được chất lượng AEC, tỷ lệ nhận nhầm người, tần suất callback trễ, mất gói hay chất lượng giọng thật. 464 test xanh không chứng minh cuộc gọi thực tế đã được nghiệm thu.

Để hoàn tác riêng tác vụ, bỏ báo cáo mới và các file audit mới trong `reports/agent-audit-20261015/`; có thể giữ `.tmp/agent-audit-20261015/` làm bằng chứng tái hiện. Không có migration hoặc thay đổi runtime cần đảo. Không xóa báo cáo/bằng chứng lịch sử, database runtime hoặc thư mục outputs có sẵn.
