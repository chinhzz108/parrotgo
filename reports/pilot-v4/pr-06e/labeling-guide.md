# Hướng dẫn gán nhãn địa chỉ — batch-01 (30 ca)

Tài liệu dành cho người duyệt nhãn. Không cần đọc code.

## 1. Mở file nào

1. Sao chép `eval/address/labeling-batch-01.csv` ra **ngoài repo**, ví dụ `~/parrotgo-labels/batch-01.csv`. Mở bằng Excel, Numbers hoặc Google Sheets, sau đó lưu lại dạng **CSV UTF-8**.
   - 30 câu này do người kiểm thử soạn, không phải lời khách thật.
   - Vẫn làm việc ngoài repo, để nhãn và ghi chú bằng chứng không vô tình vào Git.
2. Danh sách ca và lý do chọn: `reports/pilot-v4/pr-06e/selected-cases.md`.
3. Không sửa các cột `case_id`, `utterance`, `role`, `source_type`, `consent_scope`.

## 2. Các cột cần điền

| Cột | Cách điền |
|---|---|
| `address_group` | Đã điền đề xuất (`poi`, `house_number`, `entrance`, `admin_old`, `duplicate_name`, `landmark`, `street`, `other`). Được sửa nếu thấy sai |
| `dataset_split` | Đã điền đề xuất `development`/`holdout`. Hai câu gần giống nhau phải cùng split |
| `expected_action` | `CONFIRM` / `CLARIFY` / `NOT_FOUND` / `HANDOFF` (xem mục 3) |
| `expected_place_name` | Tên bot nên đọc lại, ví dụ "Bệnh viện Bạch Mai". Nhiều địa điểm đều hợp lệ thì ngăn bằng `\|` |
| `expected_place_id` | Không bắt buộc. Chỉ điền nếu lấy từ nguồn độc lập. **Không** chép ID từ kết quả Vietmap mà bot đã trả |
| `expected_coordinates` | `lat,lng` (dấu chấm thập phân), ví dụ `21.0005,105.8410`. Nhiều điểm ngăn bằng `\|` |
| `tolerance_m` | Bán kính chấp nhận (mét): số nhà ~30–50, POI nhỏ ~100, POI lớn ~200–300. Bỏ trống thì mặc định 150 |
| `expected_house_number` | Số nhà khách nói, giữ nguyên dạng (`12/3A`, `12-14`) |
| `expected_entrance` | Cổng/sảnh khách nói. Nếu không xác minh được cổng nào thì ghi đúng chữ `UNVERIFIED` |
| `expected_category` | Loại địa điểm, ví dụ `hospital`, `airport`, `mall`, `school`, `station` |
| `evidence_source` | Một hoặc nhiều giá trị, ngăn bằng `\|`: `field_visit`, `official_map`, `street_imagery`, `business_listing`, `operator_confirmed`, `customer_confirmed`. **Không** dùng `provider_response` làm nguồn duy nhất |
| `evidence_ref` | Nơi đã kiểm tra: link bản đồ, tên file ảnh, mã ghi chú. Không ghi số điện thoại hay tên người |
| `reviewer` | Mã người duyệt, ví dụ `rv-tam`. Không ghi email hay số điện thoại |
| `reviewed_at` | `YYYY-MM-DD` |
| `label_status` | `labeled` khi điền xong; để `unlabeled` nếu chưa làm; `disputed` nếu không chắc |
| `reviewer_notes` | Lý do, bắt buộc với CLARIFY/NOT_FOUND/HANDOFF |

**Verified:** cần **hai người duyệt khác nhau**. Mỗi người tự gán nhãn độc lập, không xem bài của người kia, và mỗi người thêm **một dòng riêng cùng `case_id`**, ghi `label_status=verified`. Công cụ chỉ công nhận verified khi hai dòng đồng ý (cùng action, địa điểm cách nhau trong tolerance, cùng số nhà/cổng/split). Nếu hai người khác nhau, ca bị loại khỏi ground truth cho đến khi thống nhất. Ca chỉ có một người duyệt được tính là `labeled`.

## 3. Trường bắt buộc theo expected_action

| Action | Khi nào | Bắt buộc |
|---|---|---|
| `CONFIRM` | Lời khách đủ để xác định **một** địa điểm (hoặc một nhóm điểm đều chấp nhận được) | `expected_place_name` + (`expected_coordinates` hoặc `expected_place_id`); `expected_house_number` nếu khách nói số nhà; `expected_entrance` (hoặc `UNVERIFIED`) nếu khách nói cổng/sảnh/cửa; `evidence_source`, `evidence_ref`, `reviewer`, `reviewed_at` |
| `CLARIFY` | Lời khách không đủ, có nhiều nơi hợp lệ và bot phải hỏi lại | `reviewer_notes`, bằng chứng; có thể liệt kê các địa điểm ứng viên |
| `NOT_FOUND` | Địa điểm không tồn tại | `reviewer_notes`, bằng chứng; **không** điền địa điểm, số nhà hay cổng |
| `HANDOFF` | Cần tổng đài viên, ví dụ ngoài vùng phục vụ hoặc thông tin mâu thuẫn | Giống NOT_FOUND |

Cổng: chỉ ghi tên cổng cụ thể khi có bằng chứng thấy được cổng (`field_visit`, `street_imagery`, `official_map`, `operator_confirmed`). Danh bạ doanh nghiệp hay suy luận thì ghi `UNVERIFIED`.

## 4. Ví dụ

Các ví dụ dưới đây là **hư cấu, chỉ minh họa cách điền**. Không chép tọa độ vào file; phải tự kiểm tra trên bản đồ.

**CONFIRM**

```
case_id=vd-confirm, utterance="cổng chính Bệnh viện Ví Dụ, Hà Nội", expected_action=CONFIRM,
expected_place_name="Bệnh viện Ví Dụ", expected_coordinates="<lat,lng tự kiểm tra>", tolerance_m=200,
expected_entrance="cổng chính", expected_category=hospital, evidence_source="official_map|street_imagery",
evidence_ref="<link bản đồ + ảnh đường phố>", reviewer=rv-a, reviewed_at=2026-10-20, label_status=labeled
```

**CLARIFY**

```
case_id=vd-clarify, utterance="Chuỗi Ví Dụ", expected_action=CLARIFY,
expected_place_name="Chuỗi Ví Dụ chi nhánh A|Chuỗi Ví Dụ chi nhánh B", evidence_source=business_listing,
evidence_ref="<trang danh sách chi nhánh>", reviewer_notes="Ít nhất 2 chi nhánh trong vùng, khách không nói chi nhánh",
reviewer=rv-a, reviewed_at=2026-10-20, label_status=labeled
```

**Không đủ căn cứ để có ground truth:** để `label_status=unlabeled` (chưa làm) hoặc `disputed` và ghi lý do trong `reviewer_notes`, ví dụ "không tìm được bằng chứng độc lập". Không đoán. Ca này không vào mẫu số.

## 5. Kiểm tra bằng chứng ở đâu

- `official_map`: bản đồ chính thức hoặc bản đồ nền công khai (OpenStreetMap, bản đồ địa giới hành chính). Lấy tọa độ bằng cách nhấp chuột phải vào điểm trên bản đồ.
- `street_imagery`: ảnh đường phố (dùng cho cổng/sảnh).
- `business_listing`: website hoặc trang chi nhánh chính thức của doanh nghiệp.
- `admin_old`: văn bản sắp xếp đơn vị hành chính (cổng thông tin chính phủ, tỉnh) để biết tên mới/cũ.
- `field_visit`, `operator_confirmed`: đã đến tận nơi hoặc tổng đài viên xác nhận. Ghi mã biên bản vào `evidence_ref`.
- **Không** dùng kết quả Vietmap trong `.tmp/address-live-*` hay `reports/pilot-v4/pr-06b` làm đáp án.

## 6. Chạy kiểm tra

```sh
cd ~/Downloads/parrotgo-3
.venv/bin/python -m eval.address.ground_truth report --csv ~/parrotgo-labels/batch-01.csv \
  --markdown ~/parrotgo-labels/readiness.md
```

Mở `readiness.md`, sửa từng dòng trong mục "Row problems", rồi chạy lại cho tới khi hết lỗi. Khi `live_ready` là `true`, xuất file cho evaluator:

```sh
.venv/bin/python -m eval.address.ground_truth import --csv ~/parrotgo-labels/batch-01.csv \
  --out ~/parrotgo-labels/batch-01.labels.jsonl --eval-cases ~/parrotgo-labels/batch-01.cases.jsonl
```

## 7. Khi nào đủ điều kiện live evaluation

`report` chỉ in `"live_ready": true` khi **tất cả** điều kiện sau đúng:

- ≥ 30 ca ground truth hợp lệ;
- ≥ 10 ca verified (hai người duyệt đồng ý);
- ≥ 6 ca holdout;
- mỗi nhóm có tối thiểu: poi ≥ 3, house_number ≥ 3, entrance ≥ 3, admin_old ≥ 2, duplicate_name ≥ 2;
- 0 dòng lỗi; 0 cảnh báo dữ liệu cá nhân; 0 mâu thuẫn hoặc rò split.

Batch-01 có đúng 30 ca. Ca nào bị `disputed` hoặc thiếu bằng chứng sẽ làm tổng dưới 30, khi đó cần bổ sung ca từ 45 câu audit còn lại.

`live_ready` mới chỉ là điều kiện về dữ liệu. Chạy live vẫn cần anh/chị ký approval:

1. Chạy `--dry-run --plan-live` để sinh `approval_request.json`.
2. Điền `approval_ref`, `approved_by` và trần request, rồi truyền vào bằng `--approval-file`.
