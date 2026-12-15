# ParrotGo — Đặc tả kỹ thuật

## 1. Điểm vào và công nghệ

| Lớp | Công nghệ/điểm vào |
|---|---|
| Web API | FastAPI, ASGI `src.web.server:app` |
| Core | Python, TypedDict state, LangGraph-style graph |
| NLU | Rules, mock parser, Gemini/Groq/Cerebras provider |
| Maps | Catalog SQLite/RAM, fixture mock, Vietmap V4 |
| Voice | LiveKit Agents, Azure Speech STT/TTS |
| Persistence | SQLite booking/session/message/audit |
| RAG | Chroma hoặc RAG HTTP service, embedding ONNX 384 chiều |
| Frontend | HTML/CSS/JavaScript tĩnh phục vụ từ `src/web/static` |

## 2. Cấu hình chính

| Biến | Giá trị mặc định | Ý nghĩa |
|---|---:|---|
| `LLM_MODE` | `mock` | `mock`, `gemini`, `groq`, `cerebras` |
| `MAP_MODE` | `mock` | `mock` hoặc `live` |
| `RAG_ENABLED` | `false` trong Settings | Bật FAQ retrieval |
| `PERSISTENT_DB_PATH` | `data/parrotgo.db` | SQLite nghiệp vụ |
| `ADMISSION_DB_PATH` | `data/admission.sqlite3` | SQLite giới hạn phiên chung |
| `MAX_CONCURRENT_USERS` | `4` | Số chỗ admission tối đa |
| `MAP_TIMEOUT_SECONDS` | `5` | Timeout provider bản đồ |
| `LLM_TIMEOUT_SECONDS` | `20` | Timeout provider NLU |
| `VOICE_STT_SILENCE_MS` | `400` | Ngưỡng silence segmentation |
| `TTS_CACHE_TTL_SECONDS` | `3600` | TTL cache audio |
| `DASHBOARD_ENABLED` | `false` | Bật dashboard persistence/API |
| `CUSTOMER_AUTH_ENABLED` | `false` | Bật Google customer auth |

API key và secret chỉ đặt trong môi trường `.env`/secret manager, không đưa vào tài liệu hoặc Git.

## 3. HTTP contract chính

| Method | Path | Mục đích |
|---|---|---|
| GET | `/` | Customer call/text UI |
| GET | `/gioi-thieu` | Landing tĩnh |
| GET | `/testing` | UI nghiệm thu local |
| GET | `/api/health` | Mode, provider và availability |
| GET | `/api/latency` | Tóm tắt latency theo stage |
| POST | `/api/sessions` | Tạo Web session |
| POST | `/api/sessions/{id}/turns` | Xử lý một lượt chat |
| GET | `/api/sessions/{id}` | Lịch sử và booking state |
| POST | `/api/sessions/{id}/heartbeat` | Gia hạn Web lease |
| DELETE | `/api/sessions/{id}` | Kết thúc session/release |
| POST | `/api/livekit/token` | Cấp token và reservation voice |
| DELETE | `/api/livekit/reservations/{room}` | Hủy reservation pending |
| POST/GET | `/api/tts...` | Tạo audio hoặc ticket TTS |

Dashboard/customer-auth routes chỉ được include khi runtime dashboard tồn tại.

## 4. State và dữ liệu

State chuẩn `ParrotGoGraphState` gồm:

- ngữ cảnh phiên, người dùng, timezone và input source;
- intent, extracted slot, câu hỏi/đề xuất đang chờ;
- booking slots và trạng thái từng slot;
- map/QA/NLU/persistence errors;
- `booking_revision`, `ready_to_book`, `booking_status`, `booking_id`;
- response plan, speech rate, terminal flag và turn index.

SQLite nghiệp vụ có các nhóm bảng `customers`, `customer_favorites`, `call_sessions`, `bookings`, `session_messages`, `audit_trail`. Booking giữ `slots_json`, revision, trạng thái giao dịch và `dispatch_status`.

## 5. Quy tắc an toàn dữ liệu

- Reducer là nguồn duy nhất cập nhật slot, revision và readiness.
- Commit booking và xác nhận thành công phải cùng tôn trọng transaction boundary.
- Commit lỗi giữ trạng thái có thể thử lại.
- Admission không được đếm riêng giữa Web và voice.
- Dashboard demo chỉ dùng DB trong `.tmp` và origin loopback.
- Production yêu cầu dashboard live, customer Google auth, HTTPS, bốn email operator khác nhau và tắt DEBUG.

## 6. Kiểm thử

Test hiện có bao phủ core, NLU, map, voice, API, admission, dashboard, RAG, acceptance và báo cáo thay đổi. Khi chạy offline, đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, dùng SQLite riêng trong `.tmp/`, rồi chạy pytest bằng interpreter `.venv`.

Không coi test CLI/text là bằng chứng STT/TTS/audio hoặc provider live. Các benchmark/provider check có thể yêu cầu cấu hình mạng và key; phải ghi rõ phần chưa chạy.
