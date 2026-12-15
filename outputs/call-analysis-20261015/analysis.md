# Phân tích lỗi gây khó chịu trong cuộc gọi ParrotGo

Dữ liệu có thời gian tạo phiên từ 12/10/2026 07:03 đến 15/10/2026 22:11, giờ Việt Nam. Phân tích snapshot đã xuất, chưa phải nghiệm thu phiên bản đang chạy.

## Phạm vi và cách đọc

Đã đọc 7 CSV: 90 phiên, 1.127 dòng transcript, 260 audit, 7 booking, 33 tin nhắn nhập chữ, 23 gap và 0 booking audit. Transcript có 316 khách final, 504 bot final, 3 operator final, 297 khách interim và 7 bot interim. Chỉ đọc final để đánh giá diễn biến; không đếm interim thành lượt mới. Một phản hồi bot có thể gồm nhiều đoạn.

C001–C090 là thứ tự bản ghi calls.csv, bỏ header. Số bằng chứng là cột id trong transcripts.csv, trừ khi ghi audit; không phải số dòng vật lý. Báo cáo chỉ diễn giải, không chép transcript, tên, điện thoại, tài khoản hay địa chỉ cụ thể của khách.

23 phiên đầu thuộc dữ liệu legacy có gap, nhiều phiên chào/prewarm. Trong 67 phiên còn lại, 43 có khách final. Toàn tập có 66 phiên có khách final, 4 phiên hoàn toàn không có transcript. Có thử hệ thống, hội thoại nền, gọi lại; không đủ nhãn để đếm khách thật hoặc khách duy nhất.

7 booking đều confirmed và dispatch_status=not_integrated: đã lưu yêu cầu, chưa chứng minh đã điều xe. Không dùng 7/90 hoặc 7/43 làm tỷ lệ chuyển đổi. outcome trống ở 67 phiên; collecting sau kết thúc chưa đủ chứng minh khách bỏ cuộc vì lỗi.

## Các vấn đề ưu tiên

| Ưu tiên | Lỗi | Ví dụ đã kiểm tra | Hậu quả |
|---|---|---|---|
| P0 | Kẹt vòng lặp ngoài khu vực | C068, C079 | Khách đổi câu trả lời nhưng bot vẫn lặp, có bực bội rõ |
| P0 | Sửa điểm đến chưa áp dụng, mất địa chỉ cụ thể | C047, C072 | Rủi ro lưu chuyến khác ý định vừa nêu |
| P1 | Không hiểu lựa chọn xe ngắn | C074, C082 | Khách trả lời lại rồi bị đưa sang hỗ trợ |
| P1 | Hiểu sai đồng ý/phủ nhận | C042, C044, C048, C049 | Tra địa chỉ từ lời đồng ý hoặc giữ ứng viên bị bác |
| P1 | POI thiếu ngữ cảnh | C025, C046, C047, C051, C084 | Khách phải đính chính nhiều lần |
| P1 | Chọn tiếp tục/đặt mới quá cứng | C056, C080, C086, C088 | Đã nêu yêu cầu mới vẫn bị hỏi lại |
| P1 | Handoff khó hoặc trạng thái chờ chưa rõ | C068, C075, C080, C082 | Không biết đã chuyển chưa, phải yêu cầu lại |
| P1 | FAQ giá/hành lý lệch nhu cầu | C014, C031, C081, C082 | Không biết tổng tiền hoặc chọn xe nào |
| P1 | Provider rate limit | C088 | Hai lượt liên tiếp không xử lý được |

Các nhóm trùng phiên; số ví dụ không phải tỷ lệ lỗi. P0 là ưu tiên nghiệp vụ, không khẳng định đã điều xe sai thực tế.

## 1. Vòng lặp khu vực phục vụ

C068: sau địa chỉ ngoài vùng, khách chọn lại thành phố được phục vụ rồi nêu sân bay trong vùng nhưng bot vẫn nhiều lần nhắc giới hạn. Khách than phiền và chửi bực. Hai yêu cầu hỗ trợ tiếp tục bị đáp bằng câu hỏi lựa chọn; cuối cùng bot kết thúc vì không nhận phản hồi. Tham chiếu 1195–1283, trọng tâm 1201–1206, 1228–1241, 1253, 1269–1283.

C079: khách chọn thành phố hợp lệ hai lần nhưng bot tiếp tục nhắc giới hạn; khách chất vấn vì đã chọn rồi. Tham chiếu 1552–1574, trọng tâm 1554–1568.

Giả thuyết cần replay: slot ngoài vùng cũ/focus sửa chưa được thay đúng, hoặc policy bị chặn bởi slot khác. Cần hỏi đúng slot lỗi, nhận địa chỉ thay thế và có đường thoát sau nhiều lần không tiến triển. Kiểm tra reducer, action policy, address dialogue; chưa xác định nguyên nhân code chỉ từ transcript.

## 2. Mất ý định sửa chuyến hoặc giảm độ cụ thể địa chỉ

C047: sau khi khách làm rõ muốn đến địa danh mới, bot đọc lại chuyến vẫn giữ điểm đến trước; cuối phiên lưu chuyến cũ sau xác nhận. Tham chiếu 782–817, trọng tâm 791–806. Chắc chắn yêu cầu đổi chưa phản ánh; chưa chứng minh khách phản đối booking cuối vì vẫn xác nhận.

C072: điểm đón ban đầu là một đường cụ thể; sau các phản hồi ngắn nhận dạng lạ, bot thay bằng khu vực hành chính rộng rồi lưu chuyến. Tham chiếu 1381–1420, trọng tâm 1390–1406. C078 cũng có địa điểm rộng được xác nhận, chỉ nên đánh dấu rà soát. C058 có dấu hiệu số nhà đọc từng chữ số bị giảm còn chữ số cuối; thiếu audio và khách xác nhận nên chưa kết luận sai.

Đề xuất: bảo toàn địa chỉ cụ thể khi lời mới không đủ bằng chứng thay thế; yêu cầu đổi còn chờ phải chặn booking cũ. Kiểm tra pending_location_query/pending_address_phrase, revision, readiness; giữ reducer sở hữu cập nhật state.

## 3. Câu trả lời ngắn và xác nhận theo ngữ cảnh

C074: khách trả lời số 7 hai lần sau câu hỏi chọn xe; bot hỏi lại rồi đưa lựa chọn hỗ trợ (1456–1466). C082 có các biến thể nhận dạng xe bảy chỗ và cả số 7 vẫn không tiến lên (1729–1750).

C048: câu đồng ý làm địa điểm chuyển thành vùng rộng khác (844–851). C049: biến thể đồng ý khiến bot tra lại và tiếp tục xác nhận (885–898). C044: phủ nhận rõ nhưng bot vẫn đọc ứng viên cũ (566–580). C042: khách đính chính điểm đến nhưng bot công nhận giá trị cũ (500–501).

Đối chiếu fast_extract.py hiện tại: quy tắc chọn xe nhận số kèm từ chỉ chỗ, chưa nhận số trần. Regex xác nhận chưa bao phủ mọi biến thể ngập ngừng. Đây là điểm kiểm tra, chưa replay toàn luồng. Báo cáo sửa lúc 19:24 ngày 15/10 đã bổ sung một số dạng đồng ý; không coi mọi lỗi lịch sử là còn tồn tại. C084 cũng cho thấy một dạng từng lỗi đã giúp tiến lên ở phiên sau.

Đề xuất: hiểu số trần theo focus chọn xe; xử lý phủ nhận trước tra địa chỉ; giữ câu nhiều ý. Nếu delivery chưa đủ điều kiện thì giải thích/đọc lại ngắn, không để khách đoán.

## 4. POI thiếu ngữ cảnh hoặc sai loại cơ sở

C025/C046 ban đầu chọn cơ sở không đúng loại khách nêu, sau đính chính mới tìm ra nhà ga. C047 đã có ngữ cảnh thành phố nhưng vẫn chọn ứng viên tỉnh khác trước khi khách sửa. C051 sửa nhiều lần tên khu đô thị/tòa nhà. C084 chọn gara/cơ sở trùng tên thay vì làm rõ địa danh rộng. Tham chiếu 95–107, 694–705, 722–743, 922–961, 1824–1847.

Không khẳng định POI được khách đồng ý là sai thực tế. Bằng chứng chắc chắn là chuỗi sửa và ứng viên thiếu phù hợp loại/ngữ cảnh. Tên méo trong C014/C051/C070 chưa đủ tách lỗi STT khỏi lời thực tế vì thiếu audio.

Đề xuất: giữ qualifier thành phố/khu đô thị, phân biệt nhà ga/gara/cửa hàng, hỏi phân biệt khi ứng viên yếu. Kiểm tra map resolver, candidates, normalization, address dialogue. Giảm đọc địa chỉ hành chính dài khi cần phân biệt địa danh.

## 5. Cổng khôi phục quá cứng

C056 nêu yêu cầu mới kèm điểm đón nhưng bot chỉ hướng dẫn chọn (1035–1042). C080 muốn mới nhưng chưa qua ngay (1578–1586). C086/C088 nêu chuyến mới nhưng vẫn bị hỏi tiếp tục/đặt mới (1898–1919, 1940–1945). Có ca sau đó đi tiếp bằng lựa chọn rõ hoặc giao diện; không phải mọi ca đều kẹt.

Trong voice_controller.py, _endpoint so sánh toàn câu đã chuẩn hóa với tập cụm cố định rồi return trước xử lý nghiệp vụ. Điều này giải thích câu lựa chọn kèm nội dung không khớp code hiện tại; nhận dạng/delivery cần kiểm chứng riêng.

Đề xuất: nhận lựa chọn kèm nội dung, chuyển phần còn lại thành lượt nghiệp vụ sau chọn mới. Giữ quyền truy cập, generation guard, không khôi phục eligibility cũ.

## 6. Chuyển tổng đài viên và trạng thái chờ

C068 yêu cầu hỗ trợ rồi bị hỏi lại/kết thúc. C075 phàn nàn không nối được. C080 phàn nàn chờ lâu sau thông báo cần nhân viên. C082 phải yêu cầu lại nhiều lần, sau đó hỏi về liên hệ/âm thanh chờ. Tham chiếu 1269–1283, 1471, 1588–1592, 1758–1806.

Không kết luận handoff hỏng toàn bộ: C089 có operator trả lời và khách xác nhận nối được (2009–2010); C034 cũng có operator. Trạng thái request cuối có thể do operator sửa; không dùng thay lịch sử. Chưa đủ bằng chứng quy lỗi thiếu nhân viên hay kết nối.

Đề xuất: nhận yêu cầu chuyển theo focus; báo đang chờ/đã nối/chưa có người nhận; callback hữu ích; đo thời gian đến operator. Giữ admission chung và guard tiếp quản.

## 7. Giá, khoảng cách, tư vấn hành lý

C014 hỏi quãng đường nhận fallback về quy định (47–50). C031 hỏi cách tính giá nhận fallback (258–261). C081 hỏi giá/tổng tiền nhiều lần, có lúc chỉ nhận đơn giá, có lúc fallback, không có ước tính chuyến (1659–1769). C082 hỏi chọn xe cho nhiều vali nhận fallback rồi vẫn phải chọn xe (1698–1714).

Đề xuất: phân biệt đơn giá, khoảng cách, tổng tiền; nói rõ dữ liệu thiếu. Tư vấn hành lý dùng chính sách duyệt, không bịa sức chứa. Kiểm tra qa_dispatcher, vehicle_advice, route metrics, FAQ approved. C026 có tự giới thiệu thương hiệu không nhất quán lời chào (162–163); cần rà FAQ, chưa kết luận quan hệ thương hiệu thực tế.

## 8. Lỗi provider và giới hạn đo audio

C088 lỗi xử lý hai lượt (1948, 1951). Audit 254–255 ghi Cerebras rate_limited, retry_after 60 và 48 giây: bằng chứng trực tiếp. Cần báo thử lại theo cooldown, bảo toàn thông tin và cung cấp hỗ trợ; không âm thầm chuyển parser mock.

Nhiều đoạn bot final dở câu/lặp, ví dụ C039/C040/C069/C070/C089. Đây là dấu hiệu kiểm tra delivery/ngắt lời, không chứng minh audio đã phát hết hoặc khách đã nghe. Thiếu audio/VAD/ACK/accepted trace nên chưa kết luận ngắt nhầm, bỏ lời, STT trễ. Cả 260 audit.latency_ms trống: không tính median/p95 hoặc dùng timestamp transcript làm thời gian đáp ứng. 23 gap legacy là ghi nhận thiếu audio/lời chưa commit, không phải 23 sự cố mất audio đã đo.

## Lộ trình sửa và tiêu chí kiểm tra

1. Replay/sửa vòng lặp ngoài vùng và đổi điểm đến, bảo toàn địa chỉ cụ thể. Không lưu chuyến cũ khi còn sửa dở.
2. Hỗ trợ chọn xe ngắn, đồng ý/phủ nhận theo focus, resume kèm nội dung. Câu hợp lệ phải làm tiến triển quyết định, không tra map từ lời đồng ý.
3. Cải thiện POI và FAQ giá/hành lý bằng nội dung approved, fixture tổng hợp tương đương; không đưa transcript khách vào test/tài liệu.
4. Đóng vòng handoff/rate-limit với trạng thái rõ và callback; tái hiện lỗi provider bằng SDK mock.
5. Thu audio có đồng ý và trace không chứa nội dung riêng: STT segment → accepted turn → decision → playback/ACK → booking/dispatch. Có đo mới đánh giá chờ/ngắt nhầm.

Theo dõi số lần lặp quyết định không tăng slot/revision, số đính chính, yêu cầu sửa còn chờ trước booking, thời gian tới operator và lỗi provider. Snapshot chưa cho baseline trải nghiệm tin cậy.

## Giới hạn

Diễn biến và lỗi provider là quan sát trực tiếp; phần lớn nguyên nhân kỹ thuật cần replay. Khó chịu suy ra từ lặp và một số phản ứng bực bội, không phải khảo sát hài lòng. Không suy ra tỷ lệ rời bỏ hoặc gán nhãn con người.

Đã đọc mọi phiên nhiều bước, rà 23 phiên legacy, kiểm kê 7 CSV. Không sửa nguồn/ứng dụng hoặc gọi live. [metrics.json](metrics.json) chứa kiểm kê/hash, không chứa transcript/định danh. Cxxx phụ thuộc thứ tự snapshot; kiểm tra hash trước đối soát.
