# PR-08B.1 — Gói quyết định xung đột ngữ nghĩa

## Yêu cầu và mục tiêu
Phân tích 6 conflict khi merge feature `c83a540` + PR-07E `a789023` với main `37dc65a` (base `a013779`), đưa phương án và câu hỏi cho chủ dự án. Không giải conflict.

## Hành vi trước và sau
Không đổi hành vi. Chỉ thêm tài liệu phân tích.

## File/module đã thay đổi
- `reports/pilot-v4/pr-08b/semantic-decision-matrix.md` (mới)
- `docs/changes/2026-10-16-1507-pr08b1-semantic-conflict-decision.md` (mới)

## Quyết định kỹ thuật và lý do
- `.gitattributes`, `persistence.py`, `sqlite_manager.py`, helper `driver_address.py`: tự giải được, giữ cả hai phía.
- `vietmap_v4.py`: lọc của main trước, `decide` của feature sau.
- Readback trong `driver_address`, `map_resolver.py`, đếm handoff trong reducer, test 6b: chờ chủ dự án, vì main phục vụ toàn quốc còn feature giả định miền Bắc.

## Kiểm thử
Không chạy test, vì không có thay đổi code. Bằng chứng lấy bằng lệnh git chỉ đọc trong sandbox (`git show`, `git diff`, `git grep`).

## Ảnh hưởng tương thích, dữ liệu và cấu hình
Không có. Sandbox, source, `.env`, DB và stash đều giữ nguyên.

## Hạn chế còn lại và cách hoàn tác
Chưa đo số request worst-case so với `map_budget`, và chưa chạy suite sau merge thử. Hoàn tác: xóa 2 file mới.

## Quyết định bàn giao
STOP, chờ chủ dự án trả lời Q1–Q6.
