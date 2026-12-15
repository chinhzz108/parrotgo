# BE-01 — Voice Observability Layer

Thời điểm: 2026-10-17 15:30 (giờ Việt Nam, UTC+7). Tên file: `2026-10-17-1530-be01-voice-observability.md`.

## Yêu cầu và mục tiêu

Lưu bền số đo thoại để không mất khi process worker LiveKit (một process mỗi cuộc gọi) kết thúc, đọc qua `/api/latency` riêng tư hiện có. Base `03d0cc0`, nhánh local `feature/be01-voice-observability`. Cờ `VOICE_METRICS_ENABLED` mặc định `false`. Không đổi hành vi thoại, sự kiện client, frontend, quy tắc booking/khu vực phục vụ, `/api/health`, Docker/CI hoặc baseline robustness.

## Hành vi trước và sau

Trước: số đo thoại chỉ nằm trong bộ nhớ process (`latency._samples`), mất khi cuộc gọi kết thúc; STT final gửi `server_elapsed_ms=0` cố định; độ trễ dừng audio khi ngắt lời chỉ là thời gian chạy `_interrupt()`; không có bộ đếm lỗi provider NLU, STT timeout hay ACK client bị mất.

Sau (khi bật cờ): mẫu được đưa vào hàng đợi giới hạn và một thread nền ghi vào SQLite riêng. Mốc chỉ lấy từ `perf_counter` cùng process; thiếu mốc gốc thì đếm `voice_metric_missing`, không đoán. `stt_final.server_elapsed_ms` là giá trị đo được hoặc `null` khi khách còn nói (frontend không đọc trường này). `voice_barge_in_stop` đo từ yêu cầu ngắt đến khi playout báo đã dừng; playout cũ (playback id khác) bị bỏ qua. `/api/latency` thêm khóa `voice`. Khi tắt cờ: không tạo file, `voice={"enabled": false}`, các hành vi khác như cũ.

## File/module đã thay đổi

- `src/services/voice_metrics.py` (mới): `VoiceMetrics`, danh sách tên cố định, hàng đợi + writer thread, retention, `summary()`, `default_metrics()`, `summarize()`.
- `src/config.py`: `VOICE_METRICS_ENABLED`, `VOICE_METRICS_PATH`.
- `src/services/voice_controller.py`: `observe_metric`/`count_metric` (hàm module, nuốt mọi lỗi); hook VAD, STT final/timeout/no-progress, endpoint, ngắt lời và dừng audio, first/useful audio, TTS first byte, ACK client và ACK bị mất; `count()` phản chiếu sang bộ đếm `voice_*`.
- `src/livekit_agent.py`: `SDK_METRICS` ánh xạ metrics SDK (TTS TTFB, STT duration, EOU delay, transcription delay, LLM TTFT); sự kiện gửi trình duyệt không đổi.
- `src/core/nodes/extractor.py`: đếm `nlu_provider_timeout/rate_limited/error` trong nhánh `ExtractorServiceError`; kết quả fallback không đổi.
- `src/web/routes/health.py`: `/api/latency` thêm `voice` (đọc qua `asyncio.to_thread`, lỗi trả `enabled: false`).
- `.env.example`, `deploy/production.env.example`, `docs/VOICE_LATENCY.md`: tài liệu cờ và ý nghĩa từng metric.
- `tests/test_be01_voice_metrics.py` (13 test, viết trước), `tests/test_be01_voice_metrics_hardening.py` (15 test).

## Quyết định kỹ thuật và lý do

- SQLite riêng trong volume `/app/data` đã chia sẻ giữa web và agent; không chạm DB booking, không thêm dịch vụ hay cổng.
- Callback thoại chỉ `put_nowait`; chỉ thread `voice-metrics-writer` dùng SQLite (có test). Hàng đợi 1000, lô 200, WAL, `busy_timeout` 100 ms, thử lại 3 lần; quá giới hạn thì bỏ lô, tăng `dropped` và ghi một dòng `voice_metric_dropped`.
- Khởi tạo (WAL + schema) chạy một lần mỗi process với timeout 2 giây và thử lại 5 lần, vì nhiều process khởi động cùng lúc tranh khóa chuyển WAL (đã tái hiện: một process bị tắt metrics, mất 100/300 mẫu).
- Retention 24 giờ và tối đa 100.000 dòng, dọn định kỳ trong writer. `close()` có giới hạn 1 giây, đăng ký `atexit`.
- Schema chỉ có `name`, `value_ms`, `recorded_at`; từ chối tên lạ, giá trị chữ, âm hoặc không hữu hạn.
- `client_delivery_ack` đo từ lúc server lên lịch phát đến lúc server nhận ACK, không dùng đồng hồ trình duyệt; nhóm riêng `client_observed`.
- Sửa thiết lập của test viết trước `test_missing_origin_timestamp_is_counted_not_guessed` (đặt `playback="response"`, `current_turn=1`), vì `on_playback_started` vốn bỏ qua khi không có audio đang phát. Assertion giữ nguyên.

## Kiểm thử

Môi trường offline: `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`, DB và file tạm trong `.tmp/be01/`.

- RED: 13 test BE-01 lỗi import trên `03d0cc0` trước khi triển khai. GREEN: `pytest tests/test_be01_voice_metrics.py tests/test_be01_voice_metrics_hardening.py` → 28 passed.
- Toàn bộ suite Python 3.12 (`pytest -q -p no:cacheprovider`): 1148 passed (base 1120 + 28 mới). Một lần chạy trung gian lỗi 1 test (`test_resume_choice_retains_tail_and_processes_it_once`, controller giả `SimpleNamespace`); đã sửa bằng hàm module, chạy lại xanh.
- Python 3.11 (Docker `python:3.11-slim@sha256:e88e9763…`, `--network none`, Python 3.11.17, SQLite 3.46.1): toàn bộ suite 2 lần → 1148 passed mỗi lần; nhóm voice_controller 36, dashboard + LiveKit fencing 127, booking/idempotency/checkpoint 121, Hà Nội pilot + khu vực phục vụ 91, SQLite WAL + admission 26, BE-01 28 đều passed; cặp test từng flaky (PR-07E) 20/20; secret scan 0 finding.
- Node: `node --test` cho 9 file `tests/*.cjs` → 9/9 pass.
- Robustness: smoke và regression `--gate-safety` → 0 safety failure, 0 regression. Regression so với base `03d0cc0` (cùng môi trường): regressions/improved/missing/safety/new = 0/17/100/0/0 ở cả hai, danh sách giống hệt. Exit code 1 do các case `missing` có sẵn trong baseline, giống base. Không làm mới baseline.
- `scripts/check_secrets.py`: 0 finding. `git diff --check`: sạch.
- Hiệu năng: `observe()` p50 0,8 µs, p99 1,0 µs, tối đa 59 µs; cờ tắt 0,22 µs. Ghi dồn 5000 mẫu liên tục làm đầy hàng đợi, bỏ 4000 mẫu có đếm, không chặn.
- Chưa chạy: cuộc gọi LiveKit thật, provider live và đo tại loa trình duyệt (ngoài phạm vi, không được phép gọi live).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- API: `/api/latency` chỉ thêm khóa `voice`; `window`/`stages` giữ nguyên. `/api/health` không đổi (có test). Không thêm endpoint.
- Sự kiện `voice_stage stt_final`: `server_elapsed_ms` từ `0` cố định thành giá trị đo được hoặc `null`; frontend không đọc trường này. Không thêm sự kiện client.
- Cấu hình mới: `VOICE_METRICS_ENABLED=false`, `VOICE_METRICS_PATH` (mặc định `data/voice_metrics.sqlite3`; production `/app/data/voice_metrics.sqlite3`). Không đổi schema DB booking, seed hay provider.
- Metrics không bao giờ được đọc bởi logic booking, hủy hoặc thoại; sink lỗi không đổi kết quả booking (có test).

## Hạn chế còn lại và cách hoàn tác

- `client_delivery_ack` gồm cả độ trễ mạng và thời gian phát; chưa phải mốc loa trình duyệt.
- Mẫu đang trong hàng đợi khi process bị kill cứng sẽ mất; `atexit` chỉ flush khi process thoát bình thường.
- Bật trên production là việc của Owner sau khi xác minh VPS.
- Hoàn tác: đặt `VOICE_METRICS_ENABLED=false` (mặc định) hoặc revert commit; có thể xóa file `voice_metrics.sqlite3`, không ảnh hưởng dữ liệu booking.
