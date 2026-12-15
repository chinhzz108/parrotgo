# Đánh giá chất lượng địa chỉ ParrotGo

Bộ công cụ đo chất lượng địa chỉ có thể tái lập. Mặc định chạy offline (map/LLM mock, RAG tắt, `.env` bị bỏ qua) và chỉ ghi dưới `.tmp/`. Công cụ quan sát resolver production bằng cách bọc các singleton provider/catalog **trong process đánh giá**, không sửa code ứng dụng.

## File

| File | Vai trò |
|---|---|
| `schema.py` | Schema case JSONL, kiểm tra (trùng ID, PII, nhãn, consent), `select_tuning_cases` (cấm holdout) |
| `evaluate.py` | Runner: stage `resolver` (cụm địa chỉ chuẩn → resolver) hoặc `graph` (lời khách → NLU mock → resolver); chấm điểm, metric theo split |
| `report.py` | Xuất Markdown và CSV phân loại lỗi theo tầng pipeline |
| `cases.example.jsonl` | 18 ca **synthetic**: kỳ vọng lấy từ fixture mock, không phải dữ liệu thực |
| `ground_truth.py` | Nhãn người duyệt: template CSV, importer CSV→JSONL, validator (trùng ID, mâu thuẫn, rò split, PII), báo cáo readiness, xuất case cho evaluator |
| `labeling-template.csv` | 75 câu audit, cột nhãn để trống cho người duyệt; điền ở bản sao **ngoài repo** |
| `batches/batch-01.json`, `labeling-batch-01.csv` | 30 câu audit được chọn cho đợt gán nhãn đầu (PR-06E); hướng dẫn: `reports/pilot-v4/pr-06e/labeling-guide.md` |
| `cases.cli-audit-unlabeled.jsonl` | 75 đầu vào do người kiểm thử soạn (audit 11/10/2026), **chưa gán nhãn**; danh sách cần gán nhãn |

## Chạy

```sh
.venv/bin/python -m eval.address.evaluate --cases eval/address/cases.example.jsonl --out .tmp/eval/address --stage resolver
.venv/bin/python -m eval.address.report --run .tmp/eval/address --markdown .tmp/eval/address/report.md --taxonomy .tmp/eval/address/taxonomy.csv
```

Windows: thay `.venv/bin/python` bằng `.venv\Scripts\python.exe`. `--split development|holdout` lọc tập. Vietmap live là API trả phí: cần đồng thời `--live`, `PARROTGO_EVAL_ALLOW_LIVE=1` và `VIETMAP_API_KEY`; chỉ chạy khi chủ dự án duyệt.

## Trường dữ liệu

`case_id`, `utterance` (lời khách), `transcript` (STT nếu có), `address_phrase` (cụm địa chỉ mà NLU đúng phải trích ra), `role`, `city`, `service_area`, `address_type`, `difficulty`, `source_type` (`synthetic`/`cli_audit_input`/`operator_labeled`/`real_call`), `label_status` (`unlabeled`/`synthetic_fixture`/`labeled`/`verified`), `consent_scope`, `split`, `expected_outcome` (`resolve`/`clarify`/`reject_out_of_area`/`not_found`), `expected` (`place_ids`, `coords`, `tolerance_m`, `name_tokens`, `category`, `house_number`, `entrance.gate_id`, `admin_units`), `reviewer`, `reviewed_at`.

Quy tắc: `labeled/verified` cần người duyệt và thời điểm; synthetic không được gắn `verified`; `real_call` cần consent nội bộ; văn bản có số điện thoại/email bị từ chối. **Không đưa transcript thật hoặc dữ liệu cá nhân vào Git**: lưu dữ liệu thật ngoài repo và trỏ `--cases` tới đó.

## Kết quả và tầng lỗi

Mỗi ca có đúng một `outcome`, không gộp thành một accuracy duy nhất:

| outcome | Ý nghĩa | Tầng |
|---|---|---|
| `correct_resolution` | Chọn đúng địa điểm mà không hỏi | — |
| `confirmation_requested` | Đọc lại đúng một ứng viên đúng để khách xác nhận (thêm một lượt) | chính sách xác minh |
| `correct_clarification` | Khách chưa đủ thông tin và bot hỏi lại | — |
| `correct_rejection` | Ngoài vùng/không tồn tại và không chọn | — |
| `retrieval_miss` | Ứng viên đúng không có trong kết quả catalog/provider | truy xuất (± chuẩn hóa truy vấn) |
| `ranking_error` / `wrong_candidate_proposed` | Ứng viên đúng có nhưng không đứng đầu / đề xuất sai | xếp hạng |
| `unnecessary_clarification` | Ứng viên đúng duy nhất đứng đầu nhưng vẫn hỏi | chính sách xác minh |
| `false_confident_match` | Tự chọn (không hỏi) nhưng sai, hoặc đáng lẽ phải hỏi/từ chối | chính sách xác minh |
| `wrong_rejection` | Có ứng viên đúng nhưng báo ngoài vùng/không tìm thấy | chính sách xác minh |
| `query_extraction_miss` | (graph) NLU không điền vai trò này | trích xuất truy vấn |
| `admin_unit_*` | Địa chỉ hành chính: so với đơn vị kế thừa, loại khỏi metric POI | ánh xạ hành chính |
| `missing_ground_truth` | Chưa có nhãn tin cậy; chỉ đếm | dữ liệu |

Cờ bổ sung: `query_dropped_house_number`, `query_extraction_mismatch`, `ranking_error`, `retrieval_miss`. `readback_name_match` tách lỗi **trình bày** (địa chỉ đọc lại mất tên địa điểm) khỏi lỗi **nhận dạng** (đúng ID/tọa độ).

"Tự tin" nghĩa là resolver trả địa chỉ `extracted` mà không hỏi; repo không có xác suất đã hiệu chỉnh và công cụ không đọc điểm xếp hạng như xác suất. E2E là **mô phỏng**: coi khách chọn đúng khi ứng viên đúng được đưa ra; không thay thế nghiệm thu thoại.

Holdout chỉ để báo cáo: mọi tinh chỉnh ngưỡng/luật phải đi qua `select_tuning_cases`, hàm này từ chối holdout.

## Controlled Vietmap live evaluation

Live chỉ chạy ở staging sau phê duyệt riêng cho đúng giới hạn request. Runner yêu cầu đồng thời `--live`, `PARROTGO_EVAL_ALLOW_LIVE=1`, `VIETMAP_API_KEY` và `--max-requests` dương; giữ khóa một job dưới `.tmp` và dừng trước request vượt trần. Bộ đếm bao gồm mọi HTTP call tới Autocomplete V4 và Place V4, kể cả fallback/retry nếu transport được mở rộng. Không ghi key, địa chỉ riêng tư hoặc transcript vào report.

Endpoint hiện dùng: `https://maps.vietmap.vn/api/autocomplete/v4` và `https://maps.vietmap.vn/api/place/v4`.

Ví dụ lệnh staging (chỉ dùng sau phê duyệt, không chạy production):

```bash
PARROTGO_DISABLE_DOTENV=1 MAP_MODE=live APP_ENV=local LLM_MODE=mock RAG_ENABLED=false \
PARROTGO_EVAL_ALLOW_LIVE=1 VIETMAP_API_KEY="$VIETMAP_API_KEY" \
.venv/bin/python -m eval.address.evaluate --cases eval/address/cases.example.jsonl \
  --out .tmp/address-live-YYYYMMDD --stage resolver --split development --live --max-requests N --approval-file /ngoai/repo/approval.json
```

Rollback: dừng process, bỏ `PARROTGO_EVAL_ALLOW_LIVE`, xóa key khỏi environment và đặt `MAP_MODE=mock`; production giữ `ADDRESS_VERIFICATION_ENABLED=false`. Không bật billing, deploy, commit hoặc push từ runner.

### Preflight, resume và phê duyệt (PR-06D)

- `--dry-run [--plan-live]` chỉ ghi `preflight.json` (ước tính expected/conservative theo số truy vấn fallback), không gọi mạng, không ghi đè checkpoint có sẵn.
- Checkpoint lưu fingerprint (SHA dataset, stage, split, map mode, `ADDRESS_VERIFICATION_ENABLED`, ngưỡng); `--resume` từ chối khi không khớp.
- `PARROTGO_EVAL_ENVIRONMENT` (`local`|`staging`, mặc định `local`; `production` bị từ chối) là nhãn môi trường đánh giá được gắn vào approval.
- Mỗi run live cần `--approval-file` (JSON do chủ dự án ký từ `approval_request.json` mà `--dry-run --plan-live` sinh ra) gắn với provider, SHA dataset, cờ xác minh, môi trường, trần request và run ID (= tên thư mục `--out`); không khớp thì dừng trước mọi request. Approval và run ID chỉ dùng một lần (`.tmp/address-eval-approvals.jsonl`); budget không chuyển giữa các run.
- `metrics.json` có thêm `by_group` (poi, house_number, entrance, admin_old, duplicate_name, landmark, street) và `clarify`.
