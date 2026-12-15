# Khôi phục eval/address/exploratory.py

Thời điểm: 16/10/2026 09:00 (UTC+7). Tên file: `2026-10-16-0900-khoi-phuc-exploratory-py.md`.

## Yêu cầu và mục tiêu

Khôi phục có kiểm soát file `eval/address/exploratory.py`. File này có sẵn từ trước, nhưng tôi đã ghi đè nó trong PR-06F. Yêu cầu:
- giữ module PR-06F dưới tên `exploratory_review.py`;
- không dùng git reset/checkout;
- không sửa CSV 30 ca;
- không xóa hay đổi assertion của test.

## Hành vi trước và sau

**Trước:** `exploratory.py` chứa module PR-06F, nên `test_ai_assisted_review_never_promotes_verified_status` fail với ImportError `review_csv`. Toàn suite: 737 passed, 1 failed.

**Sau:**
- `exploratory.py` được khôi phục từ checkpoint đã xác minh (`review_row`, `review_csv`, CLI `--csv --out`).
- Module PR-06F nằm ở `exploratory_review.py` (CLI `review ...`).
- Hai module import độc lập, không xung đột. Toàn suite: 738 passed.

## File/module đã thay đổi

- `eval/address/exploratory.py`: nội dung được khôi phục, SHA-256 `2bc10b36…706e`.
- `eval/address/exploratory_review.py` (mới): module PR-06F, chỉ đổi dòng lệnh trong docstring.
- `tests/test_exploratory_eval.py`: chỉ đổi dòng import sang `exploratory_review`.
- `reports/pilot-v4/pr-06f/exploratory-readiness.md`: chỉ đổi dòng lệnh sang `exploratory_review`.
- `reports/pilot-v4/pr-06f-recovery/`: pytest log/xml.

Không đổi các file khác. Báo cáo lịch sử PR-06F được giữ nguyên.

## Quyết định kỹ thuật và lý do

Đã tìm nguồn theo thứ tự ưu tiên:
1. Backup có sẵn: không có.
2. Git history: file chưa từng được track.
3. Local History của VS Code: không có. Snapshot APFS: chỉ có snapshot cập nhật OS.
4. Checkpoint Codex `refs/codex/turn-diffs/checkpoints/71b87f03…/690794ab…` (16/10 03:57:47): có file, blob `9d1c90ba…`.

Kết quả xác minh:
- Blob dài 3293 byte, **đúng bằng** kích thước nguồn ghi trong header pyc gốc.
- Bytecode biên dịch và số dòng **trùng khớp hoàn toàn** với pyc gốc (489 lệnh).
- Bản tôi dựng từ bytecode thì lệch: thiếu một dòng trống và khác thứ tự set. Vì vậy dùng blob checkpoint, không dùng bản dựng.

Kết luận: đây là nguồn có độ tin cậy cao nhất hiện có. Pyc không lưu comment hay định dạng ngoài thông tin dòng, nên đối chiếu không chứng minh được từng ký tự. Nhưng kích thước byte trùng khớp nên khả năng sai lệch rất thấp.

## Kiểm thử

| | Trước | Sau |
|---|---|---|
| Targeted (`test_address_eval`, `test_ground_truth`, `test_exploratory_eval`) | 77 passed, 1 failed | **78 passed** |
| Toàn suite (`LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`, `--basetemp=.tmp/recovery-full`) | 737 passed, 1 failed | **738 passed, 0 failed, 0 skipped** |

- Smoke import: cả hai module import được.
- Smoke CLI: cả hai CLI chạy được trên CSV.
- `git diff --check` đạt.
- SHA của CSV 30 ca không đổi (`12f6964e…a861`).
- Không gọi mạng; không đụng `.env`.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Lệnh exploratory của PR-06F đổi thành `python -m eval.address.exploratory_review review ...`.
- `eval.address.exploratory` trở lại giao diện gốc.
- Không đổi `src/`, dữ liệu hay cấu hình.

## Hạn chế còn lại và cách hoàn tác

- **Hai bộ phân loại khác nhau:**
  - module gốc: 16 READY / 10 NEEDS_EVIDENCE / 4 AMBIGUOUS;
  - module PR-06F: 8 / 15 / 6 / 1.

  Lý do: module gốc coi `repo_audit` là bằng chứng hợp lệ và không đòi tọa độ. Cần người dùng chọn tiêu chí dùng cho exploratory.
- Ref checkpoint Codex có thể bị dọn trong tương lai. Bản sao đã lưu ở backup bên dưới.

Backup ngoài repo `~/parrotgo-recovery-backup/20261016-085814/`:

| File | SHA-256 |
|---|---|
| `exploratory.py.pr06f-current` | `789f63d7…9c37` |
| `exploratory.py.codex-checkpoint` | `2bc10b36…706e` |
| `exploratory.original.reconstructed.py` | `e3cd2f89…e78c` |
| `exploratory-original.cpython-312.pyc` | `dce33e29…9b0` |

Hoàn tác riêng thao tác khôi phục:
1. Chép `exploratory.py.pr06f-current` trở lại `eval/address/exploratory.py`.
2. Xóa `eval/address/exploratory_review.py`.
3. Đổi dòng import trong `tests/test_exploratory_eval.py` về `exploratory`.
4. Đổi dòng lệnh trong `exploratory-readiness.md` về như cũ.
