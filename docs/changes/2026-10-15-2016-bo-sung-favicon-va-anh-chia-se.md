# Bổ sung favicon và ảnh chia sẻ ParrotGo

Thời điểm: 2026-10-15 20:16, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Khắc phục tab trình duyệt thiếu logo và chuẩn bị ảnh, tiêu đề, giới thiệu khi chia sẻ link qua Zalo.

## Hành vi trước và sau

Trước: HTML không khai báo favicon; landing dùng ảnh Open Graph SVG, trang gọi thiếu metadata chia sẻ. Sau: landing/call/dashboard khai báo favicon SVG, ICO và Apple PNG; landing/call trả metadata trong HTML ban đầu, trỏ ảnh PNG 1200×630 qua HTTPS đúng domain. Bổ sung site name, loại/kích thước/alt ảnh và Twitter card. Giữ SVG minh họa trên landing.

## File/module đã thay đổi

- `src/web/static/landing.html`, `index.html`, `dashboard.html`: khai báo nhận diện tab và metadata.
- `src/web/static/images/favicon.ico`, `apple-touch-icon.png`, `parrotgo-social-v1.png`: asset nhận diện từ biểu tượng xe xanh hiện có; ảnh chia sẻ có chữ tiếng Việt.
- `tests/test_public_ui.py`: đọc metadata và xác minh HTTP công khai, MIME PNG, kích thước, URL domain, favicon và tiếng Việt.
- `docs/REPO_GUIDE.md`: vị trí metadata/asset và hướng dẫn kiểm tra.

## Quyết định kỹ thuật và lý do

Dùng PNG cho ảnh chia sẻ thay SVG để cải thiện tương thích crawler; URL ảnh có phiên bản. Dùng logo hiện có, không tạo nhận diện mới. Metadata tĩnh có sẵn trước JavaScript, không cần tạo session hay đăng nhập. Asset sinh bằng Pillow trong môi trường phát triển; runtime không cần dependency mới.

## Kiểm thử

Đặt trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/share-branding/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/share-branding/admission.sqlite3`.

Lệnh `.venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/share-branding/pytest --junitxml=reports/share-branding-20261015.xml`: 3 đạt, 0 lỗi. Đã xem ảnh PNG để kiểm tra bố cục, chữ và logo. Kiểm tra diff và validator báo cáo trước bàn giao. Không chạy toàn suite vì chỉ đổi HTML/asset và test liên quan, không refactor logic.

Chưa xác minh website live: công cụ web không truy cập được URL. Chưa kiểm tra Zalo thực tế hoặc favicon trong trình duyệt sau phát hành. Một lần chèn metadata qua PowerShell làm mất dấu; đã sửa bằng apply_patch và bổ sung assertion tiếng Việt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API nghiệp vụ, DB/schema/seed, provider, Caddy, cấu hình hoặc lệnh chạy. Không commit/push/deploy. Giữ nguyên thư mục chưa theo dõi `outputs/review-cache-template-20261012/` có sẵn.

## Hạn chế còn lại và cách hoàn tác

Cần phát hành HTML cùng ba asset, rồi thử link thực trong Zalo; cache hoặc khả năng truy cập crawler có thể ảnh hưởng preview, chưa đủ bằng chứng để kết luận nguyên nhân live duy nhất. Browser có thể giữ favicon cũ. Hoàn tác riêng diff HTML/test/tài liệu và ba ảnh mới của tác vụ; không cần migration. Giữ báo cáo lịch sử.
