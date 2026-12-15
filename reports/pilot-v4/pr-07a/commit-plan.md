# PR-07A — Kế hoạch commit (đề xuất, CHƯA thực hiện)

Không commit, push, merge, rebase. Kế hoạch dựa trên change report và diff hiện tại (`git-inventory.md`).

**Không tách sạch được theo file:** 13 file bị nhiều PR sửa chung, và 3 hunk trộn nhiều PR trong cùng một khối:
- hunk import của `dashboard_store.py`;
- hunk `distinguish`/`unverified_detail` của `templates.py`;
- file mới `address_verification.py`.

**Commit trung gian chưa được kiểm chứng là chạy được.** Chỉ trạng thái cuối cùng (toàn bộ thay đổi) đã qua 855 test.

## Phương án khuyến nghị: 7 commit, kiểm tra từng commit bằng worktree

| # | Commit | Nội dung | Tách thế nào |
|---|---|---|---|
| 1 | `chore(ai-log): Phoenix endpoint & hook fixes` (**người dùng**) | `.env.example` hunk 1 (`PHOENIX_API_ENDPOINT`), `scripts/setup_ai_log_hook.sh`, `scripts/submit_ai_log.py`, (tùy chọn) `scripts/log_ai_chat.py` | `git add -p .env.example` chọn hunk 1 |
| 2 | `docs: architecture/spec set + pilot baseline` | `docs/{ARCHITECTURE_REFERENCE,PRODUCT_FEATURES,README,TECHNICAL_SPEC}.md`, `docs/changes/2026-10-15-1552-…`, `…0135-audit-baseline…`, `reports/pilot-v4/repository-baseline.md`, `baseline-pytest.*` | theo file |
| 3 | `test: hermetic test environment (PR-01)` | file PR-01 + `src/config.py` 2 hunk đầu + `docs/REPO_GUIDE.md` đoạn conftest | `git add -p src/config.py`; `tests/conftest.py` là file mới: `git add -N tests/conftest.py && git add -p` rồi dùng `e` để **bỏ** dòng `ADDRESS_VERIFICATION_ENABLED` và comment đi kèm (thuộc PR-06B) |
| 4 | `fix(sqlite): busy timeout, WAL ops, backup (PR-02)` | file PR-02 + `sqlite_manager.py` (import, connect) + `dashboard_store.py` (connect + **chỉ** dòng import `datetime`/`sqlite_config`) + REPO_GUIDE dòng SQLite | hunk 1 của `dashboard_store.py` cần `e`: giữ import `sqlite_config`, bỏ `handoff_metrics` |
| 5 | `fix(handoff): durable recovery + metrics (PR-03)` | file PR-03 + phần còn lại của `dashboard_store.py` + hunk `handoff_intent_persisted` của `sqlite_manager.py` | `git add -p` |
| 6 | `fix(checkpoint): operator fencing on resume (PR-04)` | file PR-04 + các hunk `_operator_changed` | `git add -p src/db/sqlite_manager.py` |
| 7 | `feat(address): verification, safety, evaluation (PR-05..06N)` | toàn bộ phần còn lại: địa chỉ, eval, wrapper, test, báo cáo PR-05..06N, `.env.example` khối PR-06, `src/config.py` setting PR-06, `conftest` dòng cờ | phần còn lại của mọi file |

**Vì sao gộp PR-05..06G với PR-06H..06N vào commit 7?**
- `map_resolver.py`, `address_verification.py`, `templates.py`, `vietmap_v4.py`, `evaluate.py`, `tests/test_address_eval.py`, `scripts/run_exploratory_live.sh` bị hai nhóm sửa đan xen **trong cùng hàm**.
- Ví dụ: vòng `search_queries` của PR-06 nằm cạnh `child_rejections` của PR-06M; `score_case` có phần PR-05/06 và PR-06N.
- Tách thành 2 commit đòi chỉnh tay từng dòng, và commit giữa sẽ chứa code chưa từng được test.

## Phương án B (nếu bắt buộc 2 commit cho nhóm địa chỉ)

- **7a — PR-05..06G:** dùng `git add -p` / `e` cho 7 file trên. Nguồn đối chiếu là các bản sao lưu trước PR-06M/PR-06N trong scratchpad của phiên:
  - `pr06m-before/` cho `map_resolver.py`, `templates.py`, `address_verification.py`, `validators.py`, `persistence.py`, `test_poi_catalog.py`;
  - `pr06n/evaluate.before-pr06n.py`, `pr06n/test_address_eval.before-pr06n.py`;
  - `pr06h/` cho wrapper.

  Lưu ý: các bản `before` đó **đã chứa** PR-06H–06K (auth, wrapper, PR-06I). Chúng không tương đương trạng thái cuối PR-06G.
- **7b — PR-06H..06N:** phần còn lại.
- **Phụ thuộc:**
  - `tests/test_address_eval.py` (PR-06N) cần `eval/address/evaluate.py` (PR-06N);
  - `tests/test_exploratory_eval.py` cần `exploratory_review.py`;
  - `tests/test_live_safety_gate.py` cần wrapper bản mới nhất (`--key-source`, profile).

  7a sẽ **không** chạy được với các test của 7b, nên test phải đi cùng commit với code của nó.

## Kiểm tra mỗi commit (thủ công, sau khi tạo)

```sh
git worktree add ../parrotgo-verify <commit>      # không đụng thư mục đang làm việc
cd ../parrotgo-verify && python -m venv .venv && .venv/bin/pip install -r requirements.txt
LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider
node --test tests/*.cjs
cd - && git worktree remove ../parrotgo-verify
```

## Không đưa vào Git

- `.env`, `*.sqlite3`, `.tmp/`, `node_modules/`, `.venv/` (đã có trong `.gitignore`).
- **Cần quyết định:**
  - 22 file `reports/pilot-v4/**/pytest-*.xml` chứa tên máy → đề xuất bỏ hoặc làm sạch, chỉ giữ `.log`;
  - 3 báo cáo có `/Users/<user>`;
  - `eval/address/labeling-batch-01.filled.csv` (nhãn AI-assisted, câu do người kiểm thử soạn, không phải dữ liệu khách);
  - stash `codex-pre-merge-ai-log-hook`.
