# Tách Web thành factory, runtime và router

Thời điểm: 13/10/2026 15:32 (Việt Nam, UTC+7).

## Yêu cầu và mục tiêu

Tách domain Web, quản lý state/tài nguyên theo app và giữ hợp đồng HTTP.

## Hành vi trước và sau

server.py trước chứa app/handler/global state. Sau có application/runtime/schemas/presentation và router sessions/livekit/tts/health/pages; server là ASGI entrypoint.

## File/module đã thay đổi

`src/web/` và test admission/acceptance/booking adapter/TTS; `tests/test_web_contract.py`, `tests/fixtures/web_openapi.json`.

## Quyết định kỹ thuật và lý do

create_app nhận runtime tiêm vào. Session/cache riêng, admission mặc định chung. Router lấy runtime từ Request, không import server hoặc giữ global giả. Load .env trước provider/routes; lifespan tạo/đóng client và dọn phiên hết hạn không đang giữ khóa.

## Kiểm thử

Đặt rõ `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false` trước import; dùng `PERSISTENT_DB_PATH`, `ADMISSION_DB_PATH` và basetemp riêng dưới `.tmp/repo-standardization/`. Lệnh nền `python -m pytest -q --basetemp=.tmp/repo-standardization/baseline-tests`: 217 đạt, 1 lỗi có sẵn. Sau refactor: 217 đạt, cùng 1 lỗi. Lệnh nghiệm thu `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/repo-standardization/final-tests`: 236 đạt, cùng 1 lỗi. Hai ca thêm sau collection về concurrency cùng phiên và ticket TTS expiry chạy riêng: 2 đạt. Validator chạy riêng lần cuối: 15 đạt. Test RAG đạt bằng cache embedding và Chroma riêng, không gọi provider live. Lỗi nền: `tests/test_booking_suggestions.py::test_place_lookup_then_explicit_replacement_keeps_address_validation`. Xem [bằng chứng tổng hợp](../../reports/repo-standardization-20261013/verification.json). Snapshot OpenAPI giống hệt trước thay đổi. Ca mới kiểm tra app isolation, admission chung, reaper, facade/worker import, cùng phiên serialize và ticket expiry.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API HTTP, schema database, dữ liệu seed, model/provider hoặc lệnh khởi chạy. Các module cũ xuất lại cùng hàm/class/singleton; biến private của test được patch ở module sở hữu. Giữ src.web.server:app, chạy trực tiếp server, request model/helper state, static UI và router nghiệm thu. Handler private direct cần Request nội bộ thay vì global.

## Hạn chế còn lại và cách hoàn tác

Một lỗi nền đổi pickup sang Hồ Gươm vẫn còn, không skip/xóa assertion. Không gọi provider/voice live hoặc deploy. Hoàn tác nhóm file của đợt này cùng nhau bằng revert khi đã commit hoặc hunk riêng trước commit; không cần migration, không reset thay đổi người dùng. Web vẫn giữ phiên trong RAM và dùng một Uvicorn worker; không nghiệm thu browser/microphone/LiveKit/Azure thật.
