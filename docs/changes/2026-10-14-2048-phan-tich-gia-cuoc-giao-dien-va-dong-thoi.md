# Phân tích giá cước, giao diện gọi điện và truy cập đồng thời

Thời điểm: 2026-10-14 20:48, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu kiểm tra mã nguồn và phân tích năm vấn đề: không trả lời giá sau deploy; khối giao diện gọi điện bên phải và logo Google; dashboard tại domain gốc; giật/nháy và mất lịch sử khi hai quản trị viên truy cập; khả năng phục vụ nhiều cuộc gọi và nhiều quản trị viên đồng thời. Phạm vi ban đầu chỉ đọc và trả lời, không sửa. Sau đó người dùng yêu cầu lưu báo cáo này.

Báo cáo phân biệt bằng chứng từ mã nguồn với giả thuyết về VPS. Không có truy cập SSH, log production hoặc nghiệm thu thoại thật trong tác vụ này.

## Hành vi trước và sau

Hành vi ứng dụng giữ nguyên. Kết quả duy nhất là báo cáo mới ghi nhận phân tích và các điểm cần xác minh; chưa khắc phục vấn đề nào.

### 1. Không trả lời câu hỏi giá sau deploy

- [FAQ seed](../../data/seed_data/policy_faqs.json) có `faq_fares_and_pricing`, câu hỏi giá, đáp án chung và đáp án riêng cho xe 4/7 chỗ. Vì vậy không thể kết luận mã nguồn thiếu bảng giá.
- [QA dispatcher](../../src/services/qa_dispatcher.py) và [vehicle advice](../../src/services/vehicle_advice.py) dùng FAQ client để trả lời giá. Dữ liệu JSON không được đọc trực tiếp ở mỗi lượt hỏi.
- [Settings](../../src/config.py) đặt `RAG_ENABLED=false` mặc định. [Cấu hình production mẫu](../../deploy/production.env.example) chưa khai báo biến này; đây là điểm cần kiểm tra, không phải bằng chứng VPS đang tắt RAG. Biến `RAG_ENABLED=false` trong CI chỉ áp dụng test, không tự chứng minh mode production.
- [Bootstrap FAQ](../../src/cli/bootstrap_faq.py) bỏ qua nếu RAG tắt, và giữ nguyên collection đã có dữ liệu. Volume Chroma cũ không tự cập nhật FAQ khi thay image. [Chroma client](../../src/db/chroma_client.py) loại đáp án gộp loại xe khác trong chế độ strict nếu không có đáp án riêng thích hợp; FAQ cũ thiếu `answer_oto_4_cho`/`answer_oto_7_cho` có thể bị loại.
- Truy xuất còn lọc approved/scope/topic và dùng ngưỡng cao 0.82, thấp 0.65. Kết quả không đủ tin cậy, collection trống, lỗi storage/embedding hoặc manifest không tương thích có thể dẫn tới câu trả lời dự phòng.

Ưu tiên xác minh trên VPS: mode RAG thực của init/Web/worker; log `parrotgo-rag-init`; cùng đường dẫn Chroma và volume; số bản ghi, manifest và phiên bản FAQ; image digest thực đang chạy. Push GitHub thành công không chứng minh runtime/data đã cập nhật. Chưa đủ bằng chứng chọn một nguyên nhân production duy nhất.

Hệ thống có bảng giá/chính sách cước nhưng chưa có công cụ chuyên tính chính xác tổng tiền cho chuyến cụ thể; không đồng nhất hai khả năng này.

### 2. Khối bên phải và logo Google

[dashboard_customer.js](../../src/web/static/js/dashboard_customer.js) tạo section `dashboard-customer` rồi gọi `document.body.append(panel)`. [style.css](../../src/web/static/css/style.css) đặt `body.call-app` thành flex, không đổi hướng mặc định sang cột. Panel trở thành phần tử ngang hàng với khung gọi, phù hợp vị trí bên phải trong ảnh người dùng. Đây là nguyên nhân trực tiếp từ DOM/CSS. Không có ràng buộc backend buộc panel ở bên phải; có thể tích hợp vào khung gọi chính trong tác vụ sửa riêng.

[index.html](../../src/web/static/index.html) dùng chữ `G` trong span `.google-mark`, CSS tô màu xanh, chưa dùng logo Google SVG. `git status --short` cho thấy `google_logo.svg` ở root chưa được theo dõi; giao diện chưa tham chiếu file này. Không thay đổi hoặc đưa file của người dùng vào Git trong tác vụ này.

### 3. Domain gốc dashboard

[pages.py](../../src/web/routes/pages.py) phục vụ `/` bằng trang khách. Dashboard có route `/dashboard` trong [router dashboard](../../src/web/routes/dashboard.py). [Caddyfile.production](../../deploy/Caddyfile.production) đã có `handle /` với `redir /dashboard 302` cho domain dashboard.

Nếu cấu hình này đang được áp dụng, gõ domain gốc sẽ vào dashboard nhưng URL đổi sang `/dashboard`. Nếu domain gốc không vào được, cần đối chiếu Caddyfile thực và việc reload; báo cáo chưa kiểm tra proxy đang chạy. Muốn URL vẫn giữ `/` cần phục vụ hoặc rewrite dashboard theo domain, chưa có hành vi đó trong cấu hình hiện tại.

### 4. Dashboard giật, nháy và lịch sử không hiện

Các điểm có bằng chứng từ [dashboard.js](../../src/web/static/js/dashboard.js), [router](../../src/web/routes/dashboard.py) và [DashboardStore](../../src/db/dashboard_store.py):

- SSE mới không có `Last-Event-ID` bắt đầu cursor 0, đọc lại các sự kiện outbox từ đầu. Kết nối tự nối lại có header thích hợp có thể tiếp tục từ cursor; không khẳng định mọi lần reconnect đều phát lại từ 0.
- Mỗi sự kiện update đều gọi `list()` để tải danh sách, kể cả sự kiện transcript không liên quan tab đang xem. Nếu trùng cuộc gọi đang mở, UI còn tải lại detail.
- Danh sách và transcript dùng `replaceChildren()` rồi tạo lại DOM. Chuỗi sự kiện dày gây nhiều lần dựng lại, có khả năng giải thích nháy và tăng tải.
- `list()` chưa có guard chống response cũ hoặc gộp các request đang chạy. Các callback async có thể chồng nhau; response của bộ lọc/tab cũ có thể ghi đè danh sách sau chuyển tab. Detail có `selectionVersion`, nhưng guard đó không bảo vệ request danh sách.
- Một số route async gọi DAL SQLite đồng bộ; DAL có timeout 10 giây. Nếu tranh khóa, thao tác có thể giữ event loop chờ và làm request khác chậm. Chưa đo contention thực trên VPS.
- Hai trình duyệt đều nhận sự kiện và tải lại view, tăng số request; chưa chứng minh hai tài khoản tự tạo xung đột dữ liệu.

Heartbeat operator ghi presence nhưng không phát outbox event. Không có bằng chứng vòng lặp heartbeat giữa hai operator gây refresh vô hạn.

Lịch sử có điều kiện riêng: `lifecycle='ended'` và request không ở trạng thái callback. Cuộc cần gọi lại xuất hiện tại tab Gọi lại. Session/message legacy cần [import_history](../../src/services/dashboard_history.py) qua CLI `--import-history` để có hồ sơ dashboard; chưa xác minh VPS đã thực hiện. Các điều kiện này và race danh sách là nguyên nhân khả dĩ khác nhau, cần đối chiếu response API trước khi kết luận dữ liệu mất.

### 5. Nhiều khách gọi và nhiều quản trị viên

- [LiveKit token route](../../src/web/routes/livekit.py) tạo room UUID riêng cho mỗi cuộc gọi và giữ reservation admission trước khi cấp token.
- [Worker](../../src/livekit_agent.py) đăng ký `WorkerOptions(entrypoint_fnc=entrypoint, prewarm_fnc=prewarm)`, tạo runner/controller theo job phòng, claim/gia hạn/trả lease. Thiết kế không có một room duy nhất dùng chung cho mọi khách; hỗ trợ nhiều job phòng tùy khả năng tiếp nhận của LiveKit worker và tài nguyên thực.
- [Admission](../../src/services/admission.py) dùng SQLite chung cho Web/voice. Settings giới hạn `MAX_CONCURRENT_USERS` từ 1 tới 4, mặc định 4. Đây là số phiên khách đồng thời, không phải số tài khoản đăng ký hoặc số người mở dashboard.
- Guard version/turn của runner/controller ngăn lượt hủy hoặc executor muộn ghi đè state/booking. SQLite dùng transaction để ghi và kiểm tra quyền.
- Dashboard hỗ trợ nhiều operator. Claim dùng `BEGIN IMMEDIATE`, kiểm tra cuộc đang chờ, chủ sở hữu và token/thiết bị; một operator không được nhận thêm cuộc khi đang giữ cuộc khác. Hai operator có thể xử lý hai cuộc riêng.
- Web giữ session trong RAM nên cấu hình production hiện dùng một Uvicorn worker. Tăng số Web worker không tự tạo cơ chế chia sẻ session.

Chưa có nghiệm thu bốn cuộc thoại thật cùng lúc. Khả năng phục vụ ổn định còn phụ thuộc CPU/RAM, LiveKit, hạn mức provider STT/TTS/NLU, đường dẫn/volume admission chung và SQLite contention. Chống tranh quyền không đồng nghĩa đã chứng minh sức tải production. Các điểm realtime ở mục 4 vẫn cần xử lý trong tác vụ riêng.

## File/module đã thay đổi

Chỉ thêm `docs/changes/2026-10-14-2048-phan-tich-gia-cuoc-giao-dien-va-dong-thoi.md`. Không sửa code, test, cấu hình triển khai hoặc báo cáo lịch sử. Bảo toàn hai mục chưa được theo dõi có sẵn: `google_logo.svg` và `outputs/review-cache-template-20261012/`.

## Quyết định kỹ thuật và lý do

Chỉ lưu kết quả phân tích theo yêu cầu. Các hướng khắc phục là đề xuất cho tác vụ tiếp theo, chưa được triển khai. Đọc bản đồ repo, kiến trúc, tài liệu Dashboard/Operations/handover và báo cáo gần đây để tránh coi bằng chứng lịch sử là runtime hiện tại. Không đọc hoặc ghi secret, transcript khách hàng hay dữ liệu cá nhân vào báo cáo.

## Kiểm thử

- Đã chạy `node --check src/web/static/js/dashboard.js` trong lượt phân tích: exit code 0, cú pháp hợp lệ. Đây không phải kiểm thử chức năng hoặc layout trình duyệt.
- Đọc mã nguồn/tài liệu bằng `Get-Content -Encoding utf8` và `rg`; kiểm tra `git status --short` trước lưu báo cáo.
- Kiểm tra trực tiếp báo cáo bằng `validate_report` trong `scripts/check_change_reports.py`, kiểm tra các liên kết tương đối và `git diff --check` khi bàn giao. Script CLI dùng `--base` chỉ kiểm tra diff đã commit nên không dùng nó để chứng minh báo cáo chưa commit hợp lệ.
- Không chạy pytest/full suite: tác vụ chỉ phân tích và thêm Markdown, không đổi runtime. Không có số test chức năng mới đạt/lỗi để công bố.
- Không thử Google, provider live, browser/microphone, SSH, load test hoặc nhiều cuộc thoại thật; không dùng kiểm tra cú pháp làm bằng chứng các luồng này đã đạt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, import, lệnh chạy, schema, seed, cấu hình provider, database, Chroma hoặc trạng thái deployment. Không commit/push, restart container, reload Caddy hay thay branch protection. Báo cáo không làm các vấn đề được nêu tự biến mất.

## Hạn chế còn lại và cách hoàn tác

Kết luận về DOM/CSS, logic RAG/bootstrap, SSE/list/history và admission dựa trên mã nguồn hiện tại. Nguyên nhân chính xác của lỗi giá, lịch sử và độ trễ production còn cần image digest, cấu hình hiệu lực, log và response API thực. Chưa đo sức tải hoặc xác nhận âm thanh đa phòng trên VPS.

Hoàn tác tác vụ bằng cách xóa riêng báo cáo mới này nếu người dùng yêu cầu; không cần thay đổi ứng dụng hoặc khôi phục database. Giữ nguyên các file chưa được theo dõi có trước.
