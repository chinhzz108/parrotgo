# PR-06F: Review AI-Assisted Labels & Exploratory Evaluation Readiness

Thời điểm: 16/10/2026 03:15 (UTC+7). Tên file: `2026-10-16-0315-pr06f-ai-assisted-label-review.md`.

## Yêu cầu và mục tiêu

Review nhãn AI-assisted và đánh giá mức sẵn sàng cho exploratory evaluation, không nâng nhãn thành ground truth chính thức và không gọi Vietmap live.

## Hành vi trước và sau

Đọc và kiểm tra `eval/address/labeling-batch-01.filled.csv` cùng `eval/address/ground_truth.py`. Không sửa file nhãn, không đổi reviewer, không nâng `label_status`, không gọi Vietmap live.

Bộ review exploratory riêng phân loại 30 ca: **16 READY_EXPLORATORY, 10 NEEDS_EVIDENCE, 4 AMBIGUOUS, 0 INVALID**. Validator chính thức trả **0 valid ground truth, 0 verified, 0 holdout, live_ready=false**.

## File/module đã thay đổi

Thêm `eval/address/exploratory.py`, chỉ đọc CSV và xuất status exploratory/JSONL. File nhãn và `eval/address/ground_truth.py` không sửa.

## Quyết định kỹ thuật và lý do

Module không tạo trusted cases, không thay đổi gate `ground_truth.py`, không biến AI reviewer thành người thật và không cho phép official accuracy/live.

READY chỉ có nghĩa đủ metadata để xem xét chạy thăm dò; không chứng minh đáp án. Cổng/sảnh/tầng tiếp tục cần evidence riêng; điểm POI không đồng nghĩa điểm đón.

## Preflight

20 ca exploratory tiềm năng (16 ready + 4 ambiguous) ước lượng 40 HTTP requests expected, 60 conservative nếu fallback. 10 ca thiếu evidence chưa đưa vào sample. Chưa có holdout nên không tune.

## Kiểm thử

- Validator: 30 rows, 0 valid ground truth, 0 verified, 0 holdout, `live_ready=false`.
- Targeted exploratory/ground-truth tests: **69 passed**. Full offline pytest: **729 passed, 0 failed, 0 skipped**; không có live network trong PR này.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi gate `ground_truth.py`, file nhãn hoặc cấu hình; không có live network.

## Hạn chế còn lại và cách hoàn tác

Không claim real-world accuracy; chưa có approval mới. Hoàn tác bằng cách xóa `eval/address/exploratory.py`, `tests/test_exploratory_eval.py` và báo cáo PR-06F liên quan.

## Việc cần người dùng làm

Bổ sung independent evidence/ref, xác định split development/holdout, đánh dấu `UNVERIFIED` cho cổng không có bằng chứng, chọn exploratory sample và phê duyệt request budget riêng nếu muốn chạy live sau này.

## Quyết định

**STOP / NO-GO.** Giữ nguyên official verified gate và không gọi Vietmap live.
