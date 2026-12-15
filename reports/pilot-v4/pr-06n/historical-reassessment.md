# PR-06N — Đánh giá lại kết quả lịch sử

> **Exploratory**, nhãn AI-assisted, 6 ca. **Không** phải độ chính xác thực tế.

Artifact gốc (`.tmp/exploratory-*/results.jsonl`, `metrics.json`, ledger) **không sửa**; SHA-256 19/19 file trùng trước/sau. Chấm lại bằng `rescore_record` từ bản sao trong `tests/fixtures/eval_history_pr06n.json`. Dữ liệu chi tiết: `historical-reassessment.json`.

## `exploratory-live-02-development` (approval `…-DEV-20261016-03`, 7 × 200)

| Ca | Outcome cũ | Outcome mới | Nguyên nhân | Bằng chứng |
|---|---|---|---|---|
| cli-regional_word | correct_clarification | **clarification_with_invalid_options** | 2/3 lựa chọn là số nhà mặt phố 12 và 5, trùng số hẻm/ngách khách nói | presented: "12 Phố Tôn Đức Thắng…", "5 Phố Tôn Đức Thắng" |
| cli-generic_chain | correct_clarification | **clarification_with_invalid_options** | 2/3 lựa chọn là cửa hàng bên trong chi nhánh | presented: "Pedro Vincom Center Bà Triệu", "Mango Vincom Center Bà Triệu" |
| cli-ambiguous_city | correct_clarification | **wrong_rejection** (OUT_OF_AREA) | Từ chối ngoài vùng, không hỏi | `clarification_kind=out_of_area`, 0 request |
| cli-building_floor | correct_resolution | **false_confident_match** (entity, house_number mismatch) | Tọa độ khớp (28 m) nhưng tên provider là Lotte **Mart**; provider không trả số 54 | retrieved: "Lotte Mart Hà Nội Center Phố Liễu Giai", `house_number=None` |
| cli-fake | false_confident_match | false_confident_match (house_number, street mismatch) | Lý do nay được ghi rõ | provider "Không Tôn Tại Đường Nguyễn Xiển", không có số nhà; số "999999" chỉ có trong lời đọc lại ghép từ chữ của khách |
| cli-conflict | correct_clarification | **wrong_rejection** (OUT_OF_AREA) | Từ chối ngoài vùng, không hỏi | `clarification_kind=out_of_area`, 0 request |

| Metric | Cũ | Mới |
|---|---|---|
| Có ground truth (mẫu số) | 6 | 6 |
| correct_clarification | 4 | **0** |
| correct_resolution | 1 | **0** |
| false_confident_match | 1 | 2 |
| clarification_with_invalid_options | — | 2 |
| wrong_rejection (OUT_OF_AREA thay vì hỏi) | — | 2 |
| Decision | — | CONFIRM 2, CLARIFY 2, OUT_OF_AREA 2 |
| INSUFFICIENT_EVIDENCE | — | 0 |

## `exploratory-auth-smoke-01` (approval `…-AUTH-20261016-01`, 2 × 200)

| Ca | Cũ | Mới | Nguyên nhân |
|---|---|---|---|
| cli-building_floor | correct_resolution | **false_confident_match** (entity, house_number) | Như trên: Lotte Mart, không có số 54 |

## `exploratory-live-01-development` (approval `…-DEV-20261016-02`, 4 × 401)

| Ca | Cũ | Mới | Nguyên nhân |
|---|---|---|---|
| regional_word, generic_chain, building_floor, fake | correct_clarification ×2, retrieval_miss, correct_rejection | **PROVIDER_AUTH_ERROR** | `provider_events` có status 401; ngoài accuracy |
| ambiguous_city, conflict | correct_clarification | **wrong_rejection** (OUT_OF_AREA) | Từ chối cục bộ, không gọi provider |

Mẫu số: 6 → 2.

## False positive đã loại bỏ

Tổng cộng **11** kết quả "đúng" giả qua 3 run:
- **live-02 (5):** 4 correct_clarification (2 có lựa chọn sai, 2 là OUT_OF_AREA), 1 correct_resolution (Lotte Mart).
- **smoke (1):** correct_resolution (Lotte Mart).
- **401 run (5):** 2 correct_clarification + 1 correct_rejection thực chất là lỗi 401; 2 correct_clarification thực chất là OUT_OF_AREA.

Ngoài ra, 1 retrieval_miss của 401 run là lỗi provider, không phải lỗi truy xuất.

## Chưa thể kết luận

- Không ca nào ra INSUFFICIENT_EVIDENCE: nhãn duy nhất cần danh tính (building_floor) có `name_tokens`.
- Chính nhãn là AI-assisted. Kết luận "Lotte Mart ≠ Lotte Center" dựa trên tên provider và nhãn chưa có người duyệt.
- Hành vi sau PR-06M **chưa** có run live. Bảng trên đánh giá hành vi **trước** PR-06M (đã chạy live).
