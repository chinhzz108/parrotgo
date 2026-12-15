# PR-06G: Precheck run live đã duyệt (STOP) và vá rò key

Thời điểm: 16/10/2026 09:24 (UTC+7). Tên file: `2026-10-16-0924-pr06g-live-precheck-stop.md`.

## Yêu cầu và mục tiêu

Người dùng phê duyệt một run Vietmap exploratory: 6 ca dev, trần 14, có điều kiện tiên quyết. Kiểm tra 5 điều kiện; điều kiện nào chưa đạt thì dừng, không gọi live.

## Hành vi trước và sau

**Trước:**
- Wrapper truyền key bằng here-string. Với bash 3.2 của macOS, here-string được ghi ra file tạm.
- `_git()` truyền key sang tiến trình con `git`.
- `--check-only` không kiểm cờ xác minh, environment, mode, split, stage.

**Sau:**
- Key đi qua pipe bằng builtin `printf`.
- `git` chạy với env đã loại key.
- `--check-only` kiểm đủ các ràng buộc.
- Run live **không** được chạy: approval chưa ký, sai cờ và environment; quota chưa được xác nhận.

## File/module đã thay đổi

- `scripts/run_exploratory_live.sh`: cách truyền key; kiểm approval đầy đủ hơn.
- `eval/address/evaluate.py`: `_git()` loại `VIETMAP_API_KEY` khỏi env của tiến trình con.
- `tests/test_live_safety_gate.py`:
  - thêm 3 test;
  - fixture approval hợp lệ được bổ sung các trường mà wrapper giờ bắt buộc (assertion giữ nguyên).
- `reports/pilot-v4/pr-06g/live-run-precheck.md`, `pytest-run-precheck.log/.xml`.

## Quyết định kỹ thuật và lý do

- Dừng thay vì sửa approval: approval là chữ ký của người dùng.
- Kiểm thêm ở wrapper để báo lỗi sớm và rõ. Evaluator vẫn là chốt chặn cuối.

## Kiểm thử

- Targeted: **101 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/run-gate-full2`: **761 passed, 0 failed, 0 skipped** (nền 758).
- `--check-only` trên approval của người dùng báo đủ 4 lỗi.
- 0 HTTP request; không tạo ledger.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Không đổi `src/`, `.env`, dataset hay approval của người dùng.
- Approval thiếu trường ràng buộc giờ bị wrapper từ chối sớm.

## Hạn chế còn lại và cách hoàn tác

- Đường live thật vẫn chưa được chạy.
- Quota/chi phí phụ thuộc xác nhận của người dùng.

Hoàn tác:
1. Khôi phục dòng here-string và bỏ khối kiểm thêm trong wrapper.
2. Bỏ tham số `env=` trong `_git()`.
3. Gỡ 3 test mới cùng các trường bổ sung trong fixture.

Không khuyến nghị hoàn tác phần chống rò key.
