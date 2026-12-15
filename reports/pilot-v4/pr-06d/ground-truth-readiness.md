# PR-06D — Ground truth & evaluation readiness

## Hiện trạng nhãn

| Nguồn | Số dòng | Nhãn hợp lệ (người duyệt) | Ghi chú |
|---|---:|---:|---|
| `cases.example.jsonl` | 18 | **0** | `synthetic_fixture`: kỳ vọng lấy từ fixture mock, không phải ground truth |
| `cases.cli-audit-unlabeled.jsonl` → `labeling-template.csv` | 75 | **0** | 75 dòng `unlabeled`; cả 75 thiếu `expected_action`, `address_group`, `dataset_split`, `evidence_source`, `reviewer`, `reviewed_at`. Không có dòng lỗi, ID trùng hay cảnh báo PII |
| **Tổng nhãn thật hợp lệ** | | **0** | Thiếu nhãn: 75 câu audit + mọi dữ liệu cuộc gọi thật |

Trong 75 câu audit, trường `address_type=poi`, `split=development`, `role=pickup` là giá trị điền sẵn, không phải nhãn. Template vì thế để trống `address_group` và `dataset_split`.

## Schema nhãn (`eval/address/ground_truth.py`)

Các trường: `case_id`, `customer_utterance`, `role`, `expected_action` (CONFIRM/CLARIFY/NOT_FOUND/HANDOFF), `expected_place_name`, `expected_place_id`, `expected_coordinates` (`lat,lng`), `tolerance_m`, `expected_house_number`, `expected_entrance`, `expected_poi_category`, `address_group`, `evidence_source`, `reviewer`, `reviewed_at`, `label_status`, `dataset_split`, `source_type`, `consent_scope`, `notes`.

- **Nhiều địa điểm hợp lệ:** liệt kê cách nhau bằng `|`. Evaluator chấp nhận nếu khớp bất kỳ tọa độ nào (`alt_coords`).
- **CLARIFY:** hợp lệ khi lời khách không đủ thông tin, có thể có 0..n địa điểm ứng viên.
- **CONFIRM:** cần `place_id` **hoặc** tọa độ, **hoặc** `field_visit` kèm tên. Trường hợp không có id/tọa độ vẫn hợp lệ nhưng có cảnh báo "không chấm tự động được".
- **Điều kiện là ground truth:** `label_status` là `labeled` hoặc `verified`, có người duyệt, ngày ISO không ở tương lai, có split/nhóm, và ít nhất một nguồn bằng chứng **độc lập**. `provider_response` (câu trả lời Vietmap của hệ thống) đứng một mình bị từ chối.
- **Dòng synthetic:** chỉ được là `synthetic_fixture`, không bao giờ được đếm là ground truth. Chỉ xuất ra evaluator khi dùng `--allow-synthetic` rõ ràng.

## Kiểm tra của validator

| Kiểm tra | Mức |
|---|---|
| Enum, tọa độ ngoài Việt Nam, ngày sai/tương lai | lỗi |
| `case_id` trùng | lỗi |
| Mâu thuẫn trong dòng: NOT_FOUND/HANDOFF có địa điểm, số nhà hoặc cổng; CONFIRM không định vị được | lỗi |
| Mâu thuẫn giữa dòng: cùng lời khách + vai trò nhưng khác action, hoặc không có địa điểm chung | lỗi |
| Rò split: cùng lời khách ở cả development và holdout | lỗi |
| `real_call` không có consent nội bộ | lỗi |
| PII: số điện thoại, email, số 12 chữ số, biển số, "anh/chị + Họ Tên" | cảnh báo (cần người xem) |
| Số nhà không có trong lời khách; CLARIFY chỉ có 1 địa điểm; có cổng nhưng nhóm khác `entrance` | cảnh báo |
| Ghi nhãn thật (`real_call`/`operator_labeled`) vào trong repo ngoài `.tmp/` | importer từ chối |

## Evaluation readiness

| Yêu cầu | Trạng thái |
|---|---|
| Metric chỉ tính trên ca có ground truth | Có sẵn: `missing_ground_truth` bị loại khỏi mẫu số. Importer chỉ xuất dòng hợp lệ |
| Partial/NOT_EVALUATED ngoài mẫu số | Có sẵn. Mới: tách `partial` (đã tốn request, ghi `provider_requests`) với `not_started` |
| Báo cáo CLARIFY riêng | Mới: `metrics.clarify` (đúng, bỏ qua câu hỏi bắt buộc, bot đã hỏi, hỏi thừa) |
| Phân nhóm POI / số nhà / cổng / địa danh cũ / trùng tên | Mới: `metrics.by_group` (`poi`, `house_number`, `entrance`, `admin_old`, `duplicate_name`, `landmark`, `street`) |
| Retrieval và ranking chấm riêng | Có sẵn: `source_recall_at_k` khác `ranking_top*_accuracy` |
| Holdout không dùng để tune | Có sẵn: `select_tuning_cases` từ chối holdout. Mới: validator báo lỗi khi rò cùng câu giữa hai split |

Thử nghiệm bằng fixture synthetic (`tests/test_ground_truth.py`, mọi `case_id` có tiền tố `synthetic-`): CSV → import → validator → evaluator mock → metric, qua 23 test.

## Nhóm địa chỉ chưa được bao phủ

Không nhóm nào có nhãn thật: `poi`, `house_number`, `entrance`, `admin_old`, `duplicate_name`, `landmark`, `street` đều **0**. Riêng `entrance` (cổng/sảnh) và địa danh cũ hiện chỉ có 1–2 ca synthetic. Khuyến nghị tối thiểu (công cụ dùng mặc định `--min-per-group 20`): ≥ 20 nhãn mỗi nhóm, chia development/holdout khoảng 80/20, tổng ≥ 150–200 ca. Đây là mục tiêu đề xuất, không phải ngưỡng thống kê đã kiểm chứng.

## Cách dùng

```sh
cp eval/address/labeling-template.csv /đường/dẫn/NGOÀI/repo/labels.csv   # người duyệt điền
.venv/bin/python -m eval.address.ground_truth import --csv /ngoài/repo/labels.csv \
  --out /ngoài/repo/labels.jsonl --eval-cases /ngoài/repo/cases.jsonl
.venv/bin/python -m eval.address.ground_truth report --jsonl /ngoài/repo/labels.jsonl --markdown /ngoài/repo/readiness.md
```
