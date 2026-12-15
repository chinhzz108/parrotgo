# Nguyên nhân lỗi cuộc gọi và vai trò của Qwen

## Kết luận

Chưa có bằng chứng để kết luận Qwen là nguyên nhân chính. Có lỗi ứng dụng tái hiện được trước khi gọi model, có lỗi bản đồ/truy xuất FAQ, có lỗi dịch vụ Cerebras và có nghi vấn nhận dạng giọng nói. Qwen có thể góp phần ở các lượt NLU live, nhưng export hiện tại không có request/response hoặc tên model theo lượt để quy trách nhiệm.

Không thể tính tỷ lệ lỗi do model từ tập này. Thay Qwen có thể cải thiện phần hiểu ngôn ngữ đi qua model, nhưng không sửa được nhánh cố định chặn trước model, slot bị giữ sai, lựa chọn POI hay FAQ không đủ dữ liệu.

## Qwen thực sự làm gì trong code hiện tại?

- config.py khai báo mặc định GROQ_MODEL=qwen/qwen3.8-27b và CEREBRAS_MODEL=qwen-3.8-27b; có khả năng override. Đây là mặc định source, không chứng minh model triển khai trong từng phiên lịch sử.
- nlu/providers.py gửi văn bản và ngữ cảnh để nhận JSON intents/extracted_slots. Qwen không phải thành phần trực tiếp chọn tọa độ hay phát lời thoại trong nhánh này. Lời bot được policy/template/planner và QA tạo ra.
- livekit_agent.py cấu hình Azure STT vi-VN. Nhận sai tiếng nói thành chữ trước NLU không thể mặc định quy cho Qwen.
- nlu/extractor.py có nhiều nhánh trước extract_live: greeting, unsupported vehicle, coverage, outing, short_address, question routing, focused_reply và fast_extract. Có câu không đến model.
- FAQ dùng Chroma/RAG và canonical_answer hoặc fallback, không mặc nhiên là Qwen tự sáng tác câu trả lời.

## Kết quả đối chiếu nguyên nhân

### 1. Đồng ý bị biến thành địa chỉ: chứng minh được lỗi trước model

Với fixture tổng hợp có focus xác nhận điểm đến, một dạng đồng ý có âm ngập ngừng được run_llm_extractor trả provide_info và slot destination, trong khi mock extract_live ghi 0 lần gọi. Một dạng đồng ý đã được sửa trước đó trả confirm và không tạo slot.

Cơ chế: regex trong address_dialogue.py và fast_extract.py không nhận hết biến thể; sau đó _focused_address_reply trong nlu/rules.py coi văn bản còn lại là bổ sung địa chỉ. Nhánh này trả trước extract_live. Qwen không có cơ hội sửa sai. Phù hợp dấu hiệu ở C049; không khẳng định trùng hoàn toàn state phiên lịch sử.

Phần nhận định ở báo cáo trước chỉ dừng ở nghi vấn regex; kiểm tra này nâng mức bằng chứng thành tái hiện code hiện tại. Sửa regex cần đồng bộ các nhánh và kiểm tra câu nhiều ý/phủ định, tránh chỉ thêm biến thể ở một nơi.

### 2. Tiếp tục/đặt mới: chứng minh được nhánh cứng trước model

Gọi trực tiếp VoiceController._endpoint bằng đối tượng thử: lựa chọn yêu cầu mới kèm điểm đón đi vào resume_choice_failed; lựa chọn đơn thuần được choose_resume nhận. Nhánh so sánh toàn câu với tập cụm cố định rồi return, không chuyển nội dung còn lại tới NLU. Đây là nguyên nhân trực tiếp có thể tái hiện cho kiểu lỗi C056; đổi model không giúp khi model không nhận câu.

Cần nhận lựa chọn kèm nội dung và giữ nội dung để xử lý sau khi chọn mới, vẫn giữ scope/generation/commit guard.

### 3. Vòng lặp khu vực: slot cũ chưa được giải quyết, hướng dẫn sửa quá chung

Đối chiếu snapshot cuối C068: pickup vẫn needs_clarification/out_of_area, trong khi destination đã confirmed và service_area_allowed=true. Vì vậy khách tiếp tục nói điểm đến hợp lệ không sửa được điểm đón đang chặn. C079 có pickup confirmed nhưng destination còn out_of_area. Không phải chỉ vì model không biết địa điểm ở đâu; phải hướng khách thay đúng slot còn lỗi.

action_policy.py duyệt slot cần làm rõ và templates.py phát thông báo out_of_area. Khi câu trả lời mới không thay đúng slot/địa chỉ cũ, policy lại phát cùng thông báo. failed trong state_reducer.py chủ yếu đếm unknown/unclear/nlu_error/API_ERROR; map NOT_FOUND/out_of_area với cập nhật vẫn được coi là edit có thể không được tính như một vòng không tiến triển. Đây là điểm cần kiểm tra thêm toàn luồng, chưa tái hiện lịch sử đủ state.

Một kiểm tra tổng hợp khác chứng minh đường lỗi có điều kiện: bổ sung tên POI mới vào raw còn tỉnh ngoài vùng có thể giữ tỉnh cũ; resolve_address_update trả out_of_area mà không gọi map/model. Điều này phụ thuộc định dạng raw và operation=augment. Thử ban đầu với raw có tiền tố thành phố không giữ tỉnh như giả thuyết; đổi sang dạng tỉnh không tiền tố mới tái hiện. Không dùng kiểm tra này làm bằng chứng chính xác cho C068/C079.

Vai trò Qwen: có thể phân loại replace/augment hoặc target sai nếu câu thực sự tới model; nhưng focused-address rules cũng tự gán augment trước model. Chưa đủ trace để tách đóng góp lịch sử. Cần sửa hướng dẫn chỉ rõ điểm đón/đến còn lỗi, đếm không tiến triển theo slot/revision, không bỏ kiểm tra vùng.

### 4. Lựa chọn xe bằng số: thiếu xử lý context ở fast path; vai trò model chưa xác định

simple_reply với focus vehicle_type và số trần trả None. C074/C082 có địa chỉ đã confirmed nhưng vehicle_type cuối vẫn empty. Code chưa có nhánh số trần chọn xe theo focus, nên phải phụ thuộc các bước tiếp theo/live. Đây chỉ chứng minh thiếu fast path, không chứng minh model từ chối câu đó hay không nhận được câu đó.

Muốn quy cho Qwen cần biết văn bản accepted thực tế, last_bot_action/presented_question lúc gửi và JSON thô trước validator. Nếu Qwen nhận đúng số và context chọn xe nhưng vẫn trả unclear nhiều lần, khi đó mới có bằng chứng model/prompt gây lỗi. Có thể sửa quy tắc số theo focus mà không đổi model, đồng thời giữ số khách/thời gian không bị nhầm thành loại xe.

### 5. POI sai hoặc nhảy tỉnh: bản đồ, ngữ cảnh và chiến lược chọn ứng viên

resolve_address_update nhận session_city nhưng các lời gọi resolve_address không truyền address_city. Kiểm tra tổng hợp patch cache rỗng xác nhận lời gọi map không mang tham số này dù caller có thành phố. Maps client nhận address_city, nhưng nhánh live chuyển sang vietmap_v4.resolve chỉ với cleaned_address và metadata; thành phố riêng chưa được đưa vào truy vấn live qua đường đó. Nếu người dùng không nhắc lại thành phố trong raw, ngữ cảnh trước dễ mất.

vietmap_v4.py đọc candidates[0] để chọn place; map_resolver.py cũng lấy ứng viên đầu từ cache/candidate list. Kết quả thuộc vùng phục vụ không đồng nghĩa đúng loại địa điểm hoặc đúng chi nhánh. Đây là điểm triển khai có thể giải thích chuỗi đính chính C025/C046/C047/C051, chưa chứng minh thứ hạng provider từng phiên do export không giữ response map.

Qwen có thể trích tên sai; nhưng tên trích đúng vẫn có thể được map thành ứng viên không phù hợp. Cần giữ query trước/sau chuẩn hóa, nguồn candidate, reason/score và city context ở trace đã hạn chế dữ liệu riêng.

### 6. Quãng đường, tiền chuyến, vali: routing/FAQ và thiếu công cụ phù hợp

execute_route_qa_tool dùng danh sách từ khóa hẹp. Fixture câu hỏi lộ trình với bao nhiêu km không khớp và trả None; câu dùng khoảng cách/bao xa tới được tool. Lỗi này tái hiện ở công cụ, không cần model.

Tool hiện ước tính khoảng cách/thời gian từ tọa độ, không tính tổng cước. FAQ đơn giá không tự biến thành tiền chuyến. Chroma có ngưỡng relevance, approved/scope/vehicle filter; không đủ match hoặc RAG tắt có thể trả câu fallback cố định. C081 nhận đơn giá dù muốn tổng tiền phù hợp khoảng trống này. Chưa có cấu hình RAG/index ở thời điểm gọi để chỉ ra vì sao mỗi retrieval trượt.

vehicle_advice.py nhận sức chứa theo hành khách; vali không có phép tính sức chứa riêng và phụ thuộc FAQ hành lý. Đổi Qwen không tự tạo chính sách hành lý đã xác minh hoặc công cụ báo giá.

### 7. Đồng ý bị lờ, lời thoại dở, handoff: voice delivery và state cũng tham gia

classify cùng một lời đồng ý sẽ trả backchannel khi question_delivered=false và content khi true với action xác nhận. Probe xác nhận đúng cơ chế này. Đây là guard có chủ đích để tránh chấp nhận khi chưa phát câu hỏi; không phải bằng chứng bản thân guard sai. Thiếu playback/ACK/accepted trace nên không thể biết khách đã trả lời quá sớm, ACK lỗi hoặc model hiểu sai.

focused_reply có rule request_operator trước gọi live. Một yêu cầu chuyển rõ nếu đã accepted và context đúng có thể được nhận không cần Qwen. C068 vẫn lặp, C089 lại nối operator được: cần đối chiếu accepted input, ngắt lời, support state và dashboard events. Không quy toàn bộ handoff cho model hoặc khẳng định hệ thống chuyển máy hỏng.

### 8. Rate limit: provider/cooldown, không phải bằng chứng năng lực Qwen

Audit 254–255 ở C088 ghi provider=cerebras, code=rate_limited, retry_after 60 rồi 48 giây. Điều này chứng minh NLU bị chặn bởi lỗi tần suất. providers.py có cooldown theo profile và có thể phát lỗi lần sau ngay tại local trước request HTTP. Vì vậy không khẳng định đây là hai HTTP 429 riêng biệt.

Giới hạn quota/request/token hoặc tải có thể liên quan, nhưng export không có headers/usage để chọn nguyên nhân cụ thể. Đây là độ sẵn sàng dịch vụ, không chứng minh Qwen trả sai JSON hoặc hiểu tiếng Việt kém. Đổi nhà cung cấp/cấp quota có thể xử lý phần này, nhưng không sửa các lỗi hội thoại ở trên.

## Có nên đổi Qwen ngay?

Chưa có cơ sở kết luận cần đổi ngay. Trước tiên sửa các lỗi đã chứng minh ngoài model, rồi đo riêng chất lượng NLU. Hiện audit chỉ lưu readiness/revision/fallback/nlu_error, không có model_id, route, prompt version, JSON thô hoặc kết quả trước/sau validator. Không thể xác định Qwen được gọi ở mỗi lượt lỗi; model mặc định trong code không phải bằng chứng triển khai.

Đánh giá model công bằng cần fixture tổng hợp tái hiện state trước lượt: cùng văn bản đã được chấp nhận, slot/focus, presented question, prompt version; so sánh intents, target, operation, value, questions và lỗi schema. Chạy phần model riêng rồi replay toàn pipeline. Đo cả latency, token, rate limit và chi phí, không chỉ câu bot có vẻ tự nhiên. Tác vụ này chưa gọi provider live hoặc so model nên chưa có kết quả A/B.

Ưu tiên sửa: xác nhận bị thành địa chỉ; resume làm mất nội dung; khu vực/focus và phát hiện vòng lặp; lựa chọn xe theo focus; truyền ngữ cảnh map; routing khoảng cách và giá; trạng thái handoff. Sau đó mới dùng số liệu đánh giá để quyết định model/prompt/provider.

## Bằng chứng kiểm tra

11/11 kiểm tra quan sát offline khớp kỳ vọng, gồm cả ca đối chứng hoạt động đúng. Đây không phải 11 lỗi ứng dụng hay toàn suite xanh. Không model live, map được mock ở ca có thể gọi map, RAG tắt, SQLite riêng dưới .tmp/call-cause-analysis; env đặt trước import. Dùng fixture tổng hợp, không dùng transcript thật.

- [Script kiểm tra](../../reports/call-causes-probe-20261015.py)
- [Kết quả](../../reports/call-causes-offline-20261015.json)
- [Phân tích phiên trước](analysis.md)

Chưa sửa mã ứng dụng; nguyên nhân lịch sử còn giới hạn bởi thiếu audio, trace và nhãn phiên bản.
