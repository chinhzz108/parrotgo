# PR-08F.2 — Regression cuối Python 3.11 / 3.12

## Tree

| | SHA |
|---|---|
| Trước sửa | `f88094fdc87d894fe87952f52efa7e74d363d6c3` |
| **Sau sửa (final integration tree, index sandbox, chưa commit)** | **`31efaad33a9b24a9f23e2f8ca3de24034a216c73`**. Khác trước đúng 1 dòng trong `tests/test_sqlite_concurrency.py` |
| `origin/main` | `37dc65a` |
| `git diff --name-only` (worktree so với index) | rỗng |

## Môi trường

| | Python 3.11 | Python 3.12 |
|---|---|---|
| Nơi chạy | Docker `python:3.11-slim` @ `sha256:e88e9763…`, **linux/arm64**, Debian 13.7 | Host macOS (Apple Silicon), `.venv` |
| Python / SQLite | 3.11.17 / **3.46.1** | 3.12.12 / 3.50.4 |
| Dependency | Cài đúng 142 phiên bản trong manifest PR-08F.1 (`--no-deps -r`), gồm `numpy` 2.4.6, `av` 18.1.0 | `.venv` hiện có |
| `pip check` | No broken requirements found | No broken requirements found |
| Mạng khi test | **`--network none`** (cộng conftest chặn mạng); không thể gọi provider live | conftest chặn mạng; `LLM_MODE`/`MAP_MODE=mock`, `RAG_ENABLED=false` |
| Dữ liệu và secret | Code chép vào bằng `git archive 31efaad` loại `parrotgo_data_user` (đã kiểm không có); không có `.env`; cache model công khai mount chỉ đọc | — |

## Kết quả

| Kiểm tra | Python 3.11 (arm64) | Python 3.12 |
|---|---|---|
| Test WAL, 50 lần riêng | **50/50** | **50/50** |
| Nhóm SQLite (`sqlite_concurrency`, `admission`, `handoff_recovery`, `checkpoint_consistency`) | 59 passed | 59 passed |
| Full pytest, lần 1 | **1064 passed**, 0 failed, 0 skipped | **1064 passed** |
| Full pytest, lần 2 | **1064 passed** | **1064 passed** |
| Node `tests/*.cjs` | — | **6/6** |
| `git diff --cached --check 37dc65a` | — | 0 vi phạm mới |
| `scripts/check_secrets.py` | 0 finding | 0 finding |
| Quét log (quy tắc secret, số điện thoại) | 0 / 0 | 0 / 0 |

**Bằng chứng** (sandbox, untracked):
- `.tmp/pr08f2/py311-{1,2}.{log,xml}`
- `.tmp/pr08f2/py312-{1,2}.{log,xml}`
- manifest: `.tmp/pr08f1/manifest-py311.txt`

**Dọn dẹp:** đã xóa image tạm `pr08f2-py311-git:local` và volume `pr08f2-py311-work`. Giữ `python:3.11-slim`. Không đụng tài nguyên Docker khác. Repo gốc: HEAD `c83a540`, stash còn, backup khớp SHA.

## Tương thích CI

- CI (`docker-publish.yml`, job `tests`) chạy trên **`ubuntu-latest` = linux/amd64**, Python 3.11 qua `actions/setup-python@v5`, Node 22.
- Kết quả trên **chỉ chứng minh linux/arm64 và macOS**. **Chưa** kiểm amd64, và không tuyên bố tương đương.
- Rủi ro còn mở trên amd64:
  - wheel nhị phân khác (`numpy`, `onnxruntime`, `av`, `chromadb`);
  - SQLite mà Python của CI liên kết có thể là phiên bản khác. Bản sửa đã đúng trên cả 3.46.1 lẫn 3.50.4, nên rủi ro này thấp.

**Kế hoạch xác minh trên GitHub Actions** (sau khi được phép push):
1. Push nhánh tích hợp mới, ví dụ `integration/pr08-main-37dc65a` (không push `main`, không force).
2. Mở PR nháp (draft) vào `main` để kích hoạt `docker-publish.yml` (job `tests`; `build-and-push` bị bỏ qua với PR) và `change-reports`.
3. Kiểm trên run:
   - log in Python 3.11.x và `sqlite3.sqlite_version` (có thể thêm một bước in tạm, hoặc đọc từ log pytest nếu có);
   - pytest 1064 passed;
   - Node 6/6;
   - `check_secrets.py` 0;
   - gate robustness safety đạt;
   - `change-reports` đạt.
4. Tải artifact `test-results-*` (`pytest.xml`, robustness) và đối chiếu với kết quả arm64 ở trên.
5. Có khác biệt thì dừng và phân tích; không merge.

## Rủi ro còn lại

- Chưa kiểm amd64 (xem trên).
- Robustness: so sánh đầy đủ vẫn không chặn, do lỗi hủy của main (PR-08F).
- `main` chưa có branch protection.
- Từng có 1 lần fail chập chờn ở voice/dashboard (PR-08E); không tái hiện ở PR-08F hay PR-08F.2.

## GO/NO-GO

- **Integration commit trong sandbox: GO.** Gate PR-08F.1 đã đạt:
  - full Python 3.11 1064 passed, 0 failed, 0 skipped;
  - test booking và xác minh địa chỉ đạt;
  - không gọi live;
  - log sạch;
  - tree xác định là `31efaad…`.

  Commit theo kế hoạch trong `integration-readiness.md` (thêm báo cáo PR-08A…F.2 bằng đường dẫn tường minh, nên tree sẽ đổi và được ghi lại). **Chỉ thực hiện khi chủ dự án ra lệnh commit.**
- **Push, PR, staging:** NO-GO (như PR-08F), cho tới khi:
  - được phép push;
  - CI amd64 đạt;
  - branch protection được bật;
  - `.env` staging có cấu hình pilot Hà Nội.
