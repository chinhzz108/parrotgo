# ParrotGo — Tổng quan sản phẩm và tính năng

## 1. Mục đích

ParrotGo là MVP trợ lý đặt xe bằng hội thoại tiếng Việt. Người dùng có thể nhập văn bản hoặc dùng cuộc gọi thoại để cung cấp thông tin chuyến đi, nhận tư vấn, xác nhận địa chỉ và lưu booking. CLI, Web chat và LiveKit voice dùng chung một lõi hội thoại.

## 2. Phạm vi nghiệp vụ hiện tại

- Khu vực: Hà Nội, Bắc Ninh, Phú Thọ, Ninh Bình, Hưng Yên, Hải Phòng và Quảng Ninh.
- Phương tiện được đặt mới: ô tô 4 chỗ và ô tô 7 chỗ.
- Thông tin booking: điểm đón, điểm đến, điểm dừng, thời gian đón, loại xe, số hành khách và ghi chú.
- Địa chỉ: chuẩn hóa, tra catalog/POI, tra Vietmap khi bật live, giữ ứng viên và yêu cầu xác nhận khi cần.
- Hỏi đáp: trạng thái phiên, tư vấn loại xe và FAQ qua RAG khi được bật.
- Kết quả booking: chỉ thông báo thành công sau khi SQLite commit thành công.

## 3. Các bề mặt sử dụng

| Bề mặt | Chức năng | Trạng thái |
|---|---|---|
| CLI | Hội thoại văn bản, nghiệm thu và replay | Có |
| Web customer | Landing, chat/text booking, TTS và LiveKit token | Có |
| Voice worker | STT/TTS Azure Speech qua LiveKit | Có, cần cấu hình provider |
| Dashboard operator | Phiên, booking, transcript, claim/handoff và realtime | Tùy cấu hình `DASHBOARD_ENABLED` |
| `/testing` | Ghi ca kiểm thử, catalog và bằng chứng | Có ở local; ẩn trong production |

## 4. Luồng người dùng

1. Bắt đầu phiên và nhận lời chào.
2. Cung cấp lần lượt hoặc đồng thời thông tin chuyến đi.
3. Hệ thống nhận diện intent/slot, giải địa chỉ và hỏi lại phần thiếu hoặc mơ hồ.
4. Người dùng xác nhận địa chỉ, loại xe và toàn bộ booking.
5. Hệ thống ghi booking trong giao dịch SQLite và trả mã booking.
6. Người dùng có thể hỏi FAQ, đổi thông tin, hủy hoặc yêu cầu operator theo trạng thái phiên.

## 5. Tính năng hội thoại

- Fast path cho câu ngắn, xác nhận, phủ định, sửa thông tin và câu hỏi.
- Xử lý nhiều slot trong một lượt nhưng reducer vẫn quyết định thứ tự và readiness.
- Một lượt chỉ trình bày tối đa một câu hỏi cần quyết định; đề xuất chưa được mời chọn được hoãn.
- Giữ raw input, nguồn text/voice, provenance địa chỉ và revision booking.
- Không để lượt đã hủy hoặc executor cũ ghi đè state.
- Tốc độ nói mặc định 1.0 và hỗ trợ 0.85 khi người dùng yêu cầu.

## 6. Tính năng thoại

- Azure STT tiếng Việt `vi-VN`, Azure TTS giọng `vi-VN-HoaiMyNeural` và LiveKit WebRTC.
- Phân biệt interim/final STT; final mới đi vào xử lý booking.
- Phản ứng với lệnh dừng rõ, duck, pause, resume và recovery.
- Guard theo turn/version/delivery để tránh commit nhầm khi bị ngắt.
- Có cache TTS cho lời thoại tĩnh và ticket TTS dùng một lần.

## 7. Tính năng địa chỉ và tư vấn

- Catalog POI nội bộ, alias STT có provenance và tối đa hai ứng viên lời thoại.
- Vietmap mock/live, cache TTL, singleflight và executor ba worker.
- Địa chỉ mơ hồ, ngoài vùng hoặc lỗi provider được trả về rõ ràng.
- Tư vấn vui chơi theo hoạt động/khu vực khi `OUTING_ENABLED=true`; mặc định hiện tắt để chờ nghiệm thu live.

## 8. Tài khoản và operator

- Customer auth Google và operator auth được bật trong deployment production.
- Booking dashboard tách khóa account nội bộ khỏi số điện thoại liên hệ.
- Admission SQLite dùng chung cho Web và voice; có reservation, heartbeat, expiry và release.
- Dashboard có transcript, trạng thái STT, booking, claim/handoff, callback và command/outbox khi module được bật.

## 9. Ranh giới cần nói rõ

- `dispatch_status` mặc định là `not_integrated`; hệ thống chưa chứng minh điều phối tài xế production.
- Web session nằm trong RAM và không tự khôi phục sau restart; phù hợp một Uvicorn worker nếu không có session store ngoài.
- Chế độ mock không chứng minh chất lượng LLM, STT, TTS, Vietmap hoặc LiveKit thật.
- `/gioi-thieu` là landing tĩnh, không tạo phiên và không khởi tạo voice.
