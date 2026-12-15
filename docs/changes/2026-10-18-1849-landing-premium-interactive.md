# Landing — Trang giới thiệu sản phẩm tương tác (premium)

Thời điểm: 2026-10-18 18:49 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-1849-landing-premium-interactive.md`.

## Yêu cầu và mục tiêu

Nâng landing (nhánh `feature/landing-showcase`, sau bản business evidence `2026-10-18-1627`) thành trang giới thiệu sản phẩm tương tác:

- Hero có phần demo hội thoại tự chạy, kèm nút tạm dừng và xem lại.
- Kể chuyện theo cuộn 8 bước với hình minh họa cố định (sticky).
- Hành trình sản phẩm theo 3 góc nhìn; trình khám phá 3 cột, chi tiết kỹ thuật ẩn mặc định.
- Khu tổng đài viên nền tối, có thể chọn công việc; sơ đồ kiến trúc tương tác.
- Mục bằng chứng chia A/B/C.

Không đổi booking, voice, operator, xác thực, Caddy hay VPS.

## Hành vi trước và sau

| Phần | Trước | Sau |
|---|---|---|
| Hero | Thẻ minh họa tĩnh | Chữ xuất hiện lần lượt. Demo tự chạy khi nằm trong khung nhìn, có tạm dừng và xem lại. Mã `PG-XXXXXXXXXXXX` ghi “Mã minh họa”. |
| Thị trường | Thẻ số liệu | Số lớn đếm lên (6,18 / 66% / 77%), luôn dừng đúng ở chữ trong HTML. Giữ nguyên nguồn [1][2] và giới hạn phương pháp. |
| Vấn đề → giải pháp | Có | Giữ nội dung; trình bày lại thành so sánh trước/sau. |
| Cách hoạt động | Stepper 8 bước bấm nút | Kể chuyện theo cuộn: hình bên cạnh đổi theo bước đang ở giữa màn hình. Cuộn tự nhiên, không chiếm cuộn. Trên mobile hình được thu gọn. |
| Sản phẩm | — | Tab góc nhìn Khách / AI / Tổng đài viên. |
| Khám phá 5 tình huống | Tab ngang | Tab dọc (desktop); mỗi tình huống có hội thoại, phiếu chuyến, kết quả; bước kỹ thuật trong `details` đóng. |
| Tổng đài viên | Bản dựng tĩnh | Nền tối; chọn 3 công việc mẫu để xem chi tiết, thao tác, lịch sử, điều khách thấy. |
| Kiến trúc | Danh sách | 7 nút luồng chính và 4 nút phụ. Chọn một nút sẽ hiện mô tả và tô sáng đường đi tới nút đó. |
| Bằng chứng | Một khối | A “Đã xây dựng”; B “ParrotGo đã được nhóm phát triển trực tiếp trải nghiệm và thử nghiệm các luồng nghiệp vụ.” (không số lần/tỷ lệ); C chỉ số kiểm thử tự động với một ghi chú; metadata CI và 11 năng lực có đường dẫn mã/test nằm trong accordion. |
| Trạng thái & pilot, FAQ, CTA | Có | Giữ nội dung, trình bày lại. Đúng 4 CTA thật tới `https://call.parrotgo.me`. Không tạo email hay form liên hệ. |

Thêm thanh tiến độ đọc và menu mobile (đóng bằng link hoặc Escape).

## File/module đã thay đổi

- `src/web/static/landing.html`: viết lại cấu trúc; giữ meta, canonical, chuỗi phạm vi mà `pages.py` thay thế, 4 CTA. Phiên bản cache là `20261018_premium_v1`.
- `src/web/static/css/landing.css`: viết lại. Mọi chuyển động nằm trong `prefers-reduced-motion: no-preference`; chế độ giảm chuyển động tắt toàn bộ animation. Có kiểu in trang.
- `src/web/static/js/motion.js`: giữ nguyên đoạn `page-hidden` dùng chung. Các module landing nằm trong một scope riêng, mỗi module chỉ chạy khi có markup của nó: menu, thanh tiến độ, reveal, đếm số, demo hero, kể chuyện theo cuộn, tab, console, kiến trúc. Không gọi mạng.
- `tests/test_public_ui.py`: giữ các assertion hợp đồng (CTA, phạm vi, script, asset Caddy, ID, meta, nguồn, không số liệu chưa xác minh). Cập nhật các test bố cục theo cấu trúc mới:
  - Thứ tự section.
  - Count-up dừng đúng ở chữ có nguồn.
  - 8 bước story, mỗi bước có đúng 1 layer.
  - Chi tiết kỹ thuật ẩn mặc định.
  - Bằng chứng B không có chữ số; ghi chú C xuất hiện đúng 1 lần.
  - 11 năng lực, mỗi năng lực trỏ tới tệp có thật.
- `tests/test_landing_motion.cjs`: viết lại cho các module mới; kiểm tra trang khác không bị ảnh hưởng và chế độ giảm chuyển động.
- `docs/changes/2026-10-18-1627-landing-business-evidence.md`: báo cáo của đợt trước, commit cùng đợt này.

## Quyết định kỹ thuật và lý do

- Không thêm asset (Caddy chỉ cho 9 đường dẫn); mọi hình minh họa là HTML/CSS/SVG nội tuyến.
- Không chiếm cuộn: phần kể chuyện dùng `position: sticky` và IntersectionObserver (`rootMargin -45%`). Reveal dùng `threshold: 0` để mục rất cao vẫn hiện.
- Nội dung đầy đủ khi không có JavaScript hoặc khi giảm chuyển động. Khi đó demo hiện ngay trạng thái cuối và số liệu giữ nguyên chữ gốc.
- Demo chỉ chạy khi nằm trong khung nhìn và tab đang hiển thị, để không tốn CPU nền.

## Kiểm thử

- Python (`.venv`, mock, SQLite riêng trong `.tmp/full/`): toàn bộ suite 1621 passed.
- Node: 13/13 tệp `.cjs` đạt.
- QA trình duyệt (Playwright, Chromium, server cục bộ chạy mock): 86/86 kiểm tra đạt ở 390, 768, 1024 và 1440px.
  - Không tràn ngang.
  - Menu mobile hoạt động.
  - Demo chạy hết, xem lại và tạm dừng đúng.
  - Story đi đủ 8 bước, hình giữ trong khung nhìn.
  - Tab hoạt động bằng chuột và bàn phím.
  - Chi tiết kỹ thuật ẩn mặc định.
  - Console và kiến trúc chọn được.
  - Số đếm kết thúc đúng.
  - Mọi reveal hiện ra.
  - 4 CTA; mọi anchor có đích.
  - Vùng bấm ≥ 40px.
  - Không lỗi JS; không request ra ngoài hay tới `/api/`.
  - Chế độ giảm chuyển động: demo ở trạng thái cuối, nội dung hiện đủ.
  - `/` và `/dashboard` không lỗi từ `motion.js`.
- Đã xem trực tiếp ảnh chụp hero, story, tổng đài viên, trạng thái ở desktop và mobile.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ đổi trang tĩnh và test. Không đổi API, schema, cấu hình, Caddy, voice, booking, operator hay xác thực. Trang khách và dashboard chỉ dùng đoạn `page-hidden`, được giữ nguyên.

## Hạn chế còn lại và cách hoàn tác

- Chưa thử trên Safari/iOS, thiết bị thật hay với trình đọc màn hình thật.
- Số liệu thị trường cần kiểm tra lại nguồn trước khi trình bày chính thức.
- Hoàn tác: revert commit này.
