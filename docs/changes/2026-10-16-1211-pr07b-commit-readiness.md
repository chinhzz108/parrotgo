# PR-07B: Safe Git commit readiness

Thời điểm: 16/10/2026 12:11 (UTC+7). Tên file: `2026-10-16-1211-pr07b-commit-readiness.md`.

## Yêu cầu và mục tiêu

Chuẩn bị chính xác tập file và hunk cho các commit của pilot V4.1 mà không đổi code nghiệp vụ hay lịch sử Git. Không commit, push, merge, rebase; không đụng stash, `.env`; không gọi live.

## Hành vi trước và sau

**Trước:** chỉ có kế hoạch 7 commit ở mức mô tả (PR-07A).

**Sau:**
- Manifest chính xác đến từng hunk; bộ 8 patch đã kiểm (ngoài repo).
- Diễn tập staging trong clone riêng: cây cuối trùng cây dự kiến.
- Test gate từng commit.
- Phát hiện 8 test phụ thuộc file nhãn AI-assisted.
- Phát hiện thêm 1 test chập chờn.

## File/module đã thay đổi

- Mới:
  - `reports/pilot-v4/pr-07b/commit-readiness.md`, `commit-manifest.json`;
  - báo cáo này.
- Ngoài repo: `~/parrotgo-backups/pr07b-commit-prep/` (8 patch, `SHA256SUMS`, manifest).

Không sửa `src/`, `tests/`, `eval/`, `.env`, `.gitignore`.

## Quyết định kỹ thuật và lý do

- 8 commit thay vì 7: tách báo cáo phát hành khỏi commit code.
- Nhóm địa chỉ giữ 1 commit vì các file đan xen trong cùng hàm.
- Hunk trộn PR-02/PR-03 trong `dashboard_store.py` và các dòng PR-06B trong `conftest.py` được tách theo dòng.
- Bản commit làm sạch đường dẫn home, scratchpad và tên máy; working tree giữ bản gốc (stage bằng `git apply --cached`).
- Loại JUnit XML, `.log` sinh tự động và file nhãn AI-assisted. Nhãn AI-assisted cần chủ dự án quyết định, vì 8 test phụ thuộc vào nó.

## Kiểm thử

- Toàn suite trên cây cộng dồn: 584, 584, 590, 604, 620, 637 passed cho commit 1–6. Commit 6 có 1 lần chập chờn ở `test_dashboard_api`; chạy lại 2/2 lần pass.
- Cây commit 7/8 chính xác: 855/855 nếu có CSV; 847 + 8 fail nếu không có CSV. Node 5/5.
- Diễn tập `git apply --cached` 8 patch trong clone riêng: OK; cây cuối trùng cây dự kiến; mode 100755 giữ nguyên.
- Index và ref repo dự án không đổi.
- Không có secret, tên người dùng hệ điều hành hay tên máy trong patch.
- Repo gốc kiểm lại sau sự cố đĩa đầy: patch trùng SHA, untracked trùng backup, `git fsck` sạch.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không có. Chỉ thêm báo cáo và bộ patch ngoài repo.

## Hạn chế còn lại và cách hoàn tác

- Commit chưa được tạo.
- Phương án cho CSV AI-assisted, bằng chứng JSON và luật `*.sqlite3` chờ chủ dự án quyết định.
- 2 test chập chờn.
- Ổ đĩa đã đầy một lần trong lúc dựng thử (đã giải phóng phần scratchpad của tôi). `.tmp/` của repo chiếm 2,1 GB, chưa dọn.

Hoàn tác: xóa `reports/pilot-v4/pr-07b/`, báo cáo này và `~/parrotgo-backups/pr07b-commit-prep/`.
