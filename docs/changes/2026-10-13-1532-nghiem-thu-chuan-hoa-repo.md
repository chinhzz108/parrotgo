# Nghiệm thu chuẩn hóa repo

Thời điểm: 13/10/2026 15:32 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Đối chiếu kết quả cuối với nền, kiểm tra tài liệu/hợp đồng/dependency và ghi rõ giới hạn.

## Hành vi trước và sau

Đã hoàn thành tài liệu, gate, tách NLU/maps/Web và untracking dependency. Không ghi nhận lỗi test mới so với nền; lỗi nghiệp vụ Hồ Gươm được giữ ngoài phạm vi refactor.

## File/module đã thay đổi

Toàn bộ nhóm file của năm đợt trước; bằng chứng tổng hợp reports/repo-standardization-20261013/verification.json. Sáu báo cáo độc lập, chưa tự tạo commit.

## Quyết định kỹ thuật và lý do

Dùng snapshot OpenAPI và test isolation/facade để bảo vệ giao diện; validator chạy repo Git tạm thay vì commit repo chính để kiểm tra. Không skip test lỗi nền.

## Kiểm thử

Đặt rõ `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false` trước import; dùng `PERSISTENT_DB_PATH`, `ADMISSION_DB_PATH` và basetemp riêng dưới `.tmp/repo-standardization/`. Lệnh nền `python -m pytest -q --basetemp=.tmp/repo-standardization/baseline-tests`: 217 đạt, 1 lỗi có sẵn. Sau refactor: 217 đạt, cùng 1 lỗi. Lệnh nghiệm thu `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/repo-standardization/final-tests`: 236 đạt, cùng 1 lỗi. Hai ca thêm sau collection về concurrency cùng phiên và ticket TTS expiry chạy riêng: 2 đạt. Validator chạy riêng lần cuối: 15 đạt. Test RAG đạt bằng cache embedding và Chroma riêng, không gọi provider live. Lỗi nền: `tests/test_booking_suggestions.py::test_place_lookup_then_explicit_replacement_keeps_address_validation`. Xem [bằng chứng tổng hợp](../../reports/repo-standardization-20261013/verification.json). Ruff F/E9/I trên package mới/facade/Web/validator/test mới đạt; git diff --check không có lỗi whitespace. Kiểm tra liên kết Markdown local, không tải website ngoài.

Kiểm tra bàn giao cuối: 52 liên kết local trong 18 file Markdown hợp lệ; sáu báo cáo đạt validator. YAML workflow parse hợp lệ với contents:read và persist-credentials:false. Smoke `--help` cho CLI runner, testing CLI, data CLI và worker LiveKit đều exit code 0; không khởi động service hoặc gọi provider.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API HTTP, schema database, dữ liệu seed, model/provider hoặc lệnh khởi chạy. Các module cũ xuất lại cùng hàm/class/singleton; biến private của test được patch ở module sở hữu. Dependency removals đã staged, mọi file dependency còn nguyên trên máy. Không commit/push/deploy.

## Hạn chế còn lại và cách hoàn tác

Một lỗi nền đổi pickup sang Hồ Gươm vẫn còn, không skip/xóa assertion. Không gọi provider/voice live hoặc deploy. Hoàn tác nhóm file của đợt này cùng nhau bằng revert khi đã commit hoặc hunk riêng trước commit; không cần migration, không reset thay đổi người dùng. Hai cảnh báo deprecation từ google-genai và Chroma có sẵn. Required check/CI remote và provider/voice live chưa xác minh. Hoàn tác theo nhóm tác vụ, giữ bằng chứng và báo cáo lịch sử.
