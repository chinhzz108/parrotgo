# Đợt 5 — Công cụ nghiệm thu và dọn code

Thời điểm: 15/10/2026 19:01, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Giữ DSP/provider baseline, dọn code xác nhận không có caller và chuẩn bị nghiệm thu tiếng ồn có dự toán.

## Hành vi trước và sau

Xóa continuation whitelist đã hết tác dụng, mixed_request_part, join_speech, _render_candidate_choices và singleton embedding_adapter không có nơi đọc; class embedding và facade giữ nguyên. Test mặc định phân biệt parallel/alias/outing đang tắt với code chết. Thêm evaluator chỉ đọc evidence tại loa, cùng setup và tải 1/4, đủ nhóm nhiễu; không chạy hoặc tạo số đo live.

## File/module đã thay đổi

`scripts/assess_voice_acceptance.py`, tests/test_voice_acceptance.py, tests/test_agent_resilience.py; helpers trong templates/vehicle_advice/embedding_adapter. Cập nhật docs/AGENT_RESILIENCE.md, REPO_GUIDE, ARCHITECTURE, VOICE_INTERRUPTION, VOICE_LATENCY và .env.example.

## Quyết định kỹ thuật và lý do

Tìm caller trong src/tests/scripts trước xóa; giữ DB/facade/API/config tương thích. Gates/fuzzy cache chưa nối Agent được ghi rõ, không tự bật. Không chỉnh hàng loạt VAD/AEC/noise suppression/AGC để che lỗi lượt.

## Kiểm thử

Toàn suite cuối: `499 passed, 2 warnings in 112.42s (0:01:52)`. Lệnh: `.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp=.tmp/agent-implementation/final-suite`. Môi trường đặt trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, dashboard/auth tắt; SQLite riêng `.tmp/agent-implementation/bookings.db`, admission riêng `.tmp/agent-implementation/admission.db`. Log: `reports/agent-implementation-20261015/final-suite.txt`. Nhóm voice/recovery/acceptance cuối riêng **76 passed**, log `final-focused.txt`; mốc toàn suite trước đó **497 passed**, log `full5.txt`. Không skip/xóa assertion bảo vệ booking. Hai warning deprecation SDK/Chroma không là lỗi test. `node --check src/web/static/js/app.js` và compileall đã chạy thành công trước bàn giao. Các vòng đầu có lỗi kỳ vọng focus/carry cũ, test callback đồng bộ và hồi phục overlap; log được giữ, sửa hành vi/test đúng contract rồi chạy lại. Xem [chi tiết và giới hạn](../AGENT_RESILIENCE.md).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi dependency, provider/model/seed hoặc tích hợp điều phối. Công cụ assess dùng JSON evidence, không gọi mạng. estimate_voice_acceptance.py đã tạo live-budget-envelope.json: 480 lượt, 2 giờ STT, 576.000 ký tự TTS, 1.680.000 input/240.000 output token và 2.880 map request; dự phòng 25%, đơn giá/tổng tiền chưa có nên chưa cấp phép chạy live. Không commit/push/deploy; không sửa báo cáo kiểm toán hoặc artifact có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Chưa nghiệm thu giọng nhỏ/chậm, TV/xe/người bên cạnh tại loa; chưa có kết luận ngắt nhầm dưới 2% hoặc không mất lời. Dữ liệu synthetic chỉ xác minh công thức evaluator, không là kết quả live. Chờ chốt dự toán/trần chi phí và staging đồng bộ trước chạy. Nếu giọng nền không đạt, đề xuất dịch vụ lọc kèm chi phí sau; không tự tích hợp. Hoàn tác helper/docs/tests theo hunk, giữ bằng chứng và dữ liệu khách hiện có.
