# PR-02 — Benchmark SQLite đa process

Máy: Apple M1 Pro 8 nhân, macOS (APFS SSD), Python 3.12.12, SQLite 3.50.4. **Đây là máy phát triển, không phải bằng chứng năng lực VPS Azure 2 core/4 GB.**

Script: `scripts/benchmark_sqlite_concurrency.py` (multiprocessing `spawn`, DB riêng trong `.tmp/sqlite-bench/`). Mỗi writer là một "cuộc gọi": `Admission.reserve` (limit 4) → `start_session` → `DashboardStore.create_call` (outbox) → N lượt `persist_turn` + `update_snapshot` + `renew`; lượt cuối tạo booking → `release`. Reader lặp `list_calls('history')` + `SELECT count(*) FROM bookings`. Latency ghi = một lượt (persist + snapshot + renew).

Kịch bản: `1w_4r` (1 writer, 4 reader), `2w`, `4_sessions` (4 writer + 2 reader), `10_writers` (10 writer + 2 reader; vượt limit admission có chủ đích, không nới giới hạn production). Thêm `same_booking`: 20 vòng, 2 process commit cùng lượt cuối cùng session.

## Trước / sau (20 lượt/writer, mỗi cấu hình một lần)

| Kịch bản | Cấu hình | ghi p50 | ghi p95 | đọc p95 | commit OK/lỗi | lỗi lock | booking trùng |
|---|---|---:|---:|---:|---|---:|---:|
| 1w_4r | **trước** (code gốc, delete) | 2,66 | 4,07 | 4,74 | 20/0 | 0 | 0 |
| 1w_4r | sau, delete | 3,86 | 4,31 | 4,40 | 20/0 | 0 | 0 |
| 1w_4r | sau, WAL | 3,63 | 4,75 | 3,84 | 20/0 | 0 | 0 |
| 2w | trước | 2,80 | 24,30 | — | 40/0 | 0 | 0 |
| 2w | sau, delete | 2,87 | 12,63 | — | 40/0 | 0 | 0 |
| 2w | sau, WAL | 2,89 | 13,28 | — | 40/0 | 0 | 0 |
| 4_sessions | trước | 3,64 | 24,94 | 9,88 | 80/0 | 0 | 0 |
| 4_sessions | sau, delete | 3,85 | 11,93 | 12,23 | 80/0 | 0 | 0 |
| 4_sessions | sau, WAL | 4,05 | 43,90 | 3,34 | 80/0 | 0 | 0 |
| 10_writers | trước | 2,99 | 25,30 | 18,66 | 200/0 | 0 | 0 |
| 10_writers | sau, delete | 3,06 | 67,78 | 11,05 | 200/0 | 0 | 0 |
| 10_writers | sau, WAL | 2,51 | 40,78 | 2,79 | 200/0 | 0 | 0 |

Đơn vị ms. Outbox nhất quán (mỗi call có đúng một `call.created`, không event mồ côi), admission nhất quán (không còn lease sau release; `10_writers` có 6 lần `CapacityFull` đúng như mong đợi), `integrity_check=ok` ở **mọi** dòng.

## Lặp lại (40 lượt/writer, 3 lần mỗi chế độ, sau PR-02) — trung vị

| Kịch bản | Chế độ | ghi p50 | ghi p95 (khoảng 3 lần) | đọc p50 | đọc p95 | commit OK/lỗi | lock | trùng |
|---|---|---:|---|---:|---:|---|---:|---:|
| 1w_4r | delete | 4,25 | 5,64 (4,45–15,83) | 0,88 | 8,36 | 120/0 | 0 | 0 |
| 1w_4r | WAL | 3,21 | 5,67 (3,87–10,39) | 1,18 | **3,45** | 120/0 | 0 | 0 |
| 2w | delete | 2,72 | 22,76 (6,56–35,95) | — | — | 240/0 | 0 | 0 |
| 2w | WAL | 2,73 | 11,74 (6,27–38,12) | — | — | 240/0 | 0 | 0 |
| 4_sessions | delete | 2,77 | 23,46 (8,28–26,26) | 0,79 | 14,45 | 480/0 | 0 | 0 |
| 4_sessions | WAL | 4,01 | 30,29 (15,56–49,36) | 1,15 | **4,22** | 480/0 | 0 | 0 |
| 10_writers | delete | 2,66 | 40,83 (13,69–42,86) | 0,85 | 14,83 | 1200/0 | 0 | 0 |
| 10_writers | WAL | 2,41 | 41,47 (41,41–101,06) | 1,02 | **3,59** | 1200/0 | 0 | 0 |

`same_booking` (mọi lần chạy, cả hai chế độ): 20/20 vòng có đúng một booking; bên thua nhận `PersistenceError` do UNIQUE (15–19/20 vòng), không có lỗi lock.

## Diễn giải

- **Tính đúng**: 0 lỗi lock, 0 commit thất bại, 0 booking trùng, outbox/admission nhất quán ở mọi cấu hình. Ở tải này, cấu hình hiện tại không gây lỗi trên máy dev.
- **Code PR-02 trung tính**: "trước" và "sau, delete" chỉ khác giá trị timeout tường minh (không đổi số). Chênh lệch nằm trong dao động giữa các lần chạy (ví dụ ghi p95 `10_writers` delete dao động 13,7–67,8 ms).
- **WAL**: đọc p95 khi có writer giảm khoảng 2,4–4 lần (8–15 ms → 3,5–4,2 ms), vì reader không còn chờ/chặn writer; đọc p50 tăng khoảng 0,3 ms (truy cập `-shm`). Ghi **không** nhanh hơn: p95 tương đương hoặc dao động lớn hơn (fsync WAL với `synchronous=FULL`). Lợi ích chính là dashboard/SSE đọc không làm chậm commit thoại.
- Mẫu nhỏ, máy nhanh, fsync macOS khác Linux ext4 trên đĩa Azure. Cần đo lại trên staging/VPS (BLOCKED).

File số liệu: `bench-before-delete.json`, `bench-after-delete.json`, `bench-after-wal.json`, `bench-rep{1,2,3}-{delete,wal}.json`.
