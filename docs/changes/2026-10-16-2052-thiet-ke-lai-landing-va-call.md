# Thiết kế lại landing và trang gọi ParrotGo

Thời điểm: 16/10/2026 20:52, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Triển khai giao diện theo kế hoạch đã trao đổi: cảm hứng Google, xanh lá/trắng, bố cục thoáng, chuyển động tinh tế và nội dung giới thiệu đầy đủ hơn cho landing và trang gọi. Thực hiện trong checkout FastAPI hiện có; không commit, push hoặc phát hành production.

## Hành vi trước và sau

Landing trước có minh họa SVG tĩnh, ba bước ngắn và thông tin đăng nhập chỉ nhắc Google. Sau thay đổi: hero có hội thoại HTML/CSS xuất hiện tuần tự, bản hành trình minh họa, CTA chính/phụ, các điểm hỗ trợ, ba tình huống sử dụng, phần kiểm tra thông tin và FAQ mở rộng. Nội dung phân biệt ví dụ với dữ liệu thực, bổ sung đăng nhập tên/số và giới hạn bản trải nghiệm. Các chuyển động minh họa hữu hạn, có reduced-motion; trang vẫn không chạy JavaScript hay tạo phiên.

Trang gọi trước tập trung trong thẻ hẹp. Sau thay đổi: desktop có lời chào/hướng dẫn riêng và biểu mẫu bên cạnh; mobile thu gọn hướng dẫn để ưu tiên thao tác. Lựa chọn tên/số nằm trong disclosure; Google và tên/số tiếp tục dùng handler hiện có. Radio nói/nhập có mô tả, nút bắt đầu đổi nhãn qua CSS; hướng dẫn hoàn tất thông tin chỉ hiện khi nút chưa sẵn sàng. Màn hình gọi cải thiện thứ bậc trạng thái, hội thoại, điều khiển và hỗ trợ; mobile giữ thanh điều khiển sticky. Kết quả có mã yêu cầu và giải thích chưa có nghĩa tài xế nhận chuyến. Nhãn trạng thái có role=status.

## File/module đã thay đổi

- `src/web/static/landing.html`: nội dung, minh họa và cấu trúc landing; cập nhật cache version CSS.
- `src/web/static/css/landing.css`: bố cục, bảng màu pastel, thẻ tình huống, minh họa hội thoại, tương tác, responsive và reduced-motion.
- `src/web/static/index.html`: topbar, hướng dẫn, biểu mẫu, disclosure đăng nhập, nhãn nút theo chế độ, trạng thái/hội thoại và kết quả; cập nhật cache version CSS.
- `src/web/static/css/ui-refresh.css`: lớp trình bày Garden, bố cục desktop/mobile và hiển thị theo trạng thái sẵn có.
- `docs/REPO_GUIDE.md`: chỉ dẫn điểm sửa frontend, CSS :has(), disclosure và giới hạn dữ liệu minh họa.
- `reports/garden-ui-public.xml`, `reports/garden-ui-contracts.xml`, `reports/garden-ui-contracts-final.xml`: bằng chứng kiểm thử, giữ cả đợt thiết lập lỗi.

## Quyết định kỹ thuật và lý do

Áp dụng hướng dẫn thiết kế presentation-led của kỹ năng Sites cho frontend, giữ nguyên repo và hosting hiện hữu. Dùng HTML/CSS thuần, không thêm framework, dependency, tài nguyên từ bên thứ ba hoặc asset cần mở rộng allowlist Caddy. Phần Garden được tổ chức trong lớp CSS refresh theo cơ chế hiện có. Tôn trọng prefers-reduced-motion và trạng thái speaking/listening/thinking do controller quản lý; không tạo bộ đếm trạng thái hoặc dữ liệu hành trình giả trong cuộc gọi thật.

Các radio, nút, input và anchor hỗ trợ giữ ID cũ; không sửa JavaScript nghiệp vụ. :has() chỉ điều khiển trình bày nhãn/hướng dẫn, không quyết định quyền gọi hoặc dữ liệu đặt xe. Minh họa CSS trên landing có nhãn, không phát âm thanh, không lặp vô hạn. Không tự tạo bản tóm tắt booking realtime khi backend chưa cung cấp một luồng hiển thị phù hợp.

## Kiểm thử

Môi trường offline trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, booking/admission SQLite trong `.tmp/garden-ui/`. Đợt hợp đồng cuối bổ sung `APP_ENV=local`, `DASHBOARD_ENABLED=false`, `CUSTOMER_AUTH_ENABLED=false`; fixture từng test tự đặt cấu hình cần thiết. Dùng Python trong `.venv`, không gọi provider live.

- `.venv\Scripts\python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/garden-ui/pytest --junitxml=reports/garden-ui-public.xml`: **4 passed**, 0 lỗi, 2.11 giây.
- Đợt đầu chạy `tests/test_public_ui.py tests/test_web_contract.py tests/test_production_features.py` với `--basetemp=.tmp/garden-ui/contracts --junitxml=reports/garden-ui-contracts.xml`: **10 passed, 17 setup errors**; thư mục cha `.tmp/garden-ui` chưa tồn tại nên pytest không tạo được basetemp khi test đầu tiên cần tmp_path. Đây là lỗi thiết lập, không sửa code/assertion để che lỗi.
- Sau `New-Item -ItemType Directory -Force .tmp/garden-ui`, cùng ba file với `--basetemp=.tmp/garden-ui/contracts-final --junitxml=reports/garden-ui-contracts-final.xml`: **27 passed**, 0 lỗi, 13.52 giây.
- `node tests/test_customer_account.cjs`: **10 groups passed**; `node tests/test_booking_result.cjs`: đạt kiểm tra chỉ hiện kết quả đã commit, mã còn sau disconnect và text an toàn.
- `node tests/test_dashboard_customer.cjs`: **11 passed**; `node tests/test_dashboard_refresh.cjs`: **8 passed**; `node tests/test_dashboard_events.cjs`: **7 passed**; `node tests/test_dashboard_actions.cjs`: **5 groups passed**.
- Chạy Uvicorn local cổng 8766 với mock và DB riêng, `Invoke-WebRequest` cho `/gioi-thieu` và `/`: cả hai **HTTP 200**. Đã dừng process preview sau kiểm tra.
- Rà HTML qua parser của test_public_ui: ID duy nhất, thẻ cân bằng, radio và vị trí hỗ trợ hợp lệ, landing không có script, metadata/asset công khai hợp lệ. `git diff --check` đạt.
- Sau bổ sung role=status: chạy lại `tests/test_public_ui.py` với `--basetemp=.tmp/garden-ui/public-final --junitxml=reports/garden-ui-public-final.xml`: **4 passed**, 0 lỗi, 1.96 giây. `validate_report` trả danh sách lỗi rỗng; liên kết báo cáo trong REPO_GUIDE trỏ đúng file mới.

Không chạy toàn bộ Python suite vì thay đổi chỉ HTML/CSS, không refactor module Python. Chưa đo Lighthouse/Core Web Vitals, contrast bằng công cụ, kiểm tra browser responsive, phóng chữ 200%, bàn phím ảo, OAuth/micro/STT/TTS live hoặc phát hành. Công cụ browser trả apps/browsers rỗng; tạo tab iab báo `Browser is not available: iab`. Không có screenshot và không coi HTTP/DOM test là nghiệm thu hình ảnh.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay HTTP API, DB schema, seed, provider, auth, admission, runtime, reducer, commit guard hoặc JavaScript LiveKit. `/gioi-thieu` vẫn độc lập với phiên, `/` vẫn là call. Không đọc hoặc sửa .env, dữ liệu khách hay máy production. CSS mới dùng :has() nên cần trình duyệt hiện đại; reduced-motion luôn có fallback hiển thị đầy đủ. Giữ nguyên asset path và đổi query version sang `20261016_garden_v1`, không cần thay Caddy allowlist. Bảo toàn thư mục chưa theo dõi có trước `outputs/review-cache-template-20261012/`.

## Hạn chế còn lại và cách hoàn tác

Đây là triển khai mã nguồn local, chưa thay giao diện trên c4-app-t016.parrotgo.me hoặc call.parrotgo.me. Cần nghiệm thu trực quan desktop/mobile và cuộc gọi thực trước release; chưa xác nhận các mục tiêu tương phản, zoom, viewport và hiệu năng bằng trình duyệt. Không bổ sung dữ liệu booking realtime, điều phối tài xế, chính sách quyền riêng tư hoặc thông tin liên hệ chưa được xác minh.

Hoàn tác riêng diff bốn file frontend và đoạn REPO_GUIDE của tác vụ, phát hành lại HTML/CSS đồng bộ nếu đã triển khai sau này. Không reset workspace, xóa thay đổi khác hoặc khôi phục DB. Giữ báo cáo và bằng chứng lịch sử.
