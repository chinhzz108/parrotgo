# Bỏ đường phân cách thừa trên landing

Thời điểm: 16/10/2026 23:04, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Người dùng yêu cầu bỏ gạch thừa dưới dải ba thông tin trên landing; cập nhật website trong luồng phát hành hiện tại.

## Hành vi trước và sau

Trước dải thông tin có border-bottom trong khi phần steps kế tiếp có border-top, tạo hai đường sát nhau. Sau selector .benefit-strip + .steps-section đặt border-top:0, giữ một viền dưới của dải thông tin. Không đổi spacing hoặc các đường phân cách khác.

## File/module đã thay đổi

- src/web/static/css/landing.css: bỏ viền trên của steps ngay sau benefit-strip.
- src/web/static/landing.html: tăng cache version landing.css thành 20261016_single_divider_v1.
- docs/VPS_AI20K_HANDOVER.md: bàn giao bản phát hành.
- reports/landing-single-divider-tests.xml: bằng chứng test.

## Quyết định kỹ thuật và lý do

Dùng selector liền kề để chỉ sửa đúng ranh giới bị trùng, giữ border-top của features và FAQ. Overlay trên image hiện tại, không phát hành toàn checkout. Preflight so sánh HTML chỉ khác version CSS; CSS chỉ khác rule bỏ viền. Build năm file trong manifest nhưng index.html và hai asset chuyển cảnh giữ nguyên hash; thay đổi thực chỉ landing HTML/CSS.

## Kiểm thử

- .venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/logo-transition/divider-pytest --junitxml=reports/landing-single-divider-tests.xml: 4 passed, 2,19 giây. Trước import đặt LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local; booking/admission SQLite riêng trong .tmp/logo-transition.
- Script deploy py_compile đạt; preflight source chỉ khác đúng phạm vi HTML/CSS đạt.
- git diff --check đạt, có cảnh báo LF/CRLF ở file đã có thay đổi trước.

Không viết test mới cho một CSS override đơn giản; chưa kiểm tra browser trực quan. Không chạy toàn suite vì thay đổi trình bày, không gọi provider live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay API, DB, provider, auth, call controller, chuyển cảnh hoặc responsive. Giữ Caddy allowlist hiện có; chỉ dùng maintenance tạm để drain trước recreate Web. Worker và dịch vụ khác giữ nguyên. Không commit/push.

## Hạn chế còn lại và cách hoàn tác

Cần nghiệm thu trên trình duyệt thật; HTTP/hash không chứng minh hình ảnh. Rollback riêng Web về parrotgo:transition-both-20261016-2300 sau maintenance/drain, đợi healthy rồi mở lại, không restore DB. Backup/release tương ứng /home/nvuoc/parrotgo-backups/single-divider-20261016-2305 và /home/nvuoc/parrotgo-single-divider-20261016-2305. Giữ mọi thay đổi/bằng chứng có trước.

Phát hành hoàn tất: Web healthy, image parrotgo:single-divider-20261016-2305, ID sha256:d1b2efa7297f89e1fd58f4f7f4ffa6b620288b3928bc57bfe259de3ccaa00ee4. Maintenance xác nhận 503, admission 0 trước thay Web; đã gỡ maintenance sau health/hash. Hai HTML và ba CSS/JS trên HTTPS trả 200/hash khớp manifest, asset chuyển cảnh trên call cũng khớp; dashboard 200. JavaScript nghiệp vụ và image worker giữ nguyên. Bằng chứng [deploy](../../reports/landing-single-divider-deploy-result.json), [tests](../../reports/landing-single-divider-tests.xml). validate_report đạt.
