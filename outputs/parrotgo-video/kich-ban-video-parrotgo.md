# Kịch bản video giới thiệu ParrotGo

- Thời lượng mục tiêu: **7 phút 30 giây**, nằm trong khoảng 5–10 phút.
- Thông số dựng: **1920 × 1080, 60 fps**; 450 giây tương ứng **27.000 frame**.
- Hình thức: giới thiệu dự án kết hợp giải thích sản phẩm, chèn các đoạn demo thực tế.
- Người xem dự kiến: giảng viên, hội đồng hoặc người lần đầu biết đến dự án.
- Giọng dẫn: rõ ràng, gần gũi; có thể dùng trực tiếp để thu âm.
- Tổng demo dự kiến: **70 giây**, chia thành bốn đoạn ngắn.
- Thông điệp xuyên suốt: **ParrotGo biến hội thoại tiếng Việt thành yêu cầu đặt xe có cấu trúc, hướng tới hỗ trợ tổng đài viên trong giờ cao điểm.**

Kịch bản dựa trên tài liệu và đề cương hiện có của repo. Lời phản hồi của bot phải lấy từ bản quay thực tế; các câu khách bên dưới là tình huống chuẩn bị quay. Mốc thời gian là khung dựng dự kiến, cần điều chỉnh sau khi thu âm.

## 1. Mở đầu: Khi nhu cầu tăng, tổng đài có theo kịp? — 0:00–0:40

### Hình ảnh và cách dựng

- Mở bằng nền tối, tiếng chuông điện thoại.
- Một thẻ “Cuộc gọi đến” xuất hiện, sau đó thêm nhiều thẻ.
- Minh họa tổng đài viên đang xử lý một cuộc gọi, các cuộc gọi còn lại chờ.
- Chuyển sang màn hình sáng, logo ParrotGo xuất hiện.
- Các hình ảnh về số cuộc gọi chỉ là minh họa, không đưa số liệu thống kê.

### Lời dẫn

> Một buổi sáng trời mưa. Nhiều người cùng gọi điện đặt xe để kịp giờ làm, giờ học hay chuyến bay.
>
> Trong khi đó, mỗi tổng đài viên chỉ có thể tiếp nhận một cuộc trò chuyện tại một thời điểm. Khách hàng phải chờ, còn nhân viên liên tục lặp lại những câu hỏi quen thuộc: đón ở đâu, đi đến đâu, cần xe mấy chỗ và đi lúc mấy giờ?
>
> Nếu có một trợ lý có thể tiếp nhận yêu cầu ban đầu, hỏi thêm thông tin còn thiếu và ghi nhận chuyến đi bằng tiếng Việt, quy trình này sẽ thay đổi như thế nào?
>
> Đó là bài toán mà ParrotGo hướng tới.

### Chữ trên màn hình

- “Nhu cầu tăng vào giờ cao điểm”
- “Thông tin cần được tiếp nhận đầy đủ”
- **“ParrotGo — Trợ lý đặt xe bằng hội thoại tiếng Việt”**

## 2. ParrotGo là gì? — 0:40–1:20

### Hình ảnh và cách dựng

- Hiện giao diện web ParrotGo trong khung trình duyệt.
- Bên cạnh giao diện, lần lượt xuất hiện ba hành động: “Lắng nghe”, “Làm rõ”, “Ghi nhận”.
- Dựng sơ đồ: **Khách nêu yêu cầu → Làm rõ thông tin → Khách xác nhận → Lưu yêu cầu đặt xe**.

### Lời dẫn

> ParrotGo là AI Agent hỗ trợ đặt xe và tra cứu dịch vụ thông qua hội thoại tiếng Việt.
>
> Người dùng có thể trình bày nhu cầu bằng lời nói, giống như khi trao đổi với tổng đài viên. Từ cuộc trò chuyện đó, hệ thống thu thập điểm đón, điểm đến, thời gian, loại xe, số hành khách và những yêu cầu bổ sung.
>
> Khi thông tin chưa rõ, ParrotGo hỏi lại. Khi khách thay đổi kế hoạch, hệ thống cập nhật nội dung chuyến đi. Trước khi ghi nhận yêu cầu, khách được đề nghị kiểm tra và xác nhận.
>
> Trong phiên bản hiện tại, trải nghiệm được minh họa qua giao diện web, hỗ trợ đặt ô tô bốn chỗ và bảy chỗ.

### Chữ trên màn hình

- “Hội thoại tiếng Việt”
- “Ô tô 4 chỗ / 7 chỗ”
- “Làm rõ và xác nhận thông tin”

## 3. Bắt đầu bằng một yêu cầu tự nhiên — 1:20–2:15

### Hình ảnh và cách dựng

- Mở bằng lời dẫn trên giao diện.
- Chèn **demo 1, khoảng 20 giây**: khách nói yêu cầu, hệ thống tiếp nhận và bắt đầu hỏi xác nhận.
- Sau demo, dừng hình và phóng to các thông tin đã thu thập.
- Dùng thẻ động để tách một câu nói thành từng trường dữ liệu.

### Lời dẫn trước demo

> Để thấy rõ hơn, hãy bắt đầu với một tình huống quen thuộc: đặt xe ra sân bay vào sáng hôm sau.
>
> Thay vì nhập từng trường trong biểu mẫu, người dùng có thể cung cấp nhiều thông tin ngay trong một câu.

### Lời khách dùng khi quay demo

> Tôi muốn đặt xe bảy chỗ cho năm người, đón ở số 12 phố Tràng Thi, Hà Nội, đến sân bay Nội Bài lúc sáu giờ ba mươi sáng mai.

### Đoạn demo cần giữ

- Câu nói của khách.
- Phản hồi thực tế của ParrotGo để làm rõ hoặc xác nhận địa chỉ.
- Phần giao diện thể hiện thông tin vừa được thu thập, nếu có.

### Lời dẫn sau demo

> Từ một yêu cầu bằng ngôn ngữ tự nhiên, ParrotGo tách được những thông tin cần thiết cho chuyến đi.
>
> Tuy nhiên, nhận diện được tên địa điểm mới chỉ là bước đầu. Hệ thống còn cần tra cứu, làm rõ và đề nghị khách xác nhận để hạn chế việc hiểu nhầm điểm đón hoặc điểm đến.

### Chữ trên màn hình

- Điểm đón: “12 Tràng Thi, Hà Nội”
- Điểm đến: “Sân bay Nội Bài”
- Loại xe: “7 chỗ”
- Số khách: “5 người”
- Giờ đón: “06:30 ngày mai”

**Lưu ý dựng:** đây là dữ liệu tình huống dự kiến. Chữ và trạng thái trong video phải khớp với bản demo thực tế đã quay.

## 4. Cuộc trò chuyện có thể thay đổi giữa chừng — 2:15–3:10

### Hình ảnh và cách dựng

- Hiện câu hỏi: “Nếu khách đổi giờ thì sao?”
- Chèn **demo 2, khoảng 15 giây**: khách sửa giờ đón trong lúc trò chuyện.
- Nếu quay được chế độ LiveKit hỗ trợ ngắt lời, giữ khoảnh khắc khách nói khi bot đang phát âm thanh.
- Sau đó dựng thẻ giờ đón chuyển từ “06:30” sang “07:00”.

### Lời dẫn trước demo

> Một cuộc gọi thực tế hiếm khi diễn ra đúng một kịch bản cố định. Khách có thể nhớ thêm yêu cầu, đổi giờ hoặc sửa lại địa chỉ.
>
> ParrotGo được xây dựng để tiếp tục xử lý những thay đổi đó trong cùng cuộc trò chuyện.

### Lời khách dùng khi quay demo

> À, đổi giúp tôi sang bảy giờ sáng nhé.

### Đoạn demo cần giữ

- Lời sửa giờ của khách.
- Phản hồi xác nhận giờ mới từ hệ thống.
- Nếu minh họa ngắt lời, phải thấy và nghe được bot dừng nội dung cũ.

### Lời dẫn sau demo

> Thông tin mới được cập nhật vào chuyến đi đang xử lý, thay vì buộc khách bắt đầu lại.
>
> Với chế độ thoại LiveKit, người dùng còn có thể ngắt lời để điều chỉnh yêu cầu. Điều quan trọng là phần xử lý trước đó không được tiếp tục ghi đè thông tin khách vừa sửa.

### Chữ trên màn hình

- “Thay đổi ngay trong hội thoại”
- “06:30 → 07:00”
- “Tiếp tục với thông tin mới”

## 5. Làm rõ địa chỉ và trả lời trong ngữ cảnh — 3:10–4:10

### Hình ảnh và cách dựng

- Nửa đầu dùng đồ họa địa điểm, ghim bản đồ và câu hỏi xác nhận.
- Minh họa một tên địa điểm có nhiều cách đọc dẫn đến bước “Đề nghị xác nhận”.
- Nửa sau chèn **demo 3, khoảng 15 giây**: khách hỏi loại xe khi đang đặt chuyến.
- Trở lại sơ đồ, làm nổi bật thông tin chuyến vẫn được giữ.

### Lời dẫn trước demo

> Địa chỉ là một trong những phần dễ gây nhầm lẫn khi đặt xe bằng giọng nói.
>
> Khách có thể dùng tên gọi quen thuộc, đọc tên địa điểm nước ngoài hoặc nhắc đến tên phường, xã trước khi sắp xếp hành chính.
>
> ParrotGo kết hợp tra cứu bản đồ với các cơ chế hỗ trợ đối chiếu tên địa điểm. Với dữ liệu địa chỉ cũ và mới tại Hà Nội, hệ thống có thể hỗ trợ tìm ứng viên phù hợp rồi hỏi khách xác nhận.
>
> Bên cạnh đó, người dùng cũng có thể đặt câu hỏi ngay giữa quá trình đặt xe.

### Lời khách dùng khi quay demo

> Bên mình có những loại xe nào?

### Đoạn demo cần giữ

- Câu hỏi của khách.
- Phản hồi thực tế về xe bốn chỗ và bảy chỗ.
- Một nhịp hệ thống quay lại nội dung đặt xe đang chờ.

### Lời dẫn sau demo

> Tùy câu hỏi, hệ thống sử dụng thông tin chuyến đi, logic tư vấn hoặc kho câu hỏi thường gặp đã được chuẩn bị.
>
> Mục tiêu là trả lời đúng nội dung khách đang quan tâm, đồng thời giữ được tiến trình đặt xe.

### Chữ trên màn hình

- “Tra cứu → Làm rõ → Xác nhận”
- “Hỗ trợ đối chiếu tên địa điểm”
- “Hỏi đáp trong cùng cuộc trò chuyện”

## 6. Từ xác nhận đến ghi nhận yêu cầu — 4:10–4:50

### Hình ảnh và cách dựng

- Chèn **demo 4, khoảng 20 giây**: bot đọc thông tin chuyến, khách xác nhận, giao diện hiển thị kết quả.
- Phóng to mã đặt xe thực tế của phiên demo.
- Dựng ba bước có dấu tích xuất hiện theo thứ tự.

### Lời dẫn trước demo

> Khi những thông tin cần thiết đã đầy đủ, ParrotGo đề nghị khách xác nhận lại chuyến đi.

### Lời khách dùng khi quay demo

> Đúng rồi, tôi xác nhận.

### Đoạn demo cần giữ

- Phần tóm tắt chuyến ở mức đủ hiểu.
- Lời xác nhận của khách.
- Kết quả ghi nhận thành công và mã đặt xe thực tế.

### Lời dẫn sau demo

> Sau khi khách xác nhận và dữ liệu được lưu thành công, hệ thống mới thông báo kết quả cùng mã đặt xe.
>
> Ở phiên bản MVP, đây là việc ghi nhận yêu cầu vào hệ thống. Bước kết nối với nền tảng điều phối để phân công tài xế là phần phát triển tiếp theo.

### Chữ trên màn hình

**Khách xác nhận ✓ → Lưu thành công ✓ → Hiển thị mã đặt xe ✓**

Dòng chú thích ngắn: **“MVP: ghi nhận yêu cầu đặt xe.”**

## 7. Bên trong ParrotGo hoạt động như thế nào? — 4:50–6:00

### Hình ảnh và cách dựng

Dựng sơ đồ từng lớp, đồng bộ với lời dẫn:

**Giọng nói → Văn bản → Hiểu yêu cầu → Điều phối xử lý → Phản hồi**

Sau đó mở rộng ba nhánh:

- Bản đồ và địa chỉ.
- Thông tin chuyến đi.
- Hỏi đáp dịch vụ.

Cuối cùng nối tới bước xác nhận và SQLite. Tên công nghệ xuất hiện nhỏ bên dưới từng khối, không phủ kín màn hình.

### Lời dẫn

> Đằng sau cuộc trò chuyện là nhiều thành phần phối hợp với nhau.
>
> Ở lớp giọng nói, LiveKit hỗ trợ phiên thoại thời gian thực. Dịch vụ nhận dạng tiếng nói chuyển lời khách thành văn bản, còn tổng hợp giọng nói giúp hệ thống trả lời bằng âm thanh.
>
> Tiếp theo, thành phần hiểu ngôn ngữ nhận diện ý định và trích xuất thông tin chuyến đi. Tùy cấu hình, hệ thống có thể sử dụng các dịch vụ mô hình ngôn ngữ khác nhau.
>
> Lõi hội thoại được tổ chức bằng LangGraph. Thành phần này điều phối bước xử lý tiếp theo: cần hỏi thêm thông tin, tra cứu địa chỉ, trả lời câu hỏi hay đề nghị xác nhận chuyến.
>
> Vietmap hỗ trợ tra cứu và chuẩn hóa địa chỉ. Với câu hỏi thường gặp, cơ chế RAG truy xuất nội dung từ kho kiến thức được chuẩn bị trước.
>
> Cuối cùng, thông tin hội thoại và booking được lưu bằng SQLite.
>
> Điểm quan trọng là mô hình ngôn ngữ cung cấp kết quả đề xuất, còn các quy tắc trong chương trình kiểm soát cập nhật trạng thái, điều kiện xác nhận và việc lưu booking.

### Chữ trên màn hình

| Khối | Nhãn ngắn |
|---|---|
| Giọng nói | LiveKit · Azure Speech |
| Hiểu yêu cầu | NLU / LLM |
| Điều phối | LangGraph |
| Địa chỉ | Vietmap |
| Hỏi đáp | RAG · ChromaDB |
| Lưu trữ | SQLite |

## 8. Giá trị ứng dụng và giới hạn hiện tại — 6:00–6:55

### Hình ảnh và cách dựng

- Hiện ba tác vụ lặp lại: tiếp nhận yêu cầu, làm rõ thông tin, tổng hợp chuyến.
- Chuyển sang hình tổng đài viên nhận được thông tin có cấu trúc; gắn nhãn “Định hướng ứng dụng”.
- Hiện một khung “Phạm vi hiện tại” với ba ý ngắn.
- Không dùng biểu đồ phần trăm tiết kiệm hoặc thời gian phản hồi khi chưa có kết quả đo.

### Lời dẫn

> Giá trị mà ParrotGo hướng tới là hỗ trợ những phần việc lặp lại trong quá trình tiếp nhận yêu cầu đặt xe.
>
> Khi thông tin được thu thập và tổ chức rõ ràng, tổng đài viên có thể tập trung hơn vào những tình huống cần trao đổi trực tiếp hoặc xử lý ngoại lệ.
>
> Tuy vậy, dự án hiện ở giai đoạn MVP. Bản demo sử dụng hội thoại trên web, chưa tích hợp trực tiếp với hạ tầng điện thoại và hệ thống điều phối tài xế trong môi trường vận hành thực tế.
>
> Chất lượng nhận dạng tiếng nói còn phụ thuộc vào giọng vùng miền, tiếng ồn và điều kiện kết nối. Địa chỉ cũng cần được làm rõ, đặc biệt với số nhà, ngách hoặc hẻm.
>
> Hiệu quả về thời gian chờ và chi phí vận hành cần tiếp tục được đánh giá bằng thử nghiệm thực tế.

### Chữ trên màn hình

- “Hướng tới giảm thao tác lặp lại”
- “MVP: trải nghiệm thoại trên web”
- “Cần đánh giá thêm trong môi trường thực tế”

## 9. Hướng phát triển và kết thúc — 6:55–7:30

### Hình ảnh và cách dựng

- Ba nhánh phát triển lần lượt xuất hiện: kết nối tổng đài, kết nối điều phối, nâng chất lượng hội thoại.
- Thu các nhánh về logo ParrotGo.
- Kết thúc bằng màn hình xanh, logo và thông điệp chính.
- Có thể thêm URL hoặc QR của bản demo sau khi chốt địa chỉ sử dụng.

### Lời dẫn

> Trong giai đoạn tiếp theo, ParrotGo hướng tới kết nối với hạ tầng tổng đài, đưa yêu cầu vào quy trình duyệt và điều phối, đồng thời cải thiện khả năng hiểu giọng nói trong những điều kiện đa dạng hơn.
>
> Từ một câu nói tự nhiên đến một yêu cầu đặt xe có cấu trúc, ParrotGo cho thấy cách AI Agent có thể tham gia vào một quy trình dịch vụ cụ thể.
>
> ParrotGo — tiếp nhận bằng hội thoại, làm rõ bằng tương tác và ghi nhận sau xác nhận.
>
> Cảm ơn bạn đã theo dõi.

### Chữ kết

**ParrotGo**

*Từ hội thoại đến yêu cầu đặt xe.*

## Danh sách demo cần quay

Nên quay **một phiên đặt xe hoàn chỉnh**, sau đó cắt ra bốn đoạn. Kịch bản xuyên suốt là: xe bảy chỗ, năm khách, từ Tràng Thi đến Nội Bài, đổi giờ từ 6:30 sang 7:00, hỏi loại xe rồi xác nhận.

| Đoạn | Nội dung cần lấy | Thời lượng trong video |
|---|---|---:|
| Demo 1 | Khách nói yêu cầu, bot tiếp nhận và hỏi xác nhận | 20 giây |
| Demo 2 | Khách sửa giờ, bot xử lý thông tin mới | 15 giây |
| Demo 3 | Khách hỏi loại xe, bot trả lời rồi tiếp tục | 15 giây |
| Demo 4 | Tóm tắt, xác nhận, hiển thị kết quả | 20 giây |
| **Tổng** | | **70 giây** |

Lời phản hồi của bot nên lấy nguyên từ bản quay. Có thể cắt khoảng chờ giữa các lượt; nếu tăng tốc một phần thì ghi rõ trên màn hình. Dùng thông tin khách thử nghiệm và kiểm tra kết quả cuối cùng hiển thị **07:00**, khớp với lần sửa giờ.

## Định hướng dựng bằng Remotion

- Khung hình **1920 × 1080, 60 fps**; thời lượng mục tiêu 7 phút 30 giây, tương ứng **27.000 frame**. Tăng fps giữ nguyên thời lượng và nhịp lời dẫn.
- Giữ nhận diện xanh lá, trắng và nền mint của giao diện ParrotGo.
- Xen kẽ đồ họa giải thích, giao diện và demo; tránh giữ một màn hình chữ quá lâu.
- Phụ đề tối đa hai dòng; chữ nhấn trên màn hình chỉ giữ ý chính.
- Hạ nhạc nền khi phát lời khách và tiếng bot. Trong các đoạn demo, để âm thanh cuộc gọi dẫn nội dung.
- Thu lời dẫn trước, đo thời lượng thực tế rồi chỉnh nhịp cảnh. Các mốc trên là khung dựng dự kiến, có thể dao động khoảng 20–30 giây theo tốc độ đọc.

## Phong cách hình ảnh và chuyển động đề xuất

Hướng mỹ thuật: **sáng, gọn, thân thiện, có chiều sâu nhẹ**, phù hợp giao diện ParrotGo. Dùng nền trắng và mint, điểm nhấn xanh lá; khung giao diện bo góc, viền mảnh và bóng mềm. Chuyển động giúp người xem biết nên nhìn vào đâu, thông tin nào vừa thay đổi và bước nào đang được xử lý.

- Mỗi thời điểm chỉ có **một vùng chuyển động chính**. Khi lời dẫn giải thích một khối, các khối còn lại giữ yên hoặc giảm độ nổi bật.
- Dùng hai kiểu chuyển cảnh chủ đạo: hòa tan ngắn và chuyển tiếp giữ cùng một đối tượng ở hai cảnh (match cut). Chuyển cảnh bằng mảng màu mint chỉ dùng khi đổi chương lớn.
- Tiêu đề xuất hiện theo cụm từ, kết hợp mờ dần và trượt lên 16–24 px. Giữ chữ ổn định sau khi xuất hiện; phụ đề hiện theo câu, không gõ từng ký tự.
- Nền có thể dùng gradient mint chuyển rất chậm trong cảnh giới thiệu và kết thúc. Nền demo và sơ đồ giữ yên để dễ đọc.
- Bóng đổ và độ phóng đại tạo chiều sâu vừa phải. Với giao diện có chữ, giữ góc nhìn thẳng khi cần đọc; hiệu ứng nghiêng phối cảnh chỉ dùng thoáng qua lúc giới thiệu.
- Dùng âm thanh chuyển cảnh mềm, tiếng bấm nhỏ hoặc chuông xác nhận ở những điểm quan trọng. Không thêm âm thanh cho mọi thẻ hoặc mọi dòng chữ.

### Hiệu ứng cho từng cảnh

| Cảnh | Hiệu ứng đề xuất | Nhịp dựng và mục đích |
|---|---|---|
| 1 · Bài toán | Các thẻ cuộc gọi xuất hiện lệch nhịp, xếp thành hàng chờ; một thẻ được làm nổi bật, các thẻ còn lại lùi nhẹ. Cuối cảnh, hình tròn trạng thái của thẻ trở thành điểm nhấn cạnh logo ParrotGo. | Thẻ vào trong 24–36 frame, cách nhau 10–14 frame; chỉ cần 3–4 thẻ. Tạo cảm giác nhu cầu dồn đến mà vẫn nhìn rõ từng ý. |
| 2 · Giới thiệu | Khung trình duyệt trượt lên nhẹ và rõ dần; ba nhãn “Lắng nghe / Làm rõ / Ghi nhận” xuất hiện lần lượt. Đường nối của sơ đồ được vẽ tới đâu, khối tương ứng sáng tới đó. | Mỗi khối vào trong 24–36 frame; giữ khoảng 1–2 giây cho mỗi bước theo lời dẫn. Kết thúc bằng sơ đồ đầy đủ, đứng yên. |
| 3 · Thu thập yêu cầu | Khi chuyển sang phần giải thích sau demo, lặp lại câu khách ở dạng đồ họa; tô sáng từng cụm “bảy chỗ”, “năm người”, “Tràng Thi”, “Nội Bài”, “sáu giờ ba mươi”. Thẻ dữ liệu tương ứng hiện ở cạnh câu nói. | Một cặp cụm từ và thẻ chuyển động tại một thời điểm, 30–42 frame; dừng 45–75 frame trước ý tiếp theo. Giữ nguyên văn bản gốc, không cho chữ bay ngang che giao diện. Gắn nhãn “Minh họa trích xuất thông tin”. |
| 4 · Sửa thông tin | Phóng gần vùng giờ đón; “06:30” mờ đi và “07:00” hiện đúng vị trí. Viền thẻ sáng nhẹ một lần khi cập nhật hoàn tất. Nếu minh họa âm thanh, waveform dựa trên tiếng nói thực tế. | Đổi số trong 24–30 frame, viền nhấn trong 36–48 frame, giữ kết quả ít nhất 2 giây. Không dùng số chạy qua giá trị trung gian vì đây là sửa giờ. |
| 5 · Địa chỉ và hỏi đáp | Một nét đường nối tên địa điểm với ghim bản đồ; thẻ “Cần xác nhận” chuyển thành trạng thái đã xác nhận sau lời khách. Ở phần hỏi đáp, dùng hai cột: câu hỏi và thông tin chuyến đang được giữ. | Đường nối vẽ trong 36–48 frame; ghim vào nhẹ, không nảy lặp. Bản đồ đồ họa gắn nhãn “Minh họa”; chỉ thể hiện đúng mức xác minh trong demo. |
| 6 · Kết quả | Ba bước xác nhận / lưu / hiển thị mã lần lượt sáng. Dấu tích được vẽ bằng nét, sau đó thẻ mã đặt xe xuất hiện bằng phóng nhẹ từ 98% lên 100%. | Mỗi dấu tích 24–36 frame. Chỉ hiện dấu lưu thành công và thẻ mã sau kết quả thực tế. Giữ mã rõ 3–4 giây, dùng một tiếng chuông nhỏ. |
| 7 · Kiến trúc | Mở dần sơ đồ theo lời dẫn. Một chấm tín hiệu đi dọc đường nối, khối đang được giải thích tăng độ tương phản. Khi nói về lưu booking, làm nổi bật luồng xác nhận tới SQLite. | Mỗi đường nối 36–60 frame. Chỉ một tín hiệu chính di chuyển; sau mỗi lớp giữ sơ đồ tĩnh 2–3 giây. Cuối cảnh giữ toàn sơ đồ 4 giây để người xem tổng hợp. |
| 8 · Giá trị và giới hạn | Ba thẻ giá trị xuất hiện lần lượt, sau đó chuyển bố cục sang khung “Phạm vi hiện tại”. Các giới hạn hiện theo nhóm cùng giọng dẫn. | Mỗi thẻ 24–36 frame, lệch nhịp 8–12 frame. Giữ nền yên và cỡ chữ lớn; không dùng hiệu ứng cảnh báo đỏ hoặc rung. |
| 9 · Kết thúc | Ba nhánh hướng phát triển được vẽ ra, sau đó mờ dần; logo trở thành điểm nhìn trung tâm. Một vòng sáng mint lan nhẹ sau logo, slogan hiện theo cụm. | Chuyển về logo trong 48–60 frame. Giữ màn kết 5–6 giây; nếu có QR thì giữ ít nhất 6 giây ở kích thước đủ quét, không cho QR chuyển động. |

### Nhịp chuyển động ở 60 fps

Các thông số dưới đây là đề xuất mỹ thuật để bắt đầu dựng; điều chỉnh theo lời dẫn và lượng chữ thực tế.

| Thành phần | Thời gian | Số frame ở 60 fps | Cách chuyển động |
|---|---:|---:|---|
| Nhấn trạng thái nhỏ | 0,2–0,3 giây | 12–18 | Đổi màu hoặc mờ dần, không rung |
| Thẻ hoặc tiêu đề xuất hiện | 0,4–0,6 giây | 24–36 | Chậm dần ở cuối, di chuyển ngắn |
| Vẽ đường nối / dấu tích | 0,4–0,8 giây | 24–48 | Nét vẽ liên tục, kết thúc rõ |
| Chuyển cảnh thông thường | 0,5–0,7 giây | 30–42 | Hòa tan kết hợp dịch nhẹ |
| Đổi bố cục hoặc phóng gần demo | 0,8–1,2 giây | 48–72 | Tăng rồi giảm tốc êm, giữ hình khi cần đọc |
| Khoảng giữ một ý ngắn | 2–4 giây | 120–240 | Giữ yên, cho người xem đọc |

Chỉ dùng độ nảy nhỏ cho icon hoặc thẻ giới thiệu; tiêu đề dài, phụ đề và sơ đồ kỹ thuật nên chuyển động có điểm dừng chắc. Tránh zoom liên tục, xoay camera mạnh, glitch, chớp sáng, confetti phủ màn hình hoặc hạt chuyển động dày.

### Cách chèn demo để dễ xem

- Ưu tiên quay màn hình nguồn ở **60 fps** và độ phân giải đủ lớn để cắt cận cảnh. Nếu chỉ có bản quay 30 fps, vẫn dựng timeline 60 fps nhưng đoạn quay giữ độ mượt của nguồn; không mô tả là đã có thêm chi tiết chuyển động.
- Bắt đầu mỗi đoạn với giao diện đủ rộng để nhận biết bối cảnh, sau đó phóng gần đúng vùng đang được nói đến. Chỉ đổi vùng nhìn sau khi câu hiện tại đã đọc xong.
- Dùng viền nhấn hoặc chú thích ngắn ngoài vùng hội thoại. Hạn chế làm tối phần còn lại khi người xem cần đối chiếu thông tin.
- Demo thực tế có nhãn “Demo thực tế”; phần tái dựng bằng đồ họa có nhãn “Minh họa”. Không chèn trạng thái xử lý giả vào giao diện rồi trình bày như kết quả ghi hình.
- Khi dừng hình để giải thích, hiện nhãn nhỏ “Dừng hình giải thích”, giữ lời dẫn tiếp tục. Khi trở lại demo, cắt về đúng tiến trình.
- Phụ đề có nền tương phản nhẹ; ở khung Full HD, bắt đầu thử với cỡ 40–48 px và lề an toàn 80–100 px. Kiểm tra lại trên màn hình nhỏ để điều chỉnh.
- Mở đoạn demo bằng chuyển cảnh ngắn, sau đó giữ hình ổn định. Không đặt hiệu ứng lớn vào lúc khách nói hoặc bot đang xác nhận dữ liệu.

### Bảng chia timeline 60 fps

Frame bắt đầu tính từ 0; cột kết thúc là mốc loại trừ. Các cảnh ghép nối tiếp đủ 27.000 frame. Chuyển cảnh cần được tính bên trong các khoảng này để giữ tổng thời lượng 7 phút 30 giây.

| Cảnh | Mốc thời gian | Frame bắt đầu | Frame kết thúc | Thời lượng frame |
|---|---|---:|---:|---:|
| 1 | 0:00–0:40 | 0 | 2400 | 2400 |
| 2 | 0:40–1:20 | 2400 | 4800 | 2400 |
| 3 | 1:20–2:15 | 4800 | 8100 | 3300 |
| 4 | 2:15–3:10 | 8100 | 11400 | 3300 |
| 5 | 3:10–4:10 | 11400 | 15000 | 3600 |
| 6 | 4:10–4:50 | 15000 | 17400 | 2400 |
| 7 | 4:50–6:00 | 17400 | 21600 | 4200 |
| 8 | 6:00–6:55 | 21600 | 24900 | 3300 |
| 9 | 6:55–7:30 | 24900 | 27000 | 2100 |

### Thứ tự ưu tiên khi dựng

1. Chốt lời dẫn, bản quay và khả năng đọc chữ trước.
2. Dựng chuyển cảnh, các bước sơ đồ và hiệu ứng cập nhật thông tin.
3. Thêm điểm nhấn: trích xuất câu nói thành thẻ dữ liệu, luồng tín hiệu kiến trúc, dấu tích và màn logo kết.
4. Cuối cùng thêm nền gradient và âm thanh nhỏ nếu không làm phân tán sự chú ý.

Ba điểm nhấn nên đầu tư nhất là **câu nói trở thành thông tin chuyến đi**, **giờ đón thay đổi theo lời khách** và **sơ đồ xử lý sáng theo lời dẫn**. Các hiệu ứng này vừa tạo nét riêng vừa giúp người xem hiểu sản phẩm.
