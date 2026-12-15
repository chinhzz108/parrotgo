# Thiết kế lại hội thoại ParrotGo để hiểu yêu cầu linh hoạt

Ngày lưu: 15/10/2026, giờ Việt Nam (UTC+7).

Trạng thái: kế hoạch đã thống nhất về định hướng trong cuộc trò chuyện, chưa triển khai mã nguồn. Các tiêu chí dưới đây là mục tiêu nghiệm thu, không phải kết quả đã đo. Tài liệu này lưu lại kế hoạch đã đề xuất; không thay thế tài liệu hiện trạng.

## 1. Mục tiêu và hướng thiết kế

Thay luồng hỏi–đáp theo từng bước bằng cơ chế **hiểu toàn lượt nói, ghi nhận phần rõ, giải quyết phần làm được và chỉ hỏi điều còn thiếu**.

Giữ Qwen/Cerebras, Azure và LiveKit. Thiết kế lại lõi hội thoại và bộ điều phối thoại, đồng thời tái sử dụng reducer, giao dịch SQLite, admission và các guard chống ghi từ lượt đã hủy.

Các lựa chọn người dùng đã chốt:

- Thiết kế lại toàn bộ lõi hội thoại và điều phối thoại.
- Xác nhận theo rủi ro.
- Giữ dịch vụ AI và giọng nói hiện có.
- Giữ mô tả số nhà/cổng của khách khi địa điểm nền đã đủ xác định trong vùng phục vụ.
- Chỉ báo đơn giá đã duyệt, chưa thêm công cụ tính tổng cước chuyến.

Hành vi mong muốn:

| Khách nói | Hệ thống xử lý |
|---|---|
| Đưa cả điểm đón, điểm đến và loại xe | Ghi nhận cả ba, không hỏi lại từng mục |
| Đồng ý rồi sửa một phần | Giữ phần không đổi, áp dụng phần sửa; không xác nhận chuyến cũ |
| Chọn đặt mới kèm địa chỉ | Tạo yêu cầu mới và nhận luôn địa chỉ |
| Trả lời số 7 sau câu hỏi chọn xe | Hiểu là xe bảy chỗ |
| Đổi sang địa điểm hợp lệ sau lỗi ngoài vùng | Thay đúng địa chỉ đang lỗi, giữ các thông tin khác |
| Hỏi giá giữa lúc đặt xe | Trả đơn giá đã duyệt rồi tiếp tục việc còn thiếu |
| Bản đồ có địa điểm nền nhưng không có số nhà/cổng | Giữ chi tiết khách cung cấp làm chỉ dẫn cho tài xế |

## 2. Kiến trúc hội thoại mới

**Một lớp hiểu ngôn ngữ thống nhất.** Qwen nhận toàn lượt nói cùng trạng thái chuyến, câu hỏi đã trình bày và những việc chưa giải quyết. Kết quả gồm các cập nhật thông tin, câu hỏi, yêu cầu hỗ trợ, lựa chọn tiếp tục/đặt mới và điểm còn mơ hồ. Mỗi cập nhật phải có đoạn nguồn tương ứng.

Thu hẹp regex về các lệnh đơn giản, rõ nghĩa. Câu không khớp mẫu được chuyển sang lớp hiểu ngôn ngữ; không tự biến thành địa chỉ. Dùng chung cách hiểu cho voice, chat và nội dung nhập từ giao diện.

**Bộ nhớ phân biệt thông tin và quyết định.** Mỗi thông tin có nguồn, trạng thái xác minh và trạng thái khách xác nhận. Theo dõi riêng những việc đang chờ như sửa điểm đến, chọn chi nhánh hoặc hỏi giá. Khi khách đổi một thông tin, chỉ vô hiệu hóa các kết quả phụ thuộc vào nó.

**Model đề xuất, bộ thực thi kiểm tra.** Model đề xuất cập nhật và công cụ cần dùng; công cụ chỉ được gọi qua danh sách cho phép. Reducer tiếp tục là nơi duy nhất cập nhật booking state và readiness. Không dùng điểm confidence do model tự khai để cho phép đặt xe.

**Bộ chọn hành động theo tình huống.** Ưu tiên yêu cầu hỗ trợ/hủy rõ ràng, xử lý đính chính, trả lời câu hỏi, rồi hỏi phần thiếu quan trọng nhất. Mỗi phản hồi có tối đa một câu hỏi cần khách quyết định. Không ép khách quay lại thứ tự hỏi cũ.

Thông thường dùng một lượt model để hiểu yêu cầu. Cho phép thêm tối đa một lượt lập lời đáp sau kết quả công cụ ở tình huống phức tạp; cùng chia sẻ ngân sách xử lý hiện có. Nếu hết thời gian, dùng phản hồi có căn cứ từ trạng thái và kết quả công cụ, không chạy vòng agent vô hạn.

## 3. Chính sách giúp hội thoại mượt hơn

- **Xác nhận theo rủi ro:** thông tin rõ được ghi nhận và đọc lồng trong lời đáp. Chỉ hỏi riêng khi có nhiều địa điểm hợp lý, mâu thuẫn, sửa bằng suy đoán từ tiếng nói hoặc chi tiết quan trọng chưa rõ. Luôn xác nhận toàn chuyến trước khi lưu; thay đổi sau đó làm xác nhận cũ hết hiệu lực.
- **Địa chỉ:** tách địa điểm nền đã xác minh khỏi mô tả số nhà, tòa, cổng và chỉ dẫn khách cung cấp. Không bắt bản đồ phải có từng chi tiết. Chỉ biết tỉnh hoặc khu vực quá rộng thì vẫn phải hỏi thêm. Ngữ cảnh khu vực thuộc từng địa chỉ, không tự áp dụng chung cho cả chuyến.
- **Kết quả bản đồ:** đánh giá mức phù hợp tên, loại địa điểm và khu vực; không mặc định ứng viên đầu là đúng. Khi còn mơ hồ, hỏi một điểm phân biệt ngắn. Không tự đổi tên riêng hoặc số nhà bằng suy đoán.
- **Phục hồi khi không tiến triển:** đo thay đổi thực của thông tin và quyết định, thay cho việc chỉ đếm lỗi parser. Sau hai lượt không giải quyết cùng một vấn đề, đổi cách hỏi và nêu rõ phần đã biết. Nếu vẫn kẹt, đưa lựa chọn nhập chữ hoặc người hỗ trợ; không tự chuyển chỉ vì khách hỏi ngoài kịch bản.
- **Handoff:** yêu cầu gặp người hỗ trợ rõ ràng được xử lý ngay. Hiển thị và đọc đúng trạng thái đang chờ, đã kết nối hoặc chưa có người nhận; dùng quy trình callback hiện có khi phù hợp.
- **Giá và chính sách:** chỉ trả đơn giá/nội dung đã duyệt. Khi khách hỏi tổng tiền, nói rõ chưa có giá tổng chuyến; không tự nhân khoảng cách ước lượng thành báo giá.
- **Giới hạn dịch vụ:** không mở rộng vùng phục vụ, loại xe hoặc sức chứa. Bot giải thích đúng thông tin nào đang chặn và cách sửa, thay vì lặp thông báo chung.

## 4. Điều phối thoại và giao diện

Tách bộ điều phối thành các trạng thái nghe, gom lời, xử lý, phát lời và tiếp quản. Azure tiếp tục chuyển tiếng nói thành chữ; bộ điều phối chịu trách nhiệm xác định lượt và quản lý ngắt lời.

Giữ các đoạn khách nói chưa xử lý qua lần ngắt. Khi bot đang nói mà khách sửa chuyến, hủy kết quả cũ, gom đủ lời sửa rồi xử lý trên revision mới. Nội dung nhập chữ đi qua cùng lõi và được tuần tự hóa với voice.

Giữ kiểm tra delivery cho xác nhận ngắn; khi xác nhận chưa thể áp dụng, đọc lại câu cần xác nhận và giải thích ngắn. Không âm thầm bỏ lời khách. Lệnh hỗ trợ hoặc đính chính rõ ràng không bị buộc phải đợi hoàn thành câu hỏi cũ.

Bổ sung các kiểu nội bộ có kiểm tra schema cho kết quả hiểu lượt, công việc đang chờ, kế hoạch gọi công cụ và kế hoạch phản hồi. Giữ HTTP endpoint và trường hiện có; giao diện chỉ nhận thêm trạng thái xử lý tùy chọn. Lưu trạng thái hội thoại mới có phiên bản trong checkpoint JSON hiện tại, không cần đổi schema SQLite.

## 5. Kiểm thử và triển khai

Xây bộ tình huống tổng hợp bao phủ nói nhiều ý, đổi ý, phủ định, số ngắn, địa danh trùng, ngoài vùng, địa chỉ chưa khớp bản đồ, hỏi ngược, gọi lại, nói chồng, lỗi provider và tiếp quản. Thêm biến thể thứ tự thông tin, cách diễn đạt và thời điểm ngắt; không đưa transcript khách vào test.

Điều kiện nghiệm thu:

- Không lưu sai, trùng hoặc từ lượt đã hủy trong toàn bộ ca kiểm tra.
- Mọi phần thông tin rõ trong câu nhiều ý được giữ.
- Không hỏi lại thông tin đã đủ điều kiện.
- Sau hai lượt không tiến triển, phải đổi chiến lược.
- Không phát sinh địa chỉ, giá hoặc chính sách không có nguồn.
- Nhóm tình huống khó giảm ít nhất 20% số lượt trung vị so với baseline; p95 tới đáp án hữu ích không tăng quá 10%.
- Đo audio thật ở tải một và bốn phiên; test văn bản không thay thế nghiệm thu thoại.

Triển khai bằng engine mới có cờ bật và cố định engine theo phiên. Trước tiên chạy offline, sau đó shadow dùng chung đầu vào/kết quả công cụ, rồi thử trên tài khoản kiểm thử trước khi mở rộng. Engine cũ tiếp tục xử lý các phiên đang chạy; rollback đưa phiên mới về engine cũ bằng bản tương thích checkpoint.

Trace bổ sung tên model, phiên bản prompt, nhánh xử lý, loại hành động, tiến triển, lỗi công cụ và thời gian từng chặng; không ghi transcript hoặc dữ liệu cá nhân vào log mới.

**Kết quả cần đạt:** khách có thể nói theo cách tự nhiên và đổi yêu cầu giữa chừng; hệ thống tự tổ chức công việc, chỉ yêu cầu xác nhận ở những điểm có ý nghĩa.

## Tài liệu đối chiếu

- [Bản đồ repo](REPO_GUIDE.md).
- [Kiến trúc hiện trạng](ARCHITECTURE.md).
- [Hành vi hội thoại hiện tại](CONVERSATION_BEHAVIOR.md).
- [Delivery, STT và khôi phục yêu cầu](AGENT_RESILIENCE.md).
- [Phân tích lỗi cuộc gọi](../outputs/call-analysis-20261015/analysis.md).
- [Phân tích nguyên nhân và vai trò Qwen](../outputs/call-analysis-20261015/root-causes.md).
