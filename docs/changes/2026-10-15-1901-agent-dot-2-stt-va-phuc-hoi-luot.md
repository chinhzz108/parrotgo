# Đợt 2 — STT, lịch sử và phục hồi lượt

Thời điểm: 15/10/2026 19:01, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Giữ thông tin đã nhận, một hàng interim/final theo đoạn; không treo khi thiếu final; giới hạn hỏi lại.

## Hành vi trước và sau

Adapter cấp ID theo track, giữ ID nếu provider chỉ cấp ở final; không ghép theo chữ/thời gian. Nhiều final thuộc một lượt nghiệp vụ. Watchdog 3 giây bao phủ cả STT không trả chữ; partial không được commit, final trước đó giữ làm carry. Sau 10 giây không tiến triển có trạng thái/chọn hỗ trợ; mic tắt/nhập chữ được phân biệt. Hai thất bại cùng quyết định đề nghị hỗ trợ; chỉ chuyển khi chọn, im lặng tiếp kết thúc lịch sự. Trace ID/reason liên kết final/accepted/extracted/prepared/committed/discarded.

## File/module đã thay đổi

`src/services/transcript_segments.py`, `voice_controller.py`, worker, state/reducer/policy/templates và tests/test_agent_resilience.py. Bộ test carry được đổi từ bỏ câu trước sang giữ câu trước đúng yêu cầu mới; test production event được chạy trong loop thật.

## Quyết định kỹ thuật và lý do

ID đoạn và epoch nghiệp vụ tách biệt. Không commit partial để tránh suy diễn lời khách. Counter thuộc reducer, gắn quyết định/revision. Không dùng transcript khách trong trace vận hành.

## Kiểm thử

Toàn suite cuối: `499 passed, 2 warnings in 112.42s (0:01:52)`. Lệnh: `.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp=.tmp/agent-implementation/final-suite`. Môi trường đặt trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, dashboard/auth tắt; SQLite riêng `.tmp/agent-implementation/bookings.db`, admission riêng `.tmp/agent-implementation/admission.db`. Log: `reports/agent-implementation-20261015/final-suite.txt`. Nhóm voice/recovery/acceptance cuối riêng **76 passed**, log `final-focused.txt`; mốc toàn suite trước đó **497 passed**, log `full5.txt`. Không skip/xóa assertion bảo vệ booking. Hai warning deprecation SDK/Chroma không là lỗi test. `node --check src/web/static/js/app.js` và compileall đã chạy thành công trước bàn giao. Các vòng đầu có lỗi kỳ vọng focus/carry cũ, test callback đồng bộ và hồi phục overlap; log được giữ, sửa hành vi/test đúng contract rồi chạy lại. Xem [chi tiết và giới hạn](../AGENT_RESILIENCE.md).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Thêm state/config/data-channel metadata; không đổi endpoint, seed/provider. Lịch sử SQLite dùng unique room/track/item sẵn có; không tạo bộ lưu session toàn cục. Không commit/push/deploy; không sửa báo cáo kiểm toán hoặc artifact có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

SDK không có ID/thời điểm audio nguồn thì final vô danh phát lại sau đoạn mới không thể được chứng minh là trùng bằng chữ/thời gian. Ca provider thực tế này chưa nghiệm thu; không hứa đã giải quyết mọi biến thể. Hoàn tác code theo hunk cùng test và các phần giao thức đồng bộ; không xóa bằng chứng cũ.
