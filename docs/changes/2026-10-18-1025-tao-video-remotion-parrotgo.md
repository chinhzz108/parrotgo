# Tạo dự án video giới thiệu ParrotGo bằng Remotion

Thời điểm bắt đầu: 18/10/2026 10:25, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Tạo thư mục riêng, cài thư viện và dựng video theo kịch bản Full HD 60 fps; chỉ đưa mã nguồn vào Git, giữ video xuất ra và media cục bộ ngoài GitHub. Người dùng cho phép dùng Edge TTS để tạo giọng đọc sau khi nhận thông báo về việc gửi lời dẫn ra dịch vụ bên ngoài.

## Hành vi trước và sau

Trước tác vụ chỉ có kịch bản Markdown. Sau thay đổi mã nguồn, có dự án Remotion độc lập gồm chín cảnh, timeline 27.000 frame tương ứng 450 giây, 17 đoạn giọng đọc tổng hợp và phụ đề có timestamp. Bốn đoạn hội thoại minh họa tổng 70 giây có nhãn rõ, có cơ chế thay bằng bản quay thực tế. Có nền âm thanh nhẹ tổng hợp tại máy, bản xem hình nhanh 54 giây và pipeline render từng cảnh để tiếp tục sau gián đoạn. Bản đầy đủ đang được xuất trong giai đoạn ghi nhận kiểm tra này; chưa nghiệm thu MP4 đầy đủ tại thời điểm viết mục này.

## File/module đã thay đổi

- [Dự án và hướng dẫn](../../video/parrotgo-intro/README.md): cài đặt, Studio, render, tạo âm thanh, thay demo và quy tắc Git.
- [Kịch bản đi kèm nguồn](../../video/parrotgo-intro/storyboard.md): bản sao kịch bản đã thống nhất để dự án có dữ liệu dựng riêng.
- `video/parrotgo-intro/src/`: Composition Full HD 60 fps, chín cảnh, chuyển động theo frame, phụ đề, hình hội thoại minh họa và metadata nội dung/audio.
- `video/parrotgo-intro/scripts/`: chuẩn bị nội dung/font/audio/nền âm thanh, gắn demo, render, lấy ảnh, kiểm tra và dựng bản xem nhanh.
- `video/parrotgo-intro/package.json`, `package-lock.json`, `tsconfig.json`, `requirements-audio.txt`: phiên bản thư viện và cấu hình độc lập.
- `video/parrotgo-intro/public/logo.svg`: logo SVG có sẵn của repo; không tạo hệ thống nhận diện mới.
- `video/parrotgo-intro/.gitignore`: loại render, media, font cục bộ, cache và dependency khỏi Git.
- `.dockerignore`: loại `video/` khỏi Docker build context ứng dụng.
- [Bản đồ repo](../REPO_GUIDE.md): thêm điểm vào dự án video.
- `reports/parrotgo-video/`: bằng chứng JSON của kiểm tra và thời lượng audio. Video, ảnh kiểm tra và các chunk nằm trong `renders/` bị Git bỏ qua.

## Quyết định kỹ thuật và lý do

Pin Remotion CLI/renderer/bundler cùng phiên bản 4.0.536, React 19.2.0, TypeScript 5.9.3. Tách dự án khỏi runtime Python và không sửa code xử lý booking. Đồ họa React/SVG/CSS dùng nhận diện xanh/mint, chữ lớn, icon và điểm nhấn theo từng nội dung. Hội thoại giả định không được trình bày như bản ghi ứng dụng thật; mã PG-DEMO có nhãn minh họa.

Giọng Hoài My dùng cho lời dẫn/bot, Nam Minh cho khách hư cấu. Script chỉ gửi lời dẫn và hội thoại hư cấu, không đọc key hoặc dữ liệu khách hàng. Điều chỉnh audio để không vượt thời lượng beat, phụ đề dựa trên WordBoundary. Nền âm thanh là sóng tổng hợp cục bộ; không tải bản nhạc ngoài. Font Windows được sao chép cục bộ và bỏ qua bởi Git.

Render video từng cảnh, tách mã hóa khỏi chụp frame và giới hạn cache nhằm giảm RAM. Giữ chunk hoàn tất theo dấu vân tay nguồn để có thể tiếp tục. Ghép video im tiếng trước rồi trộn âm thanh một lần để tránh khoảng đệm AAC giữa cảnh. Các file tạm Remotion được đặt trong `.tmp/parrotgo-video/`.

## Kiểm thử

- `npm install --cache E:/ParrotGo/.tmp/npm-cache --fetch-retries=1 --fetch-timeout=30000 --no-fund --no-audit`: cài 256 package thành công; tạo lockfile.
- `.venv/Scripts/python.exe -m pip install --target .tmp/video-python edge-tts --disable-pip-version-check`: cài công cụ audio trong thư mục tạm, không thay dependency ứng dụng.
- `node scripts/prepare-content.mjs`: đủ chín cảnh, 27.000 frame từ kịch bản.
- `.venv/Scripts/python.exe video/parrotgo-intro/scripts/prepare-audio.py`: tạo đủ 17 track; thời lượng và hệ số tốc độ tại `reports/parrotgo-video/audio-timing.json`.
- `.venv/Scripts/python.exe video/parrotgo-intro/scripts/prepare-soundtrack.py`: tạo loop nền 32 giây cục bộ.
- Đo `volumedetect` bằng FFmpeg trên 18 file nguồn: đỉnh lớn nhất của lời nói là -2,0 dB; bằng chứng `reports/parrotgo-video/audio-levels.json`. Đây là số đo tín hiệu, không thay thế việc nghe duyệt phát âm.
- `npm run check`: TypeScript đạt và 6 kiểm tra đạt, 0 lỗi: timeline cảnh/beat, bốn demo tổng 70 giây, asset/audio/phụ đề trong timeline, ignore media/dependency, nguồn/lockfile không bị ignore, không có video binary đã được theo dõi. Bằng chứng `reports/parrotgo-video/checks.json`.
- `npm run stills`: render đủ chín ảnh; rà trực quan và sửa nhãn minh họa bị co cùng ký tự xuống dòng JSX hiển thị sai.
- `npm run render:preview`: xuất bản xem nhanh đầu 54 giây; ffprobe xác nhận H.264, 1920×1080, 60/1 fps, 3.240 frame. Bản này dùng để kiểm tra hình, không có tiếng.
- `npm run render`: đang thực hiện pipeline từng cảnh; kết quả đầy đủ chưa được nghiệm thu ở thời điểm ghi nhận hiện tại.
- Không chạy suite backend hoặc provider live của ứng dụng vì không thay module ứng dụng, API, database hoặc cấu hình provider.

Các vướng mắc đã gặp: npm trong sandbox không truy cập được mạng; cài lại qua quyền mạng được duyệt. Tạo giọng trực tuyến lần đầu bị auto-review chặn do xuất nội dung; chỉ thực hiện lại sau khi người dùng cho phép rõ ràng. Windows sandbox gặp lỗi đăng nhập 1909; tiếp tục lệnh cục bộ qua cơ chế nâng quyền được duyệt. Edge render dài gặp Target closed khi còn render preview song song; chuyển pipeline từng cảnh, giới hạn cache, tách bước mã hóa và dùng Chrome Headless Shell. Không xóa bằng chứng cũ để xử lý lỗi.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, ASGI, core hội thoại, schema SQLite, seed, provider hoặc lệnh chạy backend. Docker image ứng dụng bỏ qua dự án video. Chỉ mã nguồn, SVG, metadata nội dung, cấu hình và lockfile thuộc phạm vi Git; video/audio/bản quay/dependency/font và ảnh render ở đường dẫn ignore. Không tự commit, push hoặc upload GitHub. Bảo toàn các thay đổi và file chưa theo dõi có sẵn của người dùng, gồm landing, tài liệu slide và các file đã bị xóa trước tác vụ.

## Hạn chế còn lại và cách hoàn tác

Chưa có bản quay demo thật; bốn đoạn là minh họa có giọng tổng hợp, waveform trang trí và mã PG-DEMO. Chưa nghiệm thu phát âm thủ công toàn bộ audio hoặc hiệu quả vận hành thực tế. Bản xem nhanh chỉ kiểm tra hình. Thời lượng cần điều chỉnh nếu thay giọng thu thật hoặc bản quay. Máy khác cần tự tạo media và chuẩn bị font theo README; các file này không đi cùng Git.

Hoàn tác riêng tác vụ: xóa thư mục mới `video/parrotgo-intro/`, bằng chứng mới `reports/parrotgo-video/` và báo cáo này; bỏ dòng video mới trong REPO_GUIDE cùng quy tắc video trong .dockerignore. Không khôi phục hoặc xóa các thay đổi có sẵn của người dùng. Không có migration hoặc rollback runtime.
