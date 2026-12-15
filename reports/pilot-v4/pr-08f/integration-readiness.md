# PR-08F — Sẵn sàng tích hợp

## 1. Nguồn gốc dataset `parrotgo_data_user/`

- **Chủ dự án xác nhận (PR-08F):** toàn bộ thư mục là dữ liệu **mockup/synthetic**, không có dữ liệu khách thật.
- **Kiểm tra bổ sung:** `scripts/check_secrets.py` quét cả 7 file (được track) → 0 secret, 0 khóa. Không chép nội dung vào báo cáo.
- **Hệ quả:** mục "SECURITY REVIEW REQUIRED" của PR-08E được **hạ xuống**. Không xử lý như sự cố rò rỉ dữ liệu khách thật.
  - Repo public và image `37dc65a` chứa bộ mockup này: chấp nhận được về dữ liệu cá nhân, theo xác nhận trên.
  - Nên ghi rõ "synthetic" trong một README của thư mục, để người đọc sau không nhầm (đề xuất; chưa làm).
- **Giữ nguyên:**
  - `.dockerignore` loại thư mục (image không chở dữ liệu không cần thiết);
  - gate CI kiểm `.dockerignore`;
  - không rewrite lịch sử.

## 2. Xác minh tích hợp cuối

| Mục | Kết quả |
|---|---|
| `origin/main` | `37dc65a` (ls-remote), không đổi |
| Sandbox | HEAD `a789023` (feature `c83a540` + PR-07E), `MERGE_HEAD` `37dc65a` |
| 6 conflict | 0 file unmerged; cả 6 file chỉ còn stage 0; 0 marker (`git grep`, không tính `.md`) |
| PR-07E | `eval/address/evaluate.py`, `tests/test_dashboard_api.py`, `tests/test_voice_controller.py` giống hệt `a789023`. `tests/test_address_eval.py` chỉ khác ở cập nhật đã duyệt của PR-08C (khẳng định r2, test phát hiện mất số nhà) |
| Tree (index) | **`f88094fdc87d894fe87952f52efa7e74d363d6c3`**, không đổi từ PR-08E; PR-08F không sửa code |
| Python 3.12 full pytest | 1064 passed |
| Node | 6/6 |
| Hà Nội + an toàn booking + PR-06M + checkpoint (5 file) | 108 passed |
| `git diff --cached --check 37dc65a` | 0 vi phạm mới |
| `check_secrets.py` | 0 finding |
| Backup `~/parrotgo-backups/pr08b-20261016` | SHA-256 khớp; 7 thư mục backup còn đủ |
| Repo gốc | HEAD `c83a540`, `stash@{0}` còn; không sửa |

## 3. Kế hoạch integration commit (chưa thực hiện)

1. **Tiền kiểm:**
   - `git ls-remote origin refs/heads/main` = `37dc65a`;
   - `git write-tree` = `f88094f…`;
   - `git diff --name-only` rỗng.
2. **Thêm báo cáo** (đường dẫn tường minh, không dùng `git add .`), vì CI `change-reports` cần báo cáo mới trong PR:
   - `docs/changes/2026-10-16-1500-pr08a-safe-integration.md`
   - `docs/changes/2026-10-16-1510-pr08b-semantic-conflict-resolution.md`
   - `docs/changes/2026-10-16-1527-pr08c.md`
   - `docs/changes/2026-10-16-1542-pr08d.md`
   - `docs/changes/2026-10-16-1614-pr08e.md`
   - `docs/changes/<PR-08F>.md`
   - `reports/pilot-v4/pr-08a/` … `pr-08f/` (file `.md`)

   Tree sẽ đổi; ghi lại SHA mới.
3. **Không thêm:** `.venv` (symlink), `.tmp/`, log/XML/JSON kết quả test.
4. **Merge commit** (đang ở trạng thái merge, `MERGE_HEAD` = `37dc65a`): `git commit` với message:
   ```
   merge: integrate main 37dc65a into V4.1 pilot (PR-08A..08F)

   Resolves 6 semantic conflicts (persistence, sqlite_manager, driver_address,
   map_resolver, vietmap_v4, .gitattributes) per approved Q1-Q6; Hanoi pilot
   service area (fail-closed), verified-only booking, CI secret scan and gates.

   Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
   ```
   - Tác giả theo `~/.gitconfig` của sandbox.
   - Hook `pre-push` không chạy, vì không push.
5. **Hậu kiểm:**
   - `git show --check HEAD` 0 vi phạm;
   - `git diff HEAD` rỗng;
   - chạy lại full pytest và Node trên clone sạch của commit;
   - `check_change_reports.py --base 37dc65a`.
6. **Chuyển kết quả về repo gốc:** chỉ khi được duyệt, và không đụng working tree đang có thay đổi chưa commit của người dùng. Ví dụ `git fetch <sandbox> integration-pr08a` vào một nhánh **mới** (đề xuất `integration/pr08-main-37dc65a`). Không checkout hay merge vào `feature/parrotgo-v4-pilot`.
7. **Rollback:**
   - trước commit: `git merge --abort` trong sandbox;
   - sau commit: `git reset --soft HEAD~1` trong sandbox (không `--hard`);
   - repo gốc không bị ảnh hưởng tới bước 6.

## 4. GO/NO-GO

| Hạng mục | Quyết định | Điều kiện |
|---|---|---|
| Integration commit trong sandbox | **GO có điều kiện** | Python 3.11 đạt, sau khi được phép tải runtime. Nếu chủ dự án chấp nhận rủi ro khi chỉ có kết quả 3.12, có thể commit ngay |
| Push feature/integration branch | **NO-GO (tạm)** | Cần: commit xong; 3.11 đạt; kiểm hàng đợi `.ai-log` của hook `pre-push` (PR-07D); quyết định đẩy nhánh mới hay đẩy feature |
| Pull Request | **NO-GO** | Cần: push; chủ repo bật branch protection và required checks; xác nhận robustness vẫn không chặn (lỗi hủy của main) |
| Staging | **NO-GO** | Cần: `.env` staging có `SERVICE_AREA_MODE=pilot`, `SERVICE_AREA_PROVINCES=Hà Nội`, `ADDRESS_VERIFICATION_ENABLED=true`; image build từ commit tích hợp; chạy live có kiểm soát sau PR-08C/08D/08E; cấu hình staging tách khỏi production |
