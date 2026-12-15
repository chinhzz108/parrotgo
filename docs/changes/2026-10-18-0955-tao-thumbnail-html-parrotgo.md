# Tạo thumbnail HTML cho ParrotGo

Thời điểm: 18/10/2026 09:55, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Tạo thumbnail bằng HTML cho dự án repo, màu sắc dựa trên web landing page. Bàn giao artifact độc lập, có thể mở offline và chỉnh nội dung trực tiếp.

## Hành vi trước và sau

Trước tác vụ chưa có bộ thumbnail HTML trong `outputs/parrotgo-thumbnail/`. Sau tác vụ có khung 16:9, kích thước gốc 1600 × 900 px, tiêu đề “Đi đâu, cứ nói.”, mô tả trợ lý đặt xe bằng giọng nói tiếng Việt và hội thoại minh họa chuyển thành thông tin hành trình. Bản PNG đi kèm được chụp từ HTML bằng trình duyệt, có liên kết tải trong trang xem trước.

Trang thu nhỏ toàn bộ bố cục theo viewport, có chế độ xem kích thước gốc qua `?full=1`. Thông tin chuyến giữ trạng thái “Chờ xác nhận”, ghi rõ minh họa/bản trải nghiệm.

## File/module đã thay đổi

- [outputs/parrotgo-thumbnail/index.html](../../outputs/parrotgo-thumbnail/index.html): HTML tự chứa CSS, SVG và đoạn JavaScript nhỏ phục vụ xem kích thước gốc/fallback scale.
- [outputs/parrotgo-thumbnail/parrotgo-thumbnail.png](../../outputs/parrotgo-thumbnail/parrotgo-thumbnail.png): ảnh xuất 1600 × 900 px.
- [outputs/parrotgo-thumbnail/README.md](../../outputs/parrotgo-thumbnail/README.md): hướng dẫn mở, sửa nội dung và cập nhật PNG.
- [reports/parrotgo-thumbnail/checks.json](../../reports/parrotgo-thumbnail/checks.json): kết quả kiểm tra trình duyệt; cùng thư mục có ảnh desktop 1280 px và mobile 390 px.
- Báo cáo mới này ghi nhận kết quả tác vụ.

## Quyết định kỹ thuật và lý do

Lấy màu từ `src/web/static/css/landing.css`: xanh `#16834b`, chữ `#203b30`, mint `#edf6ef`, chữ phụ `#56675f`; nhúng nguyên hình logo SVG đang dùng trong landing. Dùng HTML/CSS/SVG và font hệ thống để artifact mở offline, không cần backend, font mạng hoặc thư viện. Giữ thumbnail là một bố cục cố định rồi scale theo chiều rộng, bảo toàn tỷ lệ khi chụp hoặc chia sẻ. PNG là bản xuất tĩnh và không tự cập nhật khi sửa HTML.

## Kiểm thử

- `node .tmp/parrotgo-thumbnail/check.cjs`: **9 kiểm tra đạt, 0 lỗi** trên Edge headless. Đã kiểm tra khung 1600 × 900; chữ nằm trong khung, không tràn; biểu tượng micro không che thông tin chuyến; viewport 1280/390/320 px không tràn ngang; nội dung hiển thị khi tắt JavaScript; không request tài nguyên mạng và không lỗi JavaScript trình duyệt.
- Đã xuất PNG từ phần tử `.thumbnail` và mở ảnh rà trực quan; điều chỉnh vị trí biểu tượng micro để không che nhãn loại xe, rồi chạy lại kiểm tra và xuất lại ảnh cuối.
- `.venv/Scripts/python.exe .tmp/parrotgo-thumbnail/verify.py`: đạt; `validate_report` hợp lệ, 10 liên kết file trong README/báo cáo tồn tại, liên kết tải PNG đúng, PNG 1600 × 900 và không có khoảng trắng cuối dòng ở các file văn bản mới.
- `git diff --check`: không có lỗi khoảng trắng; Git chỉ cảnh báo quy ước LF/CRLF ở landing có thay đổi đồng thời ngoài tác vụ này.
- Không chạy suite backend vì chỉ tạo artifact tĩnh, không sửa code ứng dụng, không import ứng dụng hoặc ghi SQLite. Không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, schema, seed, runtime, provider, lệnh chạy, metadata hoặc asset của landing đang phục vụ. Không đọc `.env`, dùng key hoặc transcript khách hàng. Giữ các thay đổi có sẵn và thay đổi đồng thời khác trong working tree, gồm các file Markdown bị xóa, bộ slide và chỉnh sửa landing. Không commit, push hoặc deploy.

## Hạn chế còn lại và cách hoàn tác

PNG không tự đồng bộ sau khi sửa HTML; cần xuất lại ở kích thước gốc. Font hệ thống có thể hiển thị khác đôi chút trên hệ điều hành khác; bản PNG đi kèm giữ hình thức đã kiểm tra. Trên màn hình nhỏ, khung vẫn giữ toàn bộ bố cục nên chữ phụ được thu nhỏ theo tỷ lệ. Đã kiểm tra Edge, chưa nghiệm thu Safari/Firefox hoặc hộp thoại in.

Hoàn tác riêng tác vụ bằng cách xóa `outputs/parrotgo-thumbnail/`, `reports/parrotgo-thumbnail/` và báo cáo này; không đụng tới artifact hoặc thay đổi khác của người dùng. Không cần migration hoặc thay đổi cấu hình ứng dụng.
