# Landing — Chuỗi lập luận kinh doanh có nguồn: thị trường → vận hành → giải pháp → năng lực → bằng chứng → pilot

Thời điểm: 2026-10-18 16:27 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-1627-landing-business-evidence.md`.

## Yêu cầu và mục tiêu

Tăng sức thuyết phục của landing đã thiết kế lại (commit `6461e25`, nhánh `feature/landing-showcase`) bằng dữ liệu thị trường có nguồn, bài toán vận hành, giải pháp và bằng chứng năng lực, theo chuỗi:

Thị trường có nhu cầu → quy trình tiếp nhận có vấn đề → ParrotGo đưa ra giải pháp → năng lực có mã nguồn và kiểm thử → hiệu quả kinh doanh xác minh qua pilot.

Không thiết kế lại từ đầu, không đổi design system xanh lá, không sửa booking, voice, xác thực hay dashboard.

## Hành vi trước và sau

| Trước (commit `6461e25`) | Sau |
|---|---|
| Hero | Giữ nguyên |
| “Vấn đề”: 3 thẻ, không số liệu | **01 / Bối cảnh thị trường**: 3 số liệu có nguồn và giới hạn phương pháp |
| — | **02 / Bài toán vận hành**: 3 khó khăn ghi là giả thuyết; ghi rõ ParrotGo chỉ nhận hội thoại qua trình duyệt; danh sách nguồn |
| “Cách hoạt động”: dòng 5 bước | **03 / Giải pháp ParrotGo**: so sánh trước/sau, ghi rõ trách nhiệm của AI, khách, hệ thống, nhân viên |
| Hành trình, khám phá 5 tình huống, tổng đài viên | Giữ nguyên |
| — | **04 / Năng lực đã triển khai**: 12 năng lực, mỗi mục ghi tệp mã nguồn, tệp kiểm thử và mức kiểm chứng |
| Kiến trúc | Giữ nguyên |
| “Kiểm chứng” | **05 / Bằng chứng kiểm thử** (nội dung giữ nguyên) |
| “Trạng thái sản phẩm” | **06 / Trạng thái & cơ hội pilot**: thêm “Kết nối tổng đài điện thoại (SIP)” vào mục chưa tích hợp, và kế hoạch pilot 3 bước không kèm chỉ tiêu số |
| FAQ, CTA | Giữ nguyên |

Số liệu vận hành do chủ dự án cung cấp (45.000–60.000 cuộc/tháng, 8–12% cuộc gọi nhỡ, 2 phút 30 giây – 4 phút xử lý, 3–5% lỗi đặt xe, 85% sẵn sàng thử AI) **không** được đưa lên trang (Cách A). Lý do: chưa có tài liệu nguồn, thông tin doanh nghiệp và phương pháp khảo sát được xác minh. Test chặn các con số này xuất hiện.

Đối chiếu số liệu với nguồn (đã đọc trực tiếp ngày 2026-10-18; cả 3 URL trả HTTP 200):

| Trên trang | Nguồn | Giới hạn ghi trên trang |
|---|---|---|
| 6,18 tỷ lượt khách (ước tính 6.183,6 triệu) năm 2025, tăng 22,2% | Cục Thống kê, thông cáo quý IV và năm 2025 | Mọi phương thức vận tải hành khách, không riêng taxi hay đặt xe qua ứng dụng |
| 66% người tham gia khảo sát từng đặt ô tô qua ứng dụng | Rakuten Insight, 05/2025 | Khảo sát online, 7.436 người từ 16 tuổi, 5 thành phố, không đại diện cho cả nước; nguồn không nêu rõ cơ sở tính |
| 77% người dùng ứng dụng đặt xe từ 3 lượt mỗi tháng | Rakuten Insight, 05/2025 | Tính trong nhóm người dùng ứng dụng, gộp ô tô và xe máy; không đại diện cho toàn bộ dân số |
| Dưới 2/3 vấn đề được giải quyết ngay lần liên hệ đầu (bối cảnh phụ) | Qualtrics XM Institute, Contact Center Trends 2025 | Khảo sát toàn cầu hơn 23.000 người; không riêng ngành vận tải hay Việt Nam |

## File/module đã thay đổi

- `src/web/static/landing.html`: các mục 01–04, đánh số 05–06, kế hoạch pilot, danh sách nguồn, điều hướng.
- `src/web/static/css/landing.css`: kiểu cho số liệu, giả thuyết, so sánh trước/sau, vai trò, năng lực, pilot. Chỉ dùng token sẵn có; thêm một màu nhãn “Nhân viên” (#7a3f8f trên #f6eff9). Bỏ các quy tắc không còn dùng.
- `tests/test_public_ui.py`: thêm 3 URL nguồn vào danh sách link được phép, cùng 3 test:
  - Thứ tự 01–06, trích dẫn và giới hạn phương pháp; số liệu thị trường không lẫn với bằng chứng sản phẩm.
  - Không công bố số liệu vận hành chưa xác minh.
  - Vai trò trong quy trình; mọi tệp mã nguồn/kiểm thử được trích dẫn đều có thật trong repo; pilot không có chỉ tiêu phần trăm.
- `docs/changes/2026-10-18-1627-landing-business-evidence.md`: báo cáo này. Thay bản nháp `2026-10-18-1617` (chưa từng commit, đã lỗi thời).

## Quyết định kỹ thuật và lý do

- Ghép số liệu và vấn đề vào vị trí của mục “Vấn đề” cũ, không thêm mục trùng.
- Dùng tiêu đề đề xuất “Một cuộc gọi bị bỏ lỡ…”, nhưng ghi ngay bên dưới rằng ParrotGo chưa kết nối tổng đài điện thoại, vì repo không có tích hợp SIP/PSTN.
- Mức kiểm chứng phản ánh đúng thực tế. Voice và địa chỉ có test chạy trong CI nhưng chưa nghiệm thu với âm thanh hay bản đồ thật, nên gắn nhãn chờ nghiệm thu thực tế (màu hổ phách).
- Tránh chuỗi `/dashboard` (giữ test không quảng bá đường dẫn dashboard) và cụm “toàn quốc” ngoài các chuỗi phạm vi mà chế độ pilot thay thế.
- Không đổi `motion.js`.

## Kiểm thử

- Python 3.12.12, toàn bộ suite: 1621 passed (1618 ở commit trước + 3 test mới).
- Node 13/13; secret scan 0 finding; `git diff --check` sạch.
- QA trình duyệt (Playwright, Chromium 140, server cục bộ chạy mock), 36/36 kiểm tra đạt ở 390, 768 và 1440px:
  - Không tràn ngang, không lỗi console, không request ra ngoài hay tới `/api/`.
  - Tab khám phá và stepper hoạt động, dùng được bằng bàn phím; chế độ giảm chuyển động hiện đủ nội dung.
  - Chú thích dẫn tới đúng nguồn; link ngoài có `noopener`.
- Độ tương phản WCAG AA cho các màu mới (thấp nhất 4.67:1).
- Đã xem trực tiếp ảnh chụp các mục mới trên desktop và mobile. Đã sửa: nhãn “Toàn quốc” trên thẻ số liệu; nhãn kiểm chứng của thẻ voice và địa chỉ.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Chỉ đổi trang tĩnh và test. Không đổi API, schema, cấu hình, Caddy, voice, booking hay dashboard. Không thêm asset. Trang không tải tài nguyên ngoài; link nguồn chỉ mở khi người dùng bấm.

## Hạn chế còn lại và cách hoàn tác

- Nguồn có thể cập nhật sau ngày đối chiếu; cần kiểm tra lại trước Demo Day.
- Các khó khăn vận hành vẫn là giả thuyết; hiệu quả chỉ được xác minh qua pilot.
- Chưa thử trên Safari/iOS hay với trình đọc màn hình thật.
- Hoàn tác: revert 3 tệp trên và xóa báo cáo này.
