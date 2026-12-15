# PR-07A: Repository stabilization & offline release gate

Thời điểm: 16/10/2026 11:42 (UTC+7). Tên file: `2026-10-16-1142-pr07a-release-preparation.md`.

## Yêu cầu và mục tiêu

- Bảo toàn toàn bộ công việc chưa commit.
- Kiểm kê nguồn thay đổi.
- Đề xuất kế hoạch commit.
- Replay offline hành vi PR-06M bằng evaluator PR-06N.
- Chạy release gate.

Không commit, push, merge, rebase, deploy; không gọi live; không sửa `.env` hay DB production.

## Hành vi trước và sau

Không đổi hành vi code. Thêm:
- bản sao lưu ngoài repo (đã thử khôi phục);
- báo cáo kiểm kê, kế hoạch commit, release gate;
- kết quả replay.

## File/module đã thay đổi

- Mới:
  - `reports/pilot-v4/pr-07a/git-inventory.md`, `commit-plan.md`, `offline-release-gate.md`, `offline-replay.json`;
  - `pytest-full-1/2.log` / `.xml`.
- Ngoài repo: `~/parrotgo-backups/pr07a-20261016-1133/` (patch, tar untracked, tar artifact live, SHA256SUMS).
- Script replay tạm: `.tmp/pr07a/replay_eval.py` (git-ignored).

Không sửa `src/`, `tests/`, `eval/`, `.env`.

## Quyết định kỹ thuật và lý do

- **Bản sao lưu** tách patch tracked, tar untracked, tar bằng chứng `.tmp`; loại `.env`/SQLite. Kiểm khôi phục từ `git archive HEAD` + patch + tar: 234/234 file khớp.
- **Kế hoạch commit** đề xuất 7 commit. Gộp PR-05..06N vì các file đan xen trong cùng hàm; phương án tách 2 commit được mô tả kèm phụ thuộc.
- **Replay** dùng response Vietmap đã lưu. Lời gọi không có bản ghi được đánh dấu synthetic.

## Kiểm thử

- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider`: **855 passed, 0 failed, 0 skipped** × 2 lần.
- PR-01..04: 53 passed. Địa chỉ/eval/booking: 240 passed. Node 5/5.
- `git diff --check` đạt. 0 skip/xfail.
- Test voice chập chờn: 40/40 pass khi chạy lặp.
- Replay 7 ca: 7/7 không thể booking khi địa chỉ chưa xác minh.
- Không chạy được toàn suite ở chế độ cờ tắt (conftest ép cờ bật); các test ghim cờ tắt đều pass.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không có thay đổi tương thích; chỉ thêm báo cáo và bản sao lưu.

## Hạn chế còn lại và cách hoàn tác

- Commit trung gian chưa được kiểm chứng.
- 2 điểm hở evaluator: `NOT_FOUND` được tính là hỏi lại; Lotte bị chấm `retrieval_miss`.
- Conflict và ambiguous_city chưa có bằng chứng live.
- JUnit XML chứa tên máy.

Hoàn tác: xóa `reports/pilot-v4/pr-07a/`, báo cáo này và (tùy chọn) thư mục sao lưu ngoài repo.
