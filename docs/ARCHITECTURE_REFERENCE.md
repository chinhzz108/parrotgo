# ParrotGo — Tham chiếu kiến trúc triển khai

> Đây là bản tham chiếu dễ tra cứu. Mô tả kiến trúc hiện trạng đầy đủ và được ưu tiên tại [ARCHITECTURE.md](ARCHITECTURE.md).

## 1. Sơ đồ tổng thể

```mermaid
flowchart LR
    C[Customer Web/CLI] --> W[FastAPI WebRuntime]
    V[LiveKit Voice Worker] --> R[SessionRunner]
    W --> R
    R --> G[Conversation Graph]
    G --> N[NLU]
    G --> M[Map/Vietmap]
    G --> Q[QA/RAG]
    G --> S[State Reducer]
    S --> P[SQLite Persistence]
    W --> A[Admission SQLite]
    V --> A
    O[Operator Dashboard] --> D[Dashboard Store/Outbox]
    D --> P
```

## 2. Graph hội thoại

```mermaid
flowchart TD
    I[session_init] --> E[extractor]
    E --> X{route_after_extractor}
    X -->|cần địa chỉ| M[map_service]
    X -->|không cần| R[state_reducer]
    M --> R
    R --> Q{route_after_reducer}
    Q -->|câu hỏi| A[qa_dispatcher]
    Q -->|hành động| P[action_policy]
    A --> P
    P --> T[response_synthesizer]
    T --> DB[persistence]
    DB --> Z[route_turn_outcome]
    Z --> END
```

Graph có tám bước nghiệp vụ chính. Node chỉ trả partial update; reducer hợp nhất state. Policy đọc readiness, không tự sửa state.

## 3. Luồng Web

`create_app(runtime=None)` tạo hoặc nhận `WebRuntime` được inject. Runtime sở hữu session dict, runner factory, admission, TTS cache/ticket và dashboard store. Mỗi Web session có runner, lock, lease và history riêng. Handler chạy `runner.handle_turn` ngoài event loop, gia hạn lease sau lượt và trả booking/speech/latency state.

## 4. Luồng voice

LiveKit token route tạo room/identity và reservation `pending_voice`. Worker chỉ claim room hợp lệ, kết nối STT/TTS và chuyển lượt vào `VoiceController`. Controller bảo vệ turn/version, xử lý interruption và chỉ cho graph persistence commit khi input còn hợp lệ. Worker heartbeat voice lease; khi kết thúc phải release admission.

## 5. Địa chỉ và provider

Catalog được tra trước; maps layer chuẩn hóa input, giữ candidate/provenance và gọi fixture hoặc Vietmap theo `MAP_MODE`. Cache không lưu lỗi/rỗng; singleflight trả bản sao độc lập. NLU kiểm tra cấu hình provider, giữ fast path/timeout/retry/cooldown và trả mã lỗi ổn định khi provider lỗi.

## 6. RAG và dashboard

RAG chỉ dùng FAQ approved, đúng scope, có source/version và đủ relevance. Service mode có thể warm revision từ JSON operator rồi chuyển active atomic. Dashboard dùng SQLite store/migrations cho session, transcript, claim, callback, presence, command completion và idempotency; SSE là invalidation/replay, dữ liệu chính đọc qua API có quyền.

## 7. Ranh giới triển khai

- Web session RAM không phù hợp nhiều worker nếu không có session store dùng chung.
- Admission SQLite phải là volume/path chung giữa Web và voice trên một VPS.
- Token endpoint trả URL LiveKit cấu hình; endpoint HTTPS của token không phải WebSocket LiveKit.
- Landing không có quyền truy cập state booking.
- Dispatch driver production chưa được tích hợp; booking DB chỉ ghi `dispatch_status` hiện trạng.

## 8. Tài liệu liên quan

- [Bản đồ repo](REPO_GUIDE.md)
- [Kiến trúc hiện trạng](ARCHITECTURE.md)
- [Voice upgrade](VOICE_UPGRADE.md)
- [Dashboard](DASHBOARD.md)
- [RAG service](RAG_SERVICE.md)
- [Acceptance testing](ACCEPTANCE_TESTING.md)
