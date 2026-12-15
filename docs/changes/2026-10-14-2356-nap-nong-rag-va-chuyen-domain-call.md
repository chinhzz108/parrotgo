# Nạp nóng RAG và chuyển domain trang gọi

Thời điểm: 2026-10-14 23:56, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Thực hiện kế hoạch service RAG dùng chung đã warm, theo dõi JSON FAQ operator và chuyển trang gọi sang call.parrotgo.me, domain cũ thành landing. Người dùng chọn JSON nguồn chuẩn, xóa FAQ là thu hồi, dùng landing có sẵn; xác nhận đã cấu hình Google origin/callback mới và cho phép chuyển VPS sau kiểm thử. Không commit/push.

## Hành vi trước và sau

Trước: Chroma và ONNX khởi tạo khi hỏi lần đầu trong từng process; bootstrap chỉ nạp xuống đĩa, prewarm voice chưa gọi RAG. FAQ cập nhật bằng ghi Chroma riêng và restart; domain cũ là trang gọi, call chưa có Caddy block.

Sau: service một process giữ model/index, Web/worker dùng HTTP adapter, startup/prewarm chờ ready. Watcher hash hai lần đọc ổn định, build collection riêng, warm, atomic manifest và active swap; query đang chạy giữ revision cũ. File lỗi, build lỗi hoặc lỗi ghi manifest giữ bản tốt gần nhất. Giữ active/previous, dọn retired khi hết query và orphan khi startup. Cùng revision lỗi được retry sau 30 giây. File thiếu/rỗng/ID trùng bị từ chối; approved=false thu hồi. Image đóng gói ONNX, kiểm tra cache để không tải lúc query.

CLI service mode merge nguồn dưới khóa, atomic write, chờ đúng revision ready tối đa 60 giây; lỗi service không fallback local. Công cụ migration xuất FAQ cũ, giữ dữ liệu operator khi trùng seed, giữ FAQ ngoài seed. Landing gốc domain cũ, CTA tới call; call giữ API khách/private guard; dashboard giữ gốc. Backend `/` và `/gioi-thieu` giữ tương thích local.

## File/module đã thay đổi

- `src/services/rag_runtime.py`, `rag_client.py`, `src/rag_server.py`: snapshot/model lifecycle, watcher, API nội bộ search/ready và transport. `src/db/chroma_client.py`: routing service, chặn mở kho production trực tiếp. `embedding_adapter.py`: warmup và cache packaged.
- `src/config.py`, `src/web/runtime.py`, `src/livekit_agent.py`, `src/cli/data.py`, `rag_source.py`: cấu hình, readiness gating, atomic source CLI và migration. `scripts/benchmark_rag_startup.py`: benchmark ONNX cache-only, thư mục `.tmp` mới.
- Dockerfile/Compose/Caddy/autodeploy, `.env.example`, `.gitignore`, `.dockerignore`: service riêng, cache, domain, health, maintenance đúng call và loại nguồn operator khỏi Git/image. Landing có CTA/canonical/share URL mới.
- `tests/test_rag_service.py`: watcher/revision/concurrency/migration/API/failure. Các tài liệu kiến trúc/repo/operations/deployment/autodeploy/VPS và `docs/RAG_SERVICE.md` đã cập nhật. Không sửa báo cáo lịch sử.

Thay đổi giao diện/dashboard và báo cáo có sẵn trước tác vụ được bảo toàn. Image triển khai chứa mã UI hiện có trong working tree, bao gồm landing chưa commit; không xóa file audio/output/evidence của người dùng.

## Quyết định kỹ thuật và lý do

Một chủ sở hữu Chroma/model tránh nhiều process giữ bản index khác nhau hoặc nạp nhiều model. Snapshot theo collection tránh sửa index đang trả lời; manifest có hash nguồn và embedding config, fsync file/directory và atomic replace. Backend nội bộ không publish/proxy RAG; HTTP khách, reducer, admission, booking schema và commit guard giữ nguyên. RAG vẫn persistent, không chuyển thành kho chỉ trong RAM. Local không có URL giữ API Chroma/CLI cũ.

Migration giữ policy operator; không tự đồng bộ mọi seed sau nâng image. Kiểm tra VPS phát hiện FAQ giá v2 thiếu scoped metadata. Đối chiếu canonical_answer, approved và source trùng seed rồi cập nhật riêng `faq_fares_and_pricing` bằng CLI để bổ sung scope/câu hỏi v3; 29 FAQ khác giữ nguyên. Thao tác này đồng thời kiểm chứng watcher production không cần restart.

## Kiểm thử

Môi trường offline trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `RAG_SERVICE_URL=''`, `PERSISTENT_DB_PATH=.tmp/rag-service/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/rag-service/admission.sqlite3`. Dùng Python `.venv`, Chroma fixture riêng, cache ONNX sẵn có; không gọi provider live trong test.

- Lượt đầu targeted: 7 đạt, 35 lỗi setup vì chưa tạo thư mục cha basetemp; đã tạo `.tmp/rag-service`. Lượt thứ hai: 41 đạt, 1 lỗi fixture đưa hai policy giống vector/topic nên bị bộ lọc ambiguous; sửa fixture policy custom khác topic, giữ assertion đáp án.
- `.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/rag-service/pytest-full-final --junitxml=reports/rag-service-full-final.xml`: **380 đạt, 0 lỗi**, 108.66 giây; hai deprecation google-genai/Chroma. Lượt full trước bổ sung hai failure-path: 378 đạt, 0 lỗi, 119.10 giây.
- Test RAG cuối riêng: `pytest tests/test_rag_service.py -q -p no:cacheprovider --basetemp=.tmp/rag-service/pytest-final-target --junitxml=reports/rag-service-targeted-final.xml`: **14 đạt**, 7.14 giây. Gồm manifest lỗi disk, collection thiếu khi restart, stale build, query pin snapshot, deleted/revoked FAQ, invalid/missing file, API disabled, transport timeout, migration và CLI revision confirmation.
- `node tests/test_dashboard_events.cjs`, `test_dashboard_refresh.cjs`, `test_dashboard_customer.cjs`, `test_customer_account.cjs`, `test_dashboard_actions.cjs`: lần lượt 7, 8, 11 kiểm tra; 10 và 5 nhóm đạt. Compose production/base+dashboard `config --quiet` đạt. Caddy production validate trong container tạm network none đạt; validate/reload Caddy host sau merge đạt. `git diff --check` không lỗi whitespace.
- `python scripts/benchmark_rag_startup.py --work-dir .tmp/rag-service/benchmark-local`: startup 30.03 giây gồm build 29.17 giây; open 278 ms, model 527 ms, embedding 44 ms, warm query 2.73 ms. Query đầu sau ready 93.9 ms, sau 74.6/133.1 ms. Bằng chứng `reports/rag-service-benchmark-local.json`.
- Image VPS Python 3.11: test RAG/retrieval/public UI trong Docker `--network none`, DB/Chroma tạm: **30 đạt**, 28.74 giây (`reports/rag-service-image-tests.xml`). Benchmark image cuối: startup 15.28 giây, query đầu 95.9 ms, sau 113.2/79.5 ms; `reports/rag-service-image-benchmark.log`.
- VPS: 13 kiểm tra HTTP và callback OAuth đạt: landing/css 200, API/app.js trên landing 404; call/health 200, private/testing/docs 404; dashboard gốc 200, `/dashboard` 302; token POST JSON `{}` trên call 401, landing 404. Login 303 có redirect_uri call đúng. Script verification ban đầu dùng POST thiếu body nên 422, và chưa tính status 303; đã sửa phép kiểm tra theo route hiện có, không sửa API.
- RAG VPS sau cập nhật source: revision đổi từ `503ddc6c...` sang `bf1e3fbf...`, ready, không restart Web/worker; giá chung/4/7 chỗ đạt, truy vấn lần lượt 83.6/84.1/82.2 ms. Image audio `check-audio` đạt. Web/RAG/Redis healthy, agent chạy hơn 6 phút; RAM khả dụng 1593 MiB/3912 MiB, không swap. Bằng chứng JSON trong reports.

Chưa nghiệm thu Google login hoàn chỉnh, mic/STT/TTS hai chiều, operator/callback/booking thật, hoặc hình ảnh năm viewport. CUA inventory không có browser/app và IAB trả Browser is not available; HTTP/DOM không thay thế nghiệm thu hình ảnh hoặc audio. Worker Running không chứng minh cuộc gọi live.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Thêm API nội bộ `/search`, `/ready`, cấu hình URL/source/poll/timeout; không đổi HTTP nghiệp vụ khách, DB schema, seed hoặc provider. Cookie host-only nên khách đăng nhập lại trên call; account/booking/history không thay đổi.

VPS đã triển khai thủ công image local `parrotgo:rag-call-20261014`, ID `sha256:298c931387f9874bc616ba3b8219e0569d54fd78fe8faccfad0d04f176445333`. Source context riêng `/home/nvuoc/parrotgo-rag-release-20261014`; không pull/commit/push Git. Backup trước chuyển đổi `/home/nvuoc/parrotgo-backups/rag-call-20261014-234859`, directory 0700, gồm cấu hình/secret chỉ trên host, Chroma sau dừng reader/writer và SQLite backup integrity đạt. Không migration booking. Đã drain admission, chuyển 30 FAQ, giữ Caddy/app/domain khác.

Host Compose/.env/Caddy/poller/config được cập nhật; `customer_host=call.parrotgo.me`. Timer autodeploy **inactive có chủ đích** để GHCR deploy-main cũ không ghi đè image local. `.gitignore` VPS được append riêng data/rag, có backup và giữ dòng ignore Compose cũ. Nguồn operator và runtime DB không nằm trong image/Git; không đưa secret/transcript khách vào evidence.

## Hạn chế còn lại và cách hoàn tác

Cần người dùng nghiệm thu Google và một cuộc gọi thực. Sau review/commit/push do người dùng yêu cầu và GHCR promote bản mới, kiểm tra deploy-main chứa service RAG rồi bật lại timer. Không bật timer với tag GHCR cũ; host checkout hiện chưa chứa toàn bộ mã source mới. Không coi image local là bản phát hành GHCR.

Hoàn tác nội dung bằng restore JSON nguồn và chờ watcher ready. Rollback kiến trúc: maintenance, drain, dừng service mới, giữ dữ liệu hiện tại, phục hồi Chroma/config/Compose/image/domain/poller từ backup đồng bộ; không rollback booking SQLite tự động. Image cũ trước chuyển đổi là `ghcr.io/nvuoc/parrotgo@sha256:bed30bb133bc4e87f6a4d5abba7a080adf9bc9b16f211e6bf7538f70b8ae831a`. Giữ báo cáo và bằng chứng, bảo toàn diff UI/user có sẵn khi hoàn tác repo. Chi tiết lệnh/đường dẫn ở RAG_SERVICE.md và VPS_AI20K_HANDOVER.md.
