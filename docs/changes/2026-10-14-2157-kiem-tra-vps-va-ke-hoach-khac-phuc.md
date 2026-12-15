# Kiểm tra VPS và kế hoạch khắc phục năm vấn đề

Thời điểm: 2026-10-14 21:57, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Đọc hướng dẫn SSH mới, kiểm tra mã nguồn/cấu hình VPS khi cần và lập kế hoạch sửa các vấn đề người dùng đã nêu: trả lời giá, panel gọi điện/logo Google, dashboard tại domain gốc, dashboard giật/nháy/lịch sử khi hai operator truy cập, và phục vụ nhiều cuộc gọi đồng thời.

Phạm vi tác vụ này là kiểm tra chỉ đọc VPS và lưu kế hoạch. Chưa triển khai sửa code hay production. Báo cáo này bổ sung bằng chứng thực cho [phân tích trước](2026-10-14-2048-phan-tich-gia-cuoc-giao-dien-va-dong-thoi.md), không sửa báo cáo lịch sử.

## Hành vi trước và sau

Ứng dụng giữ nguyên. Đã chuyển một số giả thuyết thành bằng chứng runtime, và xác định kế hoạch thực hiện/tiêu chí nghiệm thu dưới đây.

### Bằng chứng VPS ngày 14/10/2026, khoảng 21:52–21:56

- SSH theo [DEPLOYMENT_VPS.md](../DEPLOYMENT_VPS.md) thành công với user/host được hướng dẫn. Không xuất nội dung khóa, secret, email tài khoản hoặc transcript.
- Web healthy, Redis healthy, agent Up khoảng 3 giờ, RAG init Exited (0). Hai container Web/voice cũ đã dừng. Ứng dụng khác và Caddy vẫn chạy.
- Checkout VPS HEAD `1a16cd13b392dea22ebbf780d5eea7b4766d1611`; image Web/agent có nhãn revision `767439bde8f7aed02ad845401b09d878c81e64aa`, image ID `sha256:4b4ce7e1be7e1a96e022e61ed69049f7d6516a156238e88671fd30dcd5071fc6`. Checkout không phải bằng chứng phiên bản container đang chạy.
- Runtime Web/agent cùng bật RAG, dùng `/app/data/chroma_data`, booking `/app/data/parrotgo.db`, admission `/app/data/admission.sqlite3`, giới hạn 4. Web production bật dashboard và customer auth. Embedding ONNX all-MiniLM-L6-v2. Không đổi mode/provider.
- Log init: `FAQ store already populated; preserving existing policies.` SQLite Chroma được đọc bằng `mode=ro`: collection `parrotgo_faq`, 179 bản ghi approved/metadata; các bản ghi FAQ giá được quan sát là v2. Không có key `answer_oto_4_cho`/`answer_oto_7_cho` trong thống kê metadata của kho này.
- Đọc code trong image xác nhận nhánh `strict_vehicle` tìm đáp án riêng và loại đáp án gộp xe khác, cũng như frontend `replaceChildren()`, `await list()` cho update và `document.body.append(panel)`.
- Booking DB chỉ được đọc số lượng: 36 hồ sơ dashboard `ended`, 2 request callback, 304 outbox event (sequence 1–304). Không đọc nội dung hồ sơ. Có dữ liệu lịch sử trên DB, chưa chứng minh API/browser render đúng.
- Caddy v2.11.6. File đang mount có `handle / { redir /dashboard 302 }`. Đọc config đã nạp qua admin localhost xác nhận `redir` thành handler khớp path `/dashboard`, Location `302`, status 302. Rule này nằm trong handle chỉ khớp `/`, nên không chạy với request `/`.
- HTTPS dashboard `/` trả 200, content-length 0; `/dashboard` trả 200, tải 9618 byte. Đây là bằng chứng lỗi rule redirect thực tế, không chỉ giả thuyết file chưa reload. Rule maintenance thủ công không xuất hiện trong Caddyfile/config quan sát.
- Máy có 2 CPU, RAM tổng khoảng 3,8 GiB, khả dụng 2,2 GiB, không swap. Snapshot Docker: agent khoảng 672,6 MiB, Web 107,8 MiB; CPU thời điểm xem thấp. Không dùng snapshot nhàn rỗi để khẳng định sức tải bốn cuộc thật.
- Checkout VPS có sửa `.gitignore` và thư mục chưa theo dõi `deploy/deploy/`; bảo toàn, không pull/reset/dọn dẹp.

### Kế hoạch thực hiện

#### Đợt 1 — khôi phục trả lời giá và dashboard tại domain gốc

1. Giá: xác minh seed trong image đích có FAQ giá v3 và đáp án riêng; kiểm tra đường upsert bảo toàn metadata đó. Tạo bản sao/backup Chroma nhất quán trước cập nhật, xác định các chính sách operator quản lý để tránh ghi đè toàn bộ kho ngoài ý muốn. Cập nhật có chủ đích FAQ bị lệch phiên bản, giữ quy tắc approved/scope và bộ lọc không trả giá của xe khác. Không sửa bằng cách bật mock hoặc bỏ ngưỡng tin cậy.
2. Tách bootstrap kho mới khỏi cập nhật chính sách kho cũ: bổ sung kiểm tra phiên bản/metadata FAQ và chẩn đoán lỗi có thể quan sát; không tự ghi đè dữ liệu operator mỗi lần startup. Runbook release cần chỉ rõ bước cập nhật FAQ nếu seed thay đổi.
3. Domain gốc: dùng Caddy route `/` ở domain dashboard, rewrite nội bộ tới `/dashboard` rồi proxy backend để trình duyệt giữ URL `/`. Giữ `/dashboard` làm alias tương thích, giữ callback/API/static và các domain khác. Không chỉ sửa redirect nếu yêu cầu cuối cùng là URL giữ domain gốc.
4. Rà các mẫu Caddy và tài liệu có `redir /dashboard 302`; nếu còn sử dụng redirect ở nơi khác thì dùng matcher rõ ràng, kiểm tra config adapted để tránh Location sai. Sửa file mẫu và cấu hình host trong bước triển khai có backup, validate rồi reload.

Nghiệm thu: câu hỏi giá chung, xe 4 chỗ, xe 7 chỗ, xe đã chọn, và câu hỏi nhiều ý trả lời đúng scope; FAQ approved/operator còn nguyên; domain gốc tải dashboard với nội dung HTML và URL giữ `/`; đăng nhập/callback/logout/API vẫn hoạt động; domain khách không truy cập API operator. Kiểm tra offline RAG với kho riêng/cache, sau đó nghiệm thu truy xuất trên dữ liệu production đã cập nhật theo phạm vi cho phép.

#### Đợt 2 — tích hợp panel và logo vào giao diện gọi

1. Đưa panel trạng thái/yêu cầu tổng đài viên vào vùng định sẵn trong khung gọi, bỏ append ngang hàng vào body và CSS inline rời rạc. Giữ callback, tiếp quản, tin chữ, audio attachment và lifecycle event.
2. Kiểm tra SVG Google người dùng cung cấp, tích hợp thành asset static và tham chiếu từ nút đăng nhập; xem cả trang dashboard nếu dùng nút Google riêng. Giữ logo ParrotGo. Đồng bộ cache version asset để browser nhận bản mới.
3. Render/kiểm tra desktop và mobile, tên dài, transcript dài, chuyển bot/chờ/operator/callback/ended và chế độ local không Google.

Nghiệm thu: panel nằm trong khung chính ở mọi trạng thái, không tràn ngang hoặc che nút; logo Google SVG hiển thị; gửi chữ/mic/nút handoff/callback còn hoạt động. Dùng test frontend hiện có và kiểm tra browser thực, không chỉ syntax.

#### Đợt 3 — sửa realtime, lịch sử và tải dashboard

1. Khi mở SSE lần đầu, gửi snapshot/điểm đồng bộ hiện tại thay vì buộc UI xử lý toàn bộ outbox quá khứ. Thiết kế cursor cùng snapshot/list để không bỏ mất sự kiện giữa hai bước. Khi reconnect, giữ replay từ Last-Event-ID; không xóa outbox để giảm tải.
2. Gộp invalidation, giới hạn một lượt tải danh sách đang chạy và một lượt chờ cập nhật; guard response theo generation của tab/filter/offset. Chỉ refresh list khi event ảnh hưởng view, chỉ detail đang mở khi liên quan. Tránh tải toàn bộ transcript ở mỗi interim/update.
3. Cập nhật DOM theo call ID/transcript ID, giữ focus, scroll, form nháp chưa lưu và selection; dùng paging/incremental transcript. Không chỉ debounce rồi vẫn dựng toàn bộ lịch sử trên mỗi event.
4. Đưa các thao tác DB có thể chờ khóa ra khỏi event loop theo ranh giới transaction/thread-local hiện có. Kiểm tra query/index theo tải đo được trước khi đổi schema; giữ claim/revision/idempotency fencing.
5. Đối chiếu API history và browser: bộ lọc ended/callback, múi giờ, phân trang, lịch sử legacy; giải thích hoặc hiển thị rõ hồ sơ tại tab Gọi lại. Không import lại hoặc di chuyển hồ sơ chỉ vì UI trống.

Nghiệm thu: hai operator bằng hai browser session nhận realtime, chuyển tab/tìm kiếm/phân trang không bị response cũ ghi đè; không nháy/scroll về đầu; nháp không mất; interim/final transcript không trùng/mất; reconnect không bỏ sự kiện; history và callback đúng số lượng/bộ lọc; đo request và độ trễ trước/sau trên cùng kịch bản có outbox lớn.

#### Đợt 4 — chứng minh hoạt động đồng thời

1. Giữ một Uvicorn worker và admission SQLite chung, giới hạn 4 trong phạm vi hiện tại. Kiểm tra worker job dispatch/load và hạn mức STT/TTS/NLU theo runtime, không tăng giới hạn bằng suy đoán.
2. Offline kiểm tra reservation/claim/expiry/release, bốn phiên và phiên thứ năm bị từ chối đúng hợp đồng, hai operator cùng claim một cuộc chỉ một người thắng, mỗi operator tối đa một cuộc, hai operator xử lý hai cuộc riêng.
3. Nghiệm thu bốn room thật cùng lúc bằng tài khoản thử được cấp phép: không lẫn transcript/audio/booking; gọi câu khác nhau, hủy/ngắt lời, kết thúc/mất mạng, tiếp quản và callback. Theo dõi job, CPU/RAM, provider errors, outbox, DB lock và lease.
4. Định nghĩa ngưỡng độ trễ/ổn định sau baseline; ghi số liệu, không cam kết SLA trước khi đo. Nếu tài nguyên/provider không đạt bốn room, lập phương án worker/tài nguyên riêng nhưng vẫn một admission store và fencing; không tạo bộ đếm riêng cho dashboard/voice.

Nghiệm thu: đủ bốn cuộc được agent phục vụ đồng thời, mỗi room độc lập, phiên vượt giới hạn nhận lỗi đúng; lease được nhả/gia hạn đúng; hai operator không tranh âm thanh hoặc ghi đè booking; không báo đặt xe thành công trước commit. Chưa thực hiện cuộc gọi live trong đợt kiểm tra này.

### Trình tự bàn giao và triển khai dự kiến

Sửa/kiểm thử local theo từng đợt, lưu báo cáo mới cho thay đổi, chạy full suite khi sửa nhiều module. Tạo kết quả và diff có thể review trước bước production. Không tự commit/push trong phạm vi kế hoạch. Release sau đó cần image revision/digest đã kiểm thử, backup nhất quán DB/Chroma/Caddy, drain phiên theo runbook, áp dụng cấu hình/dữ liệu có chủ đích, kiểm tra health và nghiệm thu trên hai browser/bốn cuộc. Rollback image không tự rollback dữ liệu mới; lưu dữ liệu phát sinh trước khi phục hồi backup. Không tác động ứng dụng khác trên VPS.

## File/module đã thay đổi

Chỉ thêm báo cáo này. Bảo toàn sửa có sẵn trong `docs/DEPLOYMENT_VPS.md`, `docs/VPS_AI20K_HANDOVER.md` và các báo cáo/file chưa theo dõi. Các module nêu trong kế hoạch chưa được sửa.

## Quyết định kỹ thuật và lý do

Kiểm tra runtime trực tiếp để loại giả thuyết RAG tắt và xác định lỗi redirect đã nạp. FAQ giá v2 thiếu metadata mới cùng nhánh strict đang chạy giải thích được trường hợp hỏi giá theo loại xe; chưa kết luận đó là nguyên nhân duy nhất của mọi câu hỏi giá. Quyết định giữ scope bảo vệ dữ liệu/operator/provider và lấy nghiệm thu đa phòng làm gate riêng, thay vì suy ra sức tải từ health.

## Kiểm thử

- SSH ban đầu trong sandbox bị chặn quyền key/mạng; chạy lại với escalation được duyệt và kết nối thành công. Không có auto-review rejection.
- Đã chạy read-only `docker ps -a`, inspect image/labels, đọc whitelist biến không secret, log RAG init, Caddyfile và config admin localhost, HTTP GET, `free -h`, `nproc`, `docker stats --no-stream`, grep code trong image.
- SQLite Chroma/booking mở URI `mode=ro`, chỉ đọc metadata chính sách và số lượng lifecycle/request/outbox. Không gọi Chroma client hoặc tải model để tránh tác động khởi tạo kho.
- Một curl trong script truyền stdin thất bại `Malformed input` do truyền lệnh; chạy lại trực tiếp cùng URL thành công: `/dashboard` HTTP 200, 9618 byte. Không coi lỗi truyền lệnh là lỗi website.
- Hash file raw local/container khác nhau nhưng chưa chuẩn hóa line endings nên không dùng hash đó kết luận diff code; nhãn image và đọc nhánh code là bằng chứng được sử dụng.
- Kiểm tra trực tiếp `validate_report`, liên kết tương đối và `git diff --check` trước bàn giao.
- Không chạy pytest, browser OAuth, provider live hoặc tải đồng thời vì tác vụ hiện tại là điều tra/lập kế hoạch, chưa sửa runtime. Không có test chức năng mới để công bố đạt. Các bài kiểm tra cần chạy được ghi ở từng đợt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không thay code/API/schema/seed/provider, không cập nhật FAQ hoặc runtime config, không restart/reload/pull/build/deploy, không commit/push. Chỉ tạo báo cáo local. Các HTTP GET và lệnh Docker/SQLite là phép quan sát. Không đưa secret, transcript hoặc dữ liệu cá nhân vào tài liệu.

## Hạn chế còn lại và cách hoàn tác

Chưa tái hiện dashboard bằng hai browser authenticated và chưa đo bốn cuộc thoại thật. Chưa kiểm tra retrieval score cho từng câu giá hoặc dữ liệu policy operator ngoài metadata cấu trúc. Các kết luận về lag còn cần profile/request timing thực; snapshot RAM/CPU không phải load test. Runtime có thể đổi sau thời điểm quan sát.

Hoàn tác phần bàn giao bằng cách xóa riêng báo cáo mới nếu được yêu cầu. Production không bị thay đổi nên không cần rollback dịch vụ/dữ liệu từ tác vụ này.
