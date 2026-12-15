# PR-06G — Chính sách exploratory & preflight

> **Nhãn batch-01 do AI hỗ trợ, chưa có hai người duyệt độc lập. Kết quả exploratory KHÔNG phải độ chính xác địa chỉ thực tế.** Chưa gọi Vietmap live, chưa có approval, chưa ký thay người dùng.

## Chính sách

- **Tiêu chí READY:** chỉ dùng `eval/address/exploratory_review.py`.
  - `exploratory.py` (module gốc) được giữ để tham khảo và có test riêng.
  - Review thủ công chỉ được làm trạng thái xấu đi; không ca NEEDS_EVIDENCE/AMBIGUOUS nào được nâng lên (có test).
- **Ba loại kiểm thử**, ghi trong `metrics.exploratory_scope`:

| Loại | Cần gì | Chấm gì |
|---|---|---|
| Provider connectivity | Không cần nhãn | HTTP status/latency trong `meta.live_guard.request_events`. **Không** tính accuracy |
| Expected-action exploratory | Hành động kỳ vọng phải được chứng minh từ lời khách | CLARIFY/NOT_FOUND/HANDOFF đúng hay không; CONFIRM có được resolve hay không |
| Location accuracy | Bằng chứng định danh vị trí (tọa độ/place_id từ nguồn không phải transcript audit) | Recall/top-1/số nhà. Chỉ tính trên `location_cases` |

- Validator verified, gate `live_ready` và chế độ verified **không đổi**.

## 1. Case_id được phép chạy (8 ca)

| Split | case_id | Action | Loại metric |
|---|---|---|---|
| development | cli-regional_word | CLARIFY | expected-action |
| development | cli-generic_chain | CLARIFY | expected-action |
| development | cli-ambiguous_city | CLARIFY | expected-action |
| development | cli-building_floor | CONFIRM | expected-action + location (tâm tòa nhà theo Wikipedia, tolerance 75 m) |
| development | cli-fake | NOT_FOUND | expected-action |
| development | cli-conflict | CLARIFY | expected-action |
| holdout (chỉ báo cáo) | cli-old_province | CLARIFY | expected-action |
| holdout (chỉ báo cáo) | cli-coffee_chain | CLARIFY | expected-action |

**Cảnh báo:** module gốc xếp 5/8 ca trên khác đi.
- cli-regional_word: NEEDS_EVIDENCE, vì bằng chứng là `general_knowledge`.
- cli-generic_chain, cli-coffee_chain, cli-ambiguous_city, cli-conflict: AMBIGUOUS, vì module gốc coi "nhãn yêu cầu hỏi lại" là mơ hồ.

Theo chính sách, các ca này vẫn READY: hành động hỏi lại được chứng minh trực tiếp từ lời khách.

**Tập con thận trọng** (cả hai module đều READY): **cli-building_floor, cli-fake** (dev) và **cli-old_province** (holdout).

## 2. Metric có thể và chưa thể đánh giá

- **Có thể** (thăm dò):
  - expected-action trên 6 ca dev;
  - CLARIFY/NOT_FOUND tách riêng (`metrics.clarify`);
  - connectivity: status, latency, số request;
  - location: **1 ca** (cli-building_floor), chỉ là tín hiệu, không phải tỷ lệ.
- **Chưa thể:**
  - location accuracy dạng tỷ lệ;
  - số nhà, cổng/sảnh, địa giới cũ, trùng tên ở cấp vị trí (0 ca READY có tọa độ);
  - mọi tỷ lệ "thực tế".
- Holdout 2 ca chỉ để báo cáo; `select_tuning_cases` từ chối holdout.

## 3. Ca cần anh/chị xác minh (22 ca)

Chi tiết từng ca: `reports/pilot-v4/pr-06g/review.json`.

**AMBIGUOUS (6):**

| Ca | Cần chốt / bằng chứng còn thiếu |
|---|---|
| cli-fraction (holdout) | Số 12/3A Nguyễn Trãi có tồn tại không (bản đồ chính thức/OSM) → chốt CONFIRM hay CLARIFY |
| cli-airport | Quy định điểm đón tại nhà ga T2: sảnh A tầng 2 có cho xe đón không (nguồn: cảng hàng không) |
| cli-duplicate_ward | Có xã Tân Phú trong 7 tỉnh vùng phục vụ sau sáp nhập không (văn bản sắp xếp hành chính) |
| cli-lake | Chính sách: hồ có là điểm đón hợp lệ không. Đang mâu thuẫn với `syn-landmark-001` |
| cli-relative | "Đối diện cổng": cổng nào; schema hiện chưa biểu diễn được |
| cli-intersection (holdout) | Ngã tư: xác nhận rồi hỏi góc (hai bước). Chốt action duy nhất |

**NEEDS_EVIDENCE (15):** các trường cần xác minh.

| Nhóm | Ca | Trường cần xác minh |
|---|---|---|
| Số nhà | cli-house, cli-typo, cli-range_house | `expected_coordinates` của số nhà; `evidence_source=official_map`, `evidence_ref` = link bản đồ |
| Cổng/sảnh | cli-industrial, cli-hospital (holdout), cli-university, cli-apartment, cli-park | `expected_coordinates` của cổng/sảnh; bằng chứng `street_imagery`/`field_visit`/`official_map`. Không xác minh được thì ghi `UNVERIFIED` |
| Địa giới | cli-old_admin, cli-new_admin | Tọa độ số 15 Tràng Tiền; phường mới (nghị quyết gốc, không dùng bài tổng hợp) |
| POI | cli-historical_alias, cli-hospital_branch, cli-number_name (holdout), cli-bus_station, cli-mall | `expected_coordinates` lối vào; nguồn chính thức. Riêng historical_alias: số 222 không có trong lời khách |

**INVALID (1): cli-alley.**
- Đề xuất (chưa áp dụng): `expected_house_number=8`, lấy đúng từ lời khách; ngõ 68 và ngách 12 chuyển vào ghi chú.
- File đề xuất ngoài repo: `~/parrotgo-labels/proposals/labeling-batch-01.proposed-pr06g.csv`. File này chỉ khác file gốc ở 2 ô của cli-alley; file gốc không đổi (SHA `12f6964e…a861`).
- Sau khi sửa, kiểm tra tự động cho ra NEEDS_EVIDENCE (vẫn thiếu tọa độ). Review thủ công giữ INVALID cho tới khi anh/chị chấp nhận đề xuất.

## 4. Dataset SHA

- Dataset READY khóa: `reports/pilot-v4/pr-06g/batch-01.ready.locked.jsonl` (bản chạy: `.tmp/pr06g/batch-01.ready.jsonl`).
- **SHA-256 `fc991bf46074a52e928de8ec1d68b54f5dfda7c97f582c9e34c263f82fbfe33b`**. Sinh lại từ CSV + review cho đúng SHA này (có test).
- Approval gắn SHA này; dataset đổi một byte là bị từ chối.

## 5. Request estimate (dry-run offline)

Cấu hình: Vietmap V4, `ADDRESS_VERIFICATION_ENABLED=true`, `PARROTGO_EVAL_ENVIRONMENT=staging`.

| Run | Ca | Expected | Conservative (gồm fallback) | Trần đề xuất |
|---|---:|---:|---:|---:|
| `exploratory-live-01-development` | 6 | 12 | 14 | **14** |
| `exploratory-live-01-holdout` (tùy chọn) | 2 | 4 | 4 | **4** |
| Tổng | 8 | 16 | 18 | 18 |

- Fallback: cli-regional_word và cli-fake, mỗi ca thêm 1 Autocomplete (truy vấn rút gọn sau `NOT_FOUND`).
- Client không có retry tự động. Timeout vẫn tính là request đã gửi. Trần là giới hạn cứng: request thứ 15 bị chặn trước khi gửi.
- Có thể tốn ít hơn nếu kết quả trả sớm.
- Số tiền: chưa biết vì chưa có đơn giá Vietmap.

## 6. Kết quả test

- Targeted (`test_exploratory_eval`, `test_address_eval`, `test_ground_truth`): **86 passed**.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06g-full`: **746 passed, 0 failed, 0 skipped** (nền 738 + 8 test mới).
- Test mới bao phủ:
  - module gốc;
  - tập READY;
  - các ca hai module bất đồng;
  - không nâng hạng;
  - SHA tái lập;
  - environment staging/production;
  - budget gồm fallback;
  - phạm vi location.
- `git diff --check` đạt. Ledger approval chưa tồn tại (chưa dùng approval nào). Không có approval cũ để tái sử dụng.

## 7. Thao tác thủ công

1. Duyệt danh sách 8 ca, hoặc chọn tập thận trọng 3 ca. Nếu chọn tập 3 ca, phải chạy lại bước preflight vì SHA dataset sẽ đổi.
2. Mở `.tmp/exploratory-live-01-development/approval_request.json`.
   - Điền `approval_ref` (mã mới, chưa dùng) và `approved_by`.
   - Giữ nguyên các trường còn lại.
   - Lưu ra ngoài repo, ví dụ `~/parrotgo-approvals/exploratory-live-01-development.json`.
3. Kiểm tra đơn giá/quota Vietmap trong tài khoản.
4. Export key vào shell, không dán vào lệnh:
   ```sh
   read -s VIETMAP_API_KEY; export VIETMAP_API_KEY
   ```
5. Xác minh 22 ca ở mục 3 nếu muốn mở rộng location accuracy.

## 8. Lệnh live (CHƯA chạy)

```sh
cd ~/Downloads/parrotgo-3
PARROTGO_DISABLE_DOTENV=1 MAP_MODE=live APP_ENV=local LLM_MODE=mock RAG_ENABLED=false \
ADDRESS_VERIFICATION_ENABLED=true PARROTGO_EVAL_ENVIRONMENT=staging PARROTGO_EVAL_ALLOW_LIVE=1 \
.venv/bin/python -m eval.address.evaluate \
  --cases .tmp/pr06g/batch-01.ready.jsonl \
  --out .tmp/exploratory-live-01-development \
  --stage resolver --split development --exploratory --live --max-requests 14 \
  --approval-file ~/parrotgo-approvals/exploratory-live-01-development.json
unset VIETMAP_API_KEY PARROTGO_EVAL_ALLOW_LIVE
```

- **Holdout (tùy chọn, chỉ báo cáo):** thay `--out .tmp/exploratory-live-01-holdout`, `--split holdout`, `--max-requests 4`, kèm approval riêng từ `.tmp/exploratory-live-01-holdout/approval_request.json`.
- `--out` phải trùng `run_id` trong approval. Approval và `run_id` chỉ dùng một lần.
- Lệch SHA, cờ, environment, chế độ, split hoặc trần → dừng trước request đầu tiên.
