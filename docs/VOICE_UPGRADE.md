# Phạm vi, phục hồi tên và nghiệm thu thoại

## Hành vi hiện tại

Tổng đài nhận ô tô bốn/bảy chỗ, phục vụ toàn quốc Việt Nam. Tên tỉnh cũ được chuẩn hóa theo danh mục hiện có. Tọa độ vẫn phải hợp lệ; tỉnh chưa rõ phải được giải quyết trước khi địa chỉ sẵn sàng đặt xe, không bị coi là ngoài vùng. Các biến SERVICE_CENTER_LAT/LNG và SERVICE_RADIUS_METERS được đọc để tương thích nhưng không còn giới hạn phục vụ. Không sửa booking lịch sử có xe máy; phiên cũ phải chọn lại ô tô trước khi đặt mới.

Lời nói ngắn: “Tổng đài hỗ trợ toàn quốc Việt Nam ạ.” QA nhận tên tỉnh/thành hiện tại và tên cũ; chỉ đọc đủ danh sách khi khách hỏi. Phạm vi catalog gợi ý POI/alias hiện có không giới hạn phạm vi đặt xe.

Tên địa danh ngắn theo câu hỏi địa chỉ đang chờ. Tên được nhận biết mà chưa có focus sẽ được hỏi “đón hay đến”; lựa chọn vai trò giữ tên trước đó. Bộ lọc cục bộ chỉ bỏ lời đệm/rác đã biết ở hai đầu, không suy đoán rằng mọi chữ lạ là nhiễu. Câu không nằm trong quy tắc vẫn theo NLU hiện có, nên không bảo đảm phục hồi mọi transcript vô nghĩa. Mô tả như “Vincom ở Ocean Park” giữ nguyên làm truy vấn; từ chối kèm chi tiết dùng dữ liệu khách để thu hẹp, không kế thừa địa chỉ bot bị bác bỏ.

## Cấu hình và rollout

| Cấu hình | Mặc định | Tác dụng |
|---|---|---|
| MAP_PARALLEL_ENABLED | false | Executor map dùng chung ba worker, bật sau nghiệm thu độ trễ live |
| MAP_SINGLEFLIGHT_ENABLED | true | Gộp HTTP Vietmap đang chạy theo client/endpoint/tham số |
| VOICE_FINAL_INTERRUPTION_ENABLED | true | Chỉ lệnh dừng rõ được ngắt trên partial; nội dung khác chờ final |
| NATURAL_SPEECH_ENABLED | true | Giảm “Dạ” lặp giữa các đoạn, đồng bộ delivery text |
| STT_ALIAS_ENABLED | false | Bật tìm gốc/alias sau nghiệm thu live |
| OUTING_ENABLED | false | Bật catalog gợi ý POI sau nghiệm thu live; câu “đi chơi” luôn được hỏi lại hoạt động/khu vực, không đưa “chơi” vào bản đồ |

Các template cơ bản được chỉnh trực tiếp; NATURAL_SPEECH_ENABLED chỉ điều khiển bước làm gọn khi nối đoạn. Tắt cờ không khôi phục mọi template cũ.

Không đổi HTTP, SQLite schema hoặc provider/model. Input source nội bộ là voice cho LiveKit/Web Speech có delivery metadata, text cho CLI/chat/dashboard typed. Client cũ thiếu metadata được xử lý như text. Không nạp catalog mới vào DB runtime hoặc ghi đè seed lúc startup.

Chạy lại worker/web để nhận code, cấu hình và catalog mới. Giữ MAP_PARALLEL_ENABLED/STT_ALIAS_ENABLED/OUTING_ENABLED=false tới khi có nghiệm thu; bật cả ba trong môi trường thử tách biệt để đo đúng đường song song. Luồng hỏi lại nhu cầu vui chơi cơ bản vẫn hoạt động khi OUTING_ENABLED=false, nhưng không tạo lựa chọn từ catalog. Không tự deploy hoặc gọi dịch vụ tính phí nếu người dùng chưa yêu cầu.

## Catalog và cách tổng hợp bản đồ

- [Alias phát âm](../src/services/catalogs/speech_aliases.v1.json) v1 gồm các nhầm lẫn do người dùng cung cấp, không phải kết quả đánh giá audio. Chỉ dùng làm đề xuất có xác nhận, không tự khẳng định đúng tên. Thêm alias cần kiểm tra tên thật xung đột và giới hạn khu vực.
- [POI vui chơi](../src/services/catalogs/outing_places.v1.json) v1 có 21 nơi, mỗi tỉnh ba nơi thuộc mua sắm/ăn uống/tham quan. Các URL nhà vận hành/cơ quan du lịch đã được tra ngày 15/10/2026; địa chỉ chỉ ghi độ chi tiết nguồn hỗ trợ. Tên tỉnh được chuẩn hóa, không tự điền phường mới. Nguồn web không thay thế nghiệm thu map hoặc xác nhận còn hoạt động; cần tái kiểm tra trước bật production. Không nói giá/giờ mở cửa từ dữ liệu này.
- Catalog được đóng gói cùng src.services để volume /app/data không che mất, không chép vào DB lúc startup. Dữ liệu trên là catalog tư vấn riêng, không làm thay đổi thứ tự catalog địa chỉ hiện có. Khách chọn POI mới đưa vào luồng tra/xác nhận điểm đến.

Mỗi truy vấn giữ kết quả đầu tiên của luồng địa chỉ hiện tại. Điểm đón/đến/dừng không trộn với nhau. Nhánh gốc/alias chạy chung executor ba worker, không tạo pool con. HTTP Vietmap có thêm semaphore ba request cho cả lời gọi trực tiếp từ QA. Gộp request đang chạy trả bản sao độc lập, không cache lỗi hoặc rỗng; TTL vẫn 300 giây/256 mục.

Trong hội thoại thoại, AddressBridge chỉ trình bày một ứng viên top-1 cho mỗi lượt. Dữ liệu ứng viên phía state cũng được giới hạn còn một phần tử để frontend/NLU không thể phát sinh lựa chọn đánh số. Khách đồng ý thì reducer chốt địa chỉ ngay nếu đạt điều kiện đầy đủ và vùng phục vụ; khách từ chối thì hệ thống hỏi thêm chi tiết, không tự chuyển sang ứng viên thứ hai.

Alias chỉ thay prefix tên khớp toàn từ, giữ số và mô tả phía sau; tối đa hai tên chuẩn. Địa chỉ bổ sung được hợp nhất từ raw khách trước khi tạo nhánh. Chờ toàn bộ nhánh kết thúc/timeout, không chọn theo thứ tự trả về. Tên gốc khớp đúng/catalog alias chính thức ưu tiên; cùng POI được gộp nguồn. Gốc không thấy và alias có một POI thì xác nhận POI. Các POI khác nhau chưa rõ thì hỏi lại tên/khu vực. Lỗi gốc vẫn là lỗi provider, không biến thành “không thấy”. Provenance lưu trên AddressSlot, không đưa nội dung truy vấn vào metrics/log mới.

## Nghiệm thu offline và live

Dùng `.venv`, LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false và DB riêng trước import. Chạy toàn suite sau thay nhiều module. Các test chính: test_voice_upgrade, test_voice_controller, test_voice_streaming, test_address_refinement, test_latency_optimization, test_conversation_experience và test_nlu_recovery.

Benchmark mô phỏng (không gọi mạng):

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_map_parallel.py --output reports/map-scheduling-new.json
.\.venv\Scripts\python.exe scripts/estimate_voice_acceptance.py --output reports/live-cost-envelope-new.json
```

Script thứ hai không gọi provider. Dự kiến 24 ca × baseline/bản mới × cold/warm × (một phiên + bốn phiên) = 480 lượt, kể cả tải nền. Mỗi lượt dự trù tối đa 15 giây STT, 1200 ký tự TTS, 3500/500 token LLM và sáu request map mỗi lượt. Có dự phòng 25%. Nhập giá thanh toán cùng tiền tệ bằng --stt-hour, --tts-million-chars, --llm-million-input, --llm-million-output, --map-request để tính tiền; không giả định free tier. Giá/account/region chưa được chốt nên estimated_total hiện để null, không phải nghiệm thu miễn phí.

Trước buổi live: xác nhận provider/model/region và giá account thực tế; xuất dự toán hoàn chỉnh, anh chốt trần chi phí; mới tạo audio tổng hợp và chạy. Không dùng transcript khách thật. Ma trận tại [live-acceptance.v1.json](../data/testing/live-acceptance.v1.json). Cần ghi waveform/âm tiết cuối/âm thanh tại loa trên cùng Chrome hoặc Edge, thiết bị, mạng và provider cho baseline/bản mới; ghi rõ baseline cũ chỉ để đo và dùng DB thử riêng.

Đo ngắt nhầm, bỏ sót ngắt thật, sửa sai slot, xác nhận sai, p50/p95 đáp án hữu ích, thời gian final→interrupt, từ lúc khách nói→dừng bot và chi phí từng nhánh alias. Duck/pause không tính là ngắt hẳn. `voice_counter` gửi tổng theo controller; `voice_final_to_interrupt` chỉ là thời gian xử lý sự kiện server, không phải thời gian tới loa. Báo cáo cả hai loại.

Điều kiện: không commit sai/kết quả cũ; giảm ngắt nhầm ít nhất 50%; p95 final→ngắt hẳn không quá 250 ms. Map nhiều địa chỉ giảm median ít nhất 20%; p95 tổng lượt tải bốn không tăng quá 10%. Benchmark mô phỏng chỉ kiểm tra scheduling, không chứng minh các tiêu chí provider/audio live. Chỉ bật tính năng chưa nghiệm thu sau khi có số đo đạt.

## Giai đoạn hai: giọng người bên cạnh

Chưa tích hợp lọc giọng chuyên dụng. Trình duyệt AEC/noise suppression và quy tắc transcript không xác định chủ nhân giọng nói. Ngắt nhầm có thể giảm mà lời người khác vẫn vào slot nếu câu đó rõ nghĩa.

Khảo sát ban đầu từ tài liệu chính thức, chưa benchmark trên ParrotGo:

| Hướng | Điểm cần thử | Điều kiện/chi phí |
|---|---|---|
| LiveKit enhanced noise/background voice cancellation | Lọc trên pipeline trước VAD/STT; thử lựa chọn Krisp/ai-coustics phù hợp transport | Kiểm tra hỗ trợ Cloud/self-host, package tương thích và báo giá tài khoản trước tích hợp |
| Krisp Voice Isolation SDK trực tiếp | Khả năng giữ giọng khách nói nhỏ, bỏ giọng thứ hai lớn hơn và nói chồng | Cần quyền SDK/license, model và đo CPU/latency trên VPS thực tế |
| Stack hiện có làm đối chứng | AEC với loa ngoài/tai nghe và transcript final | Không thêm dịch vụ nhưng không cam kết tách giọng |

Nguồn: [LiveKit noise cancellation](https://docs.livekit.io/cloud/noise-cancellation/), [Krisp server SDK](https://sdk-docs.krisp.ai/docs/getting-started-server), [Krisp voice models](https://sdk-docs.krisp.ai/docs/models-for-conversational-ai). Thông số/hiệu quả hãng công bố không được coi là kết quả của ParrotGo. Chờ audio gán nhãn và lựa chọn/chi phí được chốt để thử cùng ma trận, bàn giao WER riêng giọng chính, tỷ lệ lấy nhầm lời nền, ngắt nhầm, CPU và độ trễ thêm. Không tăng VAD vô hạn để che lỗi.
