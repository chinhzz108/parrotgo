# Agent: delivery, STT và khôi phục yêu cầu

Cập nhật local 16/10/2026: [giao kết quả booking](BOOKING_COMPLETION.md) bổ sung theo dõi riêng lời chốt, ACK nhận kết quả và UI giữ mã đơn. Địa chỉ phục vụ toàn quốc. Các kết quả nghiệm thu lịch sử bên dưới không thay thế báo cáo mới.

Triển khai local 15/10/2026. Chưa nghiệm thu audio live, chưa deploy hoặc migrate DB vận hành.

Quyết định phát hành tiếp theo của người dùng: bỏ bước nghiệm thu live trước push để VPS triển khai và kiểm thử trực tiếp trên web. Không lấy quyết định này làm kết quả đo audio đạt. Giữ CI offline, preflight nhạc chờ, drain/backup/migration và health checks hiện có; không thêm gate nghiệm thu live. Asset app.js được đổi cache version để tải giao thức delivery mới.

Báo cáo triển khai: [đợt 1](changes/2026-10-15-1730-agent-dot-1-hieu-hoi-thoai.md), [đợt 2](changes/2026-10-15-1901-agent-dot-2-stt-va-phuc-hoi-luot.md), [đợt 3](changes/2026-10-15-1901-agent-dot-3-delivery-va-audio.md), [đợt 4](changes/2026-10-15-1901-agent-dot-4-checkpoint-va-goi-lai.md), [đợt 5](changes/2026-10-15-1901-agent-dot-5-nghiem-thu-va-don-code.md). Toàn suite cuối **499 passed**, nhóm hồi quy cuối **76 passed**; xem log trong thư mục bằng chứng. Chưa kết luận đủ điều kiện phát hành.

Báo cáo triển khai: [đợt 1](changes/2026-10-15-1730-agent-dot-1-hieu-hoi-thoai.md), [đợt 2](changes/2026-10-15-1901-agent-dot-2-stt-va-phuc-hoi-luot.md), [đợt 3](changes/2026-10-15-1901-agent-dot-3-delivery-va-audio.md), [đợt 4](changes/2026-10-15-1901-agent-dot-4-checkpoint-va-goi-lai.md), [đợt 5](changes/2026-10-15-1901-agent-dot-5-nghiem-thu-va-don-code.md). Toàn suite cuối **499 passed**, nhóm hồi quy cuối **76 passed**; xem log trong thư mục bằng chứng. Chưa kết luận đủ điều kiện phát hành.

## Hội thoại và STT

Phần dẫn đính chính tách khỏi dữ liệu; qualifier địa danh giữ nguyên. `pending_location_query` giữ truy vấn vị trí thất bại; sửa tên tiếp tục QA. `pending_address_phrase` giữ quyết định đón/đến. Cả hai chặn xác nhận booking cũ. Phủ định/câu hỏi không biến thành lựa chọn khẳng định. NLU live đối chiếu xe/số khách/thời gian với nguồn phát ngôn; không dựa riêng confidence. POI chưa verified đi qua adapter bản đồ kể cả QA. Lời chào dùng response planner/focus điểm đón.

`TranscriptSegments` giữ ID theo track qua interim/final, kể cả provider chỉ cấp ID ở final; binding giới hạn 256. Không gộp theo chữ/thời gian. Một lượt nghiệp vụ có thể có nhiều final. Trace `accepted` liên kết các ID đoạn với turn; `final_received` chưa nghĩa Agent đã xử lý. Trace vận hành chỉ có ID/stage/reason, không thêm lời khách.

Watchdog final 3 giây sau khi dừng nói, gia hạn khi nhận dạng tiến triển; bao phủ cả VAD có tiếng nhưng STT không trả chữ. Partial không commit; các final chưa commit trước đó được giữ qua ngắt lời. Lượt timeout nội bộ đếm lỗi theo quyết định/revision: sau hai lần đề nghị người hỗ trợ/nhập chữ, chỉ handoff khi khách chọn; im lặng sau đề nghị kết thúc lịch sự. Sau 10 giây không tiến triển, giao diện hiện tình trạng STT và lựa chọn hỗ trợ; nhập chữ/tắt mic được tách riêng.

Giới hạn SDK: event STT có thể thiếu ID và thời điểm audio nguồn. Không thể chứng minh một final vô danh phát lại sau khi đoạn mới bắt đầu là trùng chỉ từ chữ/thời điểm nhận. Không dùng heuristic ghép theo chữ để che giới hạn này; cần kiểm tra provider live.

## Delivery và deadline

Worker yêu cầu output protocol 1, với response/segment/playback ID. Eligibility voice cần câu hỏi phát xong ở server và browser ACK output khả dụng cho đúng lần phát. Mute, autoplay lỗi, mất track/kết nối vô hiệu eligibility; bật lại loa đọc lại câu hỏi. ACK chỉ phản ánh ứng dụng, không chứng minh nghe tại tai. Client thiếu ACK phải bật loa/reload hoặc nhập chữ; không được bypass guard.

SDK 1.8 không có segment ID trên callback playback. Worker liên kết lifecycle theo thứ tự và timestamp; guard bỏ callback sai ID. Barrier ngắt đợi handle cũ ổn định trước lượt mới. Cần nghiệm thu callback/mạng thật trên staging.

`RunnerBridge` đưa thao tác chờ lock/SQLite khỏi audio loop và tuần tự hóa theo phiên, kể cả caller bị hủy nhiều lần. Commit thắng trước cancel thì đối soát kết quả; invalidate thắng thì epoch/version chặn kết quả cũ. Transcript/dashboard/admission worker dùng thread cho DB.

Ngân sách chuẩn bị core 8 giây; tới audio hữu ích đầu tiên 12 giây. Executor quá hạn có thể còn chạy nhưng không được commit. Map singleflight/semaphore/HTTP và RAG nhận deadline còn lại. Client HTTP RAG dùng lại qua provider pool. Một filler/lượt, cache ưu tiên tốc độ 1 và 0,85; prefetch tối đa một đoạn tiếp theo bằng queue một frame, hủy producer đóng stream.

Worker `useful_audio` và browser `browser_useful_audio` mỗi lượt một mẫu. TTS first byte/từng đoạn tách riêng. Browser RMS là tín hiệu số, không phải capture tại loa. `/api/latency` process Web không đại diện toàn cuộc gọi.

## Checkpoint và migration v4

V4 thêm `agent_requests`, `agent_request_sessions`, scope resume trên `dashboard_calls`. Checkpoint version/generation/booking ID cùng giao dịch SQLite với booking; `BEGIN IMMEDIATE` phân định claim generation và commit. Worker cũ mất generation không ghi được và được đóng phòng khi reconcile.

Trong 900 giây, tìm ứng viên theo account hoặc quyền truy cập call được backend xác thực. Không gộp theo điện thoại/địa chỉ. Bot/giao diện hỏi tiếp tục/đặt mới trước khi áp dụng checkpoint. Tiếp tục nạp trạng thái đã commit, không replay graph lịch sử; tạo ID phản hồi mới, không khôi phục eligibility đã nghe. Reducer kiểm tra giờ đón hết hạn trước khi đọc lại. Booking đã commit chỉ thông báo lại; chọn đặt mới giữ yêu cầu mới.

Operator thắng checkpoint (PR-04): `DashboardBooking.commit` tăng `agent_requests.generation` trong cùng giao dịch, nên mọi lượt AI đang chuẩn bị, chưa commit hoặc của worker cũ đều bị từ chối (`Request ownership superseded`). Nếu request có booking không do AI ghi nhận, booking đã hủy, hoặc booking có dòng trong `dashboard_booking_audit`, thì `resumable_request` không mời tiếp tục và `resume_request` từ chối (fail closed). Khi đó khách được hướng sang hỗ trợ hoặc đặt mới; AI không tự chọn giữa checkpoint và booking. Booking AI không có thao tác operator vẫn khôi phục như cũ. Outbox `booking.*` mang `revision`, `request_id`, `generation`.

Admission vẫn dùng bảng chung. API chỉ thay lease cũ khi call đã ended và quyền truy cập/account hợp lệ. Sau booked/canceled đợi lời kết rồi shutdown/release, tối đa 10 giây. Handoff giữ chờ 120 giây rồi callback theo chính sách cũ.

Drain cuộc gọi, maintenance, backup rồi migrate tường minh bằng CLI hiện có:

```powershell
.venv\Scripts\python.exe -m src.cli.dashboard --db data/parrotgo.db --backup .tmp/parrotgo-before-v4.sqlite3
```

Đây là hướng dẫn, chưa chạy trên DB thật. Đồng bộ Web/worker và buộc reload client. Dashboard yêu cầu v4. SQLiteManager vẫn đọc DB legacy; lịch sử không checkpoint không tự biến thành yêu cầu có thể khôi phục. Rollback bằng image hiểu v4/bản tương thích đã thử; không chép backup cũ đè booking mới.

## Nghiệm thu và giới hạn

Offline dùng `.venv`, mock LLM/map, RAG tắt và DB/basetemp riêng dưới `.tmp/`. Bằng chứng: `reports/agent-implementation-20261015/`; kết quả từng mốc nằm trong báo cáo mới `docs/changes/`.

Live chưa chạy. `scripts/estimate_voice_acceptance.py` lập dự toán, không gọi provider. Sau chốt đơn giá/trần chi phí, đo cùng device/provider/network ở tải 1/4, đủ quiet, soft_slow, self_correction, speakerphone, traffic, tv, bystander. Chạy `scripts/assess_voice_acceptance.py EVIDENCE.json --output RESULT.json`: yêu cầu capture tại loa, median giảm ít nhất 20%, p95 tăng tối đa 10%, ngắt nhầm dưới 2%, không tăng mất lời. Script không tự thu/tạo số đo; synthetic test chỉ kiểm tra công thức.

Chưa kết luận phân biệt mọi speaker nền. Nếu không đạt, bàn giao capture và phương án lọc giọng kèm dự toán riêng. Không đổi provider/model, chưa bật parallel/alias/outing mặc định, chưa tích hợp điều phối tài xế. Gates/fuzzy cache APIs chưa nối Agent; giữ API tương thích. Đã bỏ helper/instance nội bộ xác nhận không có caller; giữ facade và field lịch sử.

Luồng khôi phục khi operator đang tiếp quản/callback hoặc booking đã được operator sửa cần kiểm thử tích hợp riêng trước phát hành. Test core checkpoint không đủ chứng minh đồng bộ toàn luồng human. Các chỉ tiêu capture tại loa vẫn chưa có kết quả; dự toán hiện chỉ có lượng sử dụng, chưa có đơn giá và trần chi phí được duyệt.

Luồng khôi phục khi operator đang tiếp quản/callback hoặc booking đã được operator sửa cần kiểm thử tích hợp riêng trước phát hành. Test core checkpoint không đủ chứng minh đồng bộ toàn luồng human. Các chỉ tiêu capture tại loa vẫn chưa có kết quả; dự toán hiện chỉ có lượng sử dụng, chưa có đơn giá và trần chi phí được duyệt.
