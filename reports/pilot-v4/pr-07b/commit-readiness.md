# PR-07B — Safe Git commit readiness

Chưa commit, push, merge, rebase. Không đụng stash, `.env`, lịch sử Git. Không gọi API live: test dùng provider giả, và conftest chặn mạng.

## 0. Kiểm tra đầu vào

| Mục | Kết quả |
|---|---|
| Nhánh / HEAD | `feature/parrotgo-v4-pilot` / `a01377955961b7e96a1ee0edc25d4db65ac85c5e`: **khớp** baseline PR-07A |
| Backup PR-07A `~/parrotgo-backups/pr07a-20261016-1133/` | đọc được; `SHA256SUMS` OK (patch, tar untracked, tar artifact live) |
| Thay đổi so với lúc sao lưu | patch tracked trùng SHA (`56daac11…`); 207 file untracked trùng từng byte; 9 file mới đều là báo cáo PR-07A |
| Stash | `stash@{0}: On main: codex-pre-merge-ai-log-hook`: chỉ liệt kê, không đụng |
| `.gitignore` | đã chặn `.env`, `.tmp/`, `.venv/`, `node_modules/`, `*.db`, `*.sqlite`, `data/admission.sqlite3*`. **Thiếu luật chung `*.sqlite3`**: hiện không có file `*.sqlite3` untracked, nhưng đề xuất bổ sung |
| Sự cố trong lúc làm | Ổ đĩa đầy (còn 1,1 GiB) do các cây dựng thử của tôi trong scratchpad (9,5 GB). Đã xóa đúng các thư mục đó (còn 11 GiB). Repo gốc đã kiểm sau sự cố: patch trùng SHA, untracked trùng backup, `git fsck` sạch. `.tmp/` của repo chiếm 2,1 GB (thư mục tạm của pytest + bằng chứng); không xóa |

## 1. File được phép commit

**191 file:** 27 tracked (một số chỉ một phần hunk) + 164 file mới, chia 8 commit. Danh sách chính xác theo commit, hunk và file: [`commit-manifest.json`](commit-manifest.json).

| Commit | Tracked (hunk) | File mới |
|---|---|---:|
| 1 AI-log (người dùng) | `.env.example` h1; `scripts/setup_ai_log_hook.sh`; `scripts/submit_ai_log.py` | 1 (`scripts/log_ai_chat.py`) |
| 2 Docs + baseline | — | 7 |
| 3 PR-01 | `src/config.py` h1–2; `src/addressbridge/vietmap.py`; `src/livekit_agent.py`; `src/web/application.py`; `docs/REPO_GUIDE.md` h2 | 4 (gồm `tests/conftest.py` **không có** 3 dòng PR-06B) |
| 4 PR-02 | `sqlite_manager.py` h1–2; `dashboard_store.py` h1 (chỉ dòng import `sqlite_config`) + h2–3; `dashboard_migrations.py`; `admission.py`; `REPO_GUIDE.md` h3 | 18 |
| 5 PR-03 | `sqlite_manager.py` h6; `dashboard_store.py` h1 (dòng `datetime`, `handoff_metrics`) + h4; `dashboard_transport.py`; `web/routes/dashboard.py`; `docs/DASHBOARD.md` | 6 |
| 6 PR-04 | `sqlite_manager.py` h3–5; `dashboard_booking.py`; `docs/AGENT_RESILIENCE.md` | 4 |
| 7 Address PR-05..06N | `.env.example` h2; `config.py` h3; `REPO_GUIDE.md` h1; `OPERATIONS.md`; `persistence.py`; `state_reducer.py`; `validators.py`; `driver_address.py`; `map_resolver.py`; `templates.py`; `vietmap_v4.py`; `test_candidate_filter.py`; `test_poi_catalog.py`; **+3 dòng PR-06B vào `tests/conftest.py`** | 119 |
| 8 Release docs | — | 5 (PR-07A + PR-07B) |

**Bằng chứng nghiên cứu được giữ** (cần chủ dự án xác nhận):
- JSON/JSONL/CSV/TXT kết quả evaluator và benchmark trong `reports/pilot-v4/` (pr-02 bench, pr-05/06 eval-runs, pr-06b request-usage, pr-06m/06n/07a replay…). Không chứa key, tên máy hay đường dẫn home.
- Hai dataset khóa (`pr-06g/batch-01.ready.locked.jsonl`, `pr-06h/auth-smoke.locked.jsonl`) là **đầu vào bắt buộc** của test và wrapper.

## 2. File bị loại và lý do

| File | Số lượng | Lý do |
|---|---:|---|
| `reports/pilot-v4/**/*.xml` | 22 | JUnit XML sinh tự động; chứa tên máy |
| `reports/pilot-v4/**/*.log` | 29 | output test sinh tự động. Gồm cả `red-before-fix.log`/`green-after-fix.log`; số liệu đã được tóm tắt trong các `.md` |
| `eval/address/labeling-batch-01.filled.csv` | 1 | **REVIEW_REQUIRED**: nhãn AI-assisted, chưa stage (xem mục 4) |
| `.env`, `.tmp/`, SQLite, `.venv/`, `eval/.DS_Store`, `~/parrotgo-approvals/`, ledger | — | git-ignored, hoặc nằm ngoài repo |

Các file bị loại **vẫn nằm nguyên trong working tree** và trong backup.

**Hệ quả:** các link trong `.md` trỏ tới `.log`/`.xml` sẽ không có đích trên Git.

## 3. Làm sạch (chỉ trong bản commit)

| File | Thay đổi trong bản commit |
|---|---|
| `reports/pilot-v4/pr-06f/exploratory-readiness.md` | đường dẫn scratchpad → `<session-scratchpad>` |
| `reports/pilot-v4/pr-07a/commit-plan.md`, `git-inventory.md` | đường dẫn scratchpad → `<session-scratchpad>`; `~/…` → `~/…`; `/Users/<user>` → `/Users/<user>`; tên máy → `<hostname>` |
| `reports/pilot-v4/pr-07b/*.md` | như trên |

- **Working tree giữ bản gốc.** Patch stage bản đã làm sạch bằng `git apply --cached`, nên index khác working tree đúng ở các file này.
- Bản gốc nằm trong backup PR-07A.
- **Không** sửa artifact thô: `.json`/`.jsonl`, `.tmp/`.

## 4. AI-assisted labels: REVIEW_REQUIRED

`eval/address/labeling-batch-01.filled.csv`:
- 30 dòng do AI soạn, người dùng xem lại, **chưa có human review độc lập**;
- `reviewer = "Claude (AI – bản nháp…)"`, `label_status = ai_draft*`.

**Phát hiện chặn:** **8 test** trong bản commit đọc trực tiếp file này:
- `test_exploratory_eval.py` × 7;
- `test_address_eval.py::test_ai_assisted_review_never_promotes_verified_status`.

Không có file → 8 test fail. Có file → 855/855.

| Phương án | Mô tả | Đánh giá |
|---|---|---|
| **A (khuyến nghị)** | Commit file ở **đúng đường dẫn hiện tại** trong commit 7, kèm file provenance mới `eval/address/labeling-batch-01.filled.PROVENANCE.md`. Nội dung provenance: `status: REVIEW_REQUIRED`, `label_source: AI-assisted draft + owner skim`, `independent_human_review: none`, `allowed_use: exploratory only, never ground truth`, SHA-256 `12f6964e4057a654b6b95d5a15ef10e4015d5b9bccb9dc608bd4c66e520ea861`, ngày tạo, ai được phép nâng trạng thái | Không đổi code; test xanh; nhãn chỉ được dùng ở chế độ exploratory (đã có guard) |
| B | Không commit file. Phải hoãn 8 test (sửa hoặc tách test, tức đổi code test) | Trái nguyên tắc "không xóa/skip test"; không khuyến nghị |
| C | Chuyển dữ liệu vào `tests/fixtures/` thành fixture có nhãn rõ | Đổi đường dẫn trong test và docstring (đổi code); làm ở PR riêng nếu muốn |

**Nơi lưu dài hạn đề xuất:** `eval/address/labels/ai_assisted/batch-01.csv` + `batch-01.provenance.json` (schema: `source`, `reviewer_type`, `review_status`, `sha256`, `created_at`, `promoted_by`, `promoted_at`). Chỉ `ground_truth.py` mới được tạo nhãn `verified`, và phải sau khi có 2 người duyệt.

## 5. Hunk cần xử lý thủ công

Đã xử lý sẵn trong bộ patch; liệt kê để review:
- `src/db/dashboard_store.py` hunk 1 **trộn PR-02 và PR-03** trong cùng khối import: commit 4 lấy dòng `sqlite_config` (+ dòng trống); commit 5 lấy `datetime`, `handoff_metrics`.
- `tests/conftest.py` (file mới): commit 3 bỏ 3 dòng `ADDRESS_VERIFICATION_ENABLED` (PR-06B); commit 7 thêm lại.
- `src/config.py`, `.env.example`, `docs/REPO_GUIDE.md`, `src/db/sqlite_manager.py`: tách theo hunk (`-U0`), không trộn trong hunk.
- `src/services/templates.py` có một hunk trộn PR-06 và PR-06M; `address_verification.py`, `map_resolver.py`, `vietmap_v4.py`, `evaluate.py`, `tests/test_address_eval.py`, `scripts/run_exploratory_live.sh` bị đan xen PR-05..06N. Tất cả cùng nằm trong commit 7, nên **không cần tách**. Đây là lý do không tách nhóm địa chỉ thành 2 commit.
- **Nhiều tác giả trong cùng file** (đều thuộc commit 7, không có hunk trộn chủ sở hữu):
  - `.env.example`: người dùng ở h1, pilot ở h2 (h1 vào commit 1);
  - `eval/address/evaluate.py` và `tests/test_address_eval.py`: Codex (PR-06I) và pilot;
  - `eval/address/exploratory.py`: Codex.

## 6. Kế hoạch commit cuối cùng: 8 commit (thay vì 7)

So với PR-07A, thêm **commit 8** chỉ gồm báo cáo phát hành PR-07A/07B, để các commit code không chứa tài liệu sinh sau. Lý do giữ 1 commit cho nhóm địa chỉ: xem mục 5.

**Thứ tự:** 1 → 2 → 3 → 4 → 5 → 6 → 7 → 8. Phụ thuộc:
- 3 → 4: `sqlite_config` cần `conftest` cô lập;
- 4 → 5: `handoff_metrics` dùng trong `dashboard_store` và `sqlite_manager`;
- 5 → 6: fencing dựa trên hàng đợi handoff;
- 1..6 → 7.

**Bộ patch đã sinh, mỗi patch là diff giữa hai cây liên tiếp đã kiểm.** Nằm ở `~/parrotgo-backups/pr07b-commit-prep/` (ngoài repo), có `SHA256SUMS`:
`01-c1-ai-log.patch` … `08-c8-release-docs.patch`.

## 7. Kiểm chứng đã thực hiện (môi trường tách biệt)

- **Dựng cây:** 8 cây cộng dồn = HEAD + hunk/file của commit 1..k, dựng trong scratchpad từ `git archive HEAD` + nội dung working tree. Repo gốc không bị ghi.
- **Diễn tập staging:**
  - `git clone --no-hardlinks` vào scratchpad, checkout `a013779`, rồi `git apply --cached` lần lượt 8 patch + `git write-tree`;
  - cả 8 patch stage được; cây cuối **trùng hoàn toàn** cây dự kiến;
  - mode 100755 giữ cho `scripts/run_exploratory_live.sh`, `scripts/log_ai_chat.py`;
  - index và ref của repo dự án không đổi (đã so SHA).
- **So cây cuối với code đã nghiệm thu:**
  - 188 file trùng từng byte;
  - 3 `.md` khác do làm sạch;
  - 52 file vắng mặt, đúng danh sách loại;
  - 0 file tracked khác bị đổi;
  - không còn tên người dùng hệ điều hành hay tên máy trong patch;
  - không có giá trị secret nào của `.env` trong patch.

**Test gate theo commit** (toàn suite pytest offline + provider giả):

| Sau commit | Kết quả |
|---|---|
| 1 | 584 passed |
| 2 | 584 passed |
| 3 | 590 passed |
| 4 | 604 passed |
| 5 | 620 passed |
| 6 | 637 passed. Lần đầu có 1 failed `tests/test_dashboard_api.py::test_worker_claim_replay_ack_and_audio_fence`: chạy riêng 3/3 pass, toàn suite 2/2 lần pass (637) → **test chập chờn thứ hai**, có từ HEAD, pilot không sửa |
| 7 / 8 (cây commit chính xác) | **có CSV: 855/855**; không CSV: 847 pass + **8 fail** (mục 4). Node `tests/*.cjs`: 5/5 |

**Giới hạn của môi trường kiểm, không phải lỗi commit:**
- Cây tạm không có `.venv`. Các test gọi `scripts/run_exploratory_live.sh` cần `.venv/bin/python` → chạy với symlink tạm.
- Cây tạm không phải repo Git. `test_resolver_stage_end_to_end_on_mock_providers` cần `git rev-parse` → chạy với `GIT_DIR` chỉ-đọc.
- `GIT_DIR` làm hỏng `test_change_reports` (test này tự tạo repo) → chạy riêng không có `GIT_DIR`: 15/15.

Trong một checkout thật (worktree + venv), các giới hạn này không tồn tại.

## 8. Cách thực hiện (chỉ sau khi chủ dự án duyệt)

```sh
cd ~/Downloads/parrotgo-3
P=~/parrotgo-backups/pr07b-commit-prep
(cd $P && shasum -a 256 -c SHA256SUMS)
git branch pilot-v4-precommit-a013779 a013779        # điểm quay lại, không đổi working tree
git status --short | wc -l                           # kỳ vọng 90 dòng như lúc chuẩn bị (gồm báo cáo PR-07B)
for n in 01 02 03 04 05 06 07 08; do
  f=$(ls $P/$n-*.patch)
  git apply --cached --check --whitespace=nowarn "$f" || break
  git apply --cached --whitespace=nowarn "$f"
  git diff --cached --stat | tail -1                 # xem lại trước khi commit
  git commit -m "<message trong commit-manifest.json>"   # người dùng tự chạy
done
```

- `git apply --cached` chỉ ghi vào index; working tree giữ nguyên.
- Sau 8 commit, `git status` sẽ còn: 3 `.md` "modified" (bản gốc chưa làm sạch), cộng 52 file bị loại (untracked). Đây là trạng thái **đúng mong đợi**.
- Nếu chọn phương án A ở mục 4: thêm `labeling-batch-01.filled.csv` + file provenance vào commit 7 (`git add <2 file cụ thể>`) **trước** khi commit 7.

**Kiểm mỗi commit sau khi tạo:**

```sh
git worktree add ../parrotgo-verify HEAD
cd ../parrotgo-verify
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider
node --test tests/*.cjs
cd - && git worktree remove ../parrotgo-verify
```

Số kỳ vọng như bảng ở mục 7.

## 9. Bảo đảm không mất code

- Backup PR-07A (đã khôi phục thử 234/234 file), artifact live, và bộ patch PR-07B đều nằm ngoài repo, có SHA.
- Quy trình chỉ dùng `git apply --cached` và `git commit`. Không dùng `reset --hard`, `clean`, `checkout --`, `stash`, `add .`.
- Có nhánh mốc `pilot-v4-precommit-a013779` trước khi commit.

## 10. Rollback nếu commit thất bại

| Tình huống | Cách xử lý (không mất working tree) |
|---|---|
| `git apply --cached --check` lỗi | Không gì được stage. Dừng và báo lại; không tự sửa patch |
| Đã stage nhưng chưa commit | `git restore --staged <paths>`, hoặc `git read-tree HEAD`: chỉ reset index, working tree giữ nguyên |
| Đã tạo commit 1..k nhưng test gate fail | `git reset --soft pilot-v4-precommit-a013779` rồi `git restore --staged .`: bỏ commit và index, **giữ nguyên working tree**. Không dùng `--hard` |
| Working tree hỏng | Khôi phục từ `~/parrotgo-backups/pr07a-20261016-1133/` theo `git-inventory.md` |
| Đã push | Ngoài phạm vi; cần quyết định riêng (revert, không force-push) |

## 11. Cần chủ dự án phê duyệt

1. Danh sách 8 commit và message (`commit-manifest.json`).
2. Phương án cho `labeling-batch-01.filled.csv` (khuyến nghị A + file provenance).
3. Giữ hay bỏ bằng chứng JSON/JSONL/CSV/TXT trong `reports/pilot-v4/`.
4. Loại `.log`/`.xml` (link trong báo cáo sẽ không có đích trên Git).
5. Bản làm sạch của 3 (+PR-07B) tài liệu.
6. Bổ sung `*.sqlite3` vào `.gitignore` (thay đổi nhỏ, đề xuất commit riêng).
7. Cho phép tạo nhánh mốc và thực hiện commit (người dùng tự chạy, hoặc cho phép tôi chạy đúng quy trình trên).
8. Xử lý 2 test chập chờn (`test_voice_controller`, `test_dashboard_api`) ở PR riêng.
