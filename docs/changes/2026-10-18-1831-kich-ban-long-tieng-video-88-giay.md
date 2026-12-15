# Kịch bản lồng tiếng video ParrotGo 88 giây

Thời điểm: 18/10/2026 18:31, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Xem parrotgo_video.mp4 và soạn lời thuyết trình dễ nghe, dễ hiểu, logic để người dùng tự lồng tiếng.

## Hành vi trước và sau

Trước tác vụ có video cục bộ chưa có track âm thanh. Sau tác vụ có kịch bản 13 khoảng thời gian, bám thứ tự cảnh và hướng dẫn thu giọng. Không chỉnh sửa video gốc.

## File/module đã thay đổi

- [Kịch bản lồng tiếng](../../outputs/parrotgo-video-loi-thuyet-trinh.md): lời đọc, thời gian, hình ảnh đối chiếu và gợi ý thu âm.
- Báo cáo mới này ghi phạm vi và việc xác minh.

## Quyết định kỹ thuật và lý do

Dùng ffprobe xác định thời lượng và luồng media; FFmpeg trích bảng khung hình cách 4 giây rồi 2 giây trong .tmp/video-review để rà diễn biến. Viết câu ngắn theo thứ tự bài toán, giới thiệu, tiếp nhận, hiểu thông tin, đổi ý, làm rõ địa chỉ và xác nhận. Không mô tả ghi nhận yêu cầu thành việc đã điều phối tài xế.

## Kiểm thử

- `ffprobe -v error -show_entries format=duration:stream=codec_type,width,height -of json parrotgo_video.mp4`: thành công; 88 giây, 1920 × 1080, chỉ có luồng video.
- FFmpeg tạo hai contact sheet với bộ lọc fps=1/4 và fps=1/2: thành công; đã xem cả hai để đối chiếu cảnh.
- Rà 13 khoảng lời đọc: liên tục từ 00:00 đến 01:28, không chồng khoảng.
- Không chạy test ứng dụng vì chỉ thêm nội dung bàn giao; không sửa code runtime. Chưa thu giọng, chưa kiểm tra độ khớp của audio thực tế.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi code, API, schema, seed, cấu hình provider hoặc lệnh chạy. Bảo toàn video và các file chưa theo dõi có sẵn. Không đưa thông tin liên hệ khách hàng vào kịch bản.

## Hạn chế còn lại và cách hoàn tác

Mốc đọc dựa trên rà khung hình mỗi 2 giây; cần dịch nhẹ khoảng nghỉ theo tốc độ giọng thu thật. Không tạo hay ghép audio. Hoàn tác bằng cách xóa kịch bản và báo cáo mới của tác vụ; giữ nguyên video gốc và file có sẵn.
