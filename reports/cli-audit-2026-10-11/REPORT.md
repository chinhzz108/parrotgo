# Kiểm thử demo CLI ParrotGo — 11/10/2026

Đã kiểm tra CLI, graph hội thoại, NLU, resolver địa chỉ, Vietmap, RAG, QA, reducer/policy, lời thoại và SQLite. Không sửa mã nguồn, `.env`, README hay dữ liệu POI; giữ nguyên các thay đổi có sẵn của người dùng. Script kiểm thử, kết quả và database khách giả đều nằm trong thư mục báo cáo này. Không chạy web, LiveKit, ASR hoặc TTS.

**Kết luận:** luồng lưu dữ liệu và các nhánh lỗi cơ bản hoạt động, nhưng demo chưa đáng tin cậy về chọn đúng địa chỉ/POI và trả lời đúng FAQ. Đã tái hiện việc lưu booking chứa địa chỉ giả sau lựa chọn và xác nhận. Cần ưu tiên tính đúng của địa chỉ và RAG trước tối ưu tốc độ.

**Giới hạn quan trọng:** Groq live chỉ xác minh được nhóm địa chỉ và benchmark tương ứng. Khi tài khoản chạm hạn mức token/ngày, các hội thoại còn lại chạy với NLU mock, Vietmap live và RAG thật. Kết quả mock được ghi riêng; không dùng chúng để kết luận Groq hiểu đúng các luồng sửa/hủy, thời gian, FAQ, tiếng Anh hoặc đa ý định.

**Thay đổi workspace sau khi đo:** kiểm tra hash cuối cùng phát hiện `src/config.py`, `src/services/llm_extractor.py` và `.env` khác với hash đã ghi trong đợt follow-up; cấu hình hiện tại là `LLM_MODE=gemini`. Các thao tác ghi của lần kiểm thử này chỉ nằm trong `reports`, không tạo các thay đổi đó. Báo cáo và benchmark ở đây gắn với cấu hình Groq đã đo, chưa xác minh lại toàn bộ bản hiện tại dùng Gemini. Không khôi phục hoặc ghi đè các thay đổi mới này.

## Phạm vi và kết quả

| Nhóm | Số lượng | Kết quả / cách diễn giải |
|---|---:|---|
| Test có sẵn trong repository | 25 | 25 đạt; đây là số test thực sự tồn tại ở checkout hiện tại |
| Hội thoại CLI Groq + Vietmap live | 46 lượt | 43 lượt không lỗi NLU; 3 HTTP 429. Không lỗi NLU không có nghĩa địa chỉ đúng |
| Hội thoại CLI NLU mock + Vietmap live + RAG thật | 54 lượt, 17 kịch bản | Lưu riêng trong `mock-nlu/results.json`; gồm chọn chi nhánh, cổng/sảnh, sửa thông tin, điểm dừng, hủy, FAQ, số khách, giờ hẹn, đầu vào nhiễu |
| Hai hội thoại booking với NLU mock + bản đồ live | 10 lượt | Booking thông thường lưu được; địa chỉ giả cũng lưu được sau xác nhận — lỗi tính đúng |
| CLI graph + RAG thật, NLU hỏi đáp được mô phỏng | 4 lượt | Xác nhận lỗi FAQ sai chủ đề đi đến lời thoại CLI |
| Ma trận resolver địa chỉ live | 225 lượt | 75 loại × pickup/destination/stopover: 183 AMBIGUOUS, 30 NOT_FOUND, 12 SUCCESS; đây là trạng thái công cụ, không phải tỷ lệ đạt |
| So sánh truy vấn Vietmap nguyên văn/rút gọn | 13 lượt | Xác minh nguyên nhân mất số nhà và gợi ý không liên quan |
| Chọn ứng viên / so sánh tên POI | 20 lượt | Xác minh ảnh hưởng sau chọn ứng viên, địa chỉ giả, tên nước ngoài và địa danh dễ nhầm |
| Truy vấn RAG trực tiếp | 24 | Phát hiện trả lời sai chủ đề và thiếu bao phủ cách hỏi |
| Mô phỏng lỗi NLU/bản đồ/SQLite, guard đặt xe | 26 | 26 đạt |
| Kiểm tra response Groq giả lập qua parser thật | 8 | 8 đạt: rỗng, JSON hỏng, sai schema, intent/slot lạ, output hợp lệ |
| Mô phỏng Vietmap HTTP/schema/timeout | 15 | 15 đạt |
| Biên thời gian/tọa độ | 30 | 29 đạt; lỗi “hôm qua 9 giờ” khi thời gian tham chiếu là 08:00 |
| QA tuyến đường/state và CLI chờ nhập | 9 | 8 đạt theo tiêu chí kiểm tra; tuyến có điểm dừng vẫn bị ước tính như tuyến trực tiếp |

Các nhóm có thể dùng chung đầu vào để đối chiếu giữa các lớp; không cộng chúng thành số trường hợp thực tế độc lập. Đợt thăm dò 18 lượt trước khi giảm tốc được giữ ở `initial-rpm-run.json`, không trộn vào benchmark chính.

75 loại địa chỉ bao gồm: số nhà, nhà có hậu tố/phân số/khoảng/âm, ngõ/ngách/hẻm, không dấu/sai chính tả, địa chỉ hành chính cũ/mới, tỉnh/xã thiếu địa điểm, thôn/bản/làng, quốc lộ/km/cao tốc, ngã tư/cầu/phà, khu công nghiệp, sân bay/ga/bến xe, bệnh viện và cơ sở/cổng cấp cứu, trung tâm thương mại/chuỗi cửa hàng/cà phê, chung cư/sảnh/tầng/hầm, trường đại học, khách sạn, chợ/công viên/sân vận động, cây xăng/ATM/siêu thị, cơ quan/đại sứ quán, chùa/lăng/nghĩa trang, cảng/đảo/cửa khẩu, địa danh đổi tỉnh, tên không chính thức, địa điểm nước ngoài, ngoài bán kính, địa chỉ giả, tọa độ thập phân/DMS, plus code và URL GPS. Xem toàn bộ đầu vào ở [address-matrix.csv](address-matrix.csv).

## Các lỗi có bằng chứng

Mức độ bên dưới đánh giá tác động đối với demo đặt xe. Các trường hợp chỉ tái hiện ở NLU mock hoặc component được ghi rõ.

| ID | Ưu tiên / lớp xác minh | Đầu vào và hành vi quan sát | Nguyên nhân / ảnh hưởng |
|---|---|---|---|
| A01 | Cao — CLI live + truy vấn đối chứng | “Đón tôi tại 12 Cầu Giấy, Hà Nội” → hỏi chọn Phường Nghĩa Đô/Yên Hòa. “15 Tràng Tiền, quận Hoàn Kiếm…” → phường | `simplify_search_address` bỏ số nhà trước khi gọi Vietmap. Truy vấn nguyên văn trả được “12 Cầu Giấy”, “15 Tràng Tiền”; truy vấn rút gọn trả phường. Mất tín hiệu phân biệt địa chỉ |
| A02 | Cao — CLI NLU mock + bản đồ live + SQLite | “số 999999 đường Không Tồn Tại XYZ…” → chọn “một” → bot đọc lại địa chỉ giả tại Phường Xuân Đỉnh → xác nhận → `booked`, một booking thật trong DB kiểm thử | Chọn một pin khác rồi `result_to_driver_address` ghép tên/số khách cung cấp với ward của pin. Không kiểm tra độ tương thích giữa địa chỉ nguyên văn và ứng viên trước khi coi địa chỉ là usable. Có xác nhận của khách, nhưng việc xác nhận không chứng minh địa chỉ tồn tại |
| A03 | Cao — CLI live + resolver | “sảnh A tầng 2 nhà ga T2 sân bay Nội Bài” → trạm xử lý nước thải/bãi trông ô tô | Chi tiết tìm người bị đưa chung vào truy vấn POI; lấy hai ứng viên đầu mà không kiểm tra chúng có phải nhà ga được yêu cầu. Chọn ứng viên 1 có thể biến địa chỉ thành trạm xử lý nước thải |
| A04 | Cao — CLI live + resolver | “cửa chính Ga Hà Nội” → tiệm nail/cửa hàng khóa; “đối diện cổng Bệnh viện Việt Đức” → bác sĩ/nhà hàng | Không tách đủ quan hệ không gian và cửa/cổng khỏi tên POI; ứng viên không liên quan vẫn được đưa vào lựa chọn |
| A05 | Cao — CLI live + resolver | “cổng cấp cứu Bệnh viện Bạch Mai” → lựa chọn cả cổng bệnh viện Thanh Nhàn; “cổng Trần Đại Nghĩa Đại học Bách Khoa” → thêm Vinaphone | V4 tin thứ tự provider và giữ hai ứng viên đầu sau lọc vùng/loại trùng, chưa có kiểm tra tên/thực thể yêu cầu. Đã nêu rõ POI nhưng vẫn có lựa chọn sai khác |
| A06 | Cao — CLI live + đối chứng tên | “Lăng Chủ tịch Hồ Chí Minh” → ngoài vùng; thêm “Hà Nội” → có kết quả | Hàm nhận tỉnh/thành dựa hậu tố nhận “Hồ Chí Minh” trong tên danh nhân là TP.HCM, chặn trước khi tìm địa điểm |
| A07 | Cao — CLI live + chọn ứng viên | “sân bay Changi, Singapore” → khách sạn Bay/hải sản Bay ở Hà Nội | Tìm kiếm được giới hạn vào miền Bắc nhưng không nhận ra địa điểm nước ngoài; tên gần giống trong vùng bị đề xuất thay thế. Không phải hành vi từ chối địa điểm ngoài phạm vi |
| A08 | Cao — CLI live / resolver | Tên giả, sai chính tả nặng, “Hồ Gươm”, “bệnh viện 108” → POI gần chữ nhưng không đúng thực thể hoặc đơn vị phụ | Thiếu kiểm tra mức liên quan giữa truy vấn và ứng viên. `SUCCESS` chỉ cho biết có pin/đủ trường/phạm vi, chưa xác minh danh tính địa điểm |
| A09 | Trung bình — CLI live | “Đón tôi tại nhà tôi” khi khách giả không có CRM → nhà hàng “Nhà Tôi” | Alias CRM thiếu dữ liệu rơi xuống tìm POI literal. Nên làm rõ địa chỉ của khách thay vì gợi ý nhà hàng |
| A10 | Cao — resolver live | Tọa độ DMS `21°01'42.6"N 105°51'15.1"E` → SUCCESS cho “17 Trần Nguyên Hãn”; tọa độ thập phân → NOT_FOUND; “cảng Đình Vũ” → nhà máy kính | Đầu vào đặc biệt chưa được parse/nhận diện đúng; tên gần chữ vẫn được coi là một địa điểm tìm thấy. Tọa độ DMS không được giải mã như tọa độ |
| R01 | Cao — RAG thật + CLI graph, NLU câu hỏi mô phỏng | “Có xe 16 chỗ không?” và “Xe có chở đồ dễ cháy không?” → quy định mang thú cưng; `success=true`, score 0,8324/0,8492 | `_matches_topic` bỏ dấu khi match positive keywords: “chỗ” và “chở” có thể match keyword “chó”. Việc giữ dấu ở excluded keywords không khắc phục positive matching. Score vượt ngưỡng 0,82 vẫn sai chủ đề |
| R02 | Trung bình — RAG thật | “Mang mèo trong lồng được không?” → thiếu thông tin, dù FAQ thú cưng có chó/mèo/lồng; score 0,8041 | Có đúng topic nhưng dưới high threshold; bao phủ paraphrase và ngưỡng chưa phù hợp. Câu trả lời đúng với câu hỏi về chó không đảm bảo đúng với mèo |
| R03 | Cao — đối chiếu FAQ thật và core | FAQ nói tổng đài không hỗ trợ xe máy; core có `xe_may` và luồng giới hạn khách xe máy | Chính sách KB và schema/policy đang không đồng bộ. Cần xác minh quy tắc nghiệp vụ mong muốn; bài kiểm thử chỉ chỉ ra mâu thuẫn, không tự lựa chọn chính sách đúng |
| T01 | Cao — helper thời gian, mốc tham chiếu cố định | Mốc 11/10/2026 08:00 + “hôm qua 9 giờ” → 11/10/2026 09:00, `extracted` | `_natural_appointment` không xử lý “hôm qua”, lấy ngày tham chiếu. Lượt CLI thử vào 21:42 không tái hiện lỗi này vì 09:00 hôm nay đã quá khứ; lỗi phụ thuộc giờ chạy |
| Q01 | Cao — QA component, tọa độ mô phỏng | Tuyến trực tiếp 1–2 km, 5–7 phút; thêm điểm dừng vòng xa → vẫn cùng số đo | `execute_route_qa_tool` chỉ dùng pickup/destination, bỏ stopovers. Công cụ là Haversine × 1,3 và tốc độ 25 km/h, không phải Vietmap routing hoặc giao thông live |
| D01 | Trung bình — CLI NLU mock + bản đồ live | “Đi Vincom” → “cái thứ 2” → lại hỏi Royal City hay bowling bên trong Royal City | Đã chọn chi nhánh catalog nhưng tra Vietmap lại phát sinh ambiguity với đơn vị phụ. Đây là ma sát hội thoại đã tái hiện; không kết luận mọi ambiguity này đều là lỗi nếu cần phân biệt cửa hàng con |
| D02 | Cao — CLI NLU mock + bản đồ live | “Đi Vincom” → “Hà Nội” → “Bà Triệu” → gợi ý viện mắt/bia hơi ở Nam Định | Trả lời tên chi nhánh chưa được ràng buộc chắc vào candidate catalog đang hỏi; chuỗi truy vấn augment có thể đi tìm POI khác. Chưa xác minh lại bằng Groq live do hạn mức |
| D03 | Cao — chỉ NLU mock | “bỏ tất cả điểm dừng” khi đang làm rõ địa chỉ → bị hiểu thành địa chỉ khác; stopover vẫn còn | Parser/focused reply offline chưa nhận đầy đủ thao tác clear trong ngữ cảnh clarification. Trong kịch bản thêm điểm dừng, “Bạch Mai” còn bị cắt thành “Bạch” do token “mai” bị hiểu như thời gian. Không quy lỗi này cho Groq live |
| L01 | Trung bình — CLI quan sát thực tế, NLU mock | Chờ 11 giây sau lời hỏi: CLI vẫn block, không phát câu timeout dù `ANSWER_WAIT_SECONDS=10` | Text CLI dùng `input()` đồng bộ. Đây là thiếu hành vi nếu yêu cầu timeout áp dụng cho CLI; nếu timeout chỉ thuộc kênh thoại, đây là giới hạn của demo CLI |

Bằng chứng đầy đủ: [transcript.md](transcript.md), [results.json](results.json), [mock-nlu/results.json](mock-nlu/results.json), [booking-probe.json](booking-probe.json), [selection-probe.json](selection-probe.json), [map-probe.json](map-probe.json), [rag-cli-probe.json](rag-cli-probe.json), [time-matrix.json](time-matrix.json), [qa-cli-checks.json](qa-cli-checks.json).

## Benchmark phản hồi CLI

Cấu hình được kiểm tra: `LLM_MODE=groq`, `qwen/qwen3.8-27b`, `MAP_MODE=live`, `RAG_ENABLED=true`, timeout Groq 20 giây, Vietmap 5 giây, LLM retry 0. Đo bằng `perf_counter` quanh `SessionRunner.handle_turn`, từng node và HTTP request. Số đo toàn lượt còn bao gồm thao tác đọc state và đếm booking phục vụ audit sau khi bot trả lời; chưa đo tách phần overhead nhỏ này. Không đo thời gian ASR/TTS hoặc trình duyệt.

Số đo dưới đây đã trừ thời gian chờ chủ động để giới hạn nhịp gọi. 43 lượt không lỗi NLU chủ yếu là lượt đầu của các phiên địa chỉ độc lập. Chưa đại diện cho hội thoại dài hoặc lượt đặt xe live hoàn chỉnh. Percentile nội suy từ mẫu; P95 trên 43 mẫu chỉ là số đo thăm dò, chưa phải SLA.

| Thành phần | Mẫu | Trung bình | P50 | P95 | Lớn nhất |
|---|---:|---:|---:|---:|---:|
| Toàn lượt CLI, không lỗi NLU | 43 | 1,828 s | 1,460 s | 3,404 s | 7,037 s |
| Toàn lượt CLI, gồm lỗi NLU | 46 | 1,734 s | 1,407 s | 3,301 s | 7,037 s |
| Extractor node, không tính chờ chủ động | 43 | 1,577 s | 1,222 s | 3,197 s | 6,427 s |
| Groq HTTP 200 phía client | 43 | 1,499 s | 1,188 s | 2,416 s | 6,410 s |
| Groq server `usage.total_time` | 43 | 0,402 s | 0,399 s | 0,460 s | 0,473 s |
| Map service node | 43 | 0,209 s | 0,179 s | 0,510 s | 0,582 s |
| Vietmap HTTP 200 trong các lượt CLI | 43 request | 0,206 s | 0,174 s | 0,506 s | 0,580 s |
| SQLite persistence node | 43 | 0,015 s | 0,015 s | 0,018 s | 0,024 s |

RAG được đo riêng trên 24 câu hỏi, không qua Groq: lượt đầu 3,093 giây; trung bình 23 lượt tiếp theo 0,055 giây. CLI graph với RAG trong một process khác có lượt đầu khoảng 2,063 giây và các lượt tiếp theo khoảng 0,089–0,090 giây. Không cộng trung bình này vào benchmark địa chỉ để giả làm latency FAQ live.

**Phân tích nguyên nhân độ trễ:**

1. Extractor chiếm khoảng 86% tổng thời gian trung bình của nhóm địa chỉ không lỗi NLU. Đây là điểm nghẽn đo được.
2. Groq server xử lý trung bình 0,402 giây, nhưng phía client nhận xong sau 1,499 giây: chênh khoảng 1,10 giây. Khoảng chênh có thể gồm mạng, thiết lập kết nối và hàng đợi. Chưa trace DNS/TCP/TLS nên không khẳng định tỷ lệ từng phần. Mã hiện tại tạo/đóng `OpenAI` client mỗi lượt; việc thiếu tái sử dụng kết nối là nguyên nhân có cơ sở để kiểm chứng tiếp.
3. Vietmap thường dưới 0,6 giây/request, và client Vietmap được tái sử dụng. Các lượt chọn ứng viên có thể thêm Place V4; hội thoại phải hỏi lại nhiều lần làm thời gian hoàn thành một yêu cầu tăng dù từng lượt nhanh.
4. RAG có chi phí khởi tạo/lần truy vấn đầu khoảng 2–3 giây rồi giảm xuống khoảng 55 ms cho truy vấn trực tiếp. Nên tách cold/warm khi đánh giá thời gian demo.
5. SQLite khoảng 15 ms không phải điểm nghẽn trong bài đo tuần tự này. Chưa benchmark contention nhiều cuộc gọi đồng thời.
6. Lượt chậm nhất là địa chỉ tương đối Bệnh viện Việt Đức: 7,037 giây, extractor 6,427 giây. Nhóm server usage không có outlier tương ứng cỡ 6 giây; độ chậm chủ yếu xuất hiện trước khi client nhận đủ HTTP response, không phải phép tính reducer/policy.

## Groq: 30 RPM chưa đủ để tránh 429

Nhịp đợt thăm dò cách ít nhất 2,5 giây/request; đợt benchmark chính cách ít nhất 10 giây/request. Đếm cửa sổ trượt của benchmark chính: tối đa **6 request/60 giây**, dưới yêu cầu 30 RPM. Request SDK có `max_retries=0`, nên không có retry âm thầm làm tăng RPM trong các bài đo.

Trong benchmark chính có ba HTTP 429:

- `address_ward_only`, `address_conflict`: body trả **input tokens/minute = 7.000**, không phải RPM. Header đồng thời ghi token limit 8.000; body phân biệt giới hạn input token cụ thể. Prompt lượt mới khoảng 1.340 token, tổng prompt+completion khoảng 1.500 token. Sáu lượt/phút vẫn có thể vượt input token budget.
- `catalog_choice`: body trả **tokens/day = 200.000**, Used 199.213, Requested 1.503. Đây là mức sử dụng tài khoản/model được provider báo, có thể gồm các hoạt động trước bài test; không quy toàn bộ 199.213 token cho lần kiểm thử này.

Ứng dụng gộp các lỗi provider thành `nlu_error.code=provider_error`, không cho người vận hành thấy khác biệt RPM/ITPM/TPD hoặc thời gian retry. Lời thoại bảo thử lại có thể lặp lại dù hạn mức ngày chưa hồi phục. Harness có ghi HTTP body/header và nghỉ sau 429; đã dừng Groq live khi gặp TPD, không tiếp tục thử mọi kịch bản bằng request lỗi.

Để benchmark live đủ các hội thoại còn lại, cần hạn mức token khả dụng. Với prompt hiện tại, nhịp khoảng 4 lượt mới/phút đã dùng khoảng 5.360 input token/phút; hội thoại dài cần budget riêng vì context/candidates làm prompt lớn hơn. Đây là ước tính từ mẫu, không bảo đảm tránh 429 nếu tài khoản có request đồng thời từ nguồn khác.

## Những phần hoạt động trong phạm vi đã thử

- JSON/schema NLU lỗi được chuyển thành trạng thái recoverable; intent/slot lạ không được dùng để đặt xe.
- Lỗi Vietmap HTTP 429/500, timeout, connect error, JSON hỏng, thiếu ref/coords, tọa độ ngoài vùng không làm sập resolver trong 15 fixture đã thử.
- Lưu SQLite thất bại không trả booking thành công; xác nhận lại sau phục hồi commit được đúng một booking. Gọi lại sau terminal bị từ chối; không sinh booking thứ hai trong bài mô phỏng.
- Guard không cho đặt khi thiếu tọa độ, thiếu địa chỉ đầy đủ, chưa xác nhận, còn thiếu chi tiết đón hoặc ngoài vùng.
- Hội thoại hủy → không hủy → hủy → xác nhận đi đến trạng thái canceled ở CLI NLU mock.
- Xe máy 2 khách, ô tô 4 chỗ 5 khách, 7 chỗ 8 khách đều bị báo vượt sức chứa trong CLI NLU mock.
- Câu hỏi state không làm thay đổi slots trong các bài QA đã thử. ETA tài xế/thời tiết chưa tích hợp được trả lời là chưa có dữ liệu.
- Entrypoint `python -m src.cli.runner --non-interactive` qua stdin/stdout: bỏ qua dòng trắng, xuất lời thoại bot ở stdout, log/UI ở stderr, thoát sạch khi terminal hoặc EOF. Các bài entrypoint này dùng NLU mock.

## Hướng xử lý đề xuất — chưa thực hiện sửa

Ưu tiên đầu tiên là kiểm tra đúng thực thể địa chỉ trước khi ghép phần khách cung cấp vào ward của pin; giữ số nhà trong truy vấn khi provider tìm được, tách cửa/sảnh/tầng và quan hệ “đối diện” khỏi tên POI, phân biệt tên danh nhân với tỉnh, và chặn thay thế địa điểm nước ngoài bằng tên gần giống trong vùng. Sau đó xử lý topic RAG có dấu, đồng bộ chính sách xe và route có điểm dừng. Cuối cùng mới đánh giá tái sử dụng Groq client, warm-up RAG và limiter theo cả request/token/ngày. Không có thay đổi nào trong các mục này đã được áp dụng vào ứng dụng.

## File để xem hoặc chạy lại

- [Ma trận 75 loại địa chỉ, CSV](address-matrix.csv) — đầy đủ 225 hàng, gồm candidates/trạng thái/thời gian.
- [Transcript CLI Groq live](transcript.md) và [JSON thô](results.json).
- [Hội thoại NLU mock + map/RAG thật](mock-nlu/results.json).
- [Benchmark JSON](benchmark.json) — số đo máy đọc được.
- [Test có sẵn](pytest.txt); [fault guards](fault-results.json); [provider validation](provider-validation.json); [Vietmap faults](map-faults.json).
- [RAG 24 truy vấn](rag-probe.json); [tái hiện RAG trong CLI](rag-cli-probe.json).
- [Booking đúng và booking địa chỉ giả](booking-probe.json); [biên thời gian/tọa độ](time-matrix.json); [QA/CLI](qa-cli-checks.json).
- Các file `.py` trong thư mục này là harness kiểm thử ngoài mã ứng dụng. `audit.py` mặc định có gọi API live theo `.env`; không chạy lại khi chưa có đủ token budget. Chạy lại có thể tạo thêm booking giả trong database báo cáo và tiêu thụ API.

Hash mã nguồn/`.env`/README/POI được ghi và kiểm tra trong đợt follow-up, kết quả không đổi tại thời điểm đợt đó kết thúc. Kiểm tra cuối cùng sau khi tổng hợp phát hiện ba file đổi thêm như ghi ở đầu báo cáo; xem [verification.json](verification.json). Không có API key cấu hình nào xuất hiện trong các file text báo cáo đã quét. Các bản ghi POI ở report là kết quả provider tại thời điểm chạy, không phải xác minh địa lý độc lập từng POI.
