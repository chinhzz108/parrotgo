# Vận hành SQLite: busy timeout, WAL, backup và restore

Áp dụng từ PR-02 (16/10/2026). Báo cáo: [audit](../reports/pilot-v4/pr-02/sqlite-audit.md), [benchmark](../reports/pilot-v4/pr-02/concurrency-benchmark.md).

## Hai database tách biệt

| Database | Biến | Module | busy_timeout |
|---|---|---|---|
| Booking/dashboard | `PERSISTENT_DB_PATH` (VPS: `/app/data/parrotgo.db`) | `SQLiteManager` 5 s; `DashboardStore`, migration 10 s | đặt rõ trên mọi connection, bằng `timeout` của `sqlite3.connect` như trước |
| Admission | `ADMISSION_DB_PATH` (VPS: `/app/data/admission.sqlite3`) | `Admission` 10 s | như trên |

`src/db/sqlite_config.py` giữ các giá trị này. Mọi connection ghi vẫn bật `foreign_keys=ON` (admission không có FK). Không đổi `BEGIN IMMEDIATE`, retry hay rollback của booking commit.

## WAL

- Ứng dụng **không tự bật** WAL. Database mới vẫn ở chế độ rollback journal (`delete`) cho tới khi operator chạy lệnh. `journal_mode` được lưu trong file nên chỉ cần chạy một lần.
- Khuyến nghị bật cho **booking DB**: đọc dashboard/SSE không chờ writer, writer không chờ reader. Admission DB giao dịch rất ngắn, và `deploy/autodeploy.py` đọc nó bằng `mode=ro`; giữ `delete` trừ khi có số đo cho thấy cần.
- Chỉ dùng trên filesystem cục bộ, mọi process trên **cùng một host**. Web/worker/maintenance phải mount cùng thư mục host. Lệnh từ chối NFS/CIFS/SMB/9p/FUSE khi phát hiện được trên Linux. Docker Desktop (macOS/Windows) bind mount không phải môi trường production.
- `synchronous` giữ mặc định FULL: commit booking bền trước khi báo thành công.
- Checkpoint tự động mặc định của SQLite (1000 trang) và checkpoint khi connection cuối đóng. `checkpoint` dùng khi cần thu nhỏ file `-wal` trong bảo trì.
- Các file `parrotgo.db-wal` và `parrotgo.db-shm` là một phần của database: **không xóa, không copy riêng file `.db`** khi còn writer.

```sh
python -m src.cli.sqlite_ops status      --db PATH
python -m src.cli.sqlite_ops enable-wal  --db PATH   # writers stopped
python -m src.cli.sqlite_ops checkpoint  --db PATH
python -m src.cli.sqlite_ops disable-wal --db PATH   # rollback; writers stopped
```

Các lệnh không nạp provider, không tạo DB khi đường dẫn sai và in JSON không có dữ liệu khách.

## Backup và restore

- `backup_database` (dùng bởi `src.cli.dashboard --backup`, `src.cli.production backup`, autodeploy) dùng SQLite online backup API: bao gồm commit còn nằm trong `-wal`. File backup luôn được chuyển về `journal_mode=delete`, là **một file tự đủ**, không cần `-wal/-shm`. `verify-backup` chạy `integrity_check` và `foreign_key_check`.
- Restore, khi writer đã dừng:
  1. Lưu DB hiện tại bằng backup mới (không ghi đè dữ liệu phát sinh sau backup cũ).
  2. Restore bằng API backup vào **đường dẫn mới**: `python -c "from src.db.dashboard_migrations import backup_database as b; b('/backups/X.sqlite3','/app/data/parrotgo.restored.db')"`, rồi `verify-backup`.
  3. Đổi tên DB cũ cùng `-wal`/`-shm` của nó sang thư mục lưu giữ, đổi tên file restored thành `parrotgo.db`. Không để `-wal/-shm` cũ cạnh file restore.
  4. Nếu cần WAL, chạy `enable-wal` trên file restored trước khi mở lại writer.

## Runbook VPS (BLOCKED: cần người dùng thực hiện)

1. Đọc mount thực tế: `findmnt -T "$PARROTGO_DATA_DIR" -o TARGET,FSTYPE` → phải là ext4/xfs/btrfs cục bộ.
2. Cửa sổ bảo trì theo [DEPLOYMENT_VPS.md](DEPLOYMENT_VPS.md): chặn token/session mới, chờ admission về 0, dừng `parrotgo-web` và `parrotgo-agent`.
3. Backup và kiểm tra:
   `docker compose -f docker-compose.production.yml run --rm --no-deps maintenance -m src.cli.production backup --db /app/data/parrotgo.db --directory /backups`
4. `... run --rm --no-deps maintenance -m src.cli.sqlite_ops status --db /app/data/parrotgo.db`, rồi `enable-wal`, rồi `status` (phải là `wal`).
5. Khởi động lại web/worker; kiểm tra health, `/api/dashboard/readiness`, một cuộc gọi thử; theo dõi `wal_bytes` bằng `status`.
6. Rollback: dừng writer → `disable-wal` → `status` = `delete` → khởi động lại. Image cũ đọc được DB ở cả hai chế độ.

Image chứa lệnh `sqlite_ops` phải được build/deploy trước khi chạy bước 4.
