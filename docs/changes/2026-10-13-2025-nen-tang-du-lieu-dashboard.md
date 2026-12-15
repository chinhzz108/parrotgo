# Bắt đầu triển khai nền tảng dữ liệu dashboard tổng đài viên

Thời điểm: 13/10/2026 20:25, giờ Việt Nam (UTC+7).

## Yêu cầu và mục tiêu

Người dùng yêu cầu bắt đầu thực hiện `dashboard_plan.md`. Đợt này triển khai nền tảng lưu trữ và các phép chuyển vòng đời để các đợt API, worker và giao diện có nơi lưu dữ liệu bền vững. Đây là phần đầu của kế hoạch, chưa phải dashboard hoàn chỉnh.

## Hành vi trước và sau

Trước đây không có schema hoặc DAL dashboard, quyền tiếp quản cuộc gọi và hàng đợi độc lập với trạng thái booking. Sau thay đổi có hồ sơ liên kết session/phòng, snapshot, nháp revision, hàng đợi và deadline, claim độc quyền với token, xác nhận tiếp quản tường minh, reconnect grace, transcript từng track và outbox cùng giao dịch. Một email không giữ hai cuộc gọi đồng thời. Hết chờ chuyển gọi lại, hết hạn gọi lại chuyển lịch sử; không tự bật bot lại. Lỗi transaction rollback cả dữ liệu và sự kiện, giữ khả năng thử lại. Các phép chuyển trạng thái chỉ tác động DB, chưa tác động audio hoặc graph.

## File/module đã thay đổi

- `src/db/dashboard_migrations.py`: migration version 1, bảng mới và backup API SQLite.
- `src/db/dashboard_store.py`: DAL vòng đời, claim, deadline, nháp, transcript, khoảng thiếu transcript, hàng đợi và outbox.
- `src/cli/dashboard.py`: CLI yêu cầu DB nguồn và backup mới, sao lưu trước migration, không nạp provider.
- `tests/test_dashboard_store.py`: 19 test SQLite offline, concurrency, rollback, deadline, retry và restart.
- `docs/DASHBOARD.md`: tiến độ, cách dùng migration, giới hạn và phần chưa triển khai.
- `docs/ARCHITECTURE.md`, `docs/REPO_GUIDE.md`: thêm vị trí module và liên kết tài liệu mới.
- [Bằng chứng test đầy đủ](../../reports/dashboard-phase1-20261013/pytest-final.xml) và [test chuyên biệt](../../reports/dashboard-phase1-20261013/targeted.xml).

## Quyết định kỹ thuật và lý do

Không tự migration trong startup cũ; CLI tạo bản sao lưu trước. Migration dùng từng statement dưới `BEGIN IMMEDIATE`, tránh implicit commit của executescript. Chỉ mở DB có sẵn, không âm thầm tạo DB trống khi nhập sai đường dẫn. Dữ liệu mới dùng bảng dashboard riêng trong persistent SQLite, không đổi schema cũ hoặc admission. Store mở/đóng connection mỗi thao tác, dùng khóa ghi để chống hai tab nhận cùng lúc và CAS revision chống ghi đè nháp. Worker tương lai phải hủy bot và invalidate runner trước `acknowledge_claim`; DB không được coi là bằng chứng âm thanh đã dừng. Token truy cập khách chỉ lưu hash, token claim không xuất trong detail hoặc sự kiện đọc. Outbox giữ ID/sequence bền vững; xác nhận gửi không thay thế xác nhận worker xử lý, consumer vẫn cần chống trùng ở đợt tích hợp Redis.

## Kiểm thử

Mọi lệnh pytest dùng `.venv/Scripts/python.exe`, đặt trước import `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PERSISTENT_DB_PATH=.tmp/dashboard-phase1/bookings.sqlite3`, `ADMISSION_DB_PATH=.tmp/dashboard-phase1/admission.sqlite3`. DB fixture và basetemp riêng trong `.tmp/dashboard-phase1/`.

Lần đầu test chuyên biệt có 15 lỗi setup vì thư mục cha basetemp chưa tồn tại; chưa chạy được assertion. Đã tạo thư mục cha và chạy lại: 15 đạt. Sau bổ sung test: 18 đạt. Lần cuối: `python -m pytest tests/test_dashboard_store.py -q -p no:cacheprovider --basetemp=.tmp/dashboard-phase1/targeted-rw --junitxml=reports/dashboard-phase1-20261013/targeted.xml`: 19 đạt, 0 lỗi, 1,81 giây.

Toàn suite trước sửa cuối: 296 đạt, 0 lỗi, 2 cảnh báo dependency, 81,55 giây. Toàn suite cuối: `python -m pytest -q -p no:cacheprovider --basetemp=.tmp/dashboard-phase1/full-final --junitxml=reports/dashboard-phase1-20261013/pytest-final.xml`: 297 đạt, 0 lỗi, 2 cảnh báo deprecation từ Google SDK và Chroma, 78,48 giây. Test RAG chạy với fixture/cache hiện có. Không gọi provider live, không triển khai migration vào DB runtime thật. Đã kiểm tra diff whitespace; báo cáo được kiểm tra trực tiếp bằng `validate_report` vì thay đổi chưa commit.

Chưa chạy nghiệm thu Google/HTTPS/microphone/LiveKit/Redis/Caddy: các adapter và deployment chưa được triển khai trong đợt này. Không suy ra thành công chuyển máy live từ test SQLite.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

API HTTP, import cũ, lệnh chạy Web/voice/CLI, seed, provider và cấu hình hiện có được giữ nguyên. Không thêm dependency. Migration version 1 chỉ thêm bảng dashboard và indexes khi được gọi tường minh; bảo toàn dữ liệu booking/session. Backup từ DB WAL đã commit được kiểm thử. Runtime hiện tại không gọi DAL mới nên hành vi terminal/audio cũ chưa đổi. File chưa được theo dõi có sẵn `outputs/review-cache-template-20261012/` được giữ nguyên. Chưa commit, push hay deploy.

## Hạn chế còn lại và cách hoàn tác

Chưa có OAuth/phân quyền API, UI, SSE/Redis transport, STT hai track trong worker, nhạc chờ, online presence, chuyển thiết bị, lời mời và phòng gọi lại, booking thủ công xác nhận/sửa/hủy. Các bảng room callback và booking audit mới chỉ là nền tảng schema. Deadline cần adapter gọi `expire()` định kỳ; hiện chưa có background timer. Nháp mới chỉ chỉnh được khi quyền operator đang active. Bước tiếp theo nối dữ liệu vào API và service booking, sau đó worker/realtime và UI theo kế hoạch. Nghiệm thu live cần domain/DNS, email/OAuth, VPS/LiveKit và nhạc chờ.

Hoàn tác phần code/tài liệu mới theo hunk, bảo toàn thay đổi của người dùng. Code cũ không đọc bảng dashboard nên không cần drop dữ liệu mới. Nếu đã migration và cần restore, dừng writer, giữ DB hiện tại rồi khôi phục bản sao lưu tương thích; không xóa dữ liệu phát sinh. Đợt này chưa migration DB thật nên không cần restore môi trường người dùng.
