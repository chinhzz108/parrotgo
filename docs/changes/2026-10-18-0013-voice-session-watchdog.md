# Watchdog thời lượng cuộc gọi thoại

Thời điểm: 2026-10-18 00:13 (giờ Việt Nam, UTC+7). Tên file: `2026-10-18-0013-voice-session-watchdog.md`.

## Yêu cầu và mục tiêu

Chặn chi phí và rủi ro của cuộc gọi kéo dài: khi tới hạn `VOICE_MAX_CALL_DURATION_SECONDS`, job LiveKit phải tự kết thúc ngay cả khi khách im lặng, không còn gọi provider và không commit booking sau hạn. Base `feff94c` (con của main `96438ad`). Kiểm thử offline, không gọi provider.

## Hành vi trước và sau

- Trước: hạn thời lượng của `voice_cost_guard` chỉ được kiểm khi có lần `reserve()` tiếp theo. Không có gì kết thúc cuộc gọi, nên STT vẫn chạy khi khách giữ máy. Gọi `VoiceController.aclose()` lần thứ hai ném `RuntimeError` (token ContextVar đã dùng), làm dừng giữa chừng phần dọn dẹp lúc tắt job.
- Sau:
  - Watchdog theo mốc `monotonic` đóng controller, tắt audio input và gọi `ctx.shutdown()` đúng một lần (khóa và cờ chống chạy đua). Callback shutdown hủy watchdog.
  - `SessionRunner.commit_voice_turn(..., deadline=)` từ chối commit sau hạn. Controller không commit khi đã quá hạn phiên.
  - `aclose()` idempotent: token ngân sách chỉ trả một lần, nên callback `cleanup_voice` chạy tiếp tới `tts.aclose()`.

## File/module đã thay đổi

- `src/livekit_agent.py`: `_call_deadline_watchdog`, đăng ký và hủy watchdog trong `entrypoint`.
- `src/cli/runner.py`: tham số `deadline` cho `commit_voice_turn`.
- `src/services/voice_controller.py`: `session_deadline`; không commit sau hạn; `aclose()` idempotent.
- `tests/test_voice_session_watchdog.py` (mới, 9 test): đóng job và audio đúng hạn, chống chạy đua, khởi động chưa có controller, đóng hai lần, runner và controller không commit sau hạn, chặn LLM/TTS/Map sau hạn.
- `docs/changes/2026-10-18-0013-voice-session-watchdog.md`: báo cáo này.

## Quyết định kỹ thuật và lý do

- Dùng `ctx.shutdown()` của LiveKit để các callback có sẵn (`release_slot`, `cleanup_voice`) thực hiện giải phóng admission và đóng TTS, không viết lại logic dọn dẹp.
- Sửa lỗi đóng hai lần ở `aclose()` thay vì nới `close_session` cho mọi ngoại lệ, để chỉ bỏ qua trường hợp đã biết.

## Kiểm thử

Offline, `PARROTGO_DISABLE_DOTENV=1 APP_ENV=local LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`, Python 3.12.12 (venv gitignored dùng gói đã cài).

- Toàn bộ suite: 1512 passed, exit 0. Các test wrapper chạy được vì `.venv/bin/python` hợp lệ.
- `tests/test_voice_session_watchdog.py`: 9 passed.
- Nhóm voice/admission/cost guard: 102 passed.
- Secret scan 0 finding; `git diff --check` sạch.
- Chưa chạy: cuộc gọi LiveKit/Azure thật.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema hay cấu hình mặc định. `commit_voice_turn` thêm tham số tùy chọn `deadline` (mặc định `None`, giữ hành vi cũ). Giới hạn thời lượng vẫn là `VOICE_MAX_CALL_DURATION_SECONDS` (mặc định 900 giây).

## Hạn chế còn lại và cách hoàn tác

- Chưa kiểm với job LiveKit thật; việc giải phóng STT dựa vào SDK khi job tắt.
- TTS warm-up khi bật, `/api/tts`, STT của dashboard, retry bên trong SDK và tổng mức dùng qua nhiều worker vẫn chưa nằm trong ngân sách.
- Hoàn tác: revert commit.
