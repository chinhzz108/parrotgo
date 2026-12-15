# PR-08F.1 — Regression Python 3.11 trong Docker

**Kết quả gate: CHƯA ĐẠT.** 1063 passed, **1 failed**, 0 skipped. Lỗi lặp lại cả 2 lần chạy, và có thể tái hiện có chủ đích. Đây là lỗi điều kiện tiền đề của test, phụ thuộc phiên bản SQLite; hành vi backup của sản phẩm vẫn đúng (§5). Theo yêu cầu, tôi **không** sửa test; cần chủ dự án quyết định.

## 1. Image và Python

| Mục | Giá trị |
|---|---|
| Image | `docker.io/library/python:3.11-slim` (chính thức), digest `sha256:e88e9763f943ec1834f992a4b51e0f24500486803e8bc534e5767af9ea65f6ce`, tạo 2026-10-06 |
| Python | **3.11.17** (GCC 14.2.0) |
| OS / kiến trúc | Debian 13.7, **linux/arm64** (`aarch64`), chạy trên Mac Apple Silicon |
| SQLite (`sqlite3.sqlite_version`) | 3.46.1. So sánh: host Python 3.12 dùng 3.50.4 |
| Gói hệ thống thêm | `git` 2.47.3 từ apt Debian (Dockerfile của dự án cũng dùng apt) |

**arm64 so với CI amd64:** kết quả này **không** được xem là tương đương hoàn toàn với CI (`ubuntu-latest`, linux/amd64, Python 3.11 cài bằng `actions/setup-python`, Node 22). Khác biệt có thể có:
- wheel nhị phân của kiến trúc khác (`numpy`, `onnxruntime`, `av`, `chromadb`);
- phiên bản SQLite mà Python của CI liên kết;
- Ubuntu thay vì Debian.

Tôi chưa chạy trên amd64; muốn kiểm phải chạy CI thật hoặc dùng emulation.

## 2. Cách cài dependency

1. **Không mount thư mục nào của máy** vào bước cài. Tree tích hợp được đưa vào một volume Docker riêng bằng `git archive f88094f -- . ':(exclude)parrotgo_data_user'` qua stdin.
   - Kiểm trong volume: không có `parrotgo_data_user/`, 0 file `.env`.
   - Không mount Docker socket. Không truyền biến môi trường chứa key.
2. Repo không có lockfile; `requirements.txt` có 34 dòng, 13 dòng ghim `==`.
   - Để giống bộ đã kiểm trên 3.12, tôi dùng `pip freeze` của `.venv` 3.12 (142 gói) làm **constraints** (`pip install -c`).
   - Không sửa `requirements.txt`, lockfile hay source.
3. Mạng chỉ dùng ở bước cài (PyPI, apt). Có lỗi DNS tạm thời ở lần đầu; tôi chạy lại với `--retries 10`.
4. pip chỉ báo không giải được với **2 constraint**. Tôi nới đúng 2 cái đó và để pip tự chọn trong phạm vi ràng buộc của repo.
5. `pip check`: **No broken requirements found.** Tổng 142 gói; venv 817 MB.

**Gói khác phiên bản so với Python 3.12:**

| Gói | 3.12 | 3.11 | Ràng buộc trong `requirements.txt` | Lý do |
|---|---|---|---|---|
| `numpy` | 2.5.4 | **2.4.6** | không ghim (gián tiếp, qua chromadb `numpy>=1.22.5`) | numpy 2.5.x không có bản phân phối cho Python 3.11 |
| `av` | 19.0.1 | **18.1.0** | không ghim (gián tiếp, qua livekit) | `av` 19.x không có bản phân phối cho 3.11 trên môi trường này |

140 gói còn lại giống hệt phiên bản trên 3.12.

**Manifest:** `.tmp/pr08f1/manifest-py311.txt` (sandbox, untracked) và `.tmp/pr08f1/constraints-from-py312.txt`.

## 3. Full pytest (container `--network none`)

| Lần | Môi trường | Kết quả |
|---|---|---|
| Thô 1–2 | venv ở `/work/venv`, không có `USER`, không có cache model nhúng | 12 failed, 11 errors, 1041 passed (lỗi môi trường, xem dưới) |
| **CI-like 1** | + symlink `.venv` → venv (CI tạo `.venv` trong repo); `USER=runner` (runner CI có biến này); cache model nhúng **chỉ đọc** (CI có `actions/cache` cho `~/.cache/chroma/onnx_models`) | **1 failed, 1063 passed**, 0 skipped |
| **CI-like 2** | như trên | **1 failed, 1063 passed**, 0 skipped |

**Lỗi môi trường của lần thô** (không phải lỗi code):
- 9 test wrapper: thiếu `.venv/bin/python`.
- 1 test keychain: `USER: unbound variable`.
- 12 test RAG: không có model `all-MiniLM-L6-v2` khi không có mạng.

Cache model là file công khai (166 MB, chỉ có `onnx/` và tokenizer), mount chỉ đọc; không chứa dữ liệu dự án hay secret.

**Throwaway repo:** trong container tôi `git init` rồi commit một bản snapshot vì một số test cần git. Bản này **không** chứa `parrotgo_data_user`, nên tree của nó (`f599e43`) khác `f88094f`. Đây không phải integration commit và đã bị xóa cùng volume.

## 4. Targeted tests (Python 3.11, `--network none`)

| Nhóm | Kết quả |
|---|---|
| Booking, idempotency, retry (`checkpoint_consistency`, `booking_nationwide`, `agent_resilience`, `booking_suggestions`) | 133 passed |
| Checkpoint, operator fencing, handoff (`checkpoint_consistency`, `handoff_recovery`) | 33 passed |
| SQLite, admission (`sqlite_concurrency`, `admission`) | **25 passed, 1 failed** (test WAL backup, §5) |
| Voice, dashboard (`voice_controller`, `dashboard_api`, `voice_upgrade`) | 128 passed |
| Xác minh địa chỉ (PR-06M, reliability, evaluator) | 84 passed |
| Pilot Hà Nội, service area (PR-08C/08D/08E) | 66 passed |
| Scanner secret | 5 passed |
| Cặp test chập chờn đã sửa ở PR-07E | 20/20 |

## 5. Lỗi Python 3.11: `tests/test_sqlite_concurrency.py::test_backup_of_wal_database_includes_uncheckpointed_commits_and_restores`

**Triệu chứng:** dòng 227 `assert Path(db + "-wal").stat().st_size > 0` → `FileNotFoundError`. Lỗi xảy ra ở **tiền đề** của test, trước khi gọi `backup_database`.

**Nguyên nhân** (kiểm bằng probe tạm, không sửa repo):
- Test giữ một kết nối mở chỉ chạy `SELECT 1`, câu lệnh này không đọc file DB.
- Trên SQLite **3.46.1**, kết nối đó không được tính là người dùng WAL. Khi `persist_turn` đóng kết nối của nó, SQLite checkpoint và xóa `-wal`.
- Trên SQLite 3.50.4 (host), file `-wal` vẫn còn.

| Probe | SQLite 3.46.1 (container) | SQLite 3.50.4 (host) |
|---|---|---|
| Kết nối giữ mở chạy `SELECT 1` | `-wal` **không còn**; backup có 1 booking | `-wal` 70.072 byte; backup có 1 booking |
| Kết nối giữ mở có đọc DB (`SELECT count(*) FROM sqlite_master`) | `-wal` 70.072 byte; backup có **1 booking**, journal `delete` | như bên trái |

**Kết luận:**
- `backup_database` / `verify_backup` hoạt động đúng trên cả hai phiên bản; commit chưa checkpoint vẫn có trong bản backup.
- Lỗi nằm ở cách test dựng tình huống: test không còn kiểm được tình huống "frame WAL chưa checkpoint" trên SQLite cũ.
- **Rủi ro cho CI:** Python 3.11 trên `ubuntu-latest` có thể liên kết SQLite cũ hơn 3.50, nên **có khả năng** fail tương tự. Chưa kiểm chứng trên amd64.

**Đề xuất sửa tối thiểu** (cần chủ dự án duyệt; chỉ sửa test, không sửa source; giữ nguyên mọi assertion):

```python
keep_open.execute("SELECT count(*) FROM sqlite_master").fetchone()  # thay cho "SELECT 1": đọc DB nên giữ -wal trên mọi bản SQLite
```

Test này có từ PR-02 (`1dee979`), ở nhánh feature.

## 6. Dữ liệu và secret

- `parrotgo_data_user/`: không đưa vào container. Đã loại khi chép code, và đã kiểm thư mục này không có trong volume.
- `.env` / key: không đọc, không chép, không truyền. 0 file `.env` trong volume.
- Log pytest (5 file): 0 lần khớp quy tắc của `check_secrets.py`; 0 số điện thoại.
- `scripts/check_secrets.py` trong container: 0 finding.
- Provider live: không thể gọi, vì pytest chạy với `--network none` (cộng với conftest chặn mạng).

## 7. Tree SHA

| | SHA |
|---|---|
| Trước | `f88094fdc87d894fe87952f52efa7e74d363d6c3` |
| Sau | `f88094fdc87d894fe87952f52efa7e74d363d6c3` (không đổi; `git diff --name-only` rỗng) |
| `origin/main` | `37dc65a` |

Repo gốc: HEAD `c83a540`, stash còn, backup khớp SHA.

**Dọn dẹp:** đã xóa image tạm `pr08f1-py311-git:local` và volume `pr08f1-py311-work` do tôi tạo. Giữ `python:3.11-slim` (đã được phép pull). Không đụng image hay volume khác.

## 8. GO/NO-GO

- **Integration commit trong sandbox:** **NO-GO** theo đúng tiêu chí gate (full Python 3.11 phải đạt). Chuyển thành **GO** nếu chủ dự án chọn một trong hai:
  - (a) duyệt bản sửa test 1 dòng ở §5, rồi chạy lại full 3.11 (dự kiến 1064 passed);
  - (b) chấp nhận đây là lỗi đã biết, phụ thuộc phiên bản SQLite, và đưa vào danh sách ngoại lệ đã phê duyệt.
- **Push, PR, staging:** như PR-08F (NO-GO). Thêm: cần một lần chạy CI thật trên linux/amd64 để xác nhận tương đương.
