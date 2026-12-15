# PR-07A — Kiểm kê Git và bảo toàn

Thời điểm kiểm kê: 16/10/2026 11:33 (UTC+7). Chỉ đọc; không reset, clean, checkout, stash, commit.

## Trạng thái

| Mục | Giá trị |
|---|---|
| Nhánh hiện tại | `feature/parrotgo-v4-pilot`. Ảnh chụp đầu phiên ghi `main`; nhánh đã được đổi ngoài phiên này |
| HEAD | `a01377955961b7e96a1ee0edc25d4db65ac85c5e`, "chore: install Phoenix AI log pre-push hook" |
| Remote | `origin https://github.com/nvuoc/parrotgo.git` (chưa push gì trong pilot) |
| Stash | `stash@{0}: On main: codex-pre-merge-ai-log-hook`. **Không đụng**; chủ dự án cần quyết định |
| Tracked đã sửa | 27 file, +413 / −33 dòng |
| Untracked | 207 file (`git ls-files --others --exclude-standard`) |
| Bị git-ignore nhưng là bằng chứng | `.tmp/exploratory-*`, `.tmp/address-live-20261016-final`, `.tmp/address-eval-approvals.jsonl` (ledger). `~/parrotgo-approvals/` nằm ngoài repo |

## Nguồn thay đổi

| Nguồn | File |
|---|---|
| **Người dùng, có trước pilot** (theo baseline 01:37) | `.env.example` (dòng `PHOENIX_API_ENDPOINT`); `scripts/setup_ai_log_hook.sh`; `scripts/submit_ai_log.py`; `scripts/log_ai_chat.py` (untracked, 01:01, cùng nhóm AI-log). Bộ tài liệu 15/10: `docs/ARCHITECTURE_REFERENCE.md`, `PRODUCT_FEATURES.md`, `README.md`, `TECHNICAL_SPEC.md` + `docs/changes/2026-10-15-1552-…` |
| **Agent khác (Codex) trong pilot** | `eval/address/exploratory.py` (bản gốc, đã khôi phục); `docs/changes/2026-10-16-0315-pr06f-ai-assisted-label-review.md`; `reports/pilot-v4/pr-06f/ai-label-review.md`; phần phân loại HTTP của PR-06I trong `eval/address/evaluate.py` + `docs/changes/2026-10-16-0949-pr06i-provider-scoring.md` + test PR-06I trong `tests/test_address_eval.py`; `eval/address/labeling-batch-01.filled.csv` (người dùng + AI) |
| **Pilot V4.1 (phiên này)** | còn lại; ánh xạ theo PR dưới đây |

## Ánh xạ file → PR (theo change report và diff)

| PR | File chỉ thuộc PR này | File dùng chung (cần tách theo hunk/dòng) |
|---|---|---|
| Baseline 00 | `reports/pilot-v4/repository-baseline.md`, `baseline-pytest.*`, `docs/changes/…0135-audit-baseline…` | — |
| PR-01 | `src/env_files.py`, `src/addressbridge/vietmap.py`, `src/web/application.py`, `src/livekit_agent.py`, `tests/test_env_isolation.py`, `reports/pilot-v4/pr-01/` | `src/config.py` (hunk `dotenv_enabled`), `tests/conftest.py` (trừ dòng `ADDRESS_VERIFICATION_ENABLED` của PR-06B), `docs/REPO_GUIDE.md` (đoạn conftest) |
| PR-02 | `src/db/sqlite_config.py`, `src/cli/sqlite_ops.py`, `scripts/benchmark_sqlite_concurrency.py`, `src/db/dashboard_migrations.py`, `src/services/admission.py`, `docs/SQLITE_OPERATIONS.md`, `tests/sqlite_workers.py`, `tests/test_sqlite_concurrency.py`, `reports/pilot-v4/pr-02/` | `src/db/sqlite_manager.py` (import + connect), `src/db/dashboard_store.py` (**hunk 1 trộn import PR-02/PR-03**, connect), `docs/REPO_GUIDE.md` (dòng SQLite) |
| PR-03 | `src/services/handoff_metrics.py`, `src/services/dashboard_transport.py`, `src/web/routes/dashboard.py`, `docs/DASHBOARD.md`, `tests/handoff_workers.py`, `tests/test_handoff_recovery.py`, `reports/pilot-v4/pr-03/` | `src/db/dashboard_store.py` (`recover_handoffs`, metric), `src/db/sqlite_manager.py` (hunk `handoff_intent_persisted`) |
| PR-04 | `src/services/dashboard_booking.py`, `docs/AGENT_RESILIENCE.md`, `tests/test_checkpoint_consistency.py`, `reports/pilot-v4/pr-04/` | `src/db/sqlite_manager.py` (`_operator_changed` + 2 chỗ gọi) |
| PR-05..06G | `src/services/driver_address.py`, `src/core/nodes/state_reducer.py`, `tests/test_candidate_filter.py`, `tests/test_address_reliability.py`, `tests/test_ground_truth.py`, `tests/test_exploratory_eval.py`, `tests/test_live_safety_gate.py`, `eval/address/{schema,ground_truth,report,exploratory,exploratory_review}.py`, `eval/address/*.jsonl`, `*.csv`, `batches/`, `README.md`, `reports/pilot-v4/pr-05…pr-06g/` | `src/config.py` (5 setting PR-06), `.env.example` (khối PR-06/06B), `src/services/address_verification.py` (file mới: phần PR-06), `src/services/map_resolver.py`, `src/services/vietmap_v4.py` (budget PR-06B), `src/services/templates.py` (`distinguish`), `eval/address/evaluate.py`, `tests/test_address_eval.py`, `tests/conftest.py` (dòng cờ), `docs/OPERATIONS.md`, `docs/REPO_GUIDE.md` (dòng PR-06/eval), `scripts/run_exploratory_live.sh` (PR-06G) |
| PR-06H..06N | `src/core/validators.py`, `src/core/nodes/persistence.py`, `tests/test_vietmap_auth.py`, `tests/test_wrapper_key_sources.py`, `tests/test_provider_failure_scoring.py`, `tests/test_address_safety_pr06m.py`, `tests/test_metric_integrity_pr06n.py`, `tests/test_poi_catalog.py`, `tests/fixtures/*.json`, `reports/pilot-v4/pr-06h…pr-06n/` | `src/services/address_verification.py` (phần PR-06M), `map_resolver.py`, `vietmap_v4.py` (`_eval_error_summary`), `templates.py` (`unverified_detail`), `eval/address/evaluate.py`, `tests/test_address_eval.py`, `scripts/run_exploratory_live.sh` (PR-06H/K), `docs/REPO_GUIDE.md` (dòng PR-06M) |

## Bản sao lưu ngoài repo

Đường dẫn: `~/parrotgo-backups/pr07a-20261016-1133/`

| File | Nội dung | SHA-256 |
|---|---|---|
| `tracked-changes.patch` | `git diff --binary` của 27 file tracked | `56daac110de227020e9dd20f9b947d96640cdae48fbacc77859378f595cf051f` |
| `untracked-files.tar` | 207 file untracked (danh sách `untracked-files.txt`) | `cce6e140720a90f30e3ae4179764d49c476ed66a3373eac7a2f79eebc3622329` |
| `live-artifacts.tar` | 22 file bằng chứng git-ignored (3 run exploratory, run PR-06B, ledger), **không** gồm SQLite | `0cb01d864307f2b88e222a5b3f8671793e528cfd78a7cdeee083c24eea668b63` |
| `HEAD.txt`, `git-status.txt`, `SHA256SUMS` | trạng thái để khôi phục | |

- **Loại trừ:** `.env`, `*.sqlite3`, `.venv`, `node_modules`, `.tmp` (trừ artifact trên).
- **Quét:** không có giá trị secret nào của `.env` (6 giá trị, chỉ so tên) trong patch, tar hay artifact. Các số điện thoại trong test là số giả (`0900000001`, `0912345678`, `0988888888`).
- **Kiểm tra khôi phục:**
  1. Bung `git archive HEAD` vào thư mục tạm.
  2. `git apply tracked-changes.patch`.
  3. `tar -xf untracked-files.tar`.
  4. So SHA-256 từng file với repo: **234/234 khớp, 0 lệch**; không có `.env` trong bản khôi phục.

  Thư mục kiểm tra để trong scratchpad; tôi không xóa nó vì lệnh `rm -rf` dùng biến bị chặn (an toàn). Người dùng có thể xóa thủ công.

Cách khôi phục:

```sh
mkdir restore && cd restore && git -C <repo> archive a013779 | tar -x
git apply ~/parrotgo-backups/pr07a-20261016-1133/tracked-changes.patch
tar -xf ~/parrotgo-backups/pr07a-20261016-1133/untracked-files.tar
```

## File có nguy cơ mất dữ liệu nếu rollback

- **207 file untracked** (toàn bộ `eval/`, `reports/pilot-v4/`, 30+ test, 6 module `src/` mới). `git clean` sẽ xóa vĩnh viễn; `git checkout`/`reset` không giữ được vì chưa từng được track.
- **13 file dùng chung nhiều PR:** `git checkout -- <file>` xóa đồng thời thay đổi của mọi PR **và** của người dùng.
  - `.env.example`, `src/config.py`, `src/db/sqlite_manager.py`, `src/db/dashboard_store.py`, `src/services/map_resolver.py`, `vietmap_v4.py`, `templates.py`;
  - `tests/conftest.py`, `tests/test_address_eval.py`, `eval/address/evaluate.py`;
  - `docs/REPO_GUIDE.md`, `docs/OPERATIONS.md`, `scripts/run_exploratory_live.sh`.
- **Bằng chứng git-ignored** (`.tmp/` run live, ledger): một lệnh dọn `.tmp` sẽ xóa. Hiện đã có bản sao ở `live-artifacts.tar`.
- **Stash `codex-pre-merge-ai-log-hook`**: `git stash drop`/`clear` sẽ mất.
- **Chưa xác định chủ:** 22 file JUnit XML trong `reports/pilot-v4/` chứa tên máy (`<hostname>`); 3 file có đường dẫn `/Users/<user>`. Không phải secret, nhưng là thông tin cá nhân nhẹ. Cần quyết định trước khi commit.
