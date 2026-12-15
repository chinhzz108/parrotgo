# Hành vi hội thoại và nghiệm thu trải nghiệm

`NLU_ENGINE=model_v2` thay phần phân loại bằng luật trong tài liệu này bằng một lượt model nhận toàn câu; reducer, delivery, giới hạn dịch vụ và commit vẫn do code kiểm soát. Engine mặc định `legacy` trong giai đoạn nghiệm thu. Xem [hợp đồng và nghiệm thu model](MODEL_UNDERSTANDING.md); các mô tả fast path/parser dưới đây là luồng legacy.

## Hiểu toàn lượt

NLU xử lý cả lượt một lần: các cập nhật booking, câu hỏi theo thứ tự và yêu cầu điều khiển hội thoại. Fast path chỉ nhận câu đơn giản khớp toàn câu. Với live, câu nhiều ý được gửi nguyên lượt đến provider; không gọi provider riêng cho từng mệnh đề. Parser mock dùng ranh giới ý có dấu hiệu rõ, giữ dấu phẩy/liên từ trong địa chỉ khi không có yêu cầu độc lập theo sau.

“Đón tôi tại X được không?” là đề xuất địa chỉ cần tra/xác nhận. Xe hoặc số người nằm trong câu hỏi giả định là tư vấn; “Tôi đi 5 người” là dữ liệu thực của chuyến. Validator kiểm tra source_text và câu hỏi là đoạn lời khách, không nhận nguồn do provider tự tạo.

QA trả từng câu hỏi, dùng booking state sau reducer, giữ phạm vi xe riêng và dùng lại kết quả cho câu hỏi lặp trong lượt. Một công cụ lỗi không làm mất phần còn lại. Kết quả `qa_response.metadata.answers` chứa từng đáp án, câu hỏi, nguồn và trạng thái thành công.

Câu hỏi danh mục như “những loại ô tô nào”, “có các loại ô tô nào” hoặc “tổng đài có ô tô gì” được trả trực tiếp từ cấu hình xe hỗ trợ (ô tô bốn chỗ và bảy chỗ), không chuyển xuống RAG chính sách. Phụ đề LiveKit chỉ hiển thị text của segment `voice_playback` ở pha `started`, khóa theo turn/response/playback hiện hành; filler và câu trả lời là hai segment riêng, không ghép filler đã nói xong vào câu trả lời kế tiếp.

## Một quyết định mỗi lượt

`last_bot_action` lưu việc đặt xe đang chờ. `presented_question` lưu câu hỏi thực sự được trình bày, action, booking_revision và response_id. `response_plan` là các đoạn answer/question; chỉ có tối đa một đoạn yêu cầu quyết định. `pending_suggestion` chỉ chứa lời mời đang được hỏi; `deferred_suggestion` chưa được mời nên không nhận đồng ý ngắn.

Khi AddressBridge có nhiều kết quả, hệ thống chỉ giữ và đọc kết quả xếp hạng cao nhất để khách xác nhận; không đọc danh sách hoặc hỏi “phương án 1/2”. Câu đồng ý cho đề xuất top-1 là lần xác nhận địa chỉ duy nhất: reducer chốt slot nếu địa chỉ đầy đủ/hợp lệ rồi chuyển sang thông tin còn thiếu tiếp theo. Câu phủ định bỏ ứng viên và hỏi thêm đường, phường/xã hoặc mốc; không tự chọn kết quả thứ hai.

Khi khách vừa xác nhận một địa chỉ và bot chuyển sang hỏi địa chỉ còn lại, lời đáp xác nhận ngắn địa chỉ vừa chốt trước khi đặt câu hỏi mới. Mọi câu làm rõ địa chỉ phải gọi rõ vai trò “điểm đón”, “điểm đến” hoặc “điểm dừng”, tránh khiến khách hiểu rằng địa chỉ vừa xác nhận bị thay thế.

Câu đồng ý tự nhiên như “chuẩn rồi em ơi” dùng bộ nhận diện polarity chung; câu hỏi hoặc câu nhiều ý không được coi là đồng ý đơn thuần. Với “đúng rồi em, đón tôi ở X” khi đang xác nhận điểm đến, NLU vẫn xử lý nguyên lượt một lần. Sau extraction, luồng legacy gắn mệnh đề đồng ý rõ ràng ở đầu câu với câu hỏi địa chỉ đã trình bày, qua metadata nội bộ `turn_address_confirmation` gồm target, booking_revision và response_id; cập nhật điểm đón được giữ riêng. Metadata được xóa khi bắt đầu lượt và khi extraction không tạo binding. Reducer kiểm tra binding trước khi chốt địa chỉ; `model_v2` tiếp tục dùng question reference đã được xác thực. Sửa chính địa chỉ đang hỏi ưu tiên hơn lời đồng ý, nên địa chỉ thay thế vẫn cần xác nhận. Chọn ứng viên AddressBridge chỉ chốt sau khi map giải được đúng ứng viên và câu hỏi/revision còn hợp lệ. Xác nhận toàn chuyến trước commit vẫn là bước riêng.

Khi phát hành bản sửa xác nhận địa chỉ: đối chiếu SHA/digest đang chạy của cả Web và worker với bản đã kiểm thử; mở phiên mới, thử câu đồng ý có “em ơi” và câu vừa đồng ý vừa bổ sung địa chỉ khác. Mỗi địa chỉ đầy đủ chỉ được hỏi xác nhận một lần; trước khi khách xác nhận tóm tắt chưa có booking, sau đó chỉ có một booking. Kiểm tra ngắt lời/câu hỏi chưa phát xong không bị nhận đồng ý. Test offline không thay thế nghiệm thu STT/TTS và delivery trên cuộc gọi thật.

Khi khách hỏi ngược, bot trả lời rồi quay lại một câu hỏi ngắn. Gợi ý khác slot được hoãn. Không gợi ý khi đáp án chưa xác minh thành công. Với xác nhận toàn chuyến, bot chỉ dùng câu quay lại ngắn nếu câu xác nhận trước đó cùng revision đã được trình bày; nếu chưa có hoặc dữ liệu đổi, đọc đủ thông tin.

Đáp án dài khi hơn ba câu hoặc hơn 80 đơn vị phân cách bằng khoảng trắng. Bot không cắt bỏ nội dung, chia thành nhóm tối đa hai câu khi có ranh giới câu, và hoãn câu hỏi đặt xe. Câu đơn dài không có ranh giới rõ được giữ nguyên. Đây là quy tắc tổ chức văn bản, không phải ước tính thời lượng audio.

Sau đáp án không có câu hỏi, “vâng” chỉ ghi nhận và đưa bot trở lại câu hỏi đặt xe. Voice/Web Speech dùng thời gian chờ hiện có để gửi tín hiệu tiếp tục riêng; lời nhắc này không tăng fallback. Sau khi bot đã hỏi lại, im lặng tiếp theo dùng timeout thông thường.

Checkpoint cũ có cả xác nhận và gợi ý vẫn giữ guard hỏi rõ. Lượt thoại bị hủy/executor cũ không được ghi state hay booking; thành công chỉ được thông báo sau SQLite commit. Commit lỗi thay cả lời nói, response_plan và câu hỏi thử lại để audio không đọc bản thành công cũ.

## Nghe lại, nói chậm và địa chỉ thiếu thành phần

- “Nói lại/không nghe rõ” đọc câu hỏi cuối; nếu lượt trước chỉ là đáp án, đọc lại đáp án.
- Khi khách chỉ rõ điểm đón/đến, giờ, xe hoặc phần giá/sức chứa/quãng đường/chính sách, bot chọn phần tương ứng. Nếu chưa có phần đáp án đó, thông báo rõ.
- “Đọc lại thông tin chuyến” đi qua tóm tắt toàn chuyến. “Ý em là gì?” giải thích việc đang cần và hỏi lại cùng một quyết định.
- Yêu cầu điều khiển có kèm dữ liệu sửa vẫn cập nhật dữ liệu rõ ràng trước khi tạo lời đáp. Yêu cầu điều khiển đơn thuần không biến thành địa chỉ hoặc tăng fallback.
- “Nói chậm” dùng speech_rate=0.85 trong phiên; “nói bình thường” trở về 1.0. Tốc độ mặc định không đổi. Browser fallback nhân tốc độ cũ 1.05 với tùy chọn phiên.
- Nếu adapter chỉ trả địa chỉ định dạng mà thiếu name, giữ tên địa điểm provider đã trả. Khi thiếu phường, xác nhận tên trước rồi hỏi phường; không coi địa chỉ là đầy đủ hoặc tự điền phường.

## Các adapter và bổ sung API tương thích

LiveKit phát từng đoạn qua TTS streaming; chỉ câu hỏi hoàn tất mới được đánh dấu đã nghe. Filler và đáp án không đánh dấu câu hỏi. Khi có transcript phát dở khớp chính xác, recovery bỏ phần đáp án đã phát; câu hỏi phát dở được đọc lại đầy đủ. Cache PCM tốc độ thường không được dùng khi khách yêu cầu chậm; Azure SDK hiện cài hỗ trợ ProsodyConfig(rate).

API turns giữ các trường cũ và thêm `response_plan`, `speech_rate`, `resume_after_answer`, `question_response_id`. `TurnRequest` thêm hai trường tùy chọn `heard_response_id` và `question_delivered`. Client chat cũ không gửi chúng vẫn hoạt động theo luồng văn bản. Web Speech gửi tình trạng phát audio; mã cũ hoặc câu hỏi chưa phát xong không xác nhận booking. Đây là guard phía adapter, không phải cơ chế xác thực người dùng.

`TTSRequest` thêm `speech_rate` mặc định 1.0, giới hạn 0.5–2.0; SSML và cache key có tốc độ. Ticket vẫn dùng một lần, không chứa địa chỉ trong URL. Web Speech vẫn nghe/nói luân phiên và hiển thị trạng thái chờ bot nói xong; LiveKit hỗ trợ ngắt lời. Không đổi endpoint, SQLite schema, admission, seed hay provider.

## Kiểm thử offline

Đặt rõ LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false và DB riêng trước import; dùng Python `.venv`, basetemp riêng dưới `.tmp/`. Test RAG dùng Chroma riêng và cache embedding sẵn.

Các test chính: `test_conversation_experience`, `test_booking_suggestions`, `test_nlu_recovery`, `test_voice_controller`, `test_voice_streaming`, `test_web_contract`; sau thay nhiều module chạy toàn suite. `node --check src/web/static/js/app.js` kiểm tra cú pháp frontend. Test xanh không chứng minh audio live đạt mục tiêu.

## Nghiệm thu audio live còn phải đo

Chuẩn bị audio tổng hợp gán nhãn gồm các nhóm sau, cùng kịch bản baseline và bản mới; không dùng transcript khách thật:

| Nhóm | Tình huống | Kết quả cần xác minh |
|---|---|---|
| Hỏi ngược | Sức chứa/giá lúc xác nhận địa chỉ/toàn chuyến | Đủ đáp án, một quyết định, không hỏi lại do mơ hồ |
| Nhiều ý | Đón/đến/xe/giờ/số khách/ghi chú và hai câu hỏi | Đúng toàn bộ dữ liệu nguồn và đủ ý trả lời |
| Nghe lại | Nhắc lại phần giá, địa chỉ; nói chậm rồi nói bình thường | Đúng phần, không sửa slot, tốc độ nghe được |
| Khoảng nghỉ | Nghỉ giữa địa chỉ, giữa các ý, tự đính chính | Không cắt sớm, lấy dữ liệu cuối đúng |
| Ngắt lời | Trong đáp án, câu hỏi, filler, provider work và sát commit | Không nhận câu chưa nghe, không ghi/phát kết quả cũ |
| Nhiễu | Loa vọng, tiếng nền, giọng Bắc/Trung/Nam | Không lấy tiếng nền làm lời khách |

Mỗi nhóm chạy tải 1 và 4 phiên, cold/warm, cùng provider/thiết bị/mạng. Gán nhãn âm tiết cuối của khách và onset đáp án hữu ích tại loa; không lấy filler làm đáp án và không dùng số từ thay giây audio. Thu tỷ lệ đủ ý, sửa sai slot, số câu hỏi, số lượt hoàn tất, thời lượng audio, p50/p95 tới đáp án hữu ích, cắt sớm/ngắt nhầm.

Chỉ nghiệm thu khi các ca xác định đạt, không có commit sai, median thời lượng nhóm hỏi ngược giảm ít nhất 20%, p95 đáp án hữu ích tăng không quá 10%, cắt lời sớm không tăng và các mục tiêu ngắt lời trong [VOICE_INTERRUPTION](VOICE_INTERRUPTION.md) được kiểm chứng. Chưa có bộ audio/thiết bị đối chiếu thì để các chỉ số này ở trạng thái chưa đo; không đổi mặc định VAD/endpoint/model để bù số đo thiếu.

Hiện trạng ngày 15/10/2026: phạm vi bảy tỉnh/thành, chỉ đặt ô tô bốn/bảy chỗ, ngắt hẳn nội dung thường trên STT final, executor map ba worker và cơ chế gốc/alias có xác nhận. Cấu hình, catalog, giới hạn và nghiệm thu tại [VOICE_UPGRADE](VOICE_UPGRADE.md).

Sau sửa hội thoại production ngày 15/10: “alo”, “xin chào” được trả lời “Em nghe rõ ạ” trước câu hỏi đang chờ, không cập nhật địa chỉ hoặc xác nhận booking. “Đi chơi” luôn có luồng hỏi hoạt động/khu vực kể cả khi catalog POI tắt; khách nói điểm đến cụ thể sẽ thoát tư vấn để tra địa chỉ. “Đi Hồ Tây” được chuẩn hóa thành điểm đến Hồ Tây, không kế thừa focus điểm đón. Các câu bổ sung như “tôi bổ sung là ở Ocean Park” được làm sạch rồi hợp nhất từ raw khách và tra lại; không kế thừa địa chỉ bot chưa được xác nhận. QA tự giới thiệu ParrotGo; FAQ có giới hạn bán kính cũ được thay bằng policy bảy tỉnh hiện hành. Các bảo vệ revision, delivery và commit không đổi.
