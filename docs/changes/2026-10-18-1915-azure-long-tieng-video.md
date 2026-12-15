# Tạo lồng tiếng Azure cho video 88 giây

Thời điểm: 18/10/2026 19:15, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Kết nối Azure Speech bằng cấu hình có sẵn để tạo file âm thanh lồng tiếng theo kịch bản 13 cảnh người dùng cung cấp.

## Hành vi trước và sau

Trước tác vụ có video 88 giây không tiếng và kịch bản. Sau tác vụ có WAV, MP3, 13 WAV riêng và video ghép tiếng, giữ nguyên video nguồn.

## File/module đã thay đổi

- `outputs/parrotgo-voiceover/`: artifact âm thanh và video bàn giao.
- [Bằng chứng thời gian](../../reports/parrotgo-voiceover/timing.json): độ dài từng đoạn và hệ số tốc độ.
- `.tmp/azure-voiceover/create.py`: công cụ tạm tổng hợp và ghép âm thanh; không chứa khóa.
- Báo cáo mới này ghi nhận tác vụ.

## Quyết định kỹ thuật và lý do

Dùng REST Azure Speech, giọng `vi-VN-HoaiMyNeural`, PCM mono 48 kHz 16 bit. Gửi riêng 13 lời đọc, không gửi ghi chú hình ảnh. SSML dùng tốc độ -3%, alias phát âm thương hiệu và AI. Cắt im lặng đầu/cuối, đặt đầu mỗi đoạn sau mốc cảnh 150 ms, giữ khoảng nghỉ. Đoạn 7 tăng tốc khoảng 13,8%, đoạn 8 khoảng 7,1% bằng atempo để tránh tràn cảnh. Các đoạn khác giữ tốc độ tổng hợp. Không cắt lời. Xuất MP3 192 kbps và ghép AAC vào video bằng copy luồng hình ảnh. Tham chiếu [REST Azure Speech](https://learn.microsoft.com/en-us/azure/ai-services/speech-service/rest-text-to-speech).

## Kiểm thử

- `.venv/Scripts/python.exe .tmp/azure-voiceover/create.py`: hoàn tất 13/13 đoạn qua Azure; kiểm tra định dạng PCM, số đoạn và không vượt mốc kết thúc bằng assertion đều đạt. Lần đầu sandbox chặn socket; chạy lại với quyền mạng được duyệt thành công.
- `ffprobe -v error -show_entries format=duration:stream=codec_type,codec_name,sample_rate,width,height -of json outputs/parrotgo-voiceover/parrotgo-video-co-long-tieng.mp4`: đạt; H.264 1920 × 1080, AAC 48 kHz, 88,000 giây.
- `ffmpeg -v error -i outputs/parrotgo-voiceover/parrotgo-long-tieng-88s.wav -f null -`: giải mã thành công, không lỗi.
- `git diff --check`: đạt. Không chạy suite ứng dụng vì chỉ tạo artifact, không sửa runtime.
- Chưa nghe duyệt bằng tai; kiểm tra thời gian và giải mã không thay thế đánh giá chất giọng/phát âm.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, schema, seed, cấu hình provider hoặc code ứng dụng. Chỉ đọc khóa từ môi trường/.env và gửi tới endpoint Azure Speech chính thức. Không in hoặc ghi khóa vào artifact. Giữ nguyên các file chưa theo dõi có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Giọng tổng hợp cần người dùng nghe duyệt cách đọc thương hiệu và nhịp hai đoạn tăng tốc. Không bổ sung nhạc nền. Có thể xóa riêng thư mục artifact `outputs/parrotgo-voiceover`, bằng chứng `reports/parrotgo-voiceover`, thư mục tạm `.tmp/azure-voiceover` và báo cáo này để hoàn tác; video gốc không bị thay đổi.
