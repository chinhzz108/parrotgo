# PR-06F — Review nhãn AI-assisted & sẵn sàng đánh giá thăm dò

> **Nhãn batch-01 do AI hỗ trợ soạn, người dùng xem lại thủ công, chưa có hai người duyệt độc lập. Đây không phải ground truth verified. Mọi kết quả exploratory KHÔNG phải độ chính xác thực tế.**

## File đầu vào

- `eval/address/labeling-batch-01.filled.csv` (SHA-256 `12f6964e…a861`), trùng với bản trong `~/Downloads`. Chỉ đọc; SHA không đổi sau PR-06F.
- File dùng từ vựng riêng:
  - action: `confirm_place`, `confirm_with_entrance`, `ask_more_detail`, `ask_disambiguation`, `clarify_conflict`, `not_found_ask_again`
  - `label_status`: `ai_draft` / `ai_draft_needs_map_check`
  - evidence: `repo_audit`, `web`, `general_knowledge`
- Validator chính thức (`ground_truth report`): **0/30 hợp lệ, 30 dòng lỗi** (sai enum action, label_status, evidence). Kết quả: `live_ready=false`, gate verified giữ nguyên. Chi tiết: `official-validator.md`.
- Reviewer ghi là AI. PR-06F không đổi reviewer, không nâng `label_status`.

## Kết quả review 30 ca (`case-review.md`)

| Trạng thái | Số | Development | Holdout |
|---|---:|---:|---:|
| READY_EXPLORATORY | **8** | 6 | 2 |
| NEEDS_EVIDENCE | **15** | 13 | 2 |
| AMBIGUOUS | **6** | 4 | 2 |
| INVALID | **1** | 1 | 0 |

- **Dùng được để thăm dò (8):**
  - dev: cli-regional_word, cli-generic_chain, cli-ambiguous_city, cli-building_floor, cli-fake, cli-conflict
  - holdout: cli-old_province, cli-coffee_chain
- 7/8 ca là CLARIFY/NOT_FOUND. Chỉ **1 ca CONFIRM** có tọa độ (`cli-building_floor`, tâm tòa nhà theo Wikipedia). Đợt thăm dò này chủ yếu đo **hành vi hỏi lại/từ chối**, không đo độ chính xác định vị.
- **Cần xác minh lại (22 = 15 + 6 + 1):**
  - 15 ca CONFIRM chưa có tọa độ hoặc place_id;
  - 6 ca action còn tranh cãi;
  - 1 ca sai định dạng.

Phân loại = trường hợp xấu hơn giữa kiểm tra tự động và review thủ công (`batches/batch-01.exploratory-review.json`). Review thủ công chỉ làm trạng thái xấu đi, không nâng lên.

**Lưu ý:** review thủ công này cũng do AI (Claude Code) làm, cùng họ mô hình với AI soạn nhãn, nên **không độc lập**.

### Vì sao 15 ca CONFIRM là NEEDS_EVIDENCE

- `evidence_ref` của chúng phần lớn trỏ tới `reports/cli-audit-2026-10-11/transcript.md`. File này là **output của chính hệ thống** (CLI + Vietmap live): nó chứng minh bot đã làm gì (sai), không chứng minh địa điểm đúng.
- Một số ca khác dùng `general_knowledge` (AI tự nhớ) hoặc trang bán lẻ/blog.
- Không có tọa độ nên evaluator không chấm được việc khớp địa điểm.

### Nhãn đáng nghi (⚠)

| Case | Vấn đề |
|---|---|
| cli-alley | `expected_house_number` = "8 ngách 12 ngõ 68": cả chuỗi ngõ/ngách, không phải số nhà → INVALID |
| cli-fraction (holdout) | action ghi hỏi thêm, nhưng ghi chú nói "nếu có trên bản đồ thì xác nhận" → action phụ thuộc sự thật chưa kiểm |
| cli-airport | Nhầm điểm đón với sảnh/tầng: chưa rõ xe có được đón ở sảnh A tầng 2 không |
| cli-duplicate_ward | AI tự nhận chưa kiểm có xã Tân Phú trong vùng phục vụ; nếu không có, đáp án là ngoài vùng/không tìm thấy |
| cli-lake | Nhãn AI = hỏi thêm, nhưng fixture synthetic `syn-landmark-001` (cùng câu "Hồ Gươm") kỳ vọng resolve → cần chốt chính sách |
| cli-historical_alias | Số nhà 222 không có trong lời khách; ngày "khai trương 1/12/2025" cần kiểm lại nguồn |

Ngoài ra:
- cli-relative, cli-intersection: action hai bước, schema không biểu diễn được.
- cli-old_admin/cli-new_admin: chưa biết số 15 thuộc phường nào.
- cli-old_province: bằng chứng sáp nhập là blog, nên thay bằng văn bản chính thức.

## Chế độ exploratory (tách khỏi verified)

- **Nhãn:** case xuất ra có `label_status=ai_assisted`, `has_ground_truth=False`. Evaluator thường (verified) coi các ca này là `missing_ground_truth` (đã kiểm: 6 ca → 0 có ground truth).
- **Bật chế độ:** chỉ với `--exploratory`. Evaluator:
  - chỉ nhận dataset toàn `ai_assisted`, không trộn với nhãn verified;
  - yêu cầu tên thư mục output chứa `exploratory`;
  - ghi `evaluation_mode`, `disclaimer` vào `metrics.json`, từng record và báo cáo Markdown; in disclaimer ra console.
- **Approval:** gắn thêm `evaluation_mode`. Approval cho exploratory không dùng được cho verified và ngược lại. Gate `live_ready`/verified không đổi.
- **Holdout:** 2 ca holdout chỉ để báo cáo. `select_tuning_cases` từ chối holdout, có test.
- **Chạy offline mock (dev):** 6 ca → 4 `correct_clarification`, 1 `correct_rejection`, 1 `retrieval_miss` (`cli-building_floor`; mock không có Lotte). Chỉ kiểm luồng; không mang ý nghĩa chất lượng.

## Preflight request (dry-run, không gọi mạng)

| Phạm vi | Ca | Expected | Tối đa (cờ tắt) | Tối đa (cờ bật) |
|---|---:|---:|---:|---:|
| READY dev | 6 | 12 | 12 | **14** |
| READY holdout (chỉ báo cáo) | 2 | 4 | 4 | 4 |
| Cả 8 ca | 8 | 16 | 16 | 18 |

- Request có thể phát sinh thêm chỉ do truy vấn fallback (cli-regional_word, cli-fake mỗi ca +1 khi cờ bật). Client không tự retry.
- `approval_request.json` mẫu: `.tmp/exploratory-preflight-dev-true/` (`max_requests` 14, `evaluation_mode` exploratory). Chưa ký, chưa có ledger.

## Lệnh chạy exploratory khi được phép

```sh
# 1. Tạo case (chỉ ghi dưới .tmp)
.venv/bin/python -m eval.address.exploratory_review review --csv eval/address/labeling-batch-01.filled.csv \
  --review eval/address/batches/batch-01.exploratory-review.json --cases-out .tmp/exploratory/batch-01.cases.jsonl
# 2. Preflight + yêu cầu phê duyệt
PARROTGO_DISABLE_DOTENV=1 ADDRESS_VERIFICATION_ENABLED=true .venv/bin/python -m eval.address.evaluate \
  --cases .tmp/exploratory/batch-01.cases.jsonl --out .tmp/exploratory-live-01 --split development \
  --exploratory --dry-run --plan-live
# 3. Anh/chị điền approval_ref + approved_by vào .tmp/exploratory-live-01/approval_request.json, lưu ra ngoài repo
# 4. Live (CHỈ sau khi duyệt). Key export từ shell, không dán vào lệnh
PARROTGO_DISABLE_DOTENV=1 MAP_MODE=live APP_ENV=local LLM_MODE=mock RAG_ENABLED=false ADDRESS_VERIFICATION_ENABLED=true \
PARROTGO_EVAL_ALLOW_LIVE=1 .venv/bin/python -m eval.address.evaluate --cases .tmp/exploratory/batch-01.cases.jsonl \
  --out .tmp/exploratory-live-01 --split development --exploratory --live --max-requests 14 \
  --approval-file /ngoai/repo/approval-exploratory-01.json
```

`run_id` phải trùng tên thư mục `--out`. Nếu đổi thư mục thì phải chạy lại bước 2 và ký lại.

## Việc anh/chị cần làm thủ công

1. **Quyết định về `eval/address/exploratory.py`** (xem phần sự cố bên dưới).
2. Với 15 ca NEEDS_EVIDENCE: lấy tọa độ từ bản đồ chính thức/OSM (không lấy từ kết quả Vietmap), thay `evidence_ref` bằng link bản đồ/ảnh thay vì transcript audit.
3. Chốt chính sách cho 6 ca AMBIGUOUS, nhất là "Hồ Gươm" (hồ có là điểm đón không) và sảnh/tầng sân bay.
4. Sửa cli-alley: `expected_house_number=8`, ngõ/ngách ghi vào `reviewer_notes`.
5. Chuyển từ vựng sang schema chính thức và nhờ người thứ hai duyệt độc lập, nếu muốn dùng cho đánh giá verified.
6. Ký approval exploratory mới (khoảng 14 request) nếu muốn chạy thăm dò live.

## Sự cố trong PR-06F

- Tôi đã **ghi đè** file `eval/address/exploratory.py` có sẵn (không do tôi tạo, chưa commit, thời điểm 03:57) bằng module của tôi mà **không đọc trước**. Test có sẵn `tests/test_address_eval.py::test_ai_assisted_review_never_promotes_verified_status` dùng `review_csv` của file đó, nên hiện **fail**.
- Bản gốc được dựng lại từ bytecode `__pycache__` (docstring, hằng số và logic khớp bytecode):
  - bản dựng lại: `<session-scratchpad>/exploratory.original.reconstructed.py`
  - pyc gốc: `.../scratchpad/exploratory-original.cpython-312.pyc`
- Lệnh khôi phục (đổi tên module của tôi thành `exploratory_review.py` + ghi lại bản gốc) bị hệ thống quyền chặn. Tôi chưa làm gì thêm với file này.
