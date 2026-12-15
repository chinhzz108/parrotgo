# ParrotGo — Architecture diagrams

Bộ sơ đồ này lưu **thiết kế lịch sử**, có phần chưa triển khai và các đường dẫn module cũ không còn phản ánh repo. Không dùng graph sáu node/luồng quote-draft bên dưới làm mô tả code hiện tại. Nguồn hiện trạng là [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (graph tám node); setup và điểm vào ở [README.md](README.md). Giữ bộ sơ đồ để tham khảo, không coi chúng là tính năng đã nghiệm thu.

Các sơ đồ bên dưới hiển thị bằng ảnh PNG, không cần trình xem hỗ trợ Mermaid.
Mở mục **Mã Mermaid** dưới mỗi ảnh để xem hoặc sửa mã nguồn.

Bản xuất: [PDF tổng hợp 7 sơ đồ](outputs/architecture-diagrams/architecture_diagrams.pdf) ·
[Hướng dẫn xuất lại PNG/SVG/PDF](outputs/architecture-diagrams/README.md).

## 1. Components và ranh giới hệ thống

![Sơ đồ kiến trúc 1](outputs/architecture-diagrams/diagram-01.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart TB
    subgraph Client["Client — trình duyệt"]
        UI["LiveKit UI<br/>index.html + app.js"]
        DEMO["Web demo<br/>demo.html + Web Speech API"]
    end
    subgraph APIProcess["Backend — FastAPI process"]
        HTTP["HTTP API<br/>calls / chat / quotes / drafts / bookings"]
        TOKEN["LiveKit token service<br/>room JWT + session API"]
        CORE["Core<br/>core_func + LangGraph 6 node"]
        LLM["LLM module<br/>Extractor + hybrid Planner"]
        TOOL["Tool module<br/>Map / Fare / Booking"]
        SERVICES["Domain + Services<br/>pricing, validation, gateways"]
        MEM[("MemorySaver<br/>hội thoại trong RAM")]
        DB[("SQLite VoiceStore<br/>call / quote / draft / booking")]
        SIM["Demo graph<br/>demo_tools=True"]
    end
    subgraph VoiceProcess["Voice service — process riêng"]
        WORKER["LiveKit Worker<br/>AgentSession + RoomIO + Silero VAD"]
        ADAPTER["Speech adapter<br/>transcript cuối → Core API"]
        WCORE["Core + LLM + Tool modules<br/>import vào worker"]
        WMEM[("MemorySaver riêng<br/>state trong worker")]
    end
    LK["LiveKit Server / Cloud<br/>SFU, WebRTC, DataChannel"]
    AZURE["Azure Speech<br/>STT + TTS"]
    PROVIDER["LLM API / gateway<br/>Structured Outputs"]
    MAP["VIETMAP / gateway<br/>Geocoding + Routing"]
    DISPATCH["Dispatch gateway<br/>create + idempotency lookup"]

    UI -->|"HTTP + session token"| HTTP
    UI <-->|"WebRTC audio + data"| LK
    DEMO -->|"HTTP voice-turn"| HTTP
    HTTP --> TOKEN
    HTTP -->|"chat"| CORE
    HTTP -->|"voice-turn"| SIM
    HTTP --> DB
    SIM --> LLM
    CORE --> MEM
    CORE --> LLM
    CORE --> TOOL
    LLM --> PROVIDER
    TOOL --> SERVICES
    TOOL -->|"Fare / Booking HTTP"| HTTP
    HTTP --> SERVICES
    SERVICES --> MAP
    SERVICES --> DISPATCH
    WORKER <-->|"audio + data"| LK
    WORKER <-->|"STT / TTS"| AZURE
    WORKER --> ADAPTER
    ADAPTER -->|"Python call trong worker"| WCORE
    WCORE --> WMEM
    WCORE --> PROVIDER
    WCORE -->|"MapTool / Geocoding"| MAP
    WCORE -.->|"Fare / Booking qua ToolRuntime"| HTTP
    HTTP -->|"TTS tùy chọn của demo"| AZURE
```

</details>

Core là module Python chạy trong API và được import vào worker.
Singleton/MemorySaver không tự chia sẻ giữa hai process. API `/chat` bind runtime
đã xác thực và gọi quote/booking qua ASGI HTTP trong tiến trình. Các đường Tool
từ worker chỉ hoạt động khi host truyền runtime có client/context phù hợp.

| Component | Trách nhiệm | Mã chính |
| --- | --- | --- |
| Client | Session/token, microphone, nghe audio, hiển thị sự kiện | `frontend/` |
| API | Validate request, auth, ownership, quote/draft/booking | `src/api/` |
| Core | State, routing, xác nhận, khóa booking | `src/modules/core/` |
| LLM | Intent/slot extraction; template hoặc LLM diễn đạt | `src/modules/llm/` |
| Tool | Map/Fare/Booking theo context caller | `src/modules/tool/` |
| Speech | STT/TTS, transcript cuối, Core callback, interruption | `src/modules/speech/` |
| Domain/Services | Quy tắc thuần, provider adapters và lưu trữ | `src/domain/`, `src/services/` |

## 2. Khởi tạo và kết thúc cuộc gọi

![Sơ đồ kiến trúc 2](outputs/architecture-diagrams/diagram-02.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
sequenceDiagram
    autonumber
    actor User as Khách
    participant UI as Browser
    participant API as FastAPI
    participant Store as SQLite VoiceStore
    participant LK as LiveKit Server
    participant Worker as LiveKit Worker

    User->>UI: Nhập số điện thoại, bấm Gọi
    UI->>API: POST /api/v1/calls {customer_phone}
    API->>API: Validate phone, rate limit, sinh call_id/room ngẫu nhiên
    API->>API: Ký room JWT, sinh session_token
    API->>Store: Lưu call, hash token và expiry
    API-->>UI: call_id, room, access_token, session_token, URL, expiry
    UI->>LK: Join bằng access_token, publish microphone
    opt Token yêu cầu dispatch có tên
        LK->>Worker: Giao job cho agent đã đăng ký đúng tên
    end
    Worker->>LK: Join room, subscribe microphone
    Note over UI,Worker: Audio WebRTC, event UI qua DataChannel
    User->>UI: Bấm kết thúc
    UI->>API: POST /calls/{call_id}/end + Bearer session_token
    API->>Store: Thu hồi session, xóa quote/draft
    API-->>UI: HTTP 204
    UI->>LK: Disconnect, dọn state client
    Note over LK,Worker: Dọn room/job theo lifecycle LiveKit
```

</details>

API hiện ký token cục bộ, không gọi riêng để tạo room trước khi client join.
Dispatch có tên nằm trong `RoomConfiguration` của token; worker phải đăng ký
cùng tên. `/calls` không đưa phone vào room/identity. Route legacy
`/request-call` dùng contract khác và không cấp session cho Tool/backend.

Endpoint end call thu hồi session API, không tự thu hồi JWT room đã cấp hoặc
xóa checkpoint Core. JWT còn hiệu lực đến TTL nếu server chưa loại participant.
Hủy trong Core cũng chưa tự đóng kết nối LiveKit.

## 3. Data flow của một lượt thoại

![Sơ đồ kiến trúc 3](outputs/architecture-diagrams/diagram-03.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart LR
    MIC["Microphone<br/>audio track"] --> LKIN["LiveKit WebRTC"]
    LKIN --> ROOM["Worker RoomIO"]
    ROOM --> VAD["Silero VAD<br/>speech / end-of-turn"]
    VAD --> STT["Azure STT"]
    STT --> FINAL["Transcript cuối<br/>user_text + session_id"]
    FINAL --> ADAPTER["Speech Core adapter<br/>bind runtime theo turn"]
    ADAPTER --> CORE["Core LangGraph<br/>state + LLM + Tool"]
    CORE --> REPLY["final_response_text<br/>booking_result hoặc null"]
    REPLY --> TTS["Azure TTS<br/>session.say"]
    TTS --> LKOUT["LiveKit audio output"]
    LKOUT --> SPEAKER["Loa khách"]
    FINAL --> DATA["DataChannel JSON<br/>transcript_user / transcript_bot"]
    REPLY --> DATA
    REPLY --> VALID{"SUCCESS + booking_id?"}
    VALID -->|"Có"| EVENT["booking_success"]
    DATA --> UI["Client UI"]
    EVENT --> UI
```

</details>

Worker chỉ đưa transcript **final, không rỗng** vào Core, tuần tự hóa lượt của
cùng session. `session.say(..., allow_interruptions=True)` cho phép khách ngắt
lời; callback hoàn tất không có nghĩa audio đã phát xong. Core có khóa theo
session và giữ turn booking đang chạy tới khi checkpoint xong khi caller bị ngắt.

| Ranh giới | Dữ liệu đi qua |
| --- | --- |
| Browser → API | Phone khi tạo call; `message`, `session_id`, `customer_phone` khi chat |
| Browser ↔ LiveKit ↔ Worker | Audio WebRTC và JSON DataChannel |
| Speech → Core | `core_func(user_text, session_id)`; runtime tin cậy qua tham số adapter riêng |
| Core → Extractor | Text mới, context câu bot đã thực sự nói; không gửi token API |
| Extractor → Core | Envelope `status/data/error/meta`; intent, slot, confirmation, selection |
| Core → Tool | Địa chỉ/loại xe, quote/draft IDs; credential nằm trong runtime ngoài graph state |
| Core → Planner | Action, slot cần hỏi, snapshot/dữ liệu backend để diễn đạt |
| Core → Speech | `final_response_text`, `booking_result` hoặc `null` |

UI yêu cầu `version:1` và `message_id`, worker hiện phát event thiếu hai trường
này. Đường DataChannel → UI cần đồng bộ envelope trước khi hiển thị được.
Booking card cũng cần xác minh ID qua session backend.

Web demo dùng luồng riêng: **Web Speech API/text → HTTP `/voice-turn` → demo
graph → text/WAV base64**, không đi qua room LiveKit hoặc Azure STT của worker.

## 4. LangGraph — 6 node nghiệp vụ

![Sơ đồ kiến trúc 4](outputs/architecture-diagrams/diagram-04.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart TD
    START(["user_text + session_id"]) --> N1["1. node_extractor<br/>LLM Extractor + merge slot mới"]
    N1 --> GUARD{"Extractor lỗi,<br/>booking đã khóa hoặc cancel?"}
    GUARD -->|"Có"| N3
    GUARD -->|"Không"| MAPCHECK{"Địa chỉ mới/chưa có tọa độ,<br/>fare dirty hoặc quote hết hạn?"}
    MAPCHECK -->|"Có"| N2["2. node_tool_validator<br/>BackendToolAdapter.validate<br/>Map + Fare / quote"]
    MAPCHECK -->|"Không"| N3["3. node_state_manager<br/>Confirmation + readiness policy"]
    N2 --> N3
    N3 --> LOCK{"Extractor lỗi<br/>hoặc booking đã khóa?"}
    LOCK -->|"Có"| N5
    LOCK -->|"Không"| CANCEL{"intent = cancel?"}
    CANCEL -->|"Có"| N6["6. node_cancel_handler<br/>Reset flow trước booking + farewell"]
    CANCEL -->|"Không"| READY{"is_ready_to_book?"}
    READY -->|"Có"| N4["4. node_book_ride<br/>BackendToolAdapter.book<br/>Confirm quote/draft → BookingTool"]
    READY -->|"Không"| N5["5. node_response_planner<br/>Core chọn action<br/>Planner template hoặc LLM"]
    N4 --> N5
    N5 --> FINISH(["final_response_text + booking_result"])
    N6 --> FINISH
```

</details>

Graph mặc định dùng `BackendToolAdapter` cho node 2/4. Chỉ graph có
`demo_tools=True` mới thay hai bước đó bằng simulator.

Đặt xe cần năm slot hợp lệ/đã xác nhận, địa chỉ đủ chính xác, quote còn hạn/khớp
dữ liệu và đã được đồng ý, runtime đúng call, thời gian/số khách hợp lệ. Xác
nhận phải trỏ tới snapshot bot đã trình bày; câu “đồng ý” trước khi có yêu cầu
xác nhận không tự mở booking gate.

Đổi thông tin làm mất xác nhận/quote tương ứng. Thứ tự hỏi bù:
`destination → pickup → pickup_time → passengers → vehicle_type`. Địa chỉ mơ hồ
cần làm rõ; LLM hiện hỗ trợ đúng hai candidate, không tự chọn từ một/ba kết quả
hoặc chấp nhận tọa độ gần đúng.

## 5. Quote → draft → booking

![Sơ đồ kiến trúc 5](outputs/architecture-diagrams/diagram-05.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
sequenceDiagram
    autonumber
    actor User as Khách
    participant Core as Core + BackendToolAdapter
    participant Tool as Map / Fare / Booking Tool
    participant API as Backend HTTP API
    participant Map as Geocoding / Routing
    participant Store as SQLite VoiceStore
    participant Dispatch as Dispatch Gateway

    Core->>Tool: MapTool(address_text)
    Tool->>Map: Resolve địa chỉ, precision, coordinates
    Map-->>Tool: RESOLVED + ROOFTOP hoặc yêu cầu làm rõ
    Tool-->>Core: Kết quả địa chỉ
    Core->>Tool: FareTool(pickup, destination, vehicle_type)
    Tool->>API: POST /quotes + Bearer session_token
    API->>Map: Resolve hai địa chỉ, route đường bộ
    API->>API: Tính cước VND từ route + tariff
    API->>Store: Lưu quote, ownership và expiry
    API-->>Tool: quote_id, amount, provenance, expires_at
    Tool-->>Core: Quote đã validate
    Core-->>User: Đọc summary đầy đủ
    User->>Core: Xác nhận summary hiện tại
    Core-->>User: Đọc quote, hỏi đồng ý giá
    User->>Core: Xác nhận giá
    Core->>API: POST /quotes/{id}/confirm {confirmed:true}
    API->>Store: Ghi xác nhận quote
    API-->>Core: Quote confirmation_id
    Core->>API: POST /booking-drafts (quote, time, passengers, phone)
    API->>Store: Lưu draft, phone fingerprint, expiry
    API-->>Core: draft_id, summary
    Core->>API: POST /booking-drafts/{id}/confirm {confirmed:true}
    API->>Store: Ghi xác nhận draft
    API-->>Core: Draft confirmation_id
    Core->>Tool: BookingTool(draft_id, confirmation_id)
    Tool->>API: POST /bookings + Bearer + Idempotency-Key
    API->>Store: Check ownership, confirmation, expiry, request hash
    alt Retry cùng key chưa có kết quả cuối
        API->>Dispatch: GET /by-idempotency-key/{key}
        Dispatch-->>API: Kết quả hiện có hoặc chưa tìm thấy
    end
    opt Chưa có kết quả và còn đủ điều kiện gửi
        API->>Dispatch: POST confirmed draft + quote + phone, cùng key
        Dispatch-->>API: SUCCESS / PENDING / FAILED
    end
    API->>Store: Lưu status/metadata idempotency, không cache driver PII
    API-->>Tool: BookingCreateResponse
    Tool-->>Core: Kết quả backend
    alt SUCCESS kèm booking_id
        Core-->>User: Báo kết quả từ backend
    else PENDING, lỗi hoặc thiếu booking_id
        Core->>Core: Khóa reconciliation_required
        Core-->>User: Báo chưa xác nhận được booking
    end
```

</details>

MapTool gọi GeocodingService. FareTool gọi HTTP quote API, nơi địa chỉ được
resolve lại và Routing cung cấp quãng đường. Giá không lấy từ khoảng cách/số
tiền do browser hoặc LLM gửi. Không có quote hợp lệ thì Core không báo giá giả.

Core thu xác nhận summary và giá rồi ghi approval qua API. Client gọi HTTP trực
tiếp phải trình bày quote/draft và xin xác nhận trước từng endpoint `confirm`.
Quote/draft ràng buộc với call và có thời hạn.

BookingTool tạo key ổn định từ call/draft bằng HMAC. Backend phát hiện cùng key
nhưng payload khác, tuần tự hóa cùng key trong một process, đối soát retry với
Dispatch. Dispatch phải tôn trọng idempotency để tránh trùng khi timeout hoặc
nhiều API process. Core khóa `reconciliation_required` khi chưa có kết quả chắc
chắn; chưa có tác vụ tự đối soát nền.

## 6. State và lưu trữ

![Sơ đồ kiến trúc 6](outputs/architecture-diagrams/diagram-06.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart TB
    TURN["Một lượt hội thoại"] --> STATE["BotState"]
    STATE --> SLOTS["booking_slots<br/>5 slot + pickup_note + tọa độ"]
    STATE --> CONTEXT["intent, candidates, current_focus<br/>last_question_to_user, llm_context"]
    STATE --> APPROVAL["slot_confirmations, confirmation<br/>quote_confirmed, is_ready_to_book"]
    STATE --> ARTIFACT["tool_quote, tool_draft<br/>booking_status/result/error"]
    STATE --> MEMORY[("MemorySaver mặc định<br/>checkpoint theo thread_id")]
    STATE -.-> SQLITE[("AsyncSqliteSaver tùy chọn<br/>host phải gắn graph riêng")]
    HOST["Caller đã xác thực"] --> RUNTIME["ToolRuntime<br/>HTTP client + call/token/phone"]
    RUNTIME --> TOOLS["Tool/backend trong turn"]
    TOOLS --> STORE[("VoiceStore SQLite<br/>call, quote, draft, booking")]
```

</details>

| Dữ liệu | Nơi lưu | Lifecycle |
| --- | --- | --- |
| Messages, slot, context, confirmation, quote/draft artifact của Core | Checkpoint LangGraph | RAM mặc định; SQLite chỉ khi host chọn graph persistent |
| Call, room, hash token, expiry | VoiceStore | Session mặc định 3.600 giây; endpoint end thu hồi |
| Quote/draft snapshot, approval IDs | VoiceStore | Quote mặc định 300 giây; draft không vượt hạn quote, dọn khi end call |
| Phone fingerprint trong draft | VoiceStore | HMAC theo session token, không lưu raw phone trong draft |
| Idempotency/request hash, booking ID/status | VoiceStore | Dùng lại khi retry; không cache driver PII |
| API token, client, phone tin cậy | Runtime caller | Ngoài graph state, bind từng turn |

Core vẫn có `customer_phone` trong `BotState`; messages cũng có thể chứa dữ liệu
khách nói. Checkpoint hội thoại cần được quản lý như dữ liệu có thể chứa thông
tin cá nhân. Việc VoiceStore không lưu raw phone không có nghĩa toàn hệ thống
không lưu phone.

Chat thường dùng `chat:<session_id>`, Speech không runtime dùng
`speech:<session_id>`, runtime đã xác thực dùng `call:<call_id>`. Cùng namespace
ở hai process không tự chia sẻ MemorySaver.

## 7. Deployment và provider adapters

![Sơ đồ kiến trúc 7](outputs/architecture-diagrams/diagram-07.png)

<details>
<summary>Mã Mermaid</summary>

```mermaid
flowchart LR
    BROWSER["Browser"] --> API["FastAPI process<br/>static UI + HTTP API"]
    API --> DATA[("data/voice_agent.db")]
    BROWSER <-->|"WebRTC"| LK["LiveKit Cloud<br/>hoặc self-host SFU"]
    LK <-->|"Audio / jobs"| W["Worker process<br/>Speech + Core"]
    W --> AZ["Azure STT/TTS"]
    API --> LLM["LLM API / compatible gateway"]
    W --> LLM
    API --> MAP["Map / Routing provider"]
    API --> DISPATCH["Dispatch gateway"]
    W -.->|"HTTP qua ToolRuntime do host truyền"| API
```

</details>

| Lớp | Implementation hiện tại | Hướng mở rộng trong đặc tả |
| --- | --- | --- |
| Media | LiveKit worker, server/Cloud bên ngoài | Cụm worker, SFU self-host |
| STT | Azure plugin LiveKit; SDK WAV/mic | Faster-Whisper/SenseVoice cần adapter phù hợp |
| LLM | OpenAI SDK, Structured Outputs, hybrid Planner | Gateway/model self-host cần đáp ứng contract |
| TTS | Azure plugin/SDK | Kokoro/Piper/F5-TTS cần implementation mới |
| Map/Route | VIETMAP v4 hoặc gateway theo schema | Provider khác qua service adapter |
| Booking | HTTP Dispatch + idempotency lookup | Hệ thống điều phối thực tế |

Deepgram, Gemini, ElevenLabs, vLLM/Ollama, Kokoro/Piper/F5-TTS trong đặc tả là
hướng kiến trúc; repo chưa có factory cho tất cả lựa chọn. `faster_whisper` bị
factory worker từ chối do chưa đáp ứng interface LiveKit STT. Compose hiện chỉ
định nghĩa backend và cần chỉnh build/dependency layout; xem [vận hành hiện tại](docs/OPERATIONS.md).

## 8. Đối chiếu đặc tả với implementation

| Nội dung trong đặc tả | Mã hiện tại |
| --- | --- |
| SQLite lưu hội thoại mặc định | Core/Web demo dùng MemorySaver; AsyncSqliteSaver là tùy chọn |
| API tạo room/dispatch trước khi cấp token | API ký token; room config có thể yêu cầu dispatch khi join |
| Room/identity chứa số điện thoại | `/calls` dùng tên ngẫu nhiên; ví dụ chứa SĐT thuộc route legacy |
| Voice đặt xe đầy đủ ngay khi worker chạy | Host cần inject runtime; mặc định backend Tool bị chặn |
| UI nhận transcript/booking event | Worker thiếu `version`/`message_id` mà UI yêu cầu |
| Planner luôn gọi LLM | Booking/xác nhận dùng template; một số nhánh mới gọi LLM |
| Hủy cuốc đã đặt/tự kết thúc cuộc gọi | Reset flow trước booking; chưa có Dispatch cancel/auto disconnect |
| Cloud/self-host đổi hoàn toàn bằng config | Có adapter boundary; provider mới vẫn có thể cần implementation |
| Độ trễ 1–1,5 giây | Mục tiêu thiết kế, chưa phải số đo đảm bảo |

Nguồn đối chiếu lịch sử (không còn ở cấu trúc repo hiện tại): `src/modules/core/graph.py`,
`src/modules/core/api.py`, `src/modules/core/adapters/tool_backend.py`,
`src/modules/speech/worker.py`, `src/api/voice_routes.py`, `frontend/app.js`,
`docs/CORE_LLM_TOOL_INTEGRATION.md`. Tra module hiện tại trong [bản đồ repo](docs/REPO_GUIDE.md).
