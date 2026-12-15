# Chuyển cảnh hai chiều landing và call

Thời điểm: 16/10/2026 22:56, giờ Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Bổ sung chiều call về landing và triển khai trong phạm vi yêu cầu deploy đã có của phiên.

## Hành vi trước và sau

Trước chỉ chặn link từ landing sang call. Sau các link logo, tìm hiểu và hướng dẫn trên call cũng dùng chuyển cảnh logo/xe/nền trắng. Query pg-transition=arrive thay cho việc chiếm hash, giữ nguyên hash hướng dẫn rồi cuộn đến mục sau chuyển cảnh. Tiếp tục nhận fragment cũ để tương thích tab đang mở. Localhost dùng /gioi-thieu khi về landing. Giữ mở tab mới/phím bổ trợ và reduced motion.

## File/module đã thay đổi

- src/web/static/js/page-transition.js: nhận diện hai chiều, giữ hash, dọn query khi tới, nhãn trạng thái chung.
- src/web/static/landing.html và index.html: version JS v2 để làm mới cache.
- tests/test_public_ui.py và tests/test_page_transition.cjs: kiểm tra asset và điều hướng.
- docs/REPO_GUIDE.md, docs/VPS_AI20K_HANDOVER.md: cơ chế hiện tại và bàn giao phát hành.
- reports/logo-transition-reverse-tests.xml: kết quả offline.

## Quyết định kỹ thuật và lý do

Giữ cơ chế chuyển cảnh qua document khác domain, không đổi routing/backend/auth. Dùng query để link #cach-su-dung không mất đích. Không can thiệp browser Back/Forward; đó tiếp tục dùng cơ chế lịch sử/bfcache của trình duyệt. Vẫn giữ dọn overlay khi pageshow từ bfcache.

## Kiểm thử

- node --check src/web/static/js/page-transition.js: đạt.
- node tests/test_page_transition.cjs: 7 kiểm tra đạt, gồm hai chiều, hash hướng dẫn, hai chiều localhost, Ctrl-click, tab mới và link ngoài. Lần chạy đầu lỗi fixture vì options.target ghi đè event.target; sửa fixture, không sửa assertion để bỏ qua lỗi.
- .venv/Scripts/python.exe -m pytest tests/test_public_ui.py -q -p no:cacheprovider --basetemp=.tmp/logo-transition/reverse-pytest --junitxml=reports/logo-transition-reverse-tests.xml: 4 passed, 1,57 giây. Biến môi trường trước import: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, APP_ENV=local; SQLite riêng dưới .tmp/logo-transition.
- Script deploy py_compile đạt. Không chạy lại toàn suite vì chỉ frontend, không provider live. Chưa nghiệm thu trực quan browser/mobile hoặc audio.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API/DB/provider/controller. Phát hành overlay bốn file trên base transition-ui-20261016-2245, chỉ khác hai HTML ở version JS, CSS giữ nguyên. Caddy allowlist đã có, không đổi cấu hình cuối. Không commit/push. Image đích parrotgo:transition-both-20261016-2300; tag là định danh release, không phải giờ hoàn tất. Có backup, chặn phiên mới, drain, health/hash và hoàn tác khi lỗi như lượt phát hành trước.

## Hạn chế còn lại và cách hoàn tác

Hai domain vẫn cần tải document, chưa phải SPA không reload; cần nghiệm thu chuyển động trên thiết bị thật. Rollback Web về parrotgo:transition-ui-20261016-2245 sau maintenance/drain 0, đợi healthy rồi mở lại, giữ worker và DB. Backup /home/nvuoc/parrotgo-backups/transition-both-20261016-2300, release /home/nvuoc/parrotgo-transition-both-20261016-2300. Không reset workspace hoặc restore DB.

Kết quả deploy: ready, Web healthy trên image parrotgo:transition-both-20261016-2300, ID sha256:791acd4c5ed39e0eaee1e87bbf48a0942899d1d7ca291a02851bd3b23add97c7. Maintenance 503 và admission 0 trước thay Web, sau rollout đã mở lại. Hai HTML và asset HTTPS trên cả hai domain trả 200/hash khớp; dashboard 200; call /dashboard và landing /api/health giữ 404. JavaScript nghiệp vụ không đổi; worker, RAG, Redis, Caddy/app khác không restart. Bằng chứng [deploy result](../../reports/logo-transition-reverse-deploy-result.json). git diff --check và validate_report đạt. Chưa có kiểm chứng hình ảnh thực tế, không coi HTTP/hash là bằng chứng hoạt ảnh mượt.
