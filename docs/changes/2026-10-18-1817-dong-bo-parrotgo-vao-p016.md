# Đồng bộ ParrotGo mới nhất vào P-016

Thời điểm: 2026-10-18 18:17 (UTC+7). Tên file: `2026-10-18-1817-dong-bo-parrotgo-vao-p016.md`.

## Yêu cầu và mục tiêu

Cập nhật mã nguồn mới nhất từ E:/ParrotGo vào repo con P-016, tuân thủ cấu trúc và quy trình của P-016. Nguồn HEAD `3e7f4bfa97e9e4ad05eba1de89f5284d1d06b6fd`; P-016 trước đồng bộ HEAD `a2b830f98e2007c00df286fae6388ff7118fd71a`. Không commit/push hoặc triển khai.

## Hành vi trước và sau

P-016 giữ phiên bản cũ hơn. Sau đồng bộ có hộp công việc tổng đài viên, sửa/hủy đơn có audit, mã booking công khai và phục hồi tóm tắt theo quyền sở hữu, hỗ trợ sau đặt xe, cải tiến hội thoại/voice, giới hạn chi phí và landing mới như bản nguồn. Facade chuẩn P-016 vẫn trỏ cùng business logic và runtime.

## File/module đã thay đổi

Đồng bộ 160 file nguồn/test/tài liệu/cấu hình theo `reports/p016-sync/sync-manifest.json`; cập nhật README, WORKLOG, JOURNAL và quy tắc bỏ qua pytest XML. Các vùng chính: src/core, src/db, src/services, src/web, src/livekit_agent.py, tests, docs, deploy. Giữ cấu hình riêng pyproject.toml, requirements.txt, docker-compose.yml, CI, hooks, docs/guide, presentation và các facade agents/api/models/main. Giữ nguyên file người dùng chưa tracked `outputs/reports/2026-10-17-bao-cao-tong-hop-sua-doi-voice-va-hoi-thoai.md`.

## Quyết định kỹ thuật và lý do

Sao chép mã ứng dụng canonical từ working tree nguồn đã sạch, giữ phần tích hợp template. Giữ 5 test dùng fixture tests/fixtures thay vì reports/pilot-v4 để repo P-016 tự chứa dữ liệu kiểm thử. Hai script chỉ khác khoảng trắng được giữ bản P-016. Không sửa báo cáo lịch sử đã tồn tại; thêm báo cáo upstream còn thiếu. Loại bỏ khoảng trắng cuối dòng trong file code thay đổi để diff sạch. Không chép dữ liệu xuất người dùng, .env, DB, cache, dependency, outputs/reports cũ hoặc artifact trình chiếu/video. Bỏ liên kết video cục bộ không tồn tại trong bản đồ repo P-016.

## Kiểm thử

Chạy tại P-016 bằng .venv/Scripts/python.exe, LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PARROTGO_DISABLE_DOTENV=1; SQLite và basetemp trong .tmp/p016-sync. Pytest còn cách ly DB qua conftest.

- Toàn suite: `python -m pytest tests/ -q -p no:cacheprovider --basetemp=.tmp/p016-sync/pytest3`: 1589 passed, 34 failed, 1 warning trong 399.88 giây; log reports/p016-sync/pytest-final.log.
- 32 lỗi shell wrapper xuất hiện y hệt trên nguồn: chạy test_live_safety_gate.py, test_vietmap_auth.py, test_wrapper_key_sources.py bằng .venv nguồn được 22 passed, 32 failed; log source-wrapper-baseline.log. Môi trường Windows không chạy được bash wrapper như yêu cầu, không gọi provider live.
- Hai lỗi còn lại: voice controller test_filler_is_single_cached_playback_and_useful_audio_waits và test_unclear_interruption_does_not_commit_or_increment_fallback. Chạy lại riêng trong .venv P-016: 1 passed, 1 failed; chạy cả test_voice_controller.py: 37 passed, 1 failed. Test filler còn lỗi tại assert question_delivered sau sleep 5 ms. Cùng hai test trên nguồn bằng .venv nguồn: 2 passed; cùng code P-016 dùng ../.venv/Scripts/python.exe: 2 passed (voice-source-python.log). Kết quả cho thấy khác biệt môi trường/timing; chưa tuyên bố suite xanh và không sửa assertion.
- Lần chạy đầu bị lỗi collection do đường dẫn fixture upstream; đã giữ adaptation P-016. Lần tiếp theo thiếu thư mục cha basetemp gây 158 setup errors; đã tạo thư mục và chạy toàn suite lại, không dùng số liệu lần đó để nghiệm thu.
- Ruff strict facade và Ruff legacy toàn src/tests: passed. Ruff format facade: 11 files already formatted. 13/13 file tests/test_*.cjs chạy bằng Node: passed. git diff --check: passed.
- Đối chiếu mọi src/tests tracked nguồn: không thiếu file; chỉ 5 test khác nội dung có chủ đích do đường dẫn fixture (bỏ qua khoảng trắng).
- Chưa chạy CI Linux, trình duyệt thật, LiveKit/Azure/provider live hoặc deploy; đây là đồng bộ mã nguồn offline.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Giữ src.main:app và src.web.server:app cùng app/runtime, yêu cầu Python >=3.11 cùng dependency/dev config P-016. Các thay đổi tính năng upstream được mang sang nguyên trạng, gồm GET /api/customer/booking, key booking_reference thay booking_id ở booking_state và ACK kết quả, endpoint thao tác task/đơn và cấu hình voice mới trong .env.example. Client cũ có thể không ACK được booking_result; cần phục vụ đồng bộ asset mới. Không tự migrate DB, chỉnh .env thật, thay seed hoặc truy cập production. Đọc các báo cáo readiness P1/P2 và tài liệu chuyên đề đã đồng bộ để biết hợp đồng cụ thể.

## Hạn chế còn lại và cách hoàn tác

Suite hiện còn 32 lỗi môi trường shell và một test timing tái hiện trong .venv riêng P-016; một test timing khác chỉ lỗi ở lần toàn suite. Cần nghiệm thu lại CI Linux và ổn định môi trường voice riêng nếu muốn bộ kiểm thử xanh. Danh sách file đồng bộ trong manifest; bản trước của file ghi đè tại repo cha .tmp/p016-sync/backup. Hoàn tác riêng các file tracked trong diff của tác vụ về HEAD P-016 nêu trên và xóa chỉ những file mới thuộc manifest/báo cáo này; không reset/clean toàn repo và không đụng file chưa tracked có sẵn. README/WORKLOG/JOURNAL/.gitignore có thể phục hồi từ HEAD đã ghi. Báo cáo tương ứng được lưu ở cả repo nguồn và P-016.
