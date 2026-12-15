# Kế hoạch dashboard tổng đài viên ParrotGo

## 1. Mục tiêu và các quyết định đã chốt

Xây dashboard trên domain riêng, giao diện đơn giản theo màu, font, nút và thẻ của trang gọi điện hiện tại. Dashboard phục vụ **một tổng đài viên**, dùng được trên máy tính và điện thoại.

Dashboard cho phép:

- Theo dõi cuộc gọi đang diễn ra, transcript và thông tin bot đã thu thập.
- Nhận cuộc gọi chuyển từ bot và nói trực tiếp với khách trong phòng LiveKit.
- Nhập booking thủ công sau tiếp quản, tự lưu nháp, xác nhận, sửa hoặc hủy đơn.
- Gọi lại khách đang mở trang web, kể cả khi khách đã hết thời gian chờ.
- Tra cứu lịch sử và xuất CSV.

Phạm vi phiên bản đầu là **cuộc gọi Web LiveKit**. Chưa tích hợp số điện thoại/SIP, ghi âm, giá cước, thanh toán hoặc điều phối tài xế.

Dùng chung FastAPI hiện tại, SQLite lưu dữ liệu chính, thêm Redis Streams cho giao tiếp Web–worker và SSE cho cập nhật dashboard. Triển khai bằng Docker Compose trên một VPS Linux, Caddy phục vụ HTTPS, kết nối LiveKit hiện có.

## 2. Giao diện và hành trình sử dụng

### Dashboard tổng đài viên

Đăng nhập Google; chỉ email khai báo trong cấu hình VPS được truy cập. Phiên đăng nhập dài 12 giờ, dùng cookie bảo mật và bảo vệ CSRF cho thao tác ghi dữ liệu.

Trang chính có các tab:

- **Chờ:** yêu cầu chuyển máy còn trong thời gian chờ.
- **Đang diễn ra:** cuộc gọi bot và cuộc gọi tổng đài viên đang xử lý.
- **Gọi lại:** yêu cầu chưa được xử lý, có trạng thái khách online/offline.
- **Lịch sử:** cuộc gọi đã kết thúc và yêu cầu đã đóng/hết hạn.

Dashboard tự chuyển sang Sẵn sàng khi đăng nhập và kết nối; đang xử lý cuộc gọi thì chuyển Bận. Có thao tác Tạm nghỉ. Yêu cầu mới có chuông và dấu hiệu trực quan, cho phép tắt chuông; không xin quyền thông báo hệ điều hành.

Bấm một cuộc gọi mở trang chi tiết:

- Trên cùng: trạng thái, thời lượng và điều khiển cuộc gọi.
- Transcript và form booking cạnh nhau khi màn hình đủ rộng; màn hình điện thoại bố trí theo chiều dọc.
- Transcript phân biệt **Khách hàng / Bot / Tổng đài viên**, có thời gian và trạng thái tạm/cuối cùng.
- Trước tiếp quản chỉ xem transcript, không được nghe thụ động.
- Trong cuộc gọi có bật/tắt microphone và kết thúc.
- Kết thúc yêu cầu chọn **Đã đặt xe / Không đặt xe / Cần gọi lại**; không tự tạo booking khi ngắt máy.

UI bằng tiếng Việt, hiển thị giờ Việt Nam. Lịch sử mặc định 20 dòng/trang; tìm theo điện thoại, mã cuộc gọi hoặc mã booking, lọc ngày và trạng thái.

CSV xuất theo bộ lọc hiện tại, gồm dữ liệu cuộc gọi và booking; không chứa transcript.

### Chuyển từ bot sang tổng đài viên

1. Khách chủ động yêu cầu, hoặc đồng ý với đề nghị chuyển máy của bot.
2. Hệ thống đưa yêu cầu vào hàng đợi; bot thông báo chuyển máy rồi ngừng xử lý booking.
3. Khách nghe nhạc chờ từ file bạn cung cấp. Transcript vẫn được lưu.
4. Tổng đài viên bấm **Nhận cuộc gọi**; hệ thống giữ quyền nhận độc quyền.
5. Kiểm tra quyền microphone và kết nối tổng đài viên vào phòng khách.
6. Chỉ cho tổng đài viên nói khi worker xác nhận đã dừng bot và chuyển quyền thành công.

Sau tiếp quản, bot không chạy NLU/graph booking, không trả lời và không phát TTS. Dịch vụ STT tiếp tục xử lý âm thanh khách và tổng đài viên theo từng audio track.

Nếu bot đã đặt xe thành công trước khi chuyển máy, giữ hành vi kết thúc hiện tại; không thêm bước hỗ trợ tiếp sau booking.

### Chờ và gọi lại

- Khách chờ tối đa **120 giây**.
- Hết hạn: ngắt thoại, tắt microphone, giữ trang ở trạng thái chờ gọi lại.
- Yêu cầu gọi lại tồn tại tối đa **24 giờ**; quá hạn chuyển sang lịch sử.
- Cùng trình duyệt khôi phục yêu cầu bằng mã truy cập ngẫu nhiên; số điện thoại không dùng làm bằng chứng quyền truy cập.
- Khách được hủy yêu cầu sau hộp xác nhận; không tự hủy booking đã xác nhận.
- Tổng đài viên chỉ gọi lại khi trang khách online.
- Lời mời hiện nút **Nhận / Từ chối** và hết hạn sau **30 giây**.
- Không nhận hoặc từ chối: giữ yêu cầu để thử lại hoặc đóng thủ công.
- Mỗi lần gọi lại dùng phòng LiveKit mới, nhưng liên kết cùng hồ sơ, transcript và bản nháp booking.
- Không có Web Push khi khách đóng trang.

## 3. Backend, dữ liệu và kiểm soát cuộc gọi

### Vòng đời cuộc gọi và quyền tiếp quản

Tách ba trạng thái độc lập: vòng đời cuộc gọi, trạng thái yêu cầu chuyển/gọi lại và trạng thái booking. Không dùng trạng thái terminal của booking để quyết định cuộc gọi chuyển máy còn được nhận âm thanh hay không.

SQLite là nơi quyết định quyền nhận cuộc gọi và thiết bị đang giữ quyền nghe/nói. Cùng tài khoản có thể mở nhiều nơi để xem, nhưng chỉ một nơi điều khiển cuộc gọi; chuyển quyền cần xác nhận.

Khi chuyển quyền:

- Hủy tác vụ bot đang chuẩn bị hoặc phát.
- Vô hiệu hóa lượt cũ bằng guard/version hiện có.
- Chặn kết quả executor muộn sửa state hoặc commit booking.
- Worker xác nhận đổi chế độ trước khi mở microphone tổng đài viên.
- Nhận thất bại phải trả quyền giữ chỗ; khách còn trong hạn chờ được tiếp tục chờ.

Nếu tổng đài viên mất kết nối, giữ khách trong phòng và phát nhạc chờ tối đa **60 giây**. Nối lại được thì tiếp tục; hết hạn thì ngắt thoại và đưa vào gọi lại. Không tự bật lại bot.

Nếu khách ngắt máy, cập nhật trạng thái ngay và giữ dữ liệu đã lưu. Nếu STT lỗi, vẫn giữ cuộc gọi/form, cảnh báo phần transcript thiếu và thử khôi phục có giới hạn.

### Lưu trữ

Bổ sung migration có phiên bản, giữ nguyên dữ liệu hiện có và các lệnh chạy cũ. Dữ liệu mới cần lưu:

- Liên kết hồ sơ cuộc gọi với session bot và từng phòng/lần gọi lại.
- Yêu cầu chuyển máy, lý do, hạn chờ và hạn gọi lại.
- Quyền xử lý, người xử lý và thiết bị giữ quyền.
- Transcript từng người nói, thứ tự, thời gian và khoảng thiếu transcript.
- Snapshot booking từ bot, bản nháp thủ công và revision.
- Lịch sử sửa/hủy đơn: trước/sau, lý do, email và thời gian.
- Sự kiện/lệnh chờ gửi để phát lại khi process gián đoạn.

Không tự xóa lịch sử, không lưu audio. Lịch sử dashboard đọc từ DB, không dựa vào `runtime.sessions` trong RAM.

Redis truyền sự kiện/lệnh; dữ liệu đã commit trong SQLite là nguồn chính. Lưu sự kiện cần phát cùng giao dịch dữ liệu, dùng ID chống trùng và xác nhận xử lý. SSE hỗ trợ nối lại và nhận bù; tải lại trang không mất lịch sử đã lưu.

### API bổ sung

Giữ các API khách hiện tại; bổ sung các nhóm API:

| Nhóm | Chức năng |
|---|---|
| Đăng nhập | Google OAuth, phiên hiện tại, đăng xuất |
| Dashboard | Danh sách, chi tiết, tìm/lọc, CSV, sự kiện SSE |
| Cuộc gọi | Nhận chuyển máy, cấp token đúng phòng, kết thúc, chuyển quyền thiết bị |
| Gọi lại | Tạo lời mời, nhận/từ chối, hết hạn, đóng yêu cầu |
| Booking | Lưu nháp, xác minh địa chỉ, xác nhận, sửa, hủy |
| Trang khách | Khôi phục yêu cầu, báo online, nhận lời mời và hủy chờ |

Mọi API tổng đài viên kiểm tra phiên và email cho phép. Token LiveKit giới hạn đúng người, phòng và quyền; domain riêng không thay thế kiểm tra quyền.

### Booking thủ công

Điền sẵn dữ liệu bot đã thu thập, đánh dấu thông tin chưa xác nhận. Sau tiếp quản, transcript không tự sửa form.

Form gồm tên, điện thoại, điểm đón/đến, chi tiết địa chỉ, loại xe, giờ đón, số khách, điểm dừng và ghi chú. Dùng loại xe và quy tắc nghiệp vụ hiện tại.

- Gõ địa chỉ để tìm catalog/Vietmap, chọn kết quả và xác minh phạm vi.
- Chi tiết số nhà/ngõ và ghi chú có ô riêng.
- Tự lưu sau khi ngừng nhập **một giây**, hiển thị trạng thái lưu và lỗi.
- Dùng revision để tránh ghi đè từ tab cũ.
- Xác nhận booking chỉ báo thành công sau DB commit.
- Sửa booking phải kiểm tra lại và xác nhận lại.
- Sửa/hủy bắt buộc lý do, lưu lịch sử; không xóa đơn khỏi lịch sử.
- Giữ khả năng thử lại khi commit lỗi.

## 4. Triển khai và thứ tự thực hiện

Thực hiện theo các đợt có kiểm thử liên quan:

1. **Dữ liệu và vòng đời:** migration, hồ sơ cuộc gọi, bản nháp, quyền xử lý, hàng đợi và sự kiện chờ gửi.
2. **Đăng nhập và API:** Google, phân quyền, danh sách/chi tiết, booking thủ công, CSV.
3. **Worker và realtime:** Redis, SSE, đổi chế độ bot/tổng đài viên, STT hai người và guards.
4. **Dashboard và trang khách:** giao diện, điều khiển LiveKit, nhạc chờ, khôi phục yêu cầu và lời mời gọi lại.
5. **Deployment và nghiệm thu:** Compose, Caddy, cấu hình, kiểm thử đầy đủ và thử live.

Giữ một Uvicorn worker với kiến trúc phiên Web hiện tại. Web và voice dùng chung volume dữ liệu và admission SQLite; tổng đài viên tham gia cuộc gọi hiện có không bị tính thành một cuộc gọi khách mới.

Caddy đưa domain khách và dashboard tới cùng backend, API dashboard được truy cập cùng origin. Redis chỉ dùng trong mạng nội bộ Compose. Secret cung cấp ngoài image.

Cần bạn cung cấp trước nghiệm thu live:

- Domain khách và dashboard, quyền cấu hình DNS.
- Email Google được phép và OAuth client/secret.
- VPS thử nghiệm và cấu hình LiveKit hiện có.
- File nhạc chờ được phép sử dụng.

Trước migration phải sao lưu DB. Hoàn tác bằng image/cấu hình trước đó và bản sao lưu tương thích; không xóa dữ liệu mới phát sinh để lùi phiên bản.

Cập nhật tài liệu kiến trúc/vận hành, lưu báo cáo mới theo mẫu `docs/changes/`, kiểm tra diff và liên kết trước bàn giao. Không commit/push hoặc deploy production khi chưa được yêu cầu.

## 5. Kiểm thử và tiêu chí nghiệm thu

Kiểm thử offline dùng Python `.venv`, provider mock, DB riêng và file tạm trong `.tmp/`; chạy test liên quan từng đợt và toàn suite sau thay đổi nhiều module.

Các tình huống bắt buộc:

- Chỉ email được phép đăng nhập; hết phiên 12 giờ không ngắt âm thanh đang có nhưng yêu cầu đăng nhập lại trước thao tác mới.
- Nhận chuyển máy thành công, bị từ chối microphone hoặc lỗi kết nối; không mất khách hay kẹt quyền.
- Lượt bot cũ không phát/commit sau tiếp quản; STT tiếp tục dù phiên bot đã kết thúc nghiệp vụ.
- Hai tab nhận đồng thời, chuyển thiết bị và lệnh gửi lại không gây nhận trùng.
- Hết chờ 120 giây, lời mời hết 30 giây, yêu cầu hết 24 giờ, khách hủy chờ.
- Gọi lại tạo phòng mới, giữ cùng hồ sơ; khách đóng/mở lại trang đúng trình duyệt.
- Transcript hai người, nói chồng, bot bị ngắt lời, STT lỗi và SSE nối lại.
- Tự lưu nháp, xung đột revision, xác minh địa chỉ, sửa/hủy có lý do, commit lỗi và thử lại.
- Mất kết nối tổng đài viên, nối lại trong 60 giây và chuyển gọi lại khi hết hạn.
- CSV đúng bộ lọc, không chứa transcript; tải lại/restart giữ lịch sử đã commit.
- Các API, admission và luồng bot hiện có không bị hồi quy.

Sau offline, nghiệm thu live trên VPS thử nghiệm bằng hai thiết bị, có máy tính và điện thoại. Xác minh Google, HTTPS, quyền microphone, âm thanh hai chiều, nhạc chờ, chuyển máy, gọi lại, STT và mất kết nối.

Chỉ coi hoàn thành khi tổng đài viên thực sự nói được với khách, bot dừng xử lý booking sau tiếp quản, form thủ công lưu đúng, gọi lại hoạt động và lịch sử xem lại được sau restart. Báo cáo phải ghi rõ số test, lỗi, phần chưa chạy và lý do; không suy ra kết quả live từ test mock.
