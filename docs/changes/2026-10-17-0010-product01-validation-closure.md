# PRODUCT-01 Validation Closure

## Yêu cầu và mục tiêu

Đóng kiểm thử offline cho candidate PRODUCT-01 trong worktree cô lập, không commit, push, deploy hoặc gọi provider.

## Hành vi trước và sau

Không thay đổi production logic trong đợt closure này. Candidate giữ guest contact capture trước booking, location evidence, tower/entrance detail, bilingual text dialogue, voice fencing, idempotency và session cost guard.

## File/module đã thay đổi

Chỉ bổ sung báo cáo này. 34 file PRODUCT-01 đang stage được giữ nguyên; không reset hoặc discard.

## Quyết định kỹ thuật và lý do

Python 3.12 dùng dependency environment cục bộ đã tồn tại tại worktree int01 qua symlink local `.venv`; không copy secrets và không tải dependency. Python 3.11 dùng image Docker cache `be01-py311-git:tmp`; image có Python 3.11.17 và `pip check` đạt nhưng thiếu pytest nên không thể xác nhận full suite.

## Kiểm thử

- Test collection reconciliation: INT-02 snapshot collected `1499` tests; PRODUCT-01 collects `1237` tests. PRODUCT-01 has no deselection/skip configuration explaining the difference; the reduction is from source/test files present in INT-02 but absent from main/product01, not a hidden pass. Critical LOC-01, booking, voice, AUTH boundary and cost-guard tests are present and executed.
- Python 3.12 full suite: `1237 passed`.
- Failure inventory trước khi dùng environment đúng: 15 failed và 22 errors; nguyên nhân chính là thiếu dependency/RAG (`chromadb`), wrapper trỏ tới `.venv/bin/python`, cùng OpenAPI/legacy runtime mismatch khi chạy ngoài environment đúng. Các lỗi này không còn tái hiện trong Python 3.12 environment đầy đủ.
- Python 3.11 Docker: BLOCKED, `python --version` là `3.11.17`, `pip check` đạt, nhưng `pytest` không tồn tại trong image; không tải package.
- LOC-01 + INT-02 targeted: `69 passed`.
- Booking/voice/cancellation/idempotency/handoff targeted: `150 passed`.
- Node CJS: `9 passed`.
- Secret scan: `0 finding(s)`.
- Change-report validation: đạt.
- `git diff --check`: đạt.
- Không gọi provider live và không dùng credential production.
- Frozen smoke robustness: `88 PASS, 10 BLOCKED, 2 FAIL`; comparison against `baseline.smoke.v1.json`: `0 regressions`, `0 safety_failures`, `10 missing` (the known cancel-pending cases), and 2 improvements. Evidence is synthetic text, not audio.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Full Python 3.12 xác nhận các test RAG, OpenAPI, safety, latency và provider-wrapper contract trong môi trường có dependency. Python 3.11 vẫn chưa có bằng chứng full-suite. Symlink `.venv` là local ignored setup, không thuộc candidate tree.

## Hạn chế còn lại và cách hoàn tác

Thiếu pytest trong image Python 3.11 là blocker duy nhất cho cross-version closure. Không đủ cơ sở tuyên bố release đa phiên bản hoặc staging/live readiness. Xóa symlink `.venv` là đủ hoàn tác setup local; candidate code và 34 staged paths không bị thay đổi.
