# Rà soát trải nghiệm hội thoại ParrotGo — 13/10/2026

## Yêu cầu được làm rõ

Mục tiêu là đánh giá bot có hiểu đủ ý, phản hồi đúng trọng tâm và giữ nhịp hội thoại dễ theo dõi khi khách đặt xe bằng tiếng Việt. Phạm vi gồm chat, core dùng chung và cơ chế voice; chưa thay đổi hành vi ứng dụng trong đợt này. Không thể khẳng định đã tìm được mọi trường hợp có thể xảy ra chỉ bằng đọc code và chạy offline.

Đầu ra cần có: tình huống, lời khách tổng hợp, hành vi hiện tại, hậu quả, nguyên nhân, mức ưu tiên và tiêu chí nghiệm thu. Phân biệt lỗi thực sự với thiếu tính năng, lỗi mock và rủi ro âm thanh cần đo trực tiếp.

## Kết luận từ bằng chứng

1. Ghép quá nhiều nội dung là hành vi được thiết kế và được test bảo vệ, không phải LLM tự nói dài. `response_synthesizer_node` ghép QA + action + suggestion. `action_policy_node` phục hồi câu hỏi còn chờ; gợi ý chỉ thay câu hỏi nếu cùng một slot. Hai mục đích khác nhau vẫn thành hai câu hỏi.
2. Guard phân biệt “vâng/không” bảo vệ state, nhưng tạo thêm lượt làm rõ do chính bot vừa hỏi hai việc. Cần xử lý từ khâu chọn nội dung nói; không bỏ guard để làm luồng có vẻ nhanh hơn.
3. QA trả kết quả đầu tiên theo thứ tự state → xe → tuyến → địa điểm → FAQ. Chưa có cơ chế theo dõi từng câu hỏi trong một lượt, nên có thể bỏ qua câu hỏi còn lại.
4. Tách câu hỗn hợp bằng regex loại bỏ mệnh đề có dấu hỏi/từ hỏi khỏi phần cập nhật. Câu yêu cầu lịch sự có “được không?” có thể mất dữ liệu trước cả provider live.
5. `validate_spoken_text` chỉ kiểm tra định dạng/enum/JSON/ANSI; không đánh giá độ dài, số câu hỏi, mức lặp hoặc khả năng nghe hiểu.

Bằng chứng tái hiện: [probes.json](../reports/conversation-audit-20261013/probes.json). Các đầu vào đều tổng hợp, không dùng transcript khách hàng. NLU/map mock, RAG tắt; lỗi parser mock không tự chứng minh provider live cũng sai.

## Tình huống đã tái hiện

| Mã / ưu tiên | Đầu vào và bối cảnh | Hành vi hiện tại / hậu quả | Nguyên nhân / mức chắc chắn |
|---|---|---|---|
| U01 / P1 | Chờ xác nhận địa chỉ; “Có 5 người thì đi xe nào?” | Trả sức chứa + xác nhận địa chỉ + hỏi chọn xe; khách phải nhớ hai quyết định | Ghép ba khối; tái hiện core |
| U02 / P1 | Tiếp U01, “Vâng” | Hỏi đồng ý xác nhận hay gợi ý; thêm lượt vì câu hỏi của bot mơ hồ | Guard đúng nhưng thiết kế lời thoại gây mơ hồ; tái hiện |
| U03 / P1 | “Điểm đón ở đâu và giờ đón lúc mấy giờ?” | Chỉ trả điểm đón, bỏ câu hỏi giờ | QA state trả sớm; tái hiện, không phụ thuộc chất lượng LLM |
| U04 / P1 | “Xe 4 chỗ chở mấy người và chuyến đi mất bao lâu?” | Chỉ trả sức chứa, bỏ thời gian; thêm hỏi địa chỉ và chọn xe | QA xe trả sớm; tái hiện |
| U05 / P1 | “Chọn xe 7 chỗ, đón tôi tại Ga Hà Nội được không?” | Ghi xe nhưng không ghi điểm đón; trả thiếu thông tin quy định | Bộ tách hỗn hợp bỏ mệnh đề yêu cầu có từ hỏi; chạy trước live |
| U06 / P1 | Sau U01, “Nói lại giúp tôi” | Trích “Nói lại” thành pickup, hỏi mốc gần đó | Nhánh focused address/rules; tái hiện cấu hình hiện tại, cần kiểm tra biến thể live |
| U07 / P2 | “Tôi đi 5 người, xe nào phù hợp?” | Ghi 5 khách; trả cả hai loại xe rồi gợi ý 7 chỗ | Câu QA bị tách khỏi số khách; tư vấn sức chứa dùng số trong query, gợi ý dùng state; tái hiện |
| U08 / P1 | Một lượt có đón, đến, xe, số người, giờ, ghi chú và giá | Trích destination thành “Bệnh viện E, chọn”; pickup_time chứa cả câu; giá trả fallback chung | Parser mock/biên mệnh đề; tái hiện offline, chưa kết luận live |

Ví dụ U01 thực tế: “Dạ với 5 người, mình có thể đi ô tô bảy chỗ, tối đa 7 hành khách ạ. Dạ có phải mình muốn đón tại 120 Lê Duẩn, Hà Nội không ạ? Mình có muốn chọn ô tô bảy chỗ không ạ?”

## Các trường hợp bổ sung cần nghiệm thu

Đây là ma trận rủi ro để mở rộng kiểm tra, không phải danh sách lỗi đều đã xác nhận.

| Nhóm | Tình huống cần kiểm tra | Bằng chứng / giới hạn hiện tại | Mong muốn |
|---|---|---|---|
| Hỏi ngược | Hỏi FAQ lúc chờ xác nhận toàn chuyến | Policy có thể đọc lại toàn chuyến sau đáp án; test yêu cầu câu xác nhận còn hiện | Đáp án + một câu quay lại ngắn, không đọc lại toàn bộ nếu không đổi dữ liệu |
| Gợi ý | Hỏi giá nhưng chưa có giá xác nhận | Test vẫn cho phép gợi ý chọn xe sau trả không có thông tin | Không mời quyết định dựa trên đáp án còn thiếu |
| Nhắc lại | “nhắc lại”, “không nghe rõ”, “nói chậm”, “ý em là gì” ở mỗi focus | Template repeat có thể trả toàn bộ lời bot trước; chưa có chọn phần nghe lại | Nhắc phần cần nghe, không lặp cả QA và lời mời mới |
| Trả lời kép | “đúng địa chỉ, nhưng đổi xe”; “không, tôi hỏi giá” | Có test một số kết hợp, không bao phủ toàn bộ phủ định | Chỉ sửa/xác nhận đúng đối tượng khách nói |
| Đổi ý | Khách sửa nhiều slot, sửa lần hai, tự đính chính trong một câu | Cần kiểm tra reducer/revision với lời sửa mới | Không giữ giá trị đã bị khách rút lại; xác nhận dữ liệu mới |
| Nhiều ý | Nhiều câu FAQ, hai địa điểm, nhiều điểm dừng, câu hỏi xen dữ liệu | QA chỉ có một kết quả; phân tách dựa dấu câu/liên từ | Ghi đủ dữ liệu chắc chắn; trả hoặc công khai hoãn từng câu hỏi |
| Thiếu dấu câu | Transcript STT không có dấu phẩy/dấu hỏi | Bộ tách dựa dấu câu và “và/còn/nhưng” | Hành vi tương đương phiên bản có dấu câu |
| Địa chỉ | Tên riêng có “và”, số nhà/ngõ, cổng bệnh viện, trùng tên, địa danh đổi tên | Map có xác nhận, narrowing và phạm vi; vẫn ưu tiên kết quả đầu theo luồng hiện có | Không đọc dài danh mục hành chính; hỏi đúng chi tiết phân biệt |
| Đồng ý ngắn | “ừ”, “vâng”, “đúng” ở giữa hoặc cuối audio | Voice lọc lời đệm theo overlap và question_delivered | Không mất lựa chọn thật; không xác nhận thứ chưa nghe |
| Dừng để nghĩ | Khách nghỉ giữa địa chỉ hoặc giữa các ý | Endpoint 350/650 ms; kéo dài một số địa chỉ dang dở tới 2,5 s | Không cắt lượt vì khách nghỉ tự nhiên; đo với audio |
| Ngắt lời | “khoan”, đổi địa chỉ lúc bot đọc dài, nói bổ sung khi provider đang chạy | Có version guard, recovery đọc lại câu hỏi trước | Dừng đúng, giữ ý mới, không lặp cả câu dài gây ngắt lần nữa |
| Nhiễu | Loa vọng, người bên cạnh, TV, tiếng xe, giọng vùng miền | Echo heuristic/AEC không chứng minh nhận đúng người nói | Đo lỗi nhận nhầm/mất lời với audio gán nhãn |
| Chờ phản hồi | Filler nối đáp án; provider chậm/cold; tải 4 phiên | Filler đang phát được đọc hết; API web không đo worker | Đo từ âm tiết cuối tới đáp án hữu ích tại loa |
| Kênh web | Web Speech khách hỏi lúc bot nói | Fallback dừng nghe khi nói, khác LiveKit | UI báo trạng thái rõ; không hứa ngắt lời ở kênh không hỗ trợ |
| Thông tin dịch vụ | Giá, thời tiết, tài xế đến, quãng đường | ETA tài xế/thời tiết chưa tích hợp; tuyến là ước tính hình học | Nêu đúng giới hạn, tránh làm khách hiểu là số liệu điều phối thực |
| Kết thúc | Khách sửa/hủy sau lưu booking; nhờ gặp người thật | Phiên terminal; handoff là trạng thái, chưa chứng minh nối nhân viên | Phân biệt đã lưu yêu cầu với đã có tài xế; hướng tiếp theo rõ ràng |
| Lỗi dịch vụ | Timeout/rate limit/map/commit, lặp lỗi nhiều lần | Có thông báo/guard; chưa đo mức khó chịu | Nói việc nào chưa làm được, giữ dữ liệu và đường thử lại |

## Yêu cầu hành vi đề xuất

Đây là tiêu chí cho đợt sửa tiếp theo, chưa được triển khai.

1. Mỗi lượt bot chỉ có một câu yêu cầu người dùng ra quyết định. Câu trả lời có thể nhiều ý nếu khách hỏi nhiều ý; không tự nối thêm nhiều lời mời.
2. Khi khách hỏi ngược, ưu tiên trả lời câu hỏi. Giữ hành động đặt xe đang chờ trong state; chỉ quay lại bằng một câu ngắn khi phù hợp. Gợi ý khác slot được hoãn. Không chỉ ẩn câu hỏi rồi để “vâng” áp dụng vào câu khách chưa nghe.
3. Phân biệt câu hỏi thông tin và yêu cầu lịch sự: “đón ở X được không?” vẫn là đề xuất điểm đón cần xác minh, không phải FAQ chung.
4. Tách và theo dõi từng ý: dữ liệu cung cấp, dữ liệu sửa, câu hỏi và phủ định. Ý đã hiểu được ghi nhận theo reducer; ý chưa trả lời được báo rõ, không im lặng bỏ qua.
5. “Nói lại/không nghe rõ” không được trở thành địa chỉ. Hỗ trợ nghe lại phần cuối hoặc phần khách yêu cầu. “Nói chậm” cần thay đổi cách phát nếu adapter hỗ trợ, không chỉ đổi văn bản.
6. Giữ mọi guard hiện có: không tự chọn xe từ câu tư vấn, không commit khi chưa xác nhận, không nhận xác nhận khi câu hỏi chưa được phát, không để executor cũ ghi đè.
7. Đề xuất giới hạn ban đầu: đáp án thường 1–3 câu ngắn; câu xác nhận chuyến là ngoại lệ theo dữ liệu. Đo thời lượng TTS thực tế; không chuyển số từ thành cam kết giây nghe.

Ví dụ U01 mong muốn: “Với 5 người, xe 7 chỗ phù hợp ạ. Điểm đón của mình là 120 Lê Duẩn, Hà Nội, đúng không ạ?” Gợi ý chọn xe được đưa ở lượt chọn xe sau đó. Ví dụ U05: ghi đề xuất xe/địa chỉ, tra bản đồ rồi hỏi xác nhận địa chỉ; chưa coi câu “được không” là đồng ý đặt chuyến.

## Thứ tự xử lý và tiêu chí kiểm tra

- P1: lỗi mất ý/sửa sai địa chỉ, nhiều câu hỏi gây đồng ý mơ hồ, QA bỏ câu hỏi. Viết ca nghiệm thu trước khi sửa NLU/policy/synthesizer; cập nhật test cũ đang yêu cầu ghép ba khối theo đặc tả mới.
- P2: câu quay lại dài, gợi ý khi thiếu đáp án, nghe lại, tư vấn thiếu ngữ cảnh. Đánh giá toàn phiên thay vì chỉ từng câu đúng riêng lẻ.
- Voice: bộ audio tổng hợp có gán nhãn, giọng vùng miền, khoảng nghỉ, ngắt lời, nhiễu; tải 1 và 4 phiên, cold/warm, cùng thiết bị/provider/mạng.

Các chỉ số cần thu: tỷ lệ đủ ý, tỷ lệ slot bị sửa sai, số quyết định bot hỏi mỗi lượt, tỷ lệ hỏi lại do bot tạo mơ hồ, số lượt hoàn tất chuyến, số lần lặp không cần thiết, thời lượng audio, p50/p95 tới đáp án hữu ích, tỷ lệ cắt lời sớm/ngắt nhầm. Chưa có số đo live để đặt baseline thực tế. Bộ tình huống U01–U08 phải có expected state và expected response theo đặc tả; test an toàn booking/commit/cancellation tiếp tục phải đạt.

## Giới hạn đánh giá

Chưa gọi LLM/Vietmap/STT/TTS live, chưa nghe audio, chưa đo tốc độ giọng hoặc trải nghiệm khách thật. RAG tắt nên không dùng kết quả FAQ fallback để đánh giá chất lượng index production. Test xanh chứng minh hành vi được lập trình, không chứng minh hội thoại tự nhiên. Repo có nhiều thay đổi sẵn; đợt rà soát chỉ bổ sung tài liệu và bằng chứng, không sửa runtime.
