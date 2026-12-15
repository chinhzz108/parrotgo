# PR-02: Gia cố SQLite và kiểm thử đồng thời

Thời điểm: 16/10/2026 02:02 (UTC+7). Tên file: `2026-10-16-0202-pr02-sqlite-reliability.md`.

## Yêu cầu và mục tiêu

Pilot V4.1, PR-02 (sau PR-01, nền 590 pass). Gia cố SQLite khi Web, LiveKit worker, dashboard và admission chạy đồng thời. Không đổi nghiệp vụ booking, transaction guard, LangGraph, VoiceController, SessionRunner, schema hay `MAX_CONCURRENT_USERS`. Không chạy gì trên DB vận hành.

## Hành vi trước và sau

Trước: busy timeout chỉ có ngầm qua `sqlite3.connect(timeout)` với giá trị rải rác (booking 5 s ngầm, dashboard/admission 10 s), không kiểm thử được. Mọi DB ở rollback journal, reader và writer chặn nhau. Không có công cụ bật/tắt WAL. Nếu ai đó bật WAL thủ công, `backup_database` sinh file mang cờ WAL (đã tái hiện: backup kiểu cũ có `journal_mode=wal`); mở file đó bằng `mode=ro` khi thiếu `-shm` có thể lỗi. Chưa có test đa process.

Sau: mọi connection đặt `PRAGMA busy_timeout` bằng đúng timeout cũ, `foreign_keys=ON` giữ nguyên. WAL chỉ bật bằng lệnh operator `python -m src.cli.sqlite_ops enable-wal`, kiểm tra filesystem và xác nhận kết quả; ứng dụng không đổi journal mode. Backup luôn là một file `journal_mode=delete` tự đủ, kể cả từ DB WAL. Có 14 test đa process và benchmark.

## File/module đã thay đổi

- `src/db/sqlite_config.py` (mới): hằng timeout theo DB, `configure_connection`, `journal_mode`, `enable_wal`/`disable_wal`/`checkpoint`/`status`, phát hiện filesystem mạng trên Linux.
- `src/cli/sqlite_ops.py` (mới): CLI `status|enable-wal|disable-wal|checkpoint --db`.
- `src/db/sqlite_manager.py`: `timeout=5.0` tường minh (bằng mặc định cũ) + `configure_connection`.
- `src/db/dashboard_store.py`, `src/db/dashboard_migrations.py`: dùng hằng 10 s và `configure_connection`; `backup_database` đặt `journal_mode=DELETE` trên file đích.
- `src/services/admission.py`: hằng 10 s + `busy_timeout` tường minh.
- `tests/test_sqlite_concurrency.py`, `tests/sqlite_workers.py` (mới): 14 test, multiprocessing `spawn`, DB trong `.tmp/sqlite-tests/`.
- `scripts/benchmark_sqlite_concurrency.py` (mới): benchmark offline.
- `docs/SQLITE_OPERATIONS.md` (mới), `docs/REPO_GUIDE.md`: runbook và chỉ mục.
- `reports/pilot-v4/pr-02/`: `sqlite-audit.md`, `concurrency-benchmark.md`, JSON benchmark, log/JUnit pytest.

## Quyết định kỹ thuật và lý do

- Giữ nguyên giá trị timeout. Booking 5 s gắn với trải nghiệm "chưa lưu được, thử lại"; đổi giá trị là đổi semantics commit.
- WAL là thuộc tính lưu trong file. Bật bằng lệnh tường minh trong cửa sổ bảo trì thay vì trong `_init_db`/startup, tránh image mới tự đổi DB vận hành và đúng nguyên tắc "không startup migration".
- Khuyến nghị WAL cho booking DB. Giữ admission ở `delete` vì giao dịch rất ngắn, và autodeploy đọc admission bằng `mode=ro`, chế độ không ổn định với WAL khi thiếu `-shm`.
- `synchronous` giữ FULL để booking đã báo thành công vẫn bền khi mất điện.
- Không đổi `BEGIN IMMEDIATE`/deferred hiện có. Bên thua trong race cùng lượt nhận UNIQUE error (dữ liệu đúng); việc đổi được ghi thành đề xuất riêng.
- Benchmark "trước" chạy trên code chưa sửa (journal delete) trước khi chỉnh `src/`.

## Kiểm thử

Python 3.12.12 trong `.venv`, macOS arm64, SQLite 3.50.4; môi trường cách ly PR-01.

- `tests/test_sqlite_concurrency.py`: 14 passed; chạy lặp thêm 5 lần, đều 14 passed (5,6–6,6 s).
- Nhóm hồi quy (concurrency, dashboard store/API, admission, production features, agent resilience, request recovery, latency booking, env isolation): 132 passed.
- Toàn suite `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr02/full`: **604 passed, 0 failed, 0 skipped** (590 + 14). Log `reports/pilot-v4/pr-02/pytest.log`. Node `tests/*.cjs` 5/5 pass.
- Smoke CLI trên DB tạm: status → enable-wal → checkpoint → disable-wal; DB không tồn tại bị từ chối và không bị tạo.
- Benchmark: xem `reports/pilot-v4/pr-02/concurrency-benchmark.md` (0 lỗi lock, 0 trùng; WAL giảm đọc p95 khoảng 2,4–4 lần, ghi không cải thiện).
- An toàn: SHA mọi file `data/` trước/sau giống nhau; không có request live (chốt chặn mạng PR-01 bật); quét diff không thấy secret.
- Chưa chạy: VPS/filesystem thật, Windows, Python 3.11, tải thật với LiveKit (BLOCKED, cần hạ tầng).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API HTTP, schema, seed, biến môi trường, lệnh chạy hay giá trị timeout. Không có DB nào tự đổi journal mode. File backup mới luôn ở chế độ `delete`; backup cũ không bị chạm. CLI mới là bổ sung. Image cũ đọc được DB ở cả `delete` và `wal`.

## Hạn chế còn lại và cách hoàn tác

- WAL chưa bật trên VPS; runbook trong `docs/SQLITE_OPERATIONS.md` (BLOCKED, người dùng thực hiện). Phát hiện filesystem chỉ có trên Linux; Docker Desktop bind mount không được hỗ trợ cho WAL.
- Benchmark trên máy dev không chứng minh năng lực VPS.
- Race cùng lượt không `request_id` vẫn trả lỗi UNIQUE cho bên thua (hành vi có sẵn).
- Read-only `mode=ro` trên DB WAL thiếu `-shm` có thể lỗi; các reader `mode=ro` hiện có chỉ đọc admission/backup/acceptance (không WAL).

Hoàn tác code: xóa các file mới và `git checkout -- src/db/sqlite_manager.py src/db/dashboard_store.py src/db/dashboard_migrations.py src/services/admission.py`, bỏ dòng mới trong `docs/REPO_GUIDE.md`. Hoàn tác vận hành nếu đã bật WAL: dừng writer → `python -m src.cli.sqlite_ops disable-wal --db PATH` → `status` = `delete`.
