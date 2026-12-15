# ParrotGo — Baseline repository (Pilot v4, giai đoạn 00)

Thời điểm audit: 16/10/2026 01:35 (UTC+7). Phạm vi: chỉ đọc code/tài liệu, dựng môi trường test cục bộ, chạy test offline. Không sửa code ứng dụng, không gọi provider live, không chạm DB vận hành/VPS.

## 1. Commit được audit

| Mục | Giá trị |
|---|---|
| Remote | `https://github.com/nvuoc/parrotgo.git` |
| Branch | `main` |
| HEAD | `a01377955961b7e96a1ee0edc25d4db65ac85c5e` — `chore: install Phoenix AI log pre-push hook` (16/10/2026 00:59 +07) |
| Thay đổi chưa commit có sẵn (giữ nguyên) | `M .env.example` (thêm `PHOENIX_API_ENDPOINT`), `M scripts/setup_ai_log_hook.sh`, `M scripts/submit_ai_log.py` |
| File chưa theo dõi có sẵn (giữ nguyên) | `docs/ARCHITECTURE_REFERENCE.md`, `docs/PRODUCT_FEATURES.md`, `docs/README.md`, `docs/TECHNICAL_SPEC.md`, `docs/changes/2026-10-15-1552-bo-sung-bo-tai-lieu-thong-so-kien-truc-tinh-nang.md`, `scripts/log_ai_chat.py` |

Kết quả test bên dưới chạy trên **HEAD + các thay đổi chưa commit kể trên**. Các thay đổi đó chỉ chạm script AI-log/`.env.example`, không chạm `src/` hay `tests/` (`git diff HEAD --stat -- src tests` rỗng).

## 2. Bản đồ kiến trúc (đã đối chiếu với code)

```
CLI ──────────────┐
Web (FastAPI) ────┼─> SessionRunner (src/cli/runner.py) ─> LangGraph 8 node (src/core/graph.py, InMemorySaver)
LiveKit worker ───┘        ▲                                   │
  └ VoiceController ─ RunnerBridge (asyncio.Lock + to_thread)   ├─ extractor ─> src/services/nlu/ (rules, mock, providers)
                                                                ├─ map_service ─> src/services/maps/ + vietmap_v4
                                                                ├─ state_reducer (slots/revision/readiness)
                                                                ├─ qa_dispatcher ─> RAG (Chroma hoặc HTTP service)
                                                                ├─ action_policy ─> response_synthesizer
                                                                └─ persistence ─> SQLiteManager.persist_turn (SQLite)
Admission: src/services/admission.py (SQLite riêng, bảng `admission`) — dùng chung Web + worker
Dashboard: DashboardStore/migrations v1–v4 + routes/dashboard.py + dashboard_voice/transport (Redis Streams) — bật bằng DASHBOARD_ENABLED
```

### 2.1 Luồng Voice → LangGraph → booking commit

1. STT final → `VoiceController.on_transcript` → `_endpoint` → `begin_turn()` (`runner.begin_voice_turn`, tăng `_voice_epoch`) → `launch_process`.
2. `_process` ([voice_controller.py:579](../../src/services/voice_controller.py)): `asyncio.to_thread(run_before(deadline, runner.prepare_voice_turn, ...))`, budget `VOICE_CORE_TIMEOUT_SECONDS=8`.
3. `prepare_voice_turn` ([runner.py](../../src/cli/runner.py)): dưới `_turn_lock` kiểm tra `turn_id == _voice_epoch`, chưa terminal; chụp `version=_state_version`, deep-copy checkpoint; thay lời bot bằng phần **đã thực sự phát** (`heard_bot_text`) và xóa `presented_question` nếu chưa phát xong. Sau đó **nhả lock**, chạy graph mới `persist=False`.
4. Nếu `booking_pending` mà câu hỏi xác nhận chưa phát xong → không commit, phát recovery.
5. `bridge.call('commit_voice_turn', prepared)`: dưới lock kiểm tra lại `turn_id`, `version`, `session_id`, terminal → `persistence_node` → `SQLiteManager.persist_turn` (một giao dịch) → cập nhật checkpoint LangGraph → `_state_version += 1`.
6. Chỉ sau khi commit trả về mới phát `response_plan` qua TTS. `persistence_node` chuyển `booking_pending → booked` **trước** khi ghi; nếu ghi lỗi, trả về `confirming` + câu hỏi xác nhận lại (giữ đường thử lại).

CLI/Web (`handle_turn`) chạy graph có persistence trong cùng `_turn_lock`.

### 2.2 Transaction guard hiện có

| Guard | Vị trí |
|---|---|
| `persist_turn` một giao dịch: messages + audit + session + booking + favorites + checkpoint | `sqlite_manager.py` |
| `BEGIN IMMEDIATE` + kiểm tra `agent_requests.(generation, owner_session_id)` trước ghi | `persist_turn`, `resume_request` |
| `UNIQUE(session_id, turn_index)` + `payload_hash` → replay idempotent / xung đột | `session_messages` |
| `bookings.session_id UNIQUE`, check booking đã có trước insert | `persist_turn` |
| Dashboard: mọi ghi qua `_connection(write=True)` = `BEGIN IMMEDIATE`, outbox ghi cùng giao dịch | `dashboard_store.py` |
| Operator booking: owner/claim_token + lifecycle `operator` + `draft.revision` + trạng thái booking | `dashboard_booking.commit` |
| `dashboard_idempotency(actor,key,fingerprint)` cho API có side effect | `dashboard_store.idempotent` |
| Migration dưới một `BEGIN IMMEDIATE`, từ chối DB mới hơn app; backup `open('xb')` không ghi đè | `dashboard_migrations.py` |

### 2.3 Revision, idempotency, stale turn

- **Revision**: `booking_revision` do reducer quản lý; được ghi vào `audit_trail.decision_json` và `bookings.booking_revision`; câu hỏi xác nhận mang `booking_revision`.
- **Idempotency**: turn-level qua `payload_hash`; booking-level qua `bookings.session_id UNIQUE`; dashboard qua `Idempotency-Key`.
- **Stale turn**: hai bộ đếm `_voice_epoch` (hủy/ngắt) và `_state_version` (đã commit). `invalidate_voice_turn` tăng epoch dưới lock → executor muộn bị loại ở commit. `RunnerBridge` tuần tự hóa và không để cancel bỏ qua thao tác SQLite đang chạy. Tầng phân tán: `agent_requests.generation` loại worker cũ sau resume.

### 2.4 Handoff, outbox, operator ownership

- Policy chọn `human_handoff` → `booking_status=operator_required` được commit như lượt thường.
- `DashboardVoice` (vòng lặp poll) thấy `operator_required` và controller rảnh → `store.request_handoff` (giao dịch **riêng**, sau commit lượt) → lifecycle `bot → waiting`, ghi outbox `handoff.requested`.
- `claim` (một operator một cuộc; cấp `claim_token`, lifecycle `connecting`) → command → worker kiểm tra token/version, `detach_bot` (invalidate runner, hủy TTS) → `acknowledge_claim` → `operator`. Release/disconnect/reconnect/move_device/finish đều kiểm tra `(email, device, claim_token)`.
- Outbox `dashboard_outbox` (sequence) → Redis Streams `parrotgo:dashboard`; SSE replay theo `Last-Event-ID`; `mark_published` idempotent.
- Hạn: chờ 120 s → callback, lời mời 30 s, reconnect 60 s, claim 30 s.

### 2.5 Admission Web và LiveKit

Bảng `admission(id, kind, expires)` trong `ADMISSION_DB_PATH`; `reserve` dùng `BEGIN IMMEDIATE`, xóa lease hết hạn rồi đếm so với `MAX_CONCURRENT_USERS` (mặc định 4, **config giới hạn tối đa 4**).

| Kênh | Cấp | Gia hạn | Trả |
|---|---|---|---|
| Web text | `POST /api/sessions` → `reserve('web', 600)` | heartbeat/lượt | kết thúc/lỗi khởi tạo |
| LiveKit | `/api/livekit/token` → `reserve('pending_voice', 60, room)` (có `replaces` khi resume) | worker `claim_voice` → `voice` TTL 120, renew mỗi 30 s | shutdown callback `release`; lỗi ký token trả ngay |
| Callback dashboard | `routes/dashboard.py:411` → `pending_voice` 60 | như LiveKit | release khi lỗi |

## 3. Đã triển khai vs. chỉ có trong tài liệu

| Hạng mục | Trạng thái |
|---|---|
| Graph 8 node, NLU mock/gemini/groq/cerebras, maps mock/Vietmap V4, RAG Chroma/HTTP | Có code + test |
| Voice controller, delivery protocol 1, watchdog STT, checkpoint v4/resume | Có code + test offline; **chưa nghiệm thu audio live** (tài liệu tự ghi) |
| Dashboard v1–v4, OAuth Google, đăng nhập bằng số tự khai, export CSV/ZIP, Redis outbox | Có code + test offline; nghiệm thu 2 operator/4 room thật chưa có |
| AddressBridge Hà Nội (`src/addressbridge`, `services/addressbridge.py`) | Có code + test; **chưa nối vào Voice Agent/booking** (ADDRESSBRIDGE.md) |
| Điều phối tài xế | Chỉ có cột `dispatch_status='not_integrated'`; chưa có tích hợp |
| SIP, SMS OTP, ghi âm cuộc gọi | Không có |
| Gates/fuzzy cache APIs | Có API nhưng **chưa nối Agent** (AGENT_RESILIENCE.md) |
| Đồng bộ resume khi operator đang tiếp quản/đã sửa booking | Tài liệu ghi cần test tích hợp riêng; chưa có |
| `architecture_diagram.md` | Thiết kế cũ, một phần chưa triển khai |
| Backup ngoài VPS | Chưa có |
| `xe_may` | Còn trong schema `bookings` CHECK, nhưng policy chỉ phục vụ ô tô 4/7 chỗ |

## 4. Chức năng có thể tái sử dụng

- `SessionRunner.prepare_voice_turn/commit_voice_turn` + `RunnerBridge`: mẫu chuẩn bị/commit có fencing cho mọi kênh bất đồng bộ.
- `Admission`: bộ đếm chỗ liên process dùng SQLite, có `replaces`.
- `DashboardStore._connection(write=True)` + `_event`: mẫu giao dịch + outbox; `idempotent()` cho API mới.
- `migrate_dashboard`/`backup_database`: khung migration tường minh có version + backup an toàn.
- `deadline.run_before/remaining`: truyền ngân sách thời gian vào code đồng bộ.
- `src/testing/` (acceptance, offline replay), `scripts/estimate_voice_acceptance.py`, `assess_voice_acceptance.py`.
- `create_app(WebRuntime(...))`: tiêm runtime cho test.

## 5. Các điểm kỹ thuật cần sửa (đã xác minh)

| # | Mức | Vấn đề | Bằng chứng |
|---|---|---|---|
| T1 | Cao (test) | Test không hermetic: `src/web/application.py:8` và `src/livekit_agent.py:18` gọi `load_dotenv(.env)` khi import → giá trị `.env` thật vào `os.environ`, ghi đè cả `Settings(_env_file=None)`. Trên máy này `.env` có `CUSTOMER_ACCOUNT_LIMIT=100` → `test_production_config_fails_closed_and_requires_four_emails` FAIL. CI không có `.env` nên không thấy. | Đặt `CUSTOMER_ACCOUNT_LIMIT=0` → file test 19/19 pass |
| T2 | Trung bình | `SQLiteManager.get_connection` dùng `sqlite3.connect` mặc định (timeout 5 s), không bật WAL/`busy_timeout` ở đâu trong `src/`. Web, worker và dashboard cùng ghi `parrotgo.db` ở chế độ rollback journal → nguy cơ `database is locked` khi tải đồng thời (đã có đường retry, nhưng khách sẽ nghe "chưa lưu được"). | `grep journal_mode\|busy_timeout src` rỗng |
| T3 | Trung bình | Handoff không nguyên tử với commit lượt: `operator_required` được commit trước, `request_handoff` chạy sau trong vòng poll `DashboardVoice`. Worker chết giữa hai bước → call ở `bot` với booking_status `operator_required`, không vào hàng chờ cho tới khi có cơ chế đối soát khác. | `dashboard_voice.py:210-215` |
| T4 | Trung bình | Operator sửa/hủy booking (`dashboard_booking.commit`) không cập nhật `agent_requests.checkpoint_json` → resume trong 900 s có thể nạp checkpoint cũ. Tài liệu đã thừa nhận là chưa kiểm thử. | `dashboard_booking.py:75-120` |
| T5 | Thấp | `get_default_db_manager()` fallback cứng `data/parrotgo.db` (không đọc `settings.PERSISTENT_DB_PATH`) khi graph/node được gọi không có `db_manager`. Các đường chính đều truyền manager, nhưng là bẫy cho code/test mới. | `sqlite_manager.py` cuối file |
| T6 | Thấp | `prewarm` của worker tạo `SessionRunner` với DB mặc định → tạo schema trên DB vận hành khi khởi động (chỉ `CREATE IF NOT EXISTS`, không ghi dữ liệu). | `livekit_agent.py:431` |
| T7 | Thấp | `payload_hash` không gồm `booking_slots` → cùng turn_index, cùng lời/hành động nhưng khác slot vẫn bị coi là replay. | `compute_turn_payload_hash` |
| T8 | Thấp | `prepare_voice_turn` dựng graph mới mỗi lượt (`build_parrotgo_graph(persist=False)`), tốn thời gian compile mỗi lượt thoại. | `runner.py` |
| T9 | Thông tin | `MAX_CONCURRENT_USERS` bị chặn `le=4` trong config: muốn pilot >4 phiên phải đổi config + đo tài nguyên VPS 2 core/4 GB. | `config.py:24` |
| T10 | Thông tin | Tài liệu: `AGENT_RESILIENCE.md` lặp đoạn (báo cáo đợt, hạn chế); `REPO_GUIDE.md` còn số test lịch sử (278/217) khác thực tế (584). | đọc tài liệu |

## 6. Rủi ro thay đổi

- **Voice controller (905 dòng) và runner**: logic epoch/version/delivery đan xen; mọi sửa phải chạy `test_voice_controller.py`, `test_voice_streaming.py`, `test_agent_resilience.py`, `test_request_recovery.py`. Không thay thế (theo yêu cầu).
- **Schema**: DB vận hành ở v4; mọi migration mới phải tường minh, có backup, drain admission, và image rollback phải hiểu schema mới.
- **SQLite đa process**: bật WAL là thay đổi vận hành (file `-wal/-shm`, backup đã dùng API backup nên tương thích), cần thử trên bản sao DB.
- **Admission**: thay đổi TTL/limit ảnh hưởng trực tiếp tới 429 và worker shutdown.
- **Provider live**: chưa có số đo audio/latency live; mọi tối ưu dựa trên offline là chưa chứng minh.
- **Dữ liệu cá nhân**: transcript/booking nằm trong SQLite và export ZIP; báo cáo không được chứa dữ liệu thật.

## 7. Test baseline (thực tế, máy local macOS)

Môi trường: `.venv` mới tạo bằng Python **3.12.12** (CI dùng 3.11; máy không có 3.11), `pip install -r requirements.txt` + `pip install -e . --no-deps`. Node v22.19.0.

```sh
export LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false DASHBOARD_ENABLED=false \
  PERSISTENT_DB_PATH=$PWD/.tmp/baseline/bookings.sqlite3 \
  ADMISSION_DB_PATH=$PWD/.tmp/baseline/admission.sqlite3 \
  CHROMA_DATA_DIR=$PWD/.tmp/baseline/chroma GEO_DATA_PATH=$PWD/.tmp/baseline/snapshot_places.json
.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/baseline/pytest -rfEs \
  --junitxml=reports/pilot-v4/baseline-pytest.xml
```

| Bộ | Pass | Fail | Skip | Ghi chú |
|---|---:|---:|---:|---|
| pytest toàn suite | 583 | 1 | 0 | 40,1 s; log `reports/pilot-v4/baseline-pytest.log`, JUnit `baseline-pytest.xml` |
| `tests/test_production_features.py` chạy lại với `CUSTOMER_ACCOUNT_LIMIT=0` | 19 | 0 | 0 | xác nhận lỗi do rò `.env` (T1), không phải lỗi logic |
| Node `tests/*.cjs` (5 file) | 5 | 0 | 0 | |
| `node --check` app/dashboard/dashboard_customer/customer_account | 4 | 0 | 0 | |

Không chạy: nghiệm thu audio/LiveKit/Azure/Google OAuth/Redis thật, provider NLU/Vietmap live, `scripts/check_*`/`live_demo_check.py`, Docker build, acceptance `run_demo -AutoTest` — vì cần key/dịch vụ trả phí hoặc mạng, ngoài phạm vi giai đoạn 00. Test RAG trong suite đã chạy pass với cache embedding có sẵn trên máy. Repo không bị ghi ngoài `.tmp/` và `reports/pilot-v4/`.

## 8. Biến môi trường còn thiếu (chỉ so tên, không đọc giá trị secret)

| Nhóm | Biến |
|---|---|
| Có trong `Settings` nhưng thiếu trong `.env.example` | `LLM_MODEL`, `GEMINI_THINKING_BUDGET` |
| Đọc bằng `os.getenv` nhưng thiếu trong cả `.env.example` và `deploy/production.env.example` | `ADDRESSBRIDGE_ENV_FILE`, `RAG_ONNX_CACHE_PATH`, `HOST`, `PORT` |
| Có trong `.env.example` nhưng thiếu trong `.env` local | `VOICE_CORE_TIMEOUT_SECONDS`, `VOICE_AUDIO_TIMEOUT_SECONDS`, `VOICE_CLOSE_TIMEOUT_SECONDS`, `VOICE_STT_FINAL_TIMEOUT_SECONDS`, `VOICE_STT_PROGRESS_TIMEOUT_SECONDS` (có default trong code), `AI_LOG_SERVER`, `AI_LOG_API_KEY` |
| Có trong `.env.example` nhưng `src/` không đọc qua Settings/getenv | `AZURE_SPEECH_ENDPOINT`, `PHOENIX_*`, `AI_LOG_*` (dùng bởi plugin/script ngoài) |
| Lệch giá trị | `.env` local `CUSTOMER_ACCOUNT_LIMIT=100`, `deploy/production.env.example` cũng 100; code đã bỏ giới hạn (giá trị không còn tác dụng, nhưng gây T1) |
| Cần cho pilot live (chưa xác minh có trên VPS) | `LIVEKIT_URL/API_KEY/API_SECRET`, `AZURE_SPEECH_*`, khóa provider NLU, `VIETMAP_API_KEY`, `GOOGLE_CLIENT_ID/SECRET`, `DASHBOARD_ALLOWED_EMAILS` (đúng 4), `REDIS_URL`, `HOLD_MUSIC_PATH` + `assets/audio/hold.wav` |

## 9. Dependency graph các PR tiếp theo (đề xuất, chờ duyệt)

```
PR-01 Hermetic test (T1) ──┬─> PR-02 SQLite WAL + busy_timeout (T2) ──> PR-04 Handoff reconciliation (T3)
                           │                                          └─> PR-05 Operator edit → checkpoint sync (T4)
                           ├─> PR-03 Env/doc hygiene (T5, T6, T10, §8)
                           └─> PR-06 AddressBridge vào map resolver (sau feature flag, cần duyệt sản phẩm)
PR-02..05 ──> PR-07 Nghiệm thu live staging (LiveKit/Azure/2 operator/4 room) ──> PR-08 Nâng MAX_CONCURRENT_USERS (T9) nếu số đo cho phép
```

- PR-01 nhỏ, không đổi hành vi: fixture `conftest.py` cách ly biến môi trường hoặc chỉ `load_dotenv` ở entrypoint; là tiền đề để mọi PR sau có baseline xanh trên máy dev.
- PR-02/04/05 chạm persistence/dashboard → cần test concurrency đa process và thử trên bản sao DB.
- PR-07 cần chi phí/tài khoản dịch vụ — chờ người dùng phê duyệt.
