# PR-08F.2 — Tính khả chuyển của test SQLite WAL

Chủ dự án đã duyệt phương án A. Chỉ sửa test; không sửa production code; không skip, không xfail, không dùng sleep; không nới assertion.

## 1. Diff chính xác

```diff
--- a/tests/test_sqlite_concurrency.py
+++ b/tests/test_sqlite_concurrency.py
@@ -221,7 +221,7 @@ def test_backup_of_wal_database_includes_uncheckpointed_commits_and_restores(wor
     db, manager = make_db(workdir)
     store = DashboardStore(db)
     keep_open = sqlite3.connect(db)  # keeps frames in -wal instead of a close-time checkpoint
-    keep_open.execute("SELECT 1").fetchone()
+    keep_open.execute("SELECT count(*) FROM sqlite_master").fetchone()  # must read the file to join the WAL (SQLite 3.46)
     manager.persist_turn(workers.booked_state("s1", 1, PHONE))
     store.create_call("s1", "room-1")
     assert Path(db + "-wal").stat().st_size > 0
```

Mọi assertion của test giữ nguyên (dòng 227, 231–239).

## 2. Code liên quan đã đọc

- `src/db/sqlite_manager.py:get_connection`: mỗi thao tác mở rồi đóng một kết nối ngắn hạn (`persist_turn` cũng vậy).
- `src/db/sqlite_config.py:enable_wal`: `PRAGMA journal_mode=WAL`. Hàm này không tắt auto-checkpoint, cũng không checkpoint khi đóng.
- `src/db/dashboard_migrations.py:backup_database`: online backup API (`src.backup(dst)`) từ một kết nối `mode=ro`, rồi `journal_mode=DELETE` trên bản đích.

## 3. Giả thuyết và bằng chứng

**Vòng đời WAL:** khi **kết nối cuối cùng** tới DB WAL đóng, SQLite checkpoint toàn bộ và xóa `-wal`. Test giữ `keep_open` để `persist_turn` không phải kết nối cuối.

**Giả thuyết:**
- `SELECT 1` không đọc file DB, nên trên SQLite 3.46.1 `keep_open` chưa "tham gia" WAL (chưa gắn vào wal-index) và không được tính.
- Một câu SELECT có đọc file (`sqlite_master`) làm kết nối tham gia WAL.

**Probe** (script tạm ngoài repo; chạy trên bản sao DB trong `.tmp`):
- (a) kích thước `-wal`;
- (b) **số booking trong bản sao chỉ có file DB chính, mở với `immutable=1`, không có `-wal`**: bằng 0 thì commit **chưa được checkpoint**; cách đo này tất định, không phụ thuộc thời gian;
- (c) `keep_open` có thấy commit mới không: thấy nghĩa là **không** giữ snapshot đọc;
- (d) backup và restore có chính xác không.

| SQLite | Kết nối giữ mở | `-wal` (byte) | Booking chỉ trong file chính | `keep_open` thấy commit | Booking trong backup | Journal backup | Restore chính xác |
|---|---|---|---|---|---|---|---|
| **3.46.1** (Py 3.11.17) | `SELECT 1` + fetchone | **không còn** | **1** (đã checkpoint) | có | 1 | delete | có |
| 3.46.1 | `count(*) sqlite_master` + fetchone | 70072 | **0** | có | 1 | delete | có |
| 3.46.1 | `count(*) sqlite_master` + fetchall | 70072 | **0** | có | 1 | delete | có |
| **3.50.4** (Py 3.12.12) | `SELECT 1` + fetchone | 70072 | 0 | có | 1 | delete | có |
| 3.50.4 | `count(*) sqlite_master` + fetchone | 70072 | 0 | có | 1 | delete | có |
| 3.50.4 | `count(*) sqlite_master` + fetchall | 70072 | 0 | có | 1 | delete | có |

## 4. Kết luận

1. **Lỗi nằm ở test, không ở sản phẩm.**
   - Trên SQLite 3.46.1, với `SELECT 1`, commit đã được checkpoint vào file chính trước khi backup. Test **không còn kiểm** tình huống "commit chưa checkpoint", rồi fail ở tiền đề.
   - `backup_database` vẫn cho bản backup đúng và restore chính xác ở mọi biến thể, nên **không sửa production code**.
2. **Một câu SELECT là đủ, và không liên quan snapshot.**
   - `keep_open` thấy commit mới ở mọi biến thể, nghĩa là nó không giữ giao dịch đọc. `fetchone` hay `fetchall` cho kết quả như nhau.
   - Điều giữ frame trong WAL là **sự tồn tại của một kết nối đã tham gia WAL**. Kết nối này mở liên tục tới sau `backup_database` (`keep_open.close()` sau backup).
   - Vì vậy kết quả là tất định, không phụ thuộc thời gian hay ngẫu nhiên.
3. Auto-checkpoint mặc định (1000 trang) không bị chạm: WAL chỉ khoảng 70 KB (khoảng 17 trang).

**Sau khi sửa, test kiểm được trên cả 3.46.1 và 3.50.4:**

| Yêu cầu | Kiểm bởi |
|---|---|
| DB dùng WAL | `make_db(journal="wal")` gọi `enable_wal` (raise nếu SQLite từ chối) |
| Có commit chưa checkpoint | `-wal` > 0 (dòng 227) và probe (b) = 0 trên cả hai phiên bản |
| Backup chứa đủ commit đó | so sánh từng bảng và `count(bookings) == 1` |
| Restore chính xác | so sánh 6 bảng giữa bản restore và DB gốc |
| Backup độc lập | `journal_mode == delete`, không có `-wal` đi kèm, `verify_backup` |

**Đề xuất tùy chọn (chưa áp dụng):** thêm vào test chính assertion (b), tức là đếm booking trong bản sao chỉ có file chính phải bằng 0. Khi đó test tự chứng minh "chưa checkpoint" thay vì suy ra từ `-wal` > 0. Đây là assertion **chặt hơn**, nằm ngoài phạm vi sửa tối thiểu đã duyệt; cần chủ dự án quyết định.
