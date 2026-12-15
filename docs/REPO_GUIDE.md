# Bản đồ repo ParrotGo

Tích hợp code từ nhánh khác và mở PR mới: [hướng dẫn PR và merge](PR_MERGE_GUIDE.md).

Lớp hiểu toàn lượt bằng model: [MODEL_UNDERSTANDING](MODEL_UNDERSTANDING.md), `src/services/nlu/model.py`, test `test_model_understanding.py`. `NLU_ENGINE=model_v2` là opt-in cho phiên mới; mock phải có fixture có cấu trúc, không dùng parser ngôn ngữ legacy. Không bật production trước khi đáp ứng gate nghiệm thu trong tài liệu.

Đây là hướng dẫn **hiện trạng**, dành cho coding agent và người phát triển. Đọc [AGENTS.md](../AGENTS.md) trước khi sửa, rồi [kiến trúc](ARCHITECTURE.md) và tài liệu chuyên đề phù hợp. Báo cáo trong [docs/changes](changes/) ghi các tác vụ đã thực hiện; đề xuất trong phần hạn chế không phải tính năng đã triển khai.

## Mục tiêu và giới hạn

ParrotGo là MVP trợ lý đặt xe bằng hội thoại tiếng Việt, dùng chung Core LangGraph cho CLI, Web chat và worker thoại LiveKit. Hệ thống thu thập/xác nhận địa chỉ, loại xe, giờ đón, hành khách, điểm dừng và ghi chú; hỗ trợ hỏi đáp trạng thái, tư vấn đặt xe và FAQ RAG.

Phạm vi phục vụ toàn quốc Việt Nam; chỉ đặt ô tô bốn/bảy chỗ. Địa chỉ vẫn cần được xác minh và khách xác nhận; thiếu tỉnh/thành được hỏi rõ khi cần. Xem [phục hồi tên và tối ưu thoại](VOICE_UPGRADE.md) và [chốt booking](BOOKING_COMPLETION.md). Booking được ghi trong SQLite, chưa có tích hợp điều phối tài xế production. Web giữ phiên trong RAM, phù hợp một Uvicorn worker. Web/LiveKit chia sẻ mặc định bốn chỗ admission; với tài khoản khách mới, admission còn giữ một lease duy nhất theo account_id. Định danh là cặp tên/số tự khai, không xác minh người thực.

## Bản đồ module

| Khu vực | Trách nhiệm và điểm vào |
|---|---|
| `src/config.py` | Pydantic Settings, mode/provider, đường dẫn và giới hạn |
| `src/core/` | Schema state, validators, thời gian, graph và edges |
| `src/core/nodes/` | Tám bước hội thoại; reducer cập nhật slots, persistence ghi giao dịch |
| `src/services/nlu/` | Rules, mock parser, prompt, lỗi, request provider và điều phối extraction |
| `src/services/maps/` | Fixture mock, chuẩn hóa địa chỉ, ứng viên và Vietmap client |
| `src/addressbridge/`, `services/addressbridge_runtime.py` | Gợi ý địa chỉ Hà Nội/alias sau cờ `ADDRESSBRIDGE_MODE`; [tài nguyên và nghiệm thu](ADDRESSBRIDGE.md) |
| `src/services/vietmap_v4.py` | Autocomplete/Place V4, cache và kiểm tra dữ liệu provider |
| `src/services/` còn lại | Address refinement/dialogue, service area, FAQ, tư vấn xe, TTS/voice, latency, admission và cache |
| `src/db/` | SQLite DAL, cache catalog địa danh, Chroma và embedding |
| `src/db/dashboard_store.py`, `dashboard_migrations.py` | Dashboard SQLite, migration tường minh v5, claim/nháp/callback/outbox; xem [hướng dẫn](DASHBOARD.md) |
| `src/cli/` | `SessionRunner`, CLI tương tác, nạp/kiểm tra dữ liệu và bootstrap FAQ |
| `src/livekit_agent.py` | Worker LiveKit, STT/TTS và vòng đời job thoại |
| `src/web/` | Factory ứng dụng, runtime, schema/presentation, router sessions/LiveKit/TTS/health/pages và static UI |
| `src/web/static/landing.html`, `css/landing.css` | Landing công khai tại `/gioi-thieu`, không khởi tạo phiên gọi; `/` vẫn là trang gọi xe |
| `src/testing/` | Công cụ nghiệm thu, lưu bằng chứng, replay CLI/offline và API `/testing` |
| `tests/` | Test hành vi nghiệp vụ, concurrency, API, provider mock và quy trình báo cáo |
| `scripts/` | Kiểm tra provider/RAG, benchmark, xuất tài liệu và kiểm tra báo cáo |
| `data/seed_data/` | Seed có chủ đích; `data/` còn chứa snapshot và database runtime |
| `docs/` | Tài liệu hiện trạng/chuyên đề; `docs/changes/` là báo cáo thay đổi |
| `reports/`, `outputs/` | Bằng chứng kiểm thử và artifact bàn giao; không phải code ứng dụng |
| `video/parrotgo-intro/` | Dự án Remotion riêng: video giới thiệu Full HD 60 fps, kịch bản và lệnh dựng tại [README](../video/parrotgo-intro/README.md); video render, audio và bản quay chỉ lưu cục bộ, được Git bỏ qua |
| `.github/` | CI báo cáo, mẫu PR và workflow xuất bản image Docker |

Các import cũ qua `llm_extractor.py` và `vietmap_client.py` được giữ bằng facade; singleton map vẫn chỉ có một instance. Không import `server.py` từ router. Dependency provider HTTP chung vẫn ở `provider_clients.py`, không sao chép transport pool khi sửa NLU.

Giao diện gọi dùng `style.css` cùng `ui-refresh.css`; dashboard dùng `dashboard.css` cùng `dashboard-refresh.css`. Các lớp refresh tổ chức bố cục responsive và thứ bậc thao tác, giữ ID DOM cho handler hiện có. Kiểm tra frontend bằng các `tests/test_dashboard_*.cjs`, `tests/test_customer_account.cjs`; route landing và cấu trúc HTML bằng `tests/test_public_ui.py`.

Giao diện Garden dùng xanh lá/trắng và nền pastel: landing có hội thoại minh họa bằng HTML/CSS và năm cảnh hai tầng (hội thoại / xử lý bên trong). Từ 960 px, hai phần đặt cạnh nhau trong khung ngang, tiêu đề ở trên; dưới 960 px tiếp tục xếp dọc. `motion.js` đồng bộ transcript, khối nhận thông tin, mũi tên chuyển tiếp và kết quả trên timeline 14–16 giây, tự lặp sau 1,2 giây giữ kết quả khi còn trong viewport; chỉ một cảnh chạy khi ít nhất 50% khung hiện trong màn hình, dừng khi ẩn tab hoặc ra ngoài vùng nhìn, không có nút điều khiển; nội dung cố định trong khối, không có thẻ chữ di chuyển đè sơ đồ. Dòng sáng và hạt tín hiệu chỉ chạy trong khe nối 650 ms; node có icon, viền nhận và nhịp xử lý theo cùng timeline. Luồng zíc-zắc bắt đầu trên trái, sang phải, xuống, sang trái, xuống rồi sang phải; khối đang xử lý sáng rõ. Không còn mũi tên nối khối cuối về hội thoại. Reduced-motion hoặc không có JavaScript vẫn đọc được sơ đồ tĩnh; không tạo phiên. Xem [báo cáo minh hoạ luồng xử lý](changes/2026-10-18-0647-minh-hoa-luong-xu-ly-landing.md). Sửa nội dung trong `landing.html`, hiệu ứng và responsive trong `landing.css`. Trang gọi có vùng hướng dẫn và biểu mẫu riêng trên desktop; mobile ưu tiên biểu mẫu/hội thoại. Biểu mẫu dùng chung hai ô tên/số cho production và local, chỉ có nút Bắt đầu cuộc gọi, không còn bước đăng nhập riêng hoặc radio nói/nhập. `customer_account.js` cung cấp `window.pgPrepareCall()` để kiểm tra dữ liệu và tự nhận diện bằng API contact hiện có; trả thông tin hoặc null nếu biểu mẫu chưa hợp lệ, ném lỗi khi nhận diện thất bại. `app.js` khóa thao tác trong lúc chuẩn bị, gọi micro mặc định và cung cấp nút chuyển sang nhập chữ nếu mở micro thất bại. Số được chuẩn hóa theo backend rồi kiểm tra đúng 10 chữ số, bắt đầu bằng 0. Chuyển cảnh nội bộ 420–480 ms chạy song song với kết nối, tôn trọng reduced-motion; chuyển cảnh landing giữ riêng. Trạng thái cuộc gọi tiếp tục lấy từ class `speaking/listening/thinking`, kết quả chỉ xuất hiện sau booking commit. Xem [báo cáo luồng bắt đầu](changes/2026-10-17-0328-lam-gon-bat-dau-cuoc-goi.md) về kiểm thử và giới hạn nghiệm thu hình ảnh.

Logo tab khai báo trong HTML landing/call/dashboard, dùng SVG hiện có và ICO dự phòng; icon Apple dùng PNG. Metadata chia sẻ nằm trực tiếp trong head landing/call, trỏ ảnh công khai `static/images/parrotgo-social-v1.png` (1200×630). Khi đổi ảnh, dùng tên phiên bản mới và cập nhật URL metadata để hỗ trợ làm mới cache nền tảng chia sẻ. Kiểm tra HTTP, loại ảnh và kích thước bằng `tests/test_public_ui.py`; preview Zalo cần nghiệm thu riêng sau phát hành.

Domain landing giới hạn asset bằng `@assets` trong hai `deploy/Caddyfile*`. Thêm/đổi ảnh cần cập nhật allowlist và Caddyfile host, validate/reload; push image không tự đổi cấu hình Caddy trên VPS. Kiểm tra HTTP công khai qua domain landing, ngoài test backend.

## Tra cứu tác vụ → code → test

| Yêu cầu | Đọc/sửa | Kiểm thử chính |
|---|---|---|
| Trích xuất ý định/slot, provider | `nlu/`, `fast_extract.py`, node extractor | `test_cerebras_nlu.py`, `test_nlu_recovery.py`, `test_latency_optimization.py` |
| Địa chỉ, POI, ngõ/ngách | `maps/`, `vietmap_v4.py`, `map_resolver.py`, address refinement | `test_poi_catalog.py`, `test_address_refinement.py`, `test_candidate_filter.py`, `test_candidate_speech.py` |
| Xác minh ứng viên địa chỉ, giữ số nhà, đọc lại tên POI (cờ `ADDRESS_VERIFICATION_ENABLED`) | `address_verification.py`, `map_resolver.py`, `vietmap_v4.py`, `driver_address.py` | `test_address_reliability.py` |
| An toàn xác minh địa chỉ PR-06M: đối chiếu lời khách (số nhà, ngõ/ngách, thực thể cha/con, dấu, tên đường), `unverified_detail`, chặn booking địa chỉ chưa xác minh | `address_verification.verify_result`, `map_resolver.py`, `core/validators.address_unverified`, `core/nodes/persistence.py` | `test_address_safety_pr06m.py` (replay `tests/fixtures/vietmap_live_replay_pr06l.json`) |
| Đo chất lượng địa chỉ (offline, chỉ ghi `.tmp/`) | `eval/address/` ([README](../eval/address/README.md)) | `test_address_eval.py` |
| Chính sách đặt xe/tư vấn | reducer, action policy, booking suggestions, vehicle advice | `test_booking_suggestions.py`, `test_latency_booking.py` |
| FAQ/RAG | `qa_dispatcher.py`, Chroma, embedding adapter, `rag_runtime.py`, `rag_client.py`, JSON nguồn | `test_rag_retrieval.py`, `test_rag_service.py`; [runbook](RAG_SERVICE.md) |
| API/session/admission | `web/runtime.py`, router sessions/LiveKit, `admission.py` | `test_admission.py`, `test_web_contract.py` |
| Lời thoại, ngắt lời/TTS | templates, voice controller, worker, router TTS | `test_voice_controller.py`, `test_voice_streaming.py` |
| Nhiều ý, nghe lại, một quyết định mỗi lượt | utterance, response planner, NLU/QA/reducer; [hành vi hội thoại](CONVERSATION_BEHAVIOR.md) | `test_conversation_experience.py`, test booking suggestions/voice/web contract |
| Công cụ nghiệm thu/replay | `src/testing/` | `test_acceptance_tool.py`, `test_offline_replay.py` |
| Quy trình báo cáo | script validator, workflow, mẫu | `test_change_reports.py` |
| Dữ liệu dashboard/claim/nháp/outbox | `db/dashboard_store.py`, `db/dashboard_migrations.py`, `cli/dashboard.py` | `test_dashboard_store.py` |
| Dashboard API/đăng nhập/booking/worker | `web/routes/dashboard.py`, `services/dashboard_*`, `cli/dashboard_demo.py` | `test_dashboard_api.py`, test voice/admission/web contract |
| Hộp công việc tổng đài viên: đơn mới, yêu cầu sau đặt xe, giao việc, ghi chú, lịch sử | `db/operator_tasks.py`, route `/api/dashboard/tasks*`, `static/js/dashboard_tasks.js`; tạo task trong cùng giao dịch booking | `test_sprint04_operator_tasks.py`, `test_dashboard_tasks.cjs` |
| Vòng đời đơn do tổng đài viên: sửa, hủy, từ chối yêu cầu; audit `operator_booking_changes`; tóm tắt cho khách | `services/booking_operations.py`, `services/customer_booking.py`, action `/api/dashboard/tasks/{id}/modify_booking`, `cancel_booking`, `reject_request` | `test_readiness_p2.py`, `test_dashboard_booking_lifecycle.cjs` |
| Tài khoản khách, khóa, chỉ số, nghe trực tiếp/IP | `services/dashboard_admin.py`, `request_metadata.py`, `web/routes/admin.py` | `test_account_admin.py`, `test_dashboard_admin.cjs` |

Kiểm thử văn bản đối kháng, CLI/Python API, oracle và baseline: [TEXT_ROBUSTNESS.md](TEXT_ROBUSTNESS.md). Package `src/testing/robustness/` giữ DB/cache thử riêng, không thay reducer hoặc API HTTP.

## Cài đặt và chạy

PowerShell tại root repo:

```powershell
.\setup_env.ps1
.\.venv\Scripts\python.exe -m src.cli.runner --phone 0900000000 --name "Khách thử"
.\.venv\Scripts\python.exe -m src.web.run
.\.venv\Scripts\python.exe -m src.livekit_agent dev
```

Setup script tạo `.venv`, tạo `.env` nếu thiếu, cài dependency và chạy test; kiểm tra kết quả thay vì giả định mọi máy đều đạt. Cài thủ công: `python -m venv .venv`, cài `requirements.txt`, sau đó `pip install -e . --no-deps`. Linux dùng `.venv/bin/python` và `setup_env.sh`.

`run_demo.ps1`, `run_web.ps1`, `run_livekit.ps1` là launcher hỗ trợ Windows. Điểm ASGI dùng trong Docker là `src.web.server:app`; CLI/worker vẫn dùng package `src`. Không đổi tên package trong refactor thông thường.

Chạy thử LiveKit local không đăng nhập Google: `./run_livekit.ps1 -Offline` (thêm `-NoBrowser` nếu không muốn mở trình duyệt). Chế độ này chỉ nhận HostIP loopback, đặt `APP_ENV=local`, tắt customer auth/dashboard, dùng LLM/maps mock, tắt RAG và tách SQLite vào `.tmp/livekit-offline/`. Biến môi trường được áp dụng trước khi khởi động Web/worker và khôi phục khi launcher kết thúc; không sửa `.env`. LiveKit STT/TTS vẫn cần dịch vụ giọng nói, nên đây không phải chế độ thoại hoàn toàn không có mạng. Bỏ `-Offline` để dùng cấu hình hiện có.

Nghiệm thu: mở `/testing`, hoặc `python -m src.testing.cli --help`. `./run_demo.ps1 -AutoTest` chạy kịch bản CLI và lưu báo cáo trong `reports/acceptance/`; `-ReplayRun RUN_ID` dựng lại bằng chứng từ transcript. Xem [hướng dẫn nghiệm thu](ACCEPTANCE_TESTING.md).

## Cấu hình và dữ liệu

- `.env.example` là danh sách cấu hình; `.env` chứa giá trị máy triển khai, không đưa vào Git.
- `LLM_MODE`: `mock`, `gemini`, `groq`, `cerebras`. `MAP_MODE`: `mock`, `live`. Khai báo rõ mode khi chạy offline; nếu có key mà chưa khai báo mode, Settings có thể bật live.
- `RAG_ENABLED`, `CHROMA_DATA_DIR`, `RAG_SERVICE_URL`, `RAG_SOURCE_PATH` và cấu hình embedding điều khiển FAQ. Chỉ FAQ approved, phù hợp scope và đủ độ liên quan được dùng; JSON nguồn là chuẩn trong service mode, watcher xuất bản revision đã warm.
- `PERSISTENT_DB_PATH` là SQLite booking/transcript; `ADMISSION_DB_PATH` là SQLite chia sẻ chỗ Web/voice. Không dùng biến `DB_PATH` để cấu hình booking DB.
- Catalog dùng `GEO_DATA_PATH` trỏ snapshot; runner nạp snapshot khi khởi động hoặc seed nếu trống. Khởi động phiên/process mới để nhận dữ liệu mới.
- FAQ seed nằm ở `data/seed_data/policy_faqs.json`; danh mục POI hiện có không có nghĩa mọi địa chỉ đã được xác minh trong phạm vi phục vụ.

Lệnh quản lý dữ liệu, chạy bằng interpreter môi trường đã cài:

```powershell
python -m src.cli.data validate-places --input data/seed_data/places.json
python -m src.cli.data upsert-places --input data/seed_data/places.json
python -m src.cli.data validate-faq --input data/seed_data/policy_faqs.json
python -m src.cli.data upsert-faq --input data/seed_data/policy_faqs.json
python -m src.cli.data export-places --output data/snapshot_places.json
```

Các lệnh upsert ghi dữ liệu; chỉ chạy vào DB mong muốn. Test cần đường dẫn riêng, không chạy upsert vào DB production để “chuẩn bị test”.

## Kiểm thử và benchmark

```powershell
New-Item -ItemType Directory -Force .tmp/checks | Out-Null
$env:LLM_MODE = 'mock'
$env:MAP_MODE = 'mock'
$env:RAG_ENABLED = 'false'
$env:PERSISTENT_DB_PATH = "$PWD/.tmp/checks/bookings.sqlite3"
$env:ADMISSION_DB_PATH = "$PWD/.tmp/checks/admission.sqlite3"
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/checks/pytest-run
.\.venv\Scripts\python.exe -m pytest tests/test_admission.py tests/test_voice_streaming.py -q
```

`tests/conftest.py` tự cách ly môi trường trước khi import `src`: đặt `PARROTGO_DISABLE_DOTENV=1` (bỏ qua `.env` ở `load_dotenv`, `Settings` và AddressBridge), xóa biến có trong `.env.example`/`deploy/production.env.example` và mọi key/secret kế thừa từ shell, ép LLM/map mock, RAG/dashboard/customer auth tắt và đặt DB/Chroma/snapshot trong `.tmp/pytest-env/<pid>/`. Socket ra ngoài loopback bị chặn, trừ host tải model ONNX khi cache trống; `PARROTGO_TEST_ALLOW_NETWORK=1` chỉ dùng khi cố ý. Vì vậy lệnh ngắn `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/checks/pytest-run` (macOS/Linux: `.venv/bin/python`) đã đủ; các biến ở trên vẫn tương thích nhưng không bắt buộc. Ngoài pytest, ứng dụng nạp `.env` như cũ.

`--basetemp` là thư mục riêng cho mỗi lần chạy và pytest có thể xóa nội dung bên trong. Không trỏ tới thư mục có dữ liệu cần giữ. Các biến trên áp dụng cho shell hiện tại; dùng shell riêng cho test để không mang mode mock sang phiên demo live.

Test RAG bật cấu hình cần thiết bằng fixture và tạo Chroma riêng; model embedding lần đầu có thể cần tải. Nếu không có cache, ghi phần chưa xác minh. Không gọi mạng live để bù kết quả thiếu.

Benchmark offline: `python scripts/benchmark_voice_latency.py --baseline COMMIT --samples 12`; chọn commit còn chứa implementation NLU cũ khi so sánh trước refactor. `scripts/benchmark_latency.py`, `check_nlu_provider.py`, `check_provider_models.py`, `live_demo_check.py` và `check_rag.py` có thể dùng cấu hình/key/dữ liệu thật; xem nội dung và `--help` nếu hỗ trợ trước khi chạy.

## Vận hành và chẩn đoán

- Tự động CI → GHCR → VPS ai20k: [thiết lập một lần và phục hồi](AUTODEPLOY_AI20K.md), `deploy/autodeploy.py`, timer systemd và workflow `docker-publish.yml`. Tag `deploy-main` chỉ được quảng bá sau test/build/audio đạt; lỗi sau maintenance cần xử lý trước resume.

- VPS `nvuoc@ai20k`: đọc [hồ sơ cấu hình và bàn giao thực tế](VPS_AI20K_HANDOVER.md) trước khi hướng dẫn triển khai hoặc sửa lỗi VPS. Có đường dẫn, container/network/Caddyfile đã xác nhận, trạng thái cuối phiên và lệnh tiếp tục; phân biệt bằng chứng lịch sử với runtime hiện tại.

- Tài khoản tên/số, nhập chữ/xuất ZIP/nâng VPS GHCR: [runbook](DEPLOYMENT_VPS.md), `customer_auth.py`, `dashboard_text.py`, `dashboard_export.py`, `dashboard_history.py`, `tests/test_production_features.py`. Migration mới nhất v5; xem [checkpoint, delivery và phục hồi](AGENT_RESILIENCE.md). Backup/migration tường minh và thử tương thích trước rollback image.

- Docker: chuẩn bị JSON nguồn trước lần chuyển đổi, rồi `docker compose up -d --build`; RAG service ready trước Web/worker. Xem [RAG service, domain và rollback](RAG_SERVICE.md), [vận hành Docker và FAQ](OPERATIONS.md).
- SQLite: busy timeout, bật/tắt WAL có kiểm soát, backup/restore khi DB ở WAL: [SQLITE_OPERATIONS.md](SQLITE_OPERATIONS.md), `src/db/sqlite_config.py`, `python -m src.cli.sqlite_ops`; test `test_sqlite_concurrency.py`, benchmark `scripts/benchmark_sqlite_concurrency.py` (chỉ DB trong `.tmp/`).
- HTTP 429: kiểm tra admission, heartbeat và `Retry-After`; không tăng worker Web vì phiên còn trong RAM.
- Lỗi NLU live: kiểm tra mode/key/model/timeout và mã lỗi ổn định; không chuyển sang mock để che lỗi.
- FAQ không trả lời: kiểm tra RAG enabled, collection, manifest embedding, approved/source/version và scope.
- Địa chỉ không đúng: xem raw, refinement, kết quả Vietmap và confirmation; không bỏ qua xác nhận hoặc danh sách tỉnh phục vụ.
- Voice chậm/ngắt sai: xem [độ trễ](VOICE_LATENCY.md) và [ngắt lời](VOICE_INTERRUPTION.md), kiểm tra latency breakdown.

## Báo cáo và tình trạng kiểm thử

Xem [mẫu báo cáo](changes/TEMPLATE.md) và [quy trình CI](CHANGE_REPORTS.md). Không dùng số test trong tài liệu lịch sử để kết luận code hiện tại đã đạt.

Tài khoản contact ổn định, admission theo tài khoản, chỉ số và nghe trực tiếp: [báo cáo mã nguồn ngày 16/10/2026](changes/2026-10-16-2200-toi-uu-giao-dien-tai-khoan-quan-tri.md). Báo cáo này ghi trạng thái trước phát hành, có migration v5 và admission tường minh.

Đã phát hành lên VPS ai20k lúc 22:25 cùng ngày, có migration hai DB và proxy tin cậy; xem [báo cáo phát hành](changes/2026-10-16-2225-trien-khai-tai-khoan-va-quan-tri-vps.md). Hình ảnh và audio trên thiết bị thật vẫn cần nghiệm thu.

Sau sửa trải nghiệm hội thoại ngày 13/10/2026: toàn suite 278 đạt, 0 lỗi; lỗi Hồ Gươm của baseline đã sửa. Xem [báo cáo và giới hạn nghiệm thu live](changes/2026-10-13-1644-sua-hoi-thoai-va-trai-nghiem-thoai.md). Đây là kết quả offline, chưa đo audio/provider thật.

Nền được ghi nhận ngày 13/10/2026: 217 test đạt, một lỗi sẵn ở `test_place_lookup_then_explicit_replacement_keeps_address_validation` (đổi điểm đón sang Hồ Gươm). Refactor giữ hành vi, không sửa riêng lỗi nghiệp vụ này; xem báo cáo nghiệm thu trong `docs/changes/` để biết kết quả sau thay đổi.

Chuyển cảnh landing/call dùng static/js/page-transition.js và css/page-transition.css; query pg-transition=arrive nối hai document khác domain (vẫn nhận fragment #parrotgo-arrive của bản cũ), giữ hash mục hướng dẫn, chưa phải SPA không reload. Deploy đồng bộ asset và Caddy allowlist. Hỗ trợ cả landing → call và call → landing qua link; localhost dùng call / và landing /gioi-thieu cùng cổng. Không tạo session từ chuyển cảnh.

Chuyển cảnh mobile dùng overlay trực tiếp dưới documentElement, xe absolute 112px và animate translate3d/scale theo tọa độ overlay; không dùng fixed trong grid hoặc innerWidth để tính tâm. Khi tới trang, cuộn instant về đầu trước khi đo logo, rồi giữ hash hướng dẫn sau hoạt ảnh. Kiểm tra bằng node tests/test_page_transition.cjs; DOM mô phỏng không thay nghiệm thu điện thoại thật.

Landing có thêm phần tổng quan bốn bước, ví dụ lời nói thành phiếu yêu cầu và lý do xây dựng ParrotGo trước hướng dẫn sử dụng. Nội dung ở `landing.html`, style ở `landing.css`; `motion.js` kích hoạt hiệu ứng một lần khi vào vùng nhìn. Nội dung vẫn đầy đủ khi tắt JavaScript hoặc bật giảm chuyển động.
