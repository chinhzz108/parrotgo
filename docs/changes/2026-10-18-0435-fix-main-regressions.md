# Fix main regressions before Sprint 04 release

Thời điểm: 2026-10-18 04:35 UTC+7. Tên file: `2026-10-18-0435-fix-main-regressions.md`.

## Yêu cầu và mục tiêu

Sửa hai lỗi đã được xác nhận trên worktree `feature/parrotgo-main-20261018`: marker merge còn sót trong test hội thoại và câu chuyển tiếp địa chỉ bị cố định bằng tiếng Việt trong phiên tiếng Anh. Không thay đổi Sprint 04 hoặc luồng booking.

## Hành vi trước và sau

`tests/test_bot_conversation_fixes.py` không thể parse do marker conflict. Marker đã được gỡ và test chuyển tiếp địa chỉ được giữ nguyên.

`confirmed_address_transition` trước đây luôn trả câu tiếng Việt. Phiên có `response_language == "en"` hiện dùng helper tiếng Anh; phiên tiếng Việt giữ nguyên câu hiện có.

## File/module đã thay đổi

- `tests/test_bot_conversation_fixes.py`: gỡ marker, giữ coverage chuyển tiếp và thêm regression tiếng Anh.
- `src/services/language.py`: thêm helper render acknowledgement tiếng Anh.
- `src/services/response_planner.py`: chọn helper tiếng Anh theo ngôn ngữ phiên.

## Quyết định kỹ thuật và lý do

Thay đổi chỉ áp dụng cho text transition sau khi địa chỉ đã được xác nhận. Không thay đổi state, revision, booking consent, địa chỉ đã lưu hoặc số lần gọi LLM.

## Kiểm thử

- `python -m pytest -q tests/test_bot_conversation_fixes.py tests/test_loc01_location_bilingual.py tests/test_loc01_hardening.py`: 90 passed.
- `python -m pytest -q tests/test_sprint04_operator_tasks.py tests/test_prod03_journeys.py tests/test_prod03_voice_support.py tests/test_bot_conversation_fixes.py`: 88 passed, 1 warning.
- Full Python 3.12, Python 3.11, Node, robustness, secret scan và change-report validation: chưa chạy tại thời điểm báo cáo.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema, database, provider configuration hay feature flag. English speech/STT vẫn theo các flag hiện hành; thay đổi này chỉ là text rendering.

## Hạn chế còn lại và cách hoàn tác

Chưa có live-audio/provider validation. Có thể hoàn tác bằng cách đảo ba thay đổi runtime/test của tác vụ này; không đụng các thay đổi Sprint 04 đang có trong worktree.
