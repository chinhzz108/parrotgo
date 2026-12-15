# PR-05 — Baseline đánh giá địa chỉ

**Trạng thái: BLOCKED cho kết luận chất lượng thật.** Repo không có ca địa chỉ nào có ground truth do người duyệt. Số liệu dưới đây chạy trên 18 ca **synthetic**, với kỳ vọng lấy từ fixture mock. Chúng xác nhận framework và tái hiện các lỗi cơ chế, **không** đo chất lượng địa chỉ production.

## Cấu hình chạy

| Mục | Giá trị |
|---|---|
| Commit | `a01377955961` + thay đổi chưa commit (PR-01..05, file người dùng) |
| Mode | `MAP_MODE=mock`, `LLM_MODE=mock`, RAG tắt, `.env` bỏ qua, DB/catalog copy trong `.tmp/eval/` |
| Dataset | `eval/address/cases.example.jsonl` (schema v1, sha256 `59b54efa4b84…`): 18 ca synthetic, 15 development / 3 holdout; `cases.cli-audit-unlabeled.jsonl`: 75 ca chưa nhãn |
| Có ground truth tin cậy (human) | **0** |
| Có kỳ vọng synthetic | 18 |
| Thiếu ground truth | 75 (đầu vào audit 11/10) |
| Lệnh | `python -m eval.address.evaluate --cases … --out .tmp/eval/pr05-{resolver,graph} --stage {resolver,graph}` |

Bảng đầy đủ: `baseline-resolver.md`, `baseline-graph.md`; dữ liệu thô: `metrics-*.json`, `results-*.jsonl`; phân loại: `address-error-taxonomy.csv`.

## Metric tính được (synthetic, stage resolver, tổng 18 ca)

| Metric | Giá trị | Ghi chú |
|---|---|---|
| Recall@1 / @5 nguồn | 66,67% (8/12) / 66,67% (8/12) | 4 miss: 3 do mất số nhà/ngách, 1 cổng sân bay không có trong fixture |
| Top-1 / Top-5 ranking | 66,67% (8/12) / 66,67% | Fixture mock trả 1 kết quả, nên top-5 không khác top-1 |
| False Confident Match Rate | 16,67% (1/6) | "Đại học Thương Mại" tự chọn cơ sở 1 |
| Unnecessary Clarification Rate | 0% (0/8) | |
| Xác nhận 1 ứng viên đúng (thêm lượt) | 25% (3/12) | `confirm_place` với địa danh catalog chưa verified |
| Đọc lại mất tên địa điểm | 60% (3/5); 13 không đánh giá được | Bệnh viện 108, Ga Hà Nội, Bảo tàng Hà Nội |
| E2E verified (mô phỏng) | 55,56% (10/18) | Khách được giả định chọn đúng khi có lựa chọn đúng |
| Truy vấn mất số nhà | 3 ca | Bằng chứng trực tiếp: truy vấn gửi provider là `Cầu Giấy, Hà Nội`, `Lê Văn Lương`, `ngõ 51 Ngọa Long` |
| Lỗi trích xuất truy vấn (graph, NLU mock) | 1 ca | "Tôi muốn đi Vincom" không điền điểm đến |

Holdout (3 ca) chỉ báo cáo; không dùng tinh chỉnh.

## Metric chưa tính được và lý do

| Metric | Lý do | Cần gì |
|---|---|---|
| Mọi metric trên dữ liệu thật | 0 ca có nhãn người duyệt | Gán nhãn ≥ 200 ca thật/kiểm thử (mục "Việc cần làm") |
| Sai loại POI | Fixture/resolver không trả `category`; 18/18 không đánh giá được | Nhãn category + chạy live (V4 có trường category) |
| Sai số nhà | Ca số nhà đều không resolve (mất số trước khi tra); 18/18 không đánh giá được | Sửa/đo lại sau PR-06; nhãn số nhà |
| Sai cổng/lối vào | Resolver không trả `gate_id` cho kết quả provider; ca cổng không resolve | Nhãn cổng + dữ liệu entry_points |
| Lỗi STT | Không có audio có nhãn | Thu audio có consent |
| Recall/ranking Vietmap live | Không gọi API trả phí | Phê duyệt chạy `--live` có trần chi phí |

## Ba nguyên nhân lỗi lớn nhất (giả thuyết có bằng chứng cơ chế; xếp hạng tần suất cần dữ liệu thật)

1. **Chuẩn hóa truy vấn làm mất số nhà/ngách** (`simplify_search_address`): đo trực tiếp 3/3 ca synthetic, khớp A01 (audit live 11/10).
2. **Chọn ứng viên đầu không kiểm tra danh tính**: V4 `candidates[0]` + nhánh legacy tự chọn khi AMBIGUOUS; khớp A03–A08 (audit live) và ca "Đại học Thương Mại".
3. **Đọc lại mất tên địa điểm** (`result_to_driver_address`): 3/5 ca đánh giá được; khách xác nhận một địa chỉ đường phố thay vì địa điểm họ nói.

Tần suất thật của từng nguyên nhân: **BLOCKED** cho tới khi có dữ liệu gán nhãn.

## Đề xuất ưu tiên PR-06

1. Giữ số nhà/ngách trong truy vấn provider (giữ bản rút gọn như phương án dự phòng) và đo lại bằng `query_dropped_house_number` + recall.
2. Bỏ tự chọn ứng viên đầu khi `AMBIGUOUS` (hỏi chọn), thêm kiểm tra liên quan tên truy vấn↔ứng viên trước khi trả `SUCCESS`; theo dõi FCMR/UCR để không tăng hỏi lại.
3. Giữ tên địa điểm (`requested_name`/`name`) trong địa chỉ đọc lại cho POI.

Mỗi thay đổi đánh giá trên development; holdout và dữ liệu thật dùng để xác nhận cuối.
