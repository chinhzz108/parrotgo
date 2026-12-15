# PR-06N — Thiết kế metric

Chỉ sửa evaluator (`eval/address/evaluate.py`); không đổi resolver, booking, provider. Mỗi record có thêm `decision`, `resolution`, `invalid_options`. `outcome` giữ tên cũ, nhưng điều kiện chặt hơn.

## Decision outcome (`record["decision"]`)

| Giá trị | Khi nào |
|---|---|
| CONFIRM | slot `extracted`/`confirmed`, hoặc `confirm_place` có địa chỉ đọc lại |
| CLARIFY | `distinguish`, `need_*`, `unverified_detail`… (một câu hỏi) |
| NOT_FOUND | `not_found` / tool `NOT_FOUND` |
| OUT_OF_AREA | `out_of_area`. **Không bao giờ** là CLARIFY |
| HANDOFF | `support_choice` |
| PROVIDER_ERROR | 401/403/429/5xx/timeout/mạng (`provider_error_record`) |
| NOT_EVALUATED | dở dang hoặc chưa chạy |

## Resolution outcome (`record["resolution"]`)

Chỉ dùng **ứng viên của provider** (`retrieved` cùng `place_id`). Không dùng lời đọc lại đã ghép bằng chữ của khách. `None` = không áp dụng hoặc không có bằng chứng.

| Check | Áp dụng khi | Quy tắc |
|---|---|---|
| `coordinate_match` | nhãn có tọa độ hoặc id | như cũ (`matches`) |
| `entity_match` | luôn | `True` khi id provider nằm trong `place_ids`, hoặc tên nhãn (`name_tokens`/`entity_names`) nằm trong tên provider **mà không** có tên khác chen trước/giữa (Lotte **Mart** … Center, **Pedro** Vincom…). Tọa độ **không** bao giờ là bằng chứng danh tính. Không có tên/id trong nhãn → `None` |
| `house_number_match` | nhãn có số nhà, hoặc khách mở đầu bằng số nhà | provider phải có số đó (`house_number` hoặc số đầu tên). Provider không có số → **False** |
| `street_match` | khách nói "đường/phố X" | so với "Đường/Phố Y" trong **tên** provider hoặc `components.street`; không so cả tên |
| `alley_structure_match` | khách nói ngõ/ngách/hẻm | đủ các cặp (cấp, số) trong tên/địa chỉ provider |
| `entrance_match` | nhãn có `gate_id` và resolver trả cổng | bằng nhau |
| `category_match` | nhãn có category **và** provider trả category | bằng nhau; provider không trả → `None`, không tính vào mẫu số |
| `insufficient_evidence` | — | `entity_match is None` |

## Outcome

- **`correct_resolution`**: CONFIRM, khớp tọa độ/id, `entity_match=True`, không check áp dụng nào `False`.
- Có check `False` → `false_confident_match` + flag `<check>_mismatch`.
- `entity_match=None` → **`INSUFFICIENT_EVIDENCE`**: không đúng, không sai, **ngoài mọi mẫu số**, đếm riêng.
- Nhãn CLARIFY:
  - OUT_OF_AREA → `wrong_rejection`;
  - có lựa chọn không hợp lệ → `clarification_with_invalid_options` (không tính là đúng);
  - còn lại → `correct_clarification`.
- Lựa chọn không hợp lệ (`invalid_options`) gồm:
  - số nhà mặt phố trùng số ngõ/ngách khi khách không nói số nhà, mà lựa chọn không có ngõ/ngách;
  - nơi nằm trong hoặc bên cạnh nơi khách nói.
- Nhãn REJECT/NOT_FOUND: không CONFIRM → `correct_rejection`. OUT_OF_AREA vẫn đúng với nhãn `reject_out_of_area`.
- Lỗi provider và NOT_EVALUATED: ngoài accuracy (như PR-06I).

## Metric mới trong `compute_metrics`

- `decision_outcomes`, `insufficient_evidence`, `clarification_with_invalid_options`, `resolution_mismatches` (theo từng check).
- `clarify_report` có thêm `clarification_with_invalid_options` và `out_of_area_instead_of_question`.
- `house_number_match` và `category_match` (metric cũ) nay dùng bằng chứng của provider.

## Tách nhãn AI-assisted

Không đổi: `ai_assisted` chỉ được chấm khi chạy `--exploratory`, có disclaimer; verified ground truth đi đường riêng. `rescore_record` chấm lại ở chế độ exploratory.

## Hạn chế

- So khớp tên dựa trên token và danh sách từ mô tả (quốc tế, trung ương…). Tên viết tắt/alias chỉ được nhận khi nhãn có `place_ids` hoặc `entity_names`.
- `rescore_record` dựng lại observation từ record cũ. Trường nào record không lưu (ví dụ `components.street`) thì không có.
