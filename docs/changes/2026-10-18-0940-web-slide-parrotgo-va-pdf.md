# Web slide ParrotGo và bản PDF

Thời điểm: 18/10/2026 09:40, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đọc `parrotgo_slide.md`, dựng trang web trình chiếu theo màu xanh lá, trắng, xám của landing page; ưu tiên biểu đồ, sơ đồ và mô phỏng để người xem hiểu nhanh; hỗ trợ chuyển sang PDF.

## Hành vi trước và sau

Trước tác vụ chỉ có đề cương Markdown 13 slide. Sau tác vụ có web độc lập 13 slide, điều hướng bằng phím và nút, mục lục, chế độ đọc liên tục, toàn màn hình, nút tải PDF và nút in / xuất PDF. Slide 4 có mô phỏng hội thoại từng bước hoặc tự chạy, cập nhật trạng thái xác nhận, chỉ hiện kết quả sau bước mô phỏng lưu thành công. Bản PDF đã xuất có đúng 13 trang ngang, luôn hiện toàn bộ nội dung dù mô phỏng đang dừng giữa chừng.

Các sơ đồ gồm nhu cầu cao điểm, luồng tiếp nhận và hỗ trợ con người, lời nói thành thông tin chuyến, ngắt lời đổi xe, đối chiếu cách đọc địa danh, đối chiếu địa chỉ cũ / mới, giữ ngữ cảnh hỏi đáp, năm lớp công nghệ và kiến trúc chung. Nhu cầu, hội thoại, mã PG-DEMO và bản đồ đều là minh họa. Hàng chờ duyệt, chuyển tiếp nhân viên và kết nối tổng đài / dispatch được phân biệt là hướng phát triển.

## File/module đã thay đổi

- [outputs/parrotgo-slides/index.html](../../outputs/parrotgo-slides/index.html): web tự chứa CSS, JavaScript, logo SVG từ landing và các sơ đồ SVG / HTML; không cần backend hoặc tài nguyên mạng.
- [outputs/parrotgo-slides/parrotgo-slides.pdf](../../outputs/parrotgo-slides/parrotgo-slides.pdf): PDF hoàn chỉnh 13 trang, chữ có thể chọn / tìm kiếm.
- [outputs/parrotgo-slides/README.md](../../outputs/parrotgo-slides/README.md): cách mở, trình chiếu, chỉnh sửa và xuất lại PDF; nêu phạm vi mô phỏng.
- `reports/parrotgo-slides/`: kết quả kiểm tra trình duyệt, kiểm tra hình học, ảnh desktop / mobile và render PDF.
- Báo cáo mới này ghi nhận tác vụ. Công cụ dựng / kiểm tra tạm nằm riêng trong `.tmp/parrotgo-slides/`.

## Quyết định kỹ thuật và lý do

Giữ artifact độc lập trong outputs thay vì sửa router / landing ứng dụng. Tái dùng tông Garden: xanh #16834b, chữ #203b30, nền mint #edf6ef và đường viền #dce7e0. Desktop dùng slide 1440 × 810, thu nhỏ theo viewport; mobile bố cục xếp dọc để giữ chữ dễ đọc. Không thêm font ngoài hoặc dependency cho người xem.

CSS print hiện toàn bộ slide và toàn bộ hội thoại, bỏ điều khiển, hoạt ảnh và trạng thái ẩn trung gian. Edge headless xuất với preferCSSPageSize và printBackground để giữ màu, chữ và SVG. Trang in có kích thước khoảng 1080 × 607,92 pt do làm tròn đơn vị CSS khi xuất PDF. Việc tải PDF dùng file đã xuất; người dùng cần xuất lại sau khi sửa HTML.

Sửa cách diễn đạt giới hạn địa chỉ thành chưa bảo đảm định vị chính xác số nhà / ngách / hẻm và cần làm rõ, để không suy diễn rằng hệ thống đã định vị chính xác hoặc bỏ qua xác minh. Không bịa số liệu hiệu quả. Bản web hỗ trợ giảm chuyển động, không JavaScript vẫn đọc đủ nội dung; mô phỏng tự dừng khi đổi slide hoặc ẩn tab.

## Kiểm thử

- `.venv/Scripts/python.exe .tmp/parrotgo-slides/build.py`: dựng đủ 13 slide thành công.
- `node .tmp/parrotgo-slides/check.cjs`: **21 kiểm tra đạt, 0 lỗi** trên Edge headless. Bao gồm chuyển slide, Home / End, mục lục, chế độ đọc, mô phỏng từng bước, không hiện thành công trước bước lưu, tự chạy đến cuối, tạm dừng, khổ slide in, nội dung trong lề, PDF đúng 13 trang, desktop 1280 px, mobile 390 / 320 px không tràn ngang, fallback không JavaScript và không lỗi JavaScript trình duyệt. Kết quả ở `reports/parrotgo-slides/checks.json`.
- `pdfinfo outputs/parrotgo-slides/parrotgo-slides.pdf`: 13 trang, không mã hóa, PDF 1.4, kích thước trang 1080 × 607,92 pt.
- `pdftoppm -scale-to 1100 -png outputs/parrotgo-slides/parrotgo-slides.pdf reports/parrotgo-slides/pdf-page`: render PDF để rà bằng ảnh và contact sheet; kiểm tra chữ, sơ đồ, số trang và lề.
- `pdftotext -layout outputs/parrotgo-slides/parrotgo-slides.pdf reports/parrotgo-slides/pdf-text.txt`: trích xuất được chữ tiếng Việt; kiểm tra nội dung và số trang.
- Kiểm tra bổ sung bằng Python `.venv`: `validate_report` đạt; PDF có 13 dấu phân trang và đủ các từ khóa nội dung; 7 liên kết file trong README / báo cáo tồn tại. `git diff --check` không báo lỗi.
- HTTP preview bằng `.venv/Scripts/python.exe -m http.server 8771 --bind 127.0.0.1 --directory outputs/parrotgo-slides`: phản hồi 200. Dừng server kiểm tra sau tác vụ.
- Chrome headless thử ban đầu không kết nối được trong 25 giây; chuyển sang Edge trên máy và hoàn tất kiểm tra. Lần xuất đầu có một trang trắng cuối do phần tử thông báo ẩn; đã sửa CSS print và kiểm tra lại đúng 13 trang.
- Không chạy suite backend vì chỉ tạo artifact tĩnh, không sửa module ứng dụng. Không gọi provider live, không nhập ứng dụng hoặc ghi SQLite.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, database, seed, runtime, cấu hình provider, landing đang chạy hoặc lệnh chạy ứng dụng. Không đọc `.env`, không dùng transcript khách thật hoặc key. Bảo toàn các thay đổi có sẵn, gồm `chat.md`, `flow.md`, đề cương và các báo cáo chưa được theo dõi. Không commit, push hoặc xuất bản hosting, theo quy định repo chưa cho phép commit / push.

## Hạn chế còn lại và cách hoàn tác

Mô phỏng không phát âm thanh, không dùng microphone và không phải cuộc gọi qua mạng viễn thông. PDF là ảnh chụp nội dung tĩnh của luồng; không chứa tương tác. HTML không tự đồng bộ khi sửa Markdown. Đã kiểm tra bằng Edge; cách hiện hộp thoại in và toàn màn hình có thể khác giữa trình duyệt. Chưa nghiệm thu bằng máy chiếu hoặc Safari / Firefox.

Hoàn tác riêng tác vụ bằng cách xóa thư mục `outputs/parrotgo-slides/`, bằng chứng mới `reports/parrotgo-slides/` và báo cáo này; không phục hồi hoặc xóa các thay đổi có sẵn của người dùng. Không cần migration, rollback ứng dụng hoặc cấu hình triển khai.
