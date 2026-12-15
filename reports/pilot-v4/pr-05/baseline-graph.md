Commit `a01377955961` (có thay đổi chưa commit); mode {'map_mode': 'mock', 'llm_mode': 'mock', 'rag': 'disabled'}; stage `graph`; dataset sha256 `59b54efa4b84` (18 ca synthetic, 0 dòng không hợp lệ).

| Chỉ số | Tổng | Development | Holdout (chỉ báo cáo) |
|---|---|---|---|
| Số ca / có ground truth / thiếu | 18 / 18 / 0 | 15 / 15 | 3 / 3 |
| Recall@1 nguồn (catalog/Vietmap) | 66.67% (8/12) | 55.56% (5/9) | 100.00% (3/3) |
| Recall@5 nguồn | 66.67% (8/12) | 55.56% (5/9) | 100.00% (3/3) |
| Top-1 ranking | 66.67% (8/12) | 55.56% (5/9) | 100.00% (3/3) |
| Top-5 ranking (đã trình bày) | 66.67% (8/12) | 55.56% (5/9) | 100.00% (3/3) |
| Sai loại POI | n/a (0 ca đánh giá được); không đánh giá được 18 | n/a (0 ca đánh giá được); không đánh giá được 15 | n/a (0 ca đánh giá được); không đánh giá được 3 |
| Sai số nhà | n/a (0 ca đánh giá được); không đánh giá được 18 | n/a (0 ca đánh giá được); không đánh giá được 15 | n/a (0 ca đánh giá được); không đánh giá được 3 |
| Sai cổng/lối vào | n/a (0 ca đánh giá được); không đánh giá được 18 | n/a (0 ca đánh giá được); không đánh giá được 15 | n/a (0 ca đánh giá được); không đánh giá được 3 |
| False Confident Match Rate | 16.67% (1/6) | 25.00% (1/4) | 0.00% (0/2) |
| Hỏi lại không cần thiết | 0.00% (0/8) | 0.00% (0/5) | 0.00% (0/3) |
| Hỏi xác nhận 1 ứng viên đúng (thêm lượt) | 25.00% (3/12) | 22.22% (2/9) | 33.33% (1/3) |
| Đọc lại mất tên địa điểm | 60.00% (3/5); không đánh giá được 13 | 50.00% (2/4); không đánh giá được 11 | 100.00% (1/1); không đánh giá được 2 |
| E2E (mô phỏng khách chọn đúng) | 55.56% (10/18) | 46.67% (7/15) | 100.00% (3/3) |
| Lỗi trích xuất truy vấn (graph) | 1 | 1 | 0 |
| Truy vấn provider làm mất số nhà | 3 | 3 | 0 |

Phân loại kết quả: `confirmation_requested` 3, `correct_clarification` 2, `correct_rejection` 2, `correct_resolution` 5, `false_confident_match` 1, `query_extraction_miss` 1, `retrieval_miss` 4

No calibrated probability exists; 'confident' = extracted without asking.
