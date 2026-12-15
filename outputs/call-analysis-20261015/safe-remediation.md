# Vì sao khách khó chịu và không hoàn tất đặt xe — hướng sửa có kiểm soát

Đối soát ngày 15/10/2026, giờ Việt Nam. Đây là phân tích và đề xuất, chưa triển khai sửa ứng dụng.

## Kết luận nghiệp vụ

Vấn đề xuyên suốt là hệ thống phản hồi theo bước đang chờ nhưng chưa hiểu đầy đủ ý định sửa của khách. Khách đã trả lời mà không thấy tiến triển, phải lặp lại và không biết thông tin nào còn sai. Có trường hợp yêu cầu đổi điểm đến chưa được phản ánh trong bản tóm tắt. Đây là rủi ro cần ưu tiên trước việc làm lời bot tự nhiên hơn.

Không đủ bằng chứng kết luận model là nguyên nhân chính. Một số đường lỗi tái hiện được trước khi gọi model. Thiếu audio và trace triển khai nên cũng chưa thể quy các câu dở/lặp cho STT hoặc cơ chế ngắt lời.

Một giới hạn sản phẩm cần phân biệt: cả 7 booking đều đã lưu confirmed nhưng dispatch_status là not_integrated. Hoàn tất hội thoại hiện mới chứng minh lưu yêu cầu, chưa chứng minh có tài xế nhận chuyến. Sửa hội thoại giúp khách hoàn tất yêu cầu; điều xe thực tế cần quy trình vận hành hoặc tích hợp riêng.

## Dữ liệu và mức chắc chắn

Đã đọc 7 CSV bằng bộ đọc CSV, kiểm tra lại số dòng và SHA-256: 90 phiên, 1.127 dòng transcript, 260 audit, 7 booking, 33 tin nhắn chữ, 23 gap, 0 booking audit. Có 316 đoạn khách final, 504 bot final và 3 operator final; interim không được đếm thành lượt độc lập. Hash khớp [kiểm kê gốc](metrics.json).

Các mã Cxxx theo thứ tự calls.csv bỏ header. Diễn biến và ID bằng chứng chi tiết ở [phân tích phiên](analysis.md); đối chiếu code và probe ở [phân tích nguyên nhân](root-causes.md). Tài liệu chỉ diễn giải, không sao chép transcript hoặc thông tin cá nhân.

Ba mức bằng chứng: (1) trực tiếp từ dữ liệu; (2) tái hiện cơ chế trên code hiện tại bằng fixture tổng hợp; (3) giả thuyết lịch sử cần thêm trace. Tái hiện cơ chế không chứng minh phiên cũ đã đi đúng nhánh đó. Snapshot cuối không thay thế state trước từng lượt. Không tính tỷ lệ thất bại từ 7/90: có phiên thử, prewarm, dữ liệu legacy và phiên thiếu outcome.

## Các lỗi và nguyên nhân cần xử lý

| Vấn đề | Bằng chứng, nguyên nhân và tác động | Hướng sửa giới hạn phạm vi |
|---|---|---|
| Kẹt ngoài vùng phục vụ | C068: pickup còn out_of_area trong khi destination đã confirmed; C079 ngược lại. Khách nói địa điểm hợp lệ nhưng chưa giải quyết đúng slot lỗi. Quy tắc focused-address có thể gán augment; probe chứng minh có định dạng giữ tỉnh ngoài vùng cũ rồi bị chặn trước map. Bộ đếm thất bại hiện thiên về unknown/unclear/API_ERROR, có thể bỏ sót việc sửa nhiều lần nhưng vẫn chưa dùng được. | Nêu rõ đang sửa điểm đón hay điểm đến; phân biệt thay địa chỉ với bổ sung chi tiết; theo dõi cùng vấn đề chưa giải quyết. Không tự xóa tỉnh cũ nếu câu mới còn mơ hồ. |
| Đổi chuyến chưa có hiệu lực | C047 có yêu cầu làm rõ điểm đến mới nhưng bản tóm tắt còn điểm cũ; sau đó khách vẫn xác nhận. C072 cho thấy địa chỉ cụ thể bị thay bằng vùng rộng. Chưa đủ trace kết luận node gây lỗi ở từng lượt. | Giữ yêu cầu sửa ở trạng thái chờ; chặn xác nhận chuyến cũ cho tới khi sửa được hoặc khách bỏ yêu cầu sửa rõ ràng. Bản mới phải được xác nhận lại. Địa chỉ rộng hơn không tự ghi đè chi tiết đã biết nếu chưa rõ ý thay thế. |
| Lời đồng ý bị coi là địa chỉ | C048/C049 có diễn biến tương ứng. Probe tái hiện một biến thể ngập ngừng rơi vào provide_info/destination với 0 lần gọi model. Một biến thể đồng ý khác đã hoạt động đúng. | Thống nhất nhận diện confirm/deny giữa các nhánh. Fallback địa chỉ cần bằng chứng địa danh; câu chưa rõ chuyển sang hiểu theo ngữ cảnh hoặc hỏi lại. Không chỉ thêm regex ở một nơi rồi để các nơi còn lại bất nhất. |
| Không nhận lựa chọn xe ngắn | C074/C082 có hai địa chỉ confirmed nhưng vehicle_type vẫn empty. Probe chỉ chứng minh số trần chưa có fast path; chưa chứng minh model nhận đủ ngữ cảnh rồi trả sai. | Nhận 4/7 và cách đọc tương đương khi câu hỏi đang chờ thực sự là loại xe. Không áp dụng toàn cục vì số có thể là số khách, giờ, địa chỉ hoặc lựa chọn khác. |
| Cổng tiếp tục/đặt mới làm mất nội dung | C056/C080/C086/C088 phải chọn lại. VoiceController._endpoint so khớp toàn câu với cụm cố định rồi return. Probe cho thấy lựa chọn kèm nội dung bị từ chối, lựa chọn đơn thuần được nhận. | Tách quyết định tiếp tục/đặt mới và phần nội dung còn lại. Sau khi chuyển trạng thái thành công, đưa nội dung đó vào cùng pipeline một lần; giữ generation guard và không mang xác nhận chuyến cũ sang yêu cầu mới. |
| Bản đồ chọn POI chưa phù hợp | C025/C046/C047/C051/C084 phải đính chính. session_city chưa được truyền thành address_city ở lời gọi resolver được kiểm tra; một số đường chọn candidates[0]. Đúng vùng phục vụ chưa đủ chứng minh đúng cơ sở. | Ưu tiên ngữ cảnh của chính địa chỉ và loại cơ sở; chỉ dùng thành phố phiên như gợi ý mềm, không ép hai đầu chuyến cùng tỉnh. Thêm vào khóa cache khi ảnh hưởng kết quả. Giữ đường xử lý POI chắc chắn; hỏi phân biệt khi mơ hồ. |
| Câu hỏi giá/khoảng cách/hành lý không được giải quyết | C014/C031/C081/C082 có fallback hoặc chỉ nhận đơn giá. Probe tái hiện một cách hỏi km không tới route tool do từ khóa hẹp. Chưa có công cụ tính tổng cước; vali cần nội dung chính sách đã duyệt. | Mở routing bằng intent/ngữ cảnh và biến thể ngôn ngữ. Phân biệt đơn giá với tổng tiền; nói rõ chưa có giá tổng chuyến, không tự tạo công thức hoặc sức chứa hành lý. Trả lời xong tiếp tục mục đang thiếu. |
| Hỗ trợ không có vòng kết thúc rõ | C068/C075/C080/C082 thể hiện phải yêu cầu lại hoặc không biết đã nối chưa; C089 có operator trả lời nên không thể kết luận handoff hỏng toàn bộ. | Ưu tiên yêu cầu gặp người rõ ràng, báo đúng đang chờ/đã nối/chưa có người nhận dựa trên dữ liệu thật. Dùng callback hiện có khi phù hợp; giữ quyền operator và guard tiếp quản. |
| Provider không sẵn sàng | Audit 254–255 ghi Cerebras rate_limited, retry_after 60 rồi 48 giây. Có thể lần sau bị cooldown cục bộ, không chứng minh có hai HTTP 429. | Giữ thông tin đã thu thập, phản hồi thời gian thử lại phù hợp và đường hỗ trợ. Giữ timeout/retry/cooldown; không retry dồn, không âm thầm chuyển mock. |

## Vì sao khách bực

Khách không được công nhận phần đã trả lời, không biết mục nào chặn, và không thấy cách thoát khi lặp. Khi đang chọn xe mà số ngắn không được hiểu, hoặc đã nói chuyến mới mà vẫn phải chọn lại, khách phải học cú pháp của bot. Khi yêu cầu đổi điểm đến chưa phản ánh nhưng bot vẫn đọc bản cũ, mức tin cậy giảm dù câu nói của bot lịch sự. Chuyển sang người hỗ trợ mà không rõ trạng thái làm tăng cảm giác bị bỏ chờ.

Đây là diễn giải từ diễn biến và một số phản ứng bực bội được ghi nhận; chưa phải khảo sát hài lòng hoặc số đo tỷ lệ bỏ cuộc.

## Cách sửa mà bảo vệ phần đang ổn

Không thể cam kết tuyệt đối không hồi quy trước khi sửa và kiểm thử. Cách giảm rủi ro là chia thay đổi theo cơ chế, giữ hợp đồng hiện tại và luôn có ca đối chứng.

| Đợt | Phạm vi đề xuất | Nghiệm thu bắt buộc trước mở rộng |
|---|---|---|
| 1 — bảo vệ tính đúng của chuyến | Sửa điểm đón/đến đang lỗi, yêu cầu sửa còn chờ, chặn xác nhận cũ | Đổi được đúng slot, slot khác giữ nguyên; ngoài vùng vẫn bị chặn; không lưu khi sửa chưa giải quyết; sửa sau xác nhận làm hết hiệu lực xác nhận cũ. |
| 2 — nhận câu trả lời tự nhiên | Số chọn xe, confirm/deny, tiếp tục/đặt mới kèm nội dung | Câu ngắn đúng focus tiến lên; phủ định không thành đồng ý; đồng ý kèm sửa không đặt chuyến cũ; nội dung sau chọn mới được xử lý đúng một lần. |
| 3 — giảm vòng lặp | Theo dõi vấn đề chưa giải quyết và phản hồi chỉ rõ slot | Hai lượt không giải quyết cùng vấn đề phải đổi cách hỏi, trình bày phần đã biết; sau đó có đường nhập chữ/hỗ trợ. Không tính hỏi FAQ hợp lệ là thất bại. Không chỉ dùng revision vì raw thay đổi vẫn có thể không giải quyết được vấn đề. |
| 4 — map và QA | Ngữ cảnh địa chỉ, phân biệt POI, routing câu hỏi, nội dung approved | Chuyến liên tỉnh vẫn đúng; ngữ cảnh hai địa chỉ không lẫn; địa điểm chắc chắn vẫn đi đường nhanh; giữ số nhà/cổng; không tạo giá hay sức chứa không có nguồn. |
| 5 — vận hành và audio | Trạng thái hỗ trợ, cooldown, trace hạn chế dữ liệu riêng | Handoff không bị bot chiếm lại; lỗi provider không mất state; kiểm tra audio thật ở một và bốn phiên trước kết luận độ trễ/ngắt lời. |

Các bất biến phải giữ trong mọi đợt:

- Reducer là nơi duy nhất quyết định slots/revision/readiness; service chỉ đề xuất dữ liệu.
- Chỉ báo đặt thành công sau SQLite commit; commit lỗi vẫn thử lại được.
- Lượt bị hủy và executor muộn không được ghi state hoặc booking; giữ version/turn guard, kiểm tra cả hai thứ tự hoàn tất khi có cạnh tranh.
- Web và LiveKit dùng chung admission SQLite; giữ reservation/heartbeat/expiry/release khi lỗi.
- Không đổi HTTP API, schema, seed, provider config hoặc lệnh chạy trong các bản vá hẹp.
- Giữ kiểm tra vùng phục vụ và giới hạn xe hiện có. Không bỏ delivery guard để làm câu đồng ý có vẻ được nhận nhanh hơn.

## Bộ hồi quy và phát hành

Tạo fixture tổng hợp, không đưa transcript khách vào test. Mỗi lỗi có ca tương đương và ca đối chứng: lời đồng ý đang nhận đúng, đặt mới đơn thuần, địa chỉ đủ tỉnh, POI rõ, đặt xe bình thường, khách sửa sau xác nhận, lỗi commit và callback/handoff thành công.

Nhóm test liên quan: tests/test_conversation_experience.py, test_bot_conversation_fixes.py, test_nlu_recovery.py, test_address_refinement.py, test_candidate_filter.py, test_candidate_speech.py, test_booking_suggestions.py, test_latency_booking.py, test_voice_controller.py, test_web_contract.py, test_admission.py và test_production_features.py. Chạy nhóm theo thay đổi; nếu refactor nhiều module thì chạy toàn suite. Cần đọc fixture từng file trước khi chọn lệnh cuối cùng.

Môi trường offline phải đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH và ADMISSION_DB_PATH riêng dưới .tmp/ trước import. Provider lỗi dùng SDK mock. So sánh lỗi với baseline, không xóa hoặc skip assertion để đạt xanh.

Với bản vá hẹp: từng commit có thể hoàn tác độc lập sau khi người dùng yêu cầu commit. Với thay engine lớn: cờ bật, cố định engine theo phiên và checkpoint tương thích; thử offline rồi tài khoản kiểm thử trước mở rộng. Tài liệu [kế hoạch thiết kế lại](../../docs/CONVERSATION_REDESIGN_PLAN.md) là phương án lớn chưa triển khai; không cần lấy toàn bộ làm điều kiện để sửa các lỗi hẹp đã tái hiện.

Trace mới nên có route, model/prompt version, loại hành động, slot đang chặn, kết quả công cụ, mã lỗi, revision và trạng thái delivery; không ghi nội dung địa chỉ/transcript vào log mới. Thu audio cần phạm vi và quyền phù hợp. Chỉ đánh giá độ trễ khi có số đo theo chặng; audit hiện có 0/260 latency nên không tính p95 từ tập này.

## Kiểm tra đã thực hiện trong lần đối soát này

Đọc lại cả 7 CSV, kiểm tra 7 hash và số dòng đều khớp; đối chiếu snapshot trạng thái C047/C068/C072/C074/C079/C082 với nhận định cũ. Đọc code fast_extract, focused-address rules, resume endpoint, map resolver, bộ đếm thất bại và routing QA.

Chạy lại script probe cũ bằng Python .venv với đường ghi kết quả chuyển trong bộ nhớ sang .tmp/call-causes-recheck-20261015.json để bảo toàn bằng chứng cũ: 11/11 quan sát khớp, 0 lỗi. Đó là kiểm tra cơ chế gồm cả ca hoạt động đúng, không phải 11 lỗi đã sửa hoặc toàn suite đã đạt. Không gọi provider/map live; không thay ứng dụng; chưa chạy pytest, A/B model hay audio thật.
