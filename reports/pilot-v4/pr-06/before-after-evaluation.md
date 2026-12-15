# PR-06 — Đánh giá trước/sau

**Phạm vi:** dữ liệu **synthetic** của PR-05 (kỳ vọng từ fixture mock), map/NLU mock. Không phải chất lượng địa chỉ thật; **không có tuyên bố về tỷ lệ chính xác thực tế** (0 ca nhãn người duyệt).

"Trước" = cùng code với `ADDRESS_VERIFICATION_ENABLED=false` (hành vi trước PR-06). "Sau" = cờ bật. Development dùng trong quá trình làm; holdout chỉ chạy ở gate cuối, không tinh chỉnh ngưỡng (ngưỡng giữ giá trị khởi tạo 0,5 / 0,15 / 3). Dữ liệu thô: `eval-runs/`, tóm tắt `eval-summary.txt`.

## Development (15 ca), stage resolver

| Chỉ số | Trước | Sau |
|---|---|---|
| Giữ chi tiết truy vấn (ca mất số nhà) | 3 | **0** |
| Recall@1 nguồn | 5/9 | **8/9** |
| Top-1 trên tập có nhãn synthetic | 5/9 | **8/9** |
| False confident match | 1/4 | **0/6** |
| Sai loại POI | n/a (fixture không có category) | n/a |
| Sai số nhà (trên ca resolve) | n/a (0 ca resolve) | 0/3 |
| Hỏi lại không cần thiết | 0/5 | 0/8 |
| Xác nhận 1 ứng viên (thêm lượt) | 2/9 | 2/9 |
| Đọc lại mất tên POI | 2/4 | **0/6** |
| E2E mô phỏng | 7/15 | **10/15** |

Stage graph (NLU mock) cho cùng kết quả, cộng 1 lỗi trích xuất có sẵn ("Tôi muốn đi Vincom" không điền điểm đến) ở cả hai phía.

Còn lại: `syn-gate-001` ("sảnh A nhà ga T2 sân bay Nội Bài") vẫn `retrieval_miss`, vì fixture mock không có truy vấn nhà ga T2; không suy ra kết quả live.

## Holdout (3 ca), gate cuối

| Chỉ số | Trước | Sau |
|---|---|---|
| Recall@1 / Top-1 | 3/3 | 3/3 |
| False confident match | 0/2 | 0/2 |
| Hỏi lại không cần thiết | 0/3 | 0/3 |
| Đọc lại mất tên POI | 1/1 | **0/1** |
| E2E mô phỏng | 3/3 | 3/3 |

## Hỏi lại và an toàn booking

- Không tăng hỏi lại không cần thiết trên tập synthetic (0 trước và sau). Cơ chế mới **có thể tăng câu hỏi** ở dữ liệu thật: trùng tên trong margin, hoặc ứng viên duy nhất không khớp tên → `not_found`. Đổi lại giảm xác nhận sai. Tần suất thật chưa đo được.
- Booking safety (test graph): đổi điểm đón giữa cuộc gọi buộc xác nhận lại, không booking; địa chỉ không xác minh sau 3 vòng → đề nghị hỗ trợ → `operator_required`, không booking. Mọi địa chỉ `SUCCESS` vẫn được đọc lại để khách xác nhận như trước.

## 75 ca chưa gán nhãn (chỉ kiểm tra cấu trúc)

Chạy hết 75 ca, 0 dòng không hợp lệ, 0 exception. Trạng thái bot: trước 1 extracted / 74 cần làm rõ; sau 4 / 71. Do thiếu nhãn và mock chỉ có 18 khóa, **không** dùng để tính accuracy.
