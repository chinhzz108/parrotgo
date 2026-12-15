# Đợt 3 — Delivery guard và xử lý audio

Thời điểm: 15/10/2026 19:01, Việt Nam UTC+7.

## Yêu cầu và mục tiêu

Không xác nhận câu hỏi chưa phát đủ/đầu ra không khả dụng; bỏ callback/ACK cũ; không để khóa DB chặn audio loop.

## Hành vi trước và sau

Guard cần server playout và ACK browser đúng response/segment/playback. Mute/lỗi autoplay/mất track-kết nối vô hiệu eligibility; bật loa lại phát lại câu hỏi. Client thiếu giao thức được hướng dẫn reload/nhập chữ. RunnerBridge giữ thứ tự commit/invalidate kể cả double cancel; commit thắng được đối soát. Ngân sách 8 giây prepare/12 giây audio đầu; kết quả quá hạn bị vô hiệu. Một filler/lượt, cache tốc độ 1/0,85; prefetch một đoạn queue một frame đóng stream khi hủy. RAG dùng pool HTTP; map/RAG nhận deadline còn lại; useful metric mỗi lượt một mẫu, browser tách riêng.

## File/module đã thay đổi

`output_delivery.py`, `runner_bridge.py`, `audio_prefetch.py`, `deadline.py`, `voice_controller.py`, worker, dashboard_voice/text, rag_client, vietmap_v4, validators/NLU và app.js. Tests kiểm tra ACK cũ/mute-replay, callback cũ, STT thiếu final khi đang phát, bridge double cancel, prefetch cleanup.

## Quyết định kỹ thuật và lý do

ACK là trạng thái ứng dụng, không chứng minh khách nghe tại tai. SDK 1.8 không có ID callback nên adapter gắn lifecycle FIFO/timestamp và barrier SpeechHandle; không giả vờ rollback commit đã thắng. SQLite worker đưa vào thread. Không bật map parallel/alias hoặc đổi provider/model.

## Kiểm thử

Toàn suite cuối: `499 passed, 2 warnings in 112.42s (0:01:52)`. Lệnh: `.venv\Scripts\python.exe -m pytest tests -q -p no:cacheprovider --basetemp=.tmp/agent-implementation/final-suite`. Môi trường đặt trước import: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `APP_ENV=local`, dashboard/auth tắt; SQLite riêng `.tmp/agent-implementation/bookings.db`, admission riêng `.tmp/agent-implementation/admission.db`. Log: `reports/agent-implementation-20261015/final-suite.txt`. Nhóm voice/recovery/acceptance cuối riêng **76 passed**, log `final-focused.txt`; mốc toàn suite trước đó **497 passed**, log `full5.txt`. Không skip/xóa assertion bảo vệ booking. Hai warning deprecation SDK/Chroma không là lỗi test. `node --check src/web/static/js/app.js` và compileall đã chạy thành công trước bàn giao. Các vòng đầu có lỗi kỳ vọng focus/carry cũ, test callback đồng bộ và hồi phục overlap; log được giữ, sửa hành vi/test đúng contract rồi chạy lại. Xem [chi tiết và giới hạn](../AGENT_RESILIENCE.md).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Thêm protocol output 1 và metadata; cần đồng bộ Web/worker và reload client. Facade, endpoint và field cũ giữ nguyên. Thêm cấu hình ngân sách trong .env.example; không sửa .env. Không commit/push/deploy; không sửa báo cáo kiểm toán hoặc artifact có sẵn của người dùng.

## Hạn chế còn lại và cách hoàn tác

Chưa có capture loa/provider/mạng thật: chưa kết luận median giảm 20%, p95 hay tiếng giật/ngắt. SDK lifecycle cần staging nghiệm thu. Core timeout vô hiệu executor nhưng không thể giết thread/provider đang chạy. Hoàn tác đồng bộ worker/client và helper mới; dùng image hiểu schema v4 nếu đã migrate, không khôi phục DB cũ.
