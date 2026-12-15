# BE-01.1 — Làm rõ hợp đồng metrics thoại

Thời điểm: 2026-10-17 15:48 (giờ Việt Nam, UTC+7). Tên file: `2026-10-17-1548-be01-1-metrics-contract.md`.

## Yêu cầu và mục tiêu

Bản vá nhỏ sau BE-01 (PR #11, HEAD `c8fcee5`) để làm rõ ý nghĩa metrics, không đổi hành vi: (A) `voice_metric_dropped` là marker event, không phải số mẫu bị bỏ; (B) `voice_barge_in_stop` là khoảng thời gian phía server; (C) ghi rõ thời điểm khởi tạo SQLite so với admission. Giữ `VOICE_METRICS_ENABLED=false` mặc định. Không đổi schema, tên metric, booking, hủy, quyết định lượt thoại, khu vực phục vụ, frontend, baseline robustness hay CI.

## Hành vi trước và sau

Code chạy không đổi; chỉ tài liệu và comment thay đổi, kèm test khóa ý nghĩa.

- `voice_metric_dropped`, trước: tài liệu viết "bỏ mẫu và ghi một dòng `voice_metric_dropped`", dễ bị hiểu là số mẫu bị bỏ. Sau: ghi rõ đây là marker event, tối đa một dòng mỗi lô ghi; số marker không phải số mẫu bị bỏ (số chính xác chỉ nằm trong bộ nhớ process); ghi marker là best-effort; process bị kill cứng mất mẫu và marker chưa flush.
- `voice_barge_in_stop`, trước: "yêu cầu ngắt → playout báo đã dừng". Sau: bắt đầu khi server yêu cầu ngắt, kết thúc ở callback playout bị ngắt phía server. Không chứng minh audio đã dừng ở loa khách, không phải độ trễ dừng do client xác nhận, ACK client không đóng khoảng này. Cơ chế bỏ qua playout cũ theo playback id giữ nguyên.
- Khởi tạo: ghi rõ rằng khi bật cờ, thiết lập SQLite chạy đồng bộ lúc tạo `VoiceController`, sau `admission.claim_voice` (`src/livekit_agent.py`). Tranh khóa có thể làm chậm khởi động thoại tối đa khoảng 10,5 giây (5 lần × 2 giây cộng 0,5 giây backoff). Không chạy trong callback audio. Không đổi admission.

## File/module đã thay đổi

- `src/services/voice_metrics.py`: docstring module (marker, barge-in, khởi tạo), comment `_prepare` và `_run`, docstring `summarize`.
- `src/services/voice_controller.py`: chỉ comment tại `_interrupt` về ý nghĩa `voice_barge_in_stop`.
- `docs/VOICE_LATENCY.md`: mục BE-01 cập nhật marker, barge-in, khởi tạo và ý nghĩa `counters` trong `/api/latency`.
- `tests/test_be01_1_metrics_contract.py` (mới, 9 test).
- `tests/test_be01_voice_metrics.py`: sửa race trong `test_samples_survive_a_worker_restart`. Test cũ dùng `del first`, không dừng hay flush writer thread của store đầu, nên mẫu đầu có thể chưa commit khi store thứ hai đọc. Lỗi xảy ra 1 lần trên Python 3.11 Docker; tái hiện chắc chắn khi làm chậm `_write` 0,3 giây (`del` → 1 mẫu, `close` → 2). Nay mô phỏng worker thoát bình thường bằng `first.close(timeout=5)` (đúng việc `atexit` làm); assertion `== 2` giữ nguyên.
- `docs/changes/2026-10-17-1548-be01-1-metrics-contract.md`: báo cáo này.

## Quyết định kỹ thuật và lý do

- Giữ `voice_metric_dropped` là bộ đếm marker theo yêu cầu, không thêm cột, tên metric hay trường API; chỉ làm rõ ý nghĩa.
- Không chuyển `_prepare` sang thread hoặc trước admission: việc đó đổi thứ tự khởi động thoại, ngoài phạm vi.
- Test hành vi (overflow, chia lô, marker mất khi ghi lỗi, barge-in so với ACK) mô tả hành vi hiện có, nên xanh cả trên `c8fcee5`. Test tài liệu là phần RED.

## Kiểm thử

Offline: `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`; thư mục tạm pytest `.tmp/be011/` được tạo trước khi chạy.

- RED: `tests/test_be01_1_metrics_contract.py` chạy trên bản xuất `c8fcee5` (git archive) → 1 failed (`test_documentation_states_the_metric_contract`), 8 passed. GREEN: 9 passed.
- BE-01 + BE-01.1: 37 passed (28 + 9).
- Python 3.12, toàn bộ suite: 1157 passed (sau khi sửa race; trước đó cũng 1157 passed).
- Python 3.11 (Docker `python:3.11-slim`, `--network none`): lần chạy đầu trước khi sửa: run 1 có 1 failed (`test_samples_survive_a_worker_restart`), run 2 có 1157 passed. Sau khi sửa: 2 lần chạy đều 1157 passed; các file BE-01 lặp 10 lần → 10/10; voice_controller 36, dashboard + LiveKit fencing 127, booking/idempotency/checkpoint 121, Hà Nội pilot + khu vực phục vụ 91, SQLite WAL + admission 26; cặp PR-07E 20/20.
- An toàn booking/hủy (3.12): 7 file booking/checkpoint/handoff → 154 passed; `-k "cancel or idempot"` → 23 passed.
- Node: 9/9 file `tests/*.cjs`.
- Robustness smoke/regression `--gate-safety`, base `c8fcee5` (git archive) so với candidate, cùng môi trường: giống hệt (smoke 0/2/10/0/0; regression 0/17/100/0/0 cho regressions/improved/missing/safety/new). Không làm mới baseline.
- `scripts/check_secrets.py`: 0 finding. `git diff --check`: sạch.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, tên metric, cấu hình hay lệnh chạy. `VOICE_METRICS_ENABLED` vẫn mặc định `false`. Booking, hủy và quyết định lượt thoại không đổi (không sửa code chạy).

## Hạn chế còn lại và cách hoàn tác

- Số mẫu bị bỏ chính xác vẫn chỉ có trong bộ nhớ process; marker chỉ báo có sự kiện bỏ mẫu.
- Độ trễ khởi tạo khi tranh khóa vẫn còn; nếu cần loại bỏ phải đổi thứ tự khởi động, cần duyệt riêng.
- Hoàn tác: revert commit này; chỉ ảnh hưởng tài liệu, comment và test.
