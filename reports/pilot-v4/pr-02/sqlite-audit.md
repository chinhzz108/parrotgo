# PR-02 — Audit SQLite

Thời điểm: 16/10/2026 02:02 (UTC+7). HEAD `a013779` + thay đổi chưa commit của người dùng và PR-01 (giữ nguyên). SQLite 3.50.4, Python 3.12.12, macOS arm64.

## Database thực tế

| Database | Đường dẫn mặc định / VPS | Người dùng | Ghi chú |
|---|---|---|---|
| Booking + dashboard | `PERSISTENT_DB_PATH` = `data/parrotgo.db` / `/app/data/parrotgo.db` | Web, LiveKit worker, dashboard, maintenance CLI | Một file dùng chung, nhiều process |
| Admission | `ADMISSION_DB_PATH` = `data/admission.sqlite3` / `/app/data/admission.sqlite3` | Web, worker, autodeploy (read-only) | **File riêng**, không dùng chung với booking |
| Geo catalog | `:memory:` | mỗi process | Không chia sẻ, ngoài phạm vi |
| Acceptance | `reports/acceptance/RUN/CASE/bookings.sqlite3` | công cụ nghiệm thu | DB riêng từng ca |

`journal_mode` thực tế: mọi DB do code tạo ở chế độ `delete` (đã kiểm tra bằng test `test_new_databases_stay_in_rollback_journal_until_operator_enables_wal`). Không có `PRAGMA journal_mode`/`busy_timeout` nào trong `src/` trước PR-02. DB VPS chưa kiểm tra (BLOCKED, cần SSH).

## Connection factory

| Module | Factory | DB | Đọc/ghi | Transaction | Timeout trước → sau | Xử lý lỗi | Dùng chung | Rủi ro khi bật WAL |
|---|---|---|---|---|---|---|---|---|
| `db/sqlite_manager.py` `SQLiteManager.get_connection` | `sqlite3.connect(path)` mỗi thao tác | booking | session, turn, booking, CRM, checkpoint | `with conn` (BEGIN ngầm khi DML đầu); `BEGIN IMMEDIATE` khi có `request_id` hoặc `resume_request` | 5 s ngầm → 5 s tường minh + `PRAGMA busy_timeout=5000` | `PersistenceError` → `persistence_node` trả `confirming`/retry | Web, worker | Thấp: không giữ read transaction trước khi ghi (SELECT trước DML chạy autocommit) nên không gặp `SQLITE_BUSY_SNAPSHOT` |
| `db/dashboard_store.py` `_connection(write=)` | `connect(uri mode=rw, timeout=10)`, tái dùng connection thread-local | booking | lifecycle, claim, outbox, transcript, draft | `BEGIN IMMEDIATE` khi `write=True`; outbox cùng giao dịch | 10 s → 10 s + `busy_timeout=10000` | `DashboardConflict`/`NotFound`; lỗi SQLite lên router | Web, worker | Thấp; reader SSE/list không còn chặn writer |
| `services/dashboard_booking.py` | qua `DashboardStore._connection(write=True)` | booking | sửa/hủy booking | `BEGIN IMMEDIATE` | như trên | `DashboardConflict` | Web | Không đổi |
| `db/dashboard_migrations.py` `migrate_dashboard` | `connect(uri, timeout=10)` | booking | DDL | `BEGIN IMMEDIATE` một giao dịch | 10 s → 10 s + pragma | rollback toàn bộ DDL | CLI bảo trì | Không đổi journal_mode (giữ tách biệt) |
| `db/dashboard_migrations.py` `backup_database` | `connect(source mode=ro)` → `connect(target)` + `backup()` | booking → file mới | đọc toàn bộ | online backup API | mặc định | lỗi lên CLI; không ghi đè (`open('xb')`) | CLI, autodeploy, cron | **Trước PR-02**: backup từ DB WAL giữ cờ WAL trong header (đã tái hiện) → mở `mode=ro` có thể cần `-shm`. **Sau**: backup luôn `journal_mode=delete` |
| `cli/production.py` `verify_backup` | `connect(mode=ro)` | file backup | `integrity_check`, `foreign_key_check` | — | mặc định | `ValueError` | CLI | An toàn vì backup giờ luôn `delete` |
| `services/admission.py` `Admission.connection` | `connect(path, timeout=10)` + `CREATE TABLE IF NOT EXISTS` | admission | reserve, renew, claim, release | `BEGIN IMMEDIATE` cho reserve; câu UPDATE/DELETE đơn | 10 s → 10 s + `busy_timeout=10000` | `CapacityFull` → HTTP 429; lỗi SQLite lên route | Web, worker | Trung bình: autodeploy đọc `mode=ro`, read-only trên WAL cần `-shm`. Khuyến nghị giữ `delete` |
| `deploy/autodeploy.py` | lệnh inline `connect('file:...admission.sqlite3?mode=ro')` | admission | đếm lease | — | mặc định | lỗi → deploy dừng | autodeploy | Như dòng trên |
| `testing/store.py` | `connect(mode=ro, timeout=5)`, backup snapshot | DB acceptance | đọc, snapshot | — | không đổi | lỗi công cụ | công cụ test | Không áp dụng WAL |
| `db/in_memory_cache.py` | `:memory:` | — | catalog | — | — | — | không | Không áp dụng |

## Kết luận audit

1. Không có write transaction nào giữ qua lời gọi LLM/STT/Vietmap/HTTP: graph chạy trước, `persist_turn` chỉ ghi SQLite; voice chuẩn bị ngoài lock và commit sau. Dashboard route ghi DB trong thread, không gọi mạng trong `_connection(write=True)` (kiểm tra `dashboard_booking.commit`, `dashboard_store`).
2. Timeout đã có hiệu lực qua tham số `timeout` của `sqlite3.connect` (Python gọi `sqlite3_busy_timeout`). PR-02 làm nó tường minh, kiểm thử được và tập trung một chỗ, **không đổi giá trị**.
3. Rủi ro chính trước PR-02 là reader/writer chặn nhau ở chế độ `delete`, cộng lỗ hổng tiềm ẩn: backup từ DB WAL không tự đủ. Lỗ hổng thứ hai đã sửa trước khi có ai bật WAL.
4. Hành vi có sẵn, ghi nhận nhưng không đổi: khi hai process commit cùng lượt cuối của một session mà không có `request_id`, bên thua nhận `PersistenceError` (UNIQUE `session_messages`) thay vì replay idempotent. Dữ liệu đúng (một booking), đường retry của `persistence_node` vẫn giữ. Đổi sang `BEGIN IMMEDIATE` cho mọi lượt là thay đổi transaction guard; cần phê duyệt riêng.
