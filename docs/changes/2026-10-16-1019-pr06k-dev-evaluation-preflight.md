# PR-06K: Preflight đánh giá exploratory 6 ca development

Thời điểm: 16/10/2026 10:19 (UTC+7). Tên file: `2026-10-16-1019-pr06k-dev-evaluation-preflight.md`.

## Yêu cầu và mục tiêu

Sau smoke test xác thực thành công, chuẩn bị run Vietmap exploratory cho 6 ca development PR-06G. Không gọi live, không sửa `.env`, không ký approval, không commit.

## Hành vi trước và sau

**Trước:** run `exploratory-live-01-development` đã dùng (401). Chưa có run ID và approval request cho lần đánh giá tiếp theo.

**Sau:**
- Có run ID mới `exploratory-live-02-development` với approval request chưa ký (trần 14).
- Preflight và `--check-only` đã chạy offline.
- Test PR-06H giả định thư mục smoke rỗng đã được sửa thành so sánh trước/sau.

## File/module đã thay đổi

- `tests/test_vietmap_auth.py`: một test so SHA `metrics.json` trước/sau thay vì đòi file không tồn tại.
- `reports/pilot-v4/pr-06k/dev-evaluation-preflight.md`, `pytest-dev-preflight.log/.xml`.
- Artifact preflight mới (git-ignored): `.tmp/exploratory-live-02-development/`.

Không đổi wrapper, evaluator, dataset, `.env` hay `src/`.

## Quyết định kỹ thuật và lý do

- Không tận dụng response của smoke, vì fingerprint khác và ghép tay là đổi quy tắc tính.
- Trần 14 = conservative gồm fallback. Không dùng lại approval cũ.

## Kiểm thử

- Targeted: **156 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06k-full3`: **816 passed, 0 failed, 0 skipped**. Lần chạy trước có 1 failure của test voice chập chờn đã biết.
- Kiểm offline:
  - dry-run: 6 ca, expected 12, conservative 14;
  - `--check-only`: chưa ký → STOP; fixture đã ký → OK;
  - `--verify-key-only`: hợp lệ.
- Ledger 2 mục; artifact smoke không đổi; `git diff --check` đạt.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi hành vi ứng dụng hay công cụ; chỉ sửa một test và thêm báo cáo.

## Hạn chế còn lại và cách hoàn tác

- Chưa chạy live.
- Metric chỉ chấm theo tọa độ nên không phát hiện lỗi POI/cửa hàng bên trong (ca Lotte Mart).
- Test voice chập chờn vẫn tồn tại.

Hoàn tác: khôi phục assertion cũ trong `tests/test_vietmap_auth.py` (không khuyến nghị, vì sẽ fail sau smoke run) và xóa `reports/pilot-v4/pr-06k/dev-evaluation-preflight.md` cùng log.
