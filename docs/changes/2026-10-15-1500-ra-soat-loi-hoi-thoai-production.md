# Rà soát lỗi hội thoại và phiên bản production

Thời điểm: 15/10/2026 15:00 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Phân tích việc bản cập nhật chưa thể hiện trên bot, ngắt lời, lời chào, bổ sung địa chỉ, câu “đi chơi”, Hồ Tây/bán kính 100 km và lời thoại nói chung. Người dùng xác nhận ảnh chụp khoảng 14:49 tại call.parrotgo.me. SSH chỉ đọc được người dùng cho phép; không triển khai sửa nghiệp vụ trong tác vụ phân tích này.

## Hành vi trước và sau

Không thay code chạy hoặc cấu hình production. Kết quả kiểm tra phân biệt lỗi đã chứng minh với giả thuyết cần truy vết.

### 1. Phiên bản thực sự đang chạy

- Lúc kiểm tra khoảng 14:55–15:00, Web/worker/RAG dùng image `5cdbf6fb6136`, nhãn revision `976bf1c7107df79a4699707bd0cc7fb713f10ef4`, đúng HEAD local. Web và worker khởi động lúc 14:44:13 ngày 15/10/2026. Hash service_area/templates/voice_controller ở Web trùng worker. Đây là bằng chứng code mới đã được triển khai, không chỉ đã pull Git.
- Checkout host vẫn ở `1a16cd1`, có thay đổi riêng `.gitignore`, `docker-compose.production.yml` và thư mục `deploy/deploy/`. Không sửa những thay đổi này. Checkout host cũ không chứng minh image cũ.
- Timer autodeploy active; lần tick quan sát thoát mã 0. Không suy từ đó rằng mọi tính năng đã được nghiệm thu.
- Cờ worker: OUTING_ENABLED=false, STT_ALIAS_ENABLED=false, MAP_PARALLEL_ENABLED=false; VOICE_FINAL_INTERRUPTION_ENABLED=true, NATURAL_SPEECH_ENABLED=true, LLM_FAST_PATH_ENABLED=true. Ba tính năng đầu được chủ động để tắt theo báo cáo trước, nên triển khai image không đồng nghĩa bật chúng.
- Caddy: call.parrotgo.me trỏ parrotgo-backend; domain parrotgo.me trỏ ứng dụng app khác. Người dùng đã xác nhận dùng call nên khác domain không giải thích được ảnh. Hai Python host cũ là Azure waagent, không phải worker ParrotGo cũ. Chưa kiểm tra registry worker phía LiveKit để loại trừ worker trên máy khác.

### 2. Ngắt lời chưa tự nhiên

`voice_controller.py` hạ âm lượng sau khoảng 200 ms và tạm dừng sau khoảng 500 ms nếu output hỗ trợ pause. Với cờ final đang bật, nội dung thông thường chờ STT final mới ngắt hẳn; partial chỉ ngắt lệnh dừng rõ. Endpoint còn chờ phân đoạn, nên final không đồng nghĩa đã lập tức có đáp án mới. Đây là thiết kế giảm ngắt nhầm, chưa có phép đo tại loa chứng minh trải nghiệm đạt yêu cầu.

Trong `_process`, lượt vừa ngắt mà không có slot mới, intent chỉ unclear/chit_chat, không có event tư vấn/vai trò/lệnh điều khiển/lỗi NLU sẽ đi nhánh recovery. Recovery đọc remaining_parts hoặc pending_text; nếu không có thì “Dạ, mình muốn bổ sung gì ạ?”. Câu này khớp một ảnh nhưng không đủ để khẳng định chính xác đường chạy của phiên đó. Lời chào cũng có thể rơi vào nhánh này.

Đầu vào chưa commit chỉ được ghép khi `continuation()` nhận một số tiền tố như “nhưng”, “thêm”, “ở”, “phường”, “số”. Câu bổ sung không theo mẫu có nguy cơ không được ghép. Token/version guard hiện có phải tiếp tục giữ khi sửa UX; không hạ guard để ngắt nhanh hơn.

### 3. “Alo”, “xin chào”

Tái hiện local cho cả mock và đường rules trước provider: hai câu đều là chit_chat, không có cập nhật slot. Do đó không thể kết luận đơn giản NLU không hiểu lời chào. Tầng policy ưu tiên địa chỉ còn cần xác nhận/làm rõ trước nhánh chào; nhánh greeting cũng phụ thuộc pickup đang empty. Khi chen ngang, guard recovery nêu trên có thể phát lại câu đang dở. Cần xử lý lời chào/kiểm tra kết nối như một hành vi hội thoại riêng, giữ slot và trả “Em nghe rõ ạ” rồi nối một câu hỏi phù hợp.

### 4. Bổ sung địa chỉ khi đang hỏi xác nhận

Rules có hỗ trợ augment. Trong bối cảnh confirm destination, “ở Ocean Park” và “không phải, ở Ocean Park” đều tạo update destination/Ocean Park/augment trong kiểm tra local, kể cả đường trước provider. Không chứng minh mọi câu bổ sung đều hỏng. Các test refinement và guard voice cũng đang đạt.

Vùng cần truy vết là toàn chuỗi: STT final có đủ câu không; có carry_input không; focus/action lúc ngắt; slot update trước map; raw hợp nhất; query mới; kết quả mới; response_id và audio thực phát. NLU chạy được trên một câu mẫu không chứng minh controller đã gửi đúng câu đó hoặc bản đồ trả kết quả đúng. Chưa có trace đồng bộ của phiên ảnh nên chưa quy nguyên nhân cho provider, merge hay audio cũ.

Khi sửa cần chứng minh: qualifier mới được gộp vào raw khách, không tái sử dụng địa chỉ bot bị bác; truy vấn lại; vô hiệu câu xác nhận/audio cũ; chỉ hỏi xác nhận kết quả mới. Không coi thay riêng câu chữ là đã sửa lỗi này.

### 5. “Đi chơi”

Nguyên nhân chắc chắn: OUTING_ENABLED đang false trên worker nên nhánh hỏi sở thích/khu vực không chạy. Local mock ở bối cảnh xác nhận địa chỉ biến “Đi chơi.” thành destination “chơi”. Với đường live được chặn bằng stub, câu này cần tới provider, không có kết quả tư vấn cục bộ; không giả định provider thật sẽ trả giống mock. Khi kết quả không mang thông tin được chấp nhận, policy/recovery có thể quay về địa chỉ hoặc câu bổ sung.

Cần có câu dự phòng xác định ngay cả khi chưa bật catalog: “Mình đã có nơi muốn đến chưa, hay muốn em gợi ý ạ?”. Không đưa từ “chơi” vào map, không xác nhận lại Vincom như thể khách vừa chọn. Bật catalog cần nghiệm thu riêng; không tự bật cờ production trong lượt phân tích.

### 6. Hồ Tây và câu 100 km

Policy hiện tại cho phép Hà Nội; kiểm tra tọa độ Hồ Tây đại diện với province Hà Nội trả true, không còn radius. Không gọi Vietmap để xác minh pin trong tác vụ này. Hà Nội không bị loại theo chính sách mới; tìm không rõ địa điểm phải hỏi cổng/đường/mốc, không nói ngoài phạm vi chỉ vì tìm chưa ra.

Không tìm thấy chuỗi “100 km”/“100km” trong Python src hoặc JSON tại các vị trí code/nguồn FAQ đã kiểm tra trong container. RAG container có nguồn thực `/app/data/rag/policy_faqs.json`, file tồn tại, là list, không chứa “100 km”. Chưa kiểm tra toàn văn collection Chroma đang active, audio từng response hoặc registry LiveKit ngoài VPS. Vì vậy chưa xác định được nguồn câu cũ trong ảnh lúc 14:49; không kết luận do cache, FAQ cũ hay người dùng dùng bản cũ.

Phát hiện thêm ở rules: “Đi Hồ Tây.” trong focus destination được giữ thành value “Đi Hồ Tây”, operation augment. Tiền tố động từ chưa được làm sạch ở đường short_address. Đây là đầu vào truy vấn kém hơn “Hồ Tây”; chưa chứng minh là nguyên nhân Vietmap chọn sai hoặc từ chối vùng.

### 7. Rà soát lời thoại

Đã đọc các nguồn phát lời chính: templates, policy, response planner, voice controller, lời chào Web/LiveKit, QA dispatcher, vehicle advice, booking suggestions và outing. Xuất toàn bộ 1.278 hằng chuỗi Python có ký tự ngoài ASCII trong src để tra cứu; danh mục gồm regex/thông báo nội bộ, không phải 1.278 câu bot nói. Không coi trích xuất tự động là nghe nghiệm thu toàn bộ câu động, FAQ runtime và TTS.

| Nhóm | Phát hiện | Hướng chỉnh |
|---|---|---|
| Danh tính | QA tự giới thiệu “tổng đài Xanh SM”, lời chào adapter dùng ParrotGo | Thống nhất tên được chủ hệ thống xác nhận; không tự nhận liên kết thương hiệu |
| Lời chào | Web hỏi đến đâu; template hỏi đón ở đâu; worker hỏi có thể giúp gì | Thống nhất bước mở đầu, có phản hồi riêng cho “alo” |
| Phục hồi | “Mình muốn bổ sung gì?” thiếu đối tượng, phát lại câu cũ có thể bỏ qua ý mới | Nói rõ đã nghe gì; hỏi đúng phần còn thiếu |
| Phạm vi | Code mới bỏ 100 km nhưng docs OPERATIONS còn chính sách cũ | Sửa tài liệu; truy vết riêng câu trong ảnh trước khi quy nguồn |
| Xác nhận địa chỉ | Đọc địa chỉ hành chính dài; confirm_composed vừa hỏi đúng/sai vừa hỏi chuyển máy | Rút gọn nhãn đủ phân biệt, một quyết định mỗi lượt; giữ địa chỉ đầy đủ trong state |
| Chưa xác định tọa độ/vùng | missing_reference hỏi địa điểm hoặc chuyển máy cùng lúc | Phân biệt chưa tra ra với ngoài vùng, xin một mốc cụ thể trước |
| Không tìm thấy | Xin tên + xã/phường + tỉnh/thành ngay một câu | Hỏi một thuộc tính hữu ích dựa trên dữ liệu đã có |
| Chuyển người | support_choice dài, lặp nhiều khi unclear | Chỉ đề nghị chuyển khi phù hợp, giữ khả năng khách bổ sung địa chỉ |
| Đặt xe thành công | “Đã lưu yêu cầu” phù hợp việc mới ghi SQLite, QA nói chưa có tài xế khi chưa điều phối | Giữ cách diễn đạt, không đổi thành “xe đã được điều tới” |
| Lỗi NLU/map/ghi DB | Có câu báo lỗi và giữ khả năng thử lại | Giữ khác biệt lỗi dịch vụ với không hiểu/không tìm thấy |
| Tư vấn xe | Giới hạn ô tô 4/7 chỗ, xe máy chỉ còn display cho lịch sử | Giữ chặn đặt phương tiện không hỗ trợ |
| Tư vấn vui chơi | Có câu hỏi hoạt động, khu vực, lựa chọn; production đang tắt | Thêm fallback khi tắt, nghiệm thu rồi mới bật catalog |
| Filler | “Em kiểm tra thông tin” có thể xuất hiện trước recovery | Hạn chế filler cho chào/điều khiển cục bộ; không coi filler là đáp án |

Ưu tiên xử lý: (1) chặn “đi chơi” thành địa chỉ, xử lý chào chen ngang; (2) trace và hồi quy sửa địa chỉ lúc ngắt, chuẩn hóa “Đi Hồ Tây”; (3) truy nguồn response 100 km; (4) thống nhất thương hiệu/lời chào, rút gọn xác nhận; (5) nghiệm thu audio trước bật các cờ còn tắt. Đây là danh sách việc cần làm, không phải các sửa đổi đã triển khai.

## File/module đã thay đổi

- Báo cáo mới này ghi bằng chứng, phạm vi và thứ tự khắc phục.
- `docs/OPERATIONS.md`: bỏ mô tả radius cũ, dẫn policy bảy tỉnh hiện hành.
- Bằng chứng mới: [kết quả test](../../reports/bot-audit-20261015/tests.txt), [tái hiện](../../reports/bot-audit-20261015/reproduction.json), [danh mục chuỗi](../../reports/bot-audit-20261015/vietnamese-string-inventory.json).

## Quyết định kỹ thuật và lý do

Không sửa nóng VPS, restart, bật cờ, gọi provider tính phí hoặc đọc transcript khách. Phân biệt version image với checkout host và feature flag. Chỉ dùng câu thử tổng hợp; đường live local được stub để không gọi SDK thật. Không coi ảnh, test mock hoặc health là bằng chứng chất lượng audio live.

## Kiểm thử

Python `.venv/Scripts/python.exe`; PYTHONUTF8=1, LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH và ADMISSION_DB_PATH riêng trong `.tmp/bot-audit/`, đặt trước import.

Lệnh: `python -m pytest tests/test_voice_upgrade.py tests/test_voice_controller.py tests/test_address_refinement.py tests/test_conversation_experience.py tests/test_nlu_recovery.py tests/test_candidate_speech.py -q -p no:cacheprovider --basetemp=.tmp/bot-audit/pytest2`: **172 đạt, 0 lỗi, 12,58 giây**.

Lần đầu thiếu thư mục cha basetemp: 163 đạt, 9 setup errors FileNotFoundError; tạo thư mục cha rồi chạy lại toàn bộ nhóm, không sửa assertion/test. Script `.tmp/bot-audit/reproduce.py` chạy 12 ca local và kiểm tra policy; kết quả lưu riêng. Không chạy toàn suite vì chỉ thay tài liệu, không refactor code. Chưa chạy audio/STT/TTS/Vietmap/LLM thật, chưa xác minh active Chroma/registry LiveKit và trace phiên lỗi.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, seed, booking, checkpoint, provider hoặc cấu hình production. Không commit/push. Giữ thư mục chưa theo dõi có sẵn `outputs/review-cache-template-20261012/`. Không lưu secret, transcript khách hoặc nội dung khóa SSH trong bằng chứng.

## Hạn chế còn lại và cách hoàn tác

Đây là kết quả phân tích, các lỗi UX còn tồn tại. Ảnh lúc 14:49 không kèm response/session trace, nên nguyên nhân phát câu 100 km và chuỗi sửa địa chỉ thực tế chưa chốt. Cần quan sát có kiểm soát response_id/turn/revision và nguồn policy trong phiên thử, không ghi đại trà lời khách. Hoàn tác tài liệu bằng đúng hunk của tác vụ; không reset repo, sửa báo cáo lịch sử hoặc xóa bằng chứng cũ.
