# Landing — Trang giới thiệu sản phẩm ParrotGo

Thời điểm: 2026-10-18 15:37 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-1537-landing-product-showcase.md`.

## Yêu cầu và mục tiêu

Thiết kế lại landing `c4-app-t016.parrotgo.me` thành trang giới thiệu sản phẩm cho giám khảo AI20K, đối tác vận tải, người đánh giá kỹ thuật và khách hàng. Mọi khẳng định phải khớp với những gì sản phẩm thực sự làm được.

- Base `origin/main` `3e7f4bf`, worktree `~/parrotgo-work/landing-showcase`, nhánh `feature/landing-showcase`.
- Không đổi luồng đặt xe, xác thực, API, schema, cấu hình triển khai hay Caddy.

## Hành vi trước và sau

Nguồn trang: Caddy rewrite `/` của host landing sang `/gioi-thieu`, rồi trả `src/web/static/landing.html`. Bản đang chạy giống hệt từng byte bản trong repo. Host này chỉ cho phép 9 đường dẫn asset, nên thiết kế không thêm file asset nào: hình minh họa dựng bằng HTML/CSS.

| Phần | Trước | Sau |
|---|---|---|
| Thông điệp | “Đặt xe bằng một cuộc trò chuyện”, góc nhìn khách | “Đi đâu, cứ nói.” — lễ tân AI cho doanh nghiệp vận tải; nêu phạm vi “chưa tích hợp điều phối tài xế thực” ngay ở hero |
| Cấu trúc | Hero, 4 bước, 5 storyboard dài 6 bước tự lặp, FAQ | 10 phần: hero, vấn đề, luồng giá trị (AI và người), hành trình 8 trạng thái, trình khám phá 5 tình huống, không gian tổng đài viên, kiến trúc, bằng chứng, trạng thái/lộ trình, CTA (kèm FAQ) |
| 5 tình huống AI | 5 khối animation tự chạy và lặp | Một trình khám phá dạng tab (bàn phím, không tự chạy): hội thoại, phiếu chuyến, các bước có nhãn AI/quy tắc/khách, kết quả |
| Tổng đài viên, bằng chứng, trạng thái | Không có | Có: giao diện đại diện của dashboard; số liệu CI kèm commit, môi trường, số lần chạy; nhãn “đã kiểm chứng / cục bộ / chờ nghiệm thu / chưa tích hợp” |

## File/module đã thay đổi

- `src/web/static/landing.html`: viết lại nội dung và cấu trúc; giữ meta chia sẻ, canonical, đúng 4 liên kết tới `https://call.parrotgo.me` và các chuỗi phạm vi mà `pages.py` thay thế.
- `src/web/static/css/landing.css`: bộ token thiết kế (màu, chữ, khoảng cách 8px, bo góc, bóng, độ rộng, breakpoint, chuyển động, màu trạng thái); mobile-first; có quy tắc giảm chuyển động và in trang.
- `src/web/static/js/motion.js`: giữ nguyên đoạn `page-hidden` dùng chung với trang khách và dashboard. Thay bộ lập lịch storyboard bằng ba module chỉ chạy khi có markup landing: reveal một lần, tab của trình khám phá, stepper hành trình. Không gọi mạng.
- `tests/test_public_ui.py`: giữ mọi assertion hợp đồng (phạm vi, CTA, script không gọi mạng, asset Caddy, ID duy nhất, meta). Thay 3 test khóa bố cục cũ (25 `flow-link`, 30 `node-receipt`, tọa độ storyboard) bằng 2 test: trình khám phá giữ đủ 5 tình huống, và nội dung có nhãn minh họa, không phóng đại.
- `tests/test_landing_motion.cjs`: viết lại cho `motion.js` mới.

## Quyết định kỹ thuật và lý do

- Giữ thương hiệu xanh lá ParrotGo (logo, trang khách) làm màu chính, thêm màu chữ đậm và 4 màu trạng thái. Không thay toàn bộ nhận diện bằng bảng xanh dương gợi ý. Mọi cặp màu chữ/nền chính đạt WCAG AA (thấp nhất 4.79:1).
- Repo đang private nên trang không dẫn link tới GitHub hay CI. Nguồn bằng chứng ghi dạng văn bản: commit `3e7f4bf`, lần chạy CI 39108192545, Python 3.11.17.
- Chỉ dùng số liệu có trong CI hoặc báo cáo kiểm thử. Ghi rõ đây không phải tỷ lệ thành công thực tế. 3 test Node mới ghi “chưa nằm trong CI” vì workflow chỉ chạy 9 tệp `.cjs` liệt kê sẵn.
- Không có form, đăng ký giả hay nút gọi API. Bản dựng dashboard dùng `aria-hidden` cho các nút minh họa và có chú thích.

## Kiểm thử

- Python 3.12.12, toàn bộ suite: 1618 passed (trước 1619; bỏ 3 test bố cục cũ, thêm 2 test mới).
- Node: 13/13.
- Robustness smoke: 100/100. Thay đổi chỉ ở frontend tĩnh.
- Secret scan 0 finding; `git diff --check` sạch.
- QA trình duyệt thật (Playwright, Chromium 140, server cục bộ chạy mock), 31/31 kiểm tra đạt ở 390, 768 và 1440px:
  - Không tràn ngang, không lỗi console.
  - Không request ra ngoài hay tới `/api/`.
  - Đúng một bảng hành trình và một tình huống được hiển thị thật.
  - Vùng bấm cao từ 40px; skip link và viền focus hiển thị; tab dùng được với phím mũi tên, Home, End.
  - Stepper dừng ở bước 8 và có thông báo cho trình đọc màn hình; mọi anchor có đích; 4 CTA trỏ tới ứng dụng thật.
  - Chế độ giảm chuyển động hiện đủ nội dung; `motion.js` không gây lỗi trên `/` và `/dashboard`.
- Ảnh chụp từng phần đã được xem trực tiếp. Phát hiện và đã sửa: bảng hành trình hiện cả 8 cùng lúc (`display` ghi đè `[hidden]`), bong bóng hội thoại bị kéo cao, nút điều khiển xuống dòng trên mobile.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi API, schema, cấu hình, Caddy hay luồng đặt xe.
- `motion.js` vẫn được trang khách và dashboard nạp; chúng chỉ dùng đoạn `page-hidden` được giữ nguyên.
- Tăng phiên bản cache của `landing.css` và `motion.js` trên landing.

## Hạn chế còn lại và cách hoàn tác

- Chưa thử trên thiết bị thật, Safari/iOS hay với trình đọc màn hình thật; QA chỉ dùng Chromium.
- Ảnh dashboard là bản dựng đại diện, không phải ảnh chụp, vì Caddy không cho asset mới.
- Đề xuất riêng, chưa làm:
  - Đưa token dùng chung sang trang khách và dashboard.
  - Thêm 3 test Node mới vào CI.
- Hoàn tác: revert 5 file trên và xóa báo cáo này.
