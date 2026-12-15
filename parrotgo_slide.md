# Đề cương thuyết trình ParrotGo

## Slide 1 — Tên đề tài

**ParrotGo — AI Agent hỗ trợ tổng đài đặt xe và tra cứu dịch vụ bằng giọng nói**

Trợ lý hội thoại tiếng Việt hỗ trợ giờ cao điểm: tiếp nhận cuộc gọi, thu thập thông tin chuyến đi và đưa vào hàng chờ duyệt cho tổng đài viên, giúp tối ưu chi phí vận hành và giảm thời gian chờ của khách hàng.

## Slide 2 — Bài toán thực tế

**Bối cảnh thực tế**

Hiện nay, do phần lớn người dùng đã chuyển sang đặt xe qua ứng dụng, lượng khách gọi hotline thường xuyên không còn quá lớn. Vì vậy, các hãng xe chỉ duy trì một đội ngũ tổng đài viên mỏng để tối ưu chi phí vận hành 24/7. Tuy nhiên, vào các khung giờ cao điểm, thời tiết xấu hoặc ngày lễ tết, nhu cầu gọi xe qua tổng đài vẫn tăng đột biến cục bộ, dẫn đến tình trạng quá tải, nghẽn mạng và khách hàng phải chờ lâu.

---

**Mục tiêu dự án**

Xây dựng trợ lý ảo ParrotGo đóng vai trò bộ lọc thông minh hỗ trợ tổng đài viên trong các khung giờ cao điểm với quy trình vận hành:

* **Tự động tiếp nhận và tiền xử lý:** Voicebot trực tiếp tiếp nhận cuộc gọi, giải đáp thắc mắc dịch vụ và thu thập thông tin đặt xe (điểm đón, điểm đến, loại xe, thời gian).
* **Đưa vào hàng chờ duyệt (Human-in-the-loop):** Với các cuốc xe thu thập thành công và suôn sẻ, bot tự động tạo đơn trên hệ thống và chuyển vào hàng chờ. Tổng đài viên chỉ cần kiểm tra nhanh tính chính xác trên màn hình rồi bấm xác nhận điều xe, thay vì phải tốn thời gian thoại từ đầu.
* **Chuyển tiếp thông minh (Escalation):** Cuộc gọi chỉ được chuyển tiếp đến tổng đài viên khi bot đã thử lại nhiều lần mà vẫn không thu thập được thông tin đặt xe thành công, hoặc khi khách hàng chủ động yêu cầu gặp trực tiếp nhân viên trực tổng đài.
## Slide 3 — Giải pháp ParrotGo

ParrotGo là AI Agent đặt xe và tra cứu dịch vụ bằng hội thoại tiếng Việt. Agent có thể hỏi thêm khi thiếu thông tin, hỗ trợ làm rõ địa chỉ và hướng dẫn khách xác nhận yêu cầu.

**Luồng chính:** khách nêu yêu cầu → agent nhận diện ý định và thông tin chuyến đi → tra cứu/làm rõ địa chỉ và dịch vụ → khách xác nhận → hệ thống ghi nhận booking.

## Slide 4 — Mô phỏng một lượt gọi trên web

**Màn hình demo:** hiển thị trạng thái cuộc gọi, hội thoại theo thời gian thực và thông tin chuyến đang được thu thập. Tình huống minh họa: khách đặt xe từ Hà Nội ra sân bay.

| Khách hàng | ParrotGo |
|---|---|
| “Tôi muốn đặt xe 7 chỗ, 5 người. Đón ở số 12 phố Tràng Thi, Hà Nội, đến sân bay Nội Bài lúc 6 giờ 30 sáng mai.” | “Em đã ghi nhận chuyến đi. Anh/chị xác nhận điểm đón là số 12 phố Tràng Thi, quận Hoàn Kiếm, Hà Nội phải không ạ?” |
| “Đúng rồi.” | “Em đã xác nhận điểm đón. Điểm đến là sân bay Nội Bài, xe 7 chỗ cho 5 người, đón lúc 6 giờ 30 sáng mai. Anh/chị xác nhận đặt chuyến này nhé?” |
| “Tôi xác nhận.” | “Yêu cầu đặt xe đã được ghi nhận. Mã đặt xe: PG-… .” |

**Trạng thái hiển thị cạnh hội thoại:** Điểm đón ✓ · Điểm đến ✓ · Thời gian ✓ · Xe 7 chỗ ✓ · 5 hành khách ✓ · Chờ xác nhận → Đã ghi nhận.

**Cách trình bày:** cho hội thoại xuất hiện lần lượt; cập nhật các mục chuyến đi khi khách cung cấp và chỉ hiện kết quả cùng mã đặt xe sau khi khách xác nhận và hệ thống lưu thành công. Đây là mô phỏng tương tác giọng nói trên web, không phải cuộc gọi qua mạng điện thoại thật.

## Slide 5 — Đặt xe qua hội thoại

**Tính năng đầu tiên:** đặt xe bằng cách trò chuyện tự nhiên với ParrotGo.

- Thu thập điểm đón, điểm đến, giờ đón, loại xe, số hành khách, điểm dừng và ghi chú.

## Slide 6 — Đổi ý? Cứ nói ngay

**Ngắt lời tự nhiên**

Bạn có thể ngắt lời để sửa thông tin khi ParrotGo đang nói. Trợ lý xử lý yêu cầu mới và tiếp tục cuộc trò chuyện theo ngữ cảnh.

## Slide 7 — Tên địa điểm khó đọc, vẫn có cách tìm

**Hỗ trợ tên địa điểm khó đọc**

ParrotGo hỗ trợ đối chiếu các cách đọc và biến thể nhận dạng của tên địa điểm, kể cả tên nước ngoài trong danh mục, rồi hỏi bạn xác nhận.

## Slide 8 — Quen địa chỉ cũ? ParrotGo hỗ trợ đối chiếu

**Đối chiếu địa chỉ trước và sau sáp nhập**

Hỗ trợ đối chiếu tên xã, phường Hà Nội trước và sau sắp xếp hành chính, kết hợp làm rõ địa chỉ để xác nhận điểm đón, điểm đến.

## Slide 9 — Hỏi ngay trong lúc đặt xe

**Hỏi đáp theo ngữ cảnh**

Hỏi thông tin chuyến, tư vấn loại xe hoặc chính sách mà vẫn giữ tiến trình đặt xe.


## Slide 10 — Tech stack sử dụng

| Thành phần | Công nghệ | Vai trò |
|---|---|---|
| Lõi hội thoại | LangGraph (Python) | Điều phối luồng xử lý và quản lý trạng thái chuyến đi |
| Hiểu ngôn ngữ | Gemini / Groq / Cerebras, tùy cấu hình | Nhận diện ý định và trích xuất thông tin chuyến đi |
| Giọng nói thời gian thực | LiveKit Agents, Azure Speech, Silero VAD | Kết nối âm thanh, chuyển giọng nói thành văn bản và ngược lại, phát hiện tiếng nói |
| Bản đồ & địa chỉ | Vietmap API | Tra cứu, chuẩn hóa và hỗ trợ xác minh địa chỉ |
| Lưu trữ & hỏi đáp | SQLite, ChromaDB | Lưu booking và hội thoại; truy xuất FAQ bằng vector embedding cho RAG |

## Slide 11 — Kiến trúc kỹ thuật

```text
Web / CLI / Voice
        ↓
SessionRunner
        ↓
Core hội thoại LangGraph
  ├─ NLU: nhận diện ý định và trích xuất thông tin
  ├─ Maps: tra cứu, chuẩn hóa và xác minh địa chỉ
  ├─ QA/RAG: trạng thái, tư vấn và FAQ
  └─ Reducer + Persistence: cập nhật trạng thái và lưu booking
        ↓
      SQLite
```

Các kênh sử dụng chung lõi hội thoại. Reducer là nơi quyết định cập nhật thông tin chuyến đi và trạng thái sẵn sàng; các dịch vụ NLU/bản đồ/QA cung cấp kết quả để lõi xử lý.


## Slide 12 — Tính ứng dụng và phạm vi hiện tại

**Giá trị ứng dụng hướng tới:** hỗ trợ tiếp nhận yêu cầu đặt xe và tra cứu dịch vụ vào giờ cao điểm, giảm thao tác lặp lại cho tổng đài viên và có thể giúp giảm áp lực duy trì nhân sự ở mức nhu cầu tăng cao.

**Phạm vi MVP:** hội thoại tiếng Việt; đặt ô tô 4 hoặc 7 chỗ; thông tin chuyến cần được khách xác nhận; booking được lưu bằng SQLite. Web là giao diện demo chính của đề tài.


## Slide 13 — Giới hạn và Hướng phát triển

**Giới hạn hiện tại (Giai đoạn PoC / MVP)**

* **Môi trường thử nghiệm giới hạn:** Chưa tích hợp trực tiếp vào hạ tầng viễn thông/SIP Trunk của tổng đài thật; các kịch bản đang chạy trên môi trường giả lập cuộc gọi và giọng nói chuẩn.
* **Xử lý âm thanh thực tế:** Độ chính xác nhận diện giọng nói (ASR) có thể bị ảnh hưởng khi khách hàng nói tiếng địa phương nặng, sử dụng từ ngữ vùng miền đặc thù hoặc gọi từ môi trường nhiều tạp âm (ngoài đường, quán ăn).
* **Chuẩn hóa địa chỉ đón/trả:** Giới hạn xử lý của Map API dừng ở cấp ngõ, đường, xã/phường, tỉnh/thành. Hệ thống không cố gắng nhận diện chính xác số nhà hoặc ngách/hẻm, tài xế và khách hàng sẽ tự chủ động liên hệ để khớp điểm đón cụ thể.

**Hướng phát triển & Thương mại hóa**

* **Tích hợp hạ tầng tổng đài (SIP/VoIP) & Hệ thống Dispatch:** Kết nối trực tiếp vào tổng đài đám mây (Cloud PBX) và phần mềm điều phối cuốc xe của hãng, cho phép bot tự động bắn đơn vào hàng chờ theo thời gian thực (real-time).
* **Nâng cao khả năng hiểu giọng nói đa vùng miền:** Fine-tune mô hình ASR/LLM với tập dữ liệu hội thoại thực tế của ngành vận tải hành khách để nhận diện tốt tiếng lóng, tên địa danh viết tắt và xử lý lọc ồn nâng cao.
