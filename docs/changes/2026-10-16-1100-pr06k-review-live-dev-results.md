# PR-06K: Review kết quả Vietmap live 6 ca development

Thời điểm: 16/10/2026 11:00 (UTC+7). Tên file: `2026-10-16-1100-pr06k-review-live-dev-results.md`.

## Yêu cầu và mục tiêu

Phân tích artifact thực tế của run `exploratory-live-02-development` mà không gọi API. Báo cáo từng ca, tách coordinate match khỏi entity match, đánh dấu ca Lotte, đề xuất tối đa 3 cải tiến có bằng chứng. Không đổi thuật toán.

## Hành vi trước và sau

**Trước:** run đã chạy, nhưng mới chỉ có metrics tự động. Metrics này đánh giá cao hơn thực tế: tính `out_of_area` là hỏi lại, không kiểm entity.

**Sau:** có báo cáo review từng ca (`reports/pilot-v4/pr-06k/dev-live-results-review.md`). Không đổi code hay dữ liệu.

## File/module đã thay đổi

- `reports/pilot-v4/pr-06k/dev-live-results-review.md` (mới).

Artifact `.tmp/exploratory-live-02-development/` và ledger chỉ được đọc.

## Quyết định kỹ thuật và lý do

- Chỉ ghi nhận lỗi có bằng chứng trong artifact (query, candidate, selected, outcome) và kết quả chạy lại `assess` offline cho cli-fake.
- Đề xuất cải tiến nhưng chưa thực hiện, vì cần phê duyệt.

## Kiểm thử

- Không có thay đổi code nên không chạy lại pytest. Kết quả gần nhất: 816 passed (PR-06K preflight).
- Đối chiếu:
  - 7 request khớp tổng request theo từng ca;
  - SHA dataset, approval, run_id khớp;
  - `assess` chạy offline trên candidate của cli-fake xác nhận cơ chế khớp tên.
- Không gọi mạng.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không có.

## Hạn chế còn lại và cách hoàn tác

- 6 ca synthetic/AI-assisted; không kết luận được tỷ lệ chính xác thực tế.
- Phần nói có đường Nguyễn Huệ trong vùng phục vụ dựa trên nhãn AI, chưa kiểm chứng.

Hoàn tác: xóa file báo cáo.
