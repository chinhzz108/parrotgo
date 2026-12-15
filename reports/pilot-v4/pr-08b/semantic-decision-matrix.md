# PR-08B.1 — Ma trận quyết định xung đột ngữ nghĩa

Chỉ phân tích, không sửa gì. Không giải conflict, không sửa source, sandbox hay repo gốc (trừ 2 file báo cáo mới). Không commit, push, merge, rebase. Không gọi provider live.

## 0. Bối cảnh

| Mục | Giá trị |
|---|---|
| Sandbox | `/tmp/parrotgo08a-sandbox.CqgiHF/repo`, nhánh `integration-pr08a` = `c83a540` + `a789023` (PR-07E), đang merge `MERGE_HEAD=37dc65a` |
| Base | `a013779` |
| File unmerged | `.gitattributes`, `src/core/nodes/persistence.py`, `src/db/sqlite_manager.py`, `driver_address.py`, `map_resolver.py`, `vietmap_v4.py` |
| `a789023` | không chạm 6 file trên |
| Cảnh báo `origin/main is not a valid attribute name` | do marker conflict nằm trong `.gitattributes`; hết khi giải file này |

**Hai hướng thay đổi chính của main `37dc65a`:**
- phục vụ **toàn quốc** (`VIETNAM_PROVINCES`, `SERVICE_LABEL="toàn quốc Việt Nam"`);
- `booking_outcome` tính trong transaction; `map_budget` 6 request/target (vượt → `TimeoutError`); `has_place_reference` / `place_name_key`; AddressBridge; NLU `model_v2`; `address_progress`.

**Hướng của feature:** an toàn địa chỉ PR-06M:
- `verify_result`, `unverified_detail`;
- guard `address_unverified` → `operator_required`;
- `decide` / `distinguish` cho catalog;
- guard đường Huế, probe xung đột thành phố (giả định **phục vụ miền Bắc**);
- metric handoff.

## 1. Tóm tắt phân loại

| # | File / khối | Phân loại | Đề xuất mặc định |
|---|---|---|---|
| 1 | `.gitattributes` | AUTO_RESOLVABLE | giữ cả hai khối (đường dẫn rời nhau) |
| 2 | `persistence.py` | AUTO_RESOLVABLE | A: kết quả main + guard PR-06M áp sau |
| 3 | `sqlite_manager.py` | AUTO_RESOLVABLE | A: metric feature + `{**outcome, booking_id}` của main |
| 4a | `driver_address.py` helper | AUTO_RESOLVABLE | giữ `_provider_place_name` và `has_place_reference` |
| 4b | `driver_address.py` readback | **NEEDS_OWNER_DECISION** | A: điều kiện main **và** không `keep_provider` khi bật cờ |
| 5 | `vietmap_v4.py` chọn candidate | AUTO_RESOLVABLE (kèm test), chủ dự án xác nhận | A: bộ lọc main trước, `decide` feature sau |
| 6 | `map_resolver.py` | **NEEDS_OWNER_DECISION** | phụ thuộc Q1 (vùng phục vụ); mặc định A nếu toàn quốc |
| 7 | Ngoài 6 file (`state_reducer`, `templates`, test PR-06M, budget) | **NEEDS_MORE_EVIDENCE** | chạy suite sau merge thử, quyết định theo Q1/Q4/Q5 |

## 2. Phân tích từng file

### 2.1 `.gitattributes` (add/add)

- **Feature:** 4 dòng `-whitespace` cho CSV bằng chứng (PR-07C).
- **Main:** `src/addressbridge/resources/**/*.json|*.csv|*.txt text eol=lf`, `manifest.json text eol=lf`.
- **Invariant:** SHA bằng chứng của 4 CSV không đổi; tài nguyên AddressBridge dùng LF.
- **Phương án:** A, nối hai khối, khối feature trước. Không có B/C hợp lý.
- **Ảnh hưởng:** không DB/API/booking. Kiểm: `git check-attr whitespace text eol` trên 4 CSV và một file `src/addressbridge/resources/...`; `git diff --check` = 0; SHA 4 CSV khớp bảng PR-07C.

### 2.2 `src/core/nodes/persistence.py` (`persistence_node`)

- **Base:** `return {booking_id, booking_status, is_terminal, persistence_error}`.
- **Main:** `return {**{k: v for k, v in result.items() if k != 'booking_id'}, ...}`, chuyển tiếp `booking_outcome` và các trường khác từ `create_booking`.
- **Feature:** `out = {...}`, rồi nếu `address_verification_block` thì đặt `operator_required`, không terminal booked.
- **Invariant:**
  - booking chưa xác minh không bao giờ báo "booked";
  - chỉ báo thành công sau commit;
  - `booking_outcome` của main phải tới UI.

| Phương án | Diff cấp hàm | Ưu | Rủi ro |
|---|---|---|---|
| **A (mặc định)** | `out = {**{k:v for k,v in result.items() if k!='booking_id'}, 'booking_id':…, 'booking_status':…, 'is_terminal':…, 'persistence_error':…}`; sau đó khối PR-06M sửa `out`; `return out` | giữ cả hai | cần chắc khối guard ghi đè `booking_status` / `is_terminal` **và** `booking_outcome` nếu main đặt nó là "booked" |
| B | bản main + chèn guard trước `create_booking` (không ghi DB khi unverified) | không tạo bản ghi | đổi hành vi PR-06M (hiện ghi `operator_required` để operator xử lý) |
| C | bản feature + thêm `booking_outcome` thủ công | ít đổi | dễ sót trường mới của main |

- **Ảnh hưởng:** không đổi schema/API. Booking: guard phải thắng. Rollback: `git merge --abort` trong sandbox.
- **Test:**
  - `test_address_safety_pr06m` (unverified → `operator_required`);
  - test `booking_outcome` của main (`test_booking_nationwide`, `test_booking_result.cjs`);
  - test mới: unverified + main trả `booking_outcome` → không có "booked".

### 2.3 `src/db/sqlite_manager.py` (`create_booking`)

- **Main:** `payload_hash` và cấp `booking_id` / `booking_outcome` trong transaction; `return {**outcome, "booking_id": booking_id}`.
- **Feature:** sau commit, nếu `booking_status=="operator_required"` thì `handoff_metrics.record(...)`; `return {"booking_id": booking_id}`.
- **Invariant:**
  - metric chỉ ghi sau commit, và lỗi metric không làm hỏng booking;
  - idempotency theo `payload_hash` của main;
  - commit lỗi vẫn thử lại được.
- **A (mặc định):** giữ thân transaction của main; sau commit chạy khối metric feature; `return {**outcome, "booking_id": booking_id}`.
- **B/C:** không có lợi thế.
- **Rủi ro:** nhánh idempotent-replay của main (trả bản ghi cũ) có thể ghi metric **lần hai**. Cần ràng buộc metric chỉ chạy khi thực sự insert mới.
- **Test:**
  - test PR-03 handoff metrics;
  - test idempotency của main;
  - test mới: replay cùng payload `operator_required` → metric đếm 1.
- **Ảnh hưởng:** không đổi schema.

### 2.4 `src/services/maps/driver_address.py`

**Conflict 1 (helper):** `_provider_place_name` (feature) và `has_place_reference` / `place_name_key` (main) độc lập → giữ cả hai. AUTO.

**Conflict 2 (tên đọc lại cho khách, `result_to_driver_address`):**
- **Main:** dùng `requested_name` của khách khi `place_name_key` trùng, hoặc tên đường neo (`anchor`) nằm trong yêu cầu.
- **Feature (khi bật `ADDRESS_VERIFICATION_ENABLED`):** giữ tên provider (`keep_provider`) nếu yêu cầu không có chữ, hoặc số nhà khớp; ngược lại dùng tên khách.
- **Invariant:** không đọc lại cho khách một địa chỉ khác nơi xe sẽ đến (PR-06M), và không đọc tên chỉ có số nhà.
- **Lưu ý:** hai bên dùng chung tên biến `requested` với nghĩa khác (main: normalized `requested_name`; feature: chuỗi gốc). Khi gộp phải đặt tên riêng.

| Phương án | Quy tắc | Ưu | Rủi ro |
|---|---|---|---|
| **A (mặc định)** | `use_customer = main_condition and not (flag and keep_provider)` | an toàn nhất: chỉ dùng tên khách khi cả hai bên đồng ý | đọc tên provider nhiều hơn main (khách có thể thấy lạ) |
| B | main, cộng guard: khi bật cờ và số nhà provider ≠ số nhà khách thì dùng tên provider | gần UX của main | logic thứ ba, cần test riêng |
| C | feature, gọi `place_name_key` để so khớp | giữ PR-06M nguyên vẹn | bỏ cải tiến anchor của main |

- **Ảnh hưởng:** chỉ văn bản xác nhận; không DB/API.
- **Test:** test readback PR-06M; `test_addressbridge_booking`, `test_booking_nationwide` (readback); bảng mới: {số nhà khớp/không} × {tên trùng/anchor/khác} × cờ on/off.

### 2.5 `src/services/maps/vietmap_v4.py` (chọn candidate)

- **Main:**
  - `original = metadata.get('original_input') or query`; `city = explicit_province(...)`;
  - lọc `VIETNAM_PROVINCES` và city;
  - `places = [c for c in candidates if has_place_reference(c)]`, rỗng → `need_place`;
  - ưu tiên trùng tên chính xác với `requested_place_name`;
  - không có city mà nhiều tỉnh → AMBIGUOUS `city`;
  - kiểm sau Place (thiếu tỉnh → city; lệch city → city);
  - `_fetch_json` gọi `map_budget.consume()`.
- **Feature:** `selected = candidates[0]`; khi bật cờ, `decide(query, candidates)`: `none` → NOT_FOUND, `distinguish` → AMBIGUOUS; `_EVAL_REQUEST_BUDGET` (auto-merge cạnh `map_budget`).
- **Invariant:** không chọn candidate sai tỉnh/sai thực thể con; ngân sách request đúng.

| Phương án | Diff | Ưu | Rủi ro |
|---|---|---|---|
| **A (mặc định)** | lọc của main → nếu cờ bật, `decide(query, places)` (thay vì `candidates`) → nhánh `exact` / `city` của main → `selected` | cả hai lớp an toàn | `decide` thấy ít candidate hơn → số case `distinguish` có thể đổi; cần chạy lại eval offline |
| B | main + `decide` chỉ sau khi đã chọn `selected` (kiểm xác nhận) | ít thay đổi luồng | mất khả năng hỏi `distinguish` khi nhiều nhánh |
| C | feature + bộ lọc tỉnh của main | — | mất `need_place` / `exact` |

- **Budget:** đếm `_EVAL_REQUEST_BUDGET` và `map_budget` song song trong `_fetch_json`. Thứ tự đề xuất: kiểm eval budget trước (lỗi rõ), rồi `map_budget.consume()`.
- **Test:** `test_booking_nationwide`, `test_robustness_tool`, PR-06M `decide`, `tests/test_address_eval.py` (budget).

### 2.6 `src/services/maps/map_resolver.py` (3 khối)

| Khối | Main | Feature |
|---|---|---|
| 1. Vùng / query | `VIETNAM_PROVINCES`; `query = raw` + `address_city` (từ `explicit_city`, `meta['address_city']` hoặc slot đã xác nhận) | guard đường Huế; probe xung đột thành phố theo `NORTHERN_PROVINCES` |
| 2. Catalog nhiều nhánh | AMBIGUOUS `city` khi candidate local thuộc nhiều tỉnh | `distinct_local` → `distinguish`; `city_conflict` |
| 3. Resolve | `metadata={'original_input': raw}`; NOT_FOUND / `need_place` → thử query rút gọn; bỏ xử lý AMBIGUOUS cho kind `city`/`need_place`/`need_ward` | vòng `search_queries`, `child_rejections`, provenance bị loại, guard `decide` / `unverified_detail` |

**Invariant:**
- không đặt xe sai tỉnh;
- không chấp nhận thực thể con / đường trùng tên ở thành phố khác;
- lỗi provider rõ ràng;
- tổng request ≤ budget.

| Phương án | Mô tả | Ưu | Rủi ro |
|---|---|---|---|
| **A (mặc định nếu Q1 = toàn quốc)** | khung main (toàn quốc, `address_city`, fallback). Thêm guard PR-06M: `child_rejections`, `unverified_detail`, `decide` trên kết quả cuối. Đổi probe xung đột thành phố thành "tỉnh khách nói ≠ tỉnh kết quả" (dùng `VIETNAM_PROVINCES`, không dùng `NORTHERN_PROVINCES`). Guard Huế giữ theo tên tỉnh. Catalog: nếu nhiều tỉnh → `city` (main), nếu cùng tỉnh nhiều nhánh → `distinguish` (feature) | an toàn + toàn quốc | khối lượng sửa lớn nhất; cần đếm request worst-case |
| B (main + guard tối thiểu) | main, chỉ thêm `unverified_detail` / `decide` cuối | ít rủi ro merge | mất probe xung đột thành phố và `child_rejections` (hồi quy PR-06M test 6, 5) |
| C (feature + tương thích main) | giữ phục vụ miền Bắc; nhận `address_city` / `original_input` | giữ hành vi pilot | mâu thuẫn chính sách toàn quốc; test `test_booking_nationwide` fail |

**Budget worst-case (A):** feature `search_queries` (≤ N query) + probe city + fallback của main. Mỗi query Vietmap v4 là search + place (2 request), nên với limit 6 chỉ đủ khoảng 3 query, sau đó `TimeoutError`. Cần đo bằng mock đếm request (Q4).

- **Ảnh hưởng:** không đổi schema/API; hành vi khách đổi theo Q1. Rollback: `git merge --abort`.

## 3. Xung đột ngữ nghĩa ngoài 6 file (đã auto-merge)

| Chỗ | Rủi ro | Bằng chứng cần |
|---|---|---|
| `tests/test_address_safety_pr06m.py::test_6b` ("Vincom Thủ Đức, TP.HCM" → `out_of_area`) | sai dưới chính sách toàn quốc; main `test_no_province_is_not_out_of_area` khẳng định ngược hướng | Q1; nếu toàn quốc thì đổi kỳ vọng (cần duyệt vì là sửa assertion) |
| `test_6` (Nội Bài + "TP.HCM" → conflict `stated="Hồ Chí Minh"`) | vẫn đúng nếu probe tổng quát hóa | chạy sau merge |
| `tests/test_voice_upgrade.py` | main bỏ case `None` khỏi parametrize, feature giữ | xem kết quả auto-merge |
| `src/services/templates.py` | main viết lại `out_of_area` toàn quốc + `bridge_*`, `no_progress`, `human_handoff`; feature thêm `unverified_detail` | kiểm text không còn nhắc "miền Bắc" |
| `src/core/nodes/state_reducer.py` | main `address_progress.advance` → `support` sau 3 lượt; feature đếm retry PR-06 → handoff. Có thể chuyển operator **2 lần** hoặc metric đếm đôi | Q5; test chuỗi 3 lượt sai địa chỉ |
| `map_budget` (limit 6, `TimeoutError`) | `TimeoutError` được map thành lỗi provider hay timeout? Có lẫn với PR-06I scoring `PROVIDER_FAILURES`? | Q4; test đếm request |
| `src/config.py`, `.env.example` | cờ mới của main + `ADDRESS_VERIFICATION_ENABLED` / eval của feature | kiểm trùng key, giá trị mặc định |
| `docs/REPO_GUIDE.md`, `docs/AGENT_RESILIENCE.md` | nội dung chồng | đọc lại sau merge |

## 4. Câu hỏi chỉ chủ dự án trả lời được

1. **Q1 — Vùng phục vụ:** pilot V4.1 chạy **toàn quốc** (main) hay **miền Bắc** (feature)? Quyết định khối 1–2 `map_resolver`, test 6b và template `out_of_area`.
2. **Q2 — Đọc lại địa chỉ:** khi tên khách nói khác tên provider (số nhà lệch), đọc tên **provider** (A, an toàn) hay **khách** (main)?
3. **Q3 — Catalog nhiều nhánh:** cùng tỉnh, nhiều chi nhánh: hỏi `distinguish` (feature); khác tỉnh: hỏi `city` (main). Đồng ý tách như vậy?
4. **Q4 — Ngân sách request:** giữ limit 6/target của main (có thể cắt query dự phòng PR-06M) hay nâng (ví dụ 8)? Đổi cấu hình cần phê duyệt.
5. **Q5 — Chuyển operator:** khi cả `address_progress` (3 lượt) và retry PR-06 cùng kích hoạt, nguồn nào là chuẩn? Đề xuất: một lần handoff, metric đếm 1.
6. **Q6 — Sửa test 6b:** nếu Q1 = toàn quốc, cho phép đổi kỳ vọng `out_of_area` → `SUCCESS`/`AMBIGUOUS` (là sửa assertion)?

## 5. Thay đổi chính xác sau khi được duyệt (trong sandbox, không phải repo gốc)

1. `.gitattributes`: bỏ marker, giữ khối feature, rồi khối main.
2. `persistence.py`: phương án 2.2 A; guard ghi đè cả `booking_outcome`.
3. `sqlite_manager.py`: phương án 2.3 A; metric chỉ khi insert mới.
4. `driver_address.py`: giữ cả hai helper; readback theo Q2; đổi tên biến `requested` để không trùng nghĩa.
5. `vietmap_v4.py`: phương án 2.5 A; thứ tự budget: eval trước, rồi `map_budget`.
6. `map_resolver.py`: theo Q1/Q3/Q4 (mặc định A).
7. Ngoài 6 file: chỉnh theo Q5/Q6. Không sửa assertion khác.
8. `git diff --check`, chạy toàn bộ suite, Node, báo cáo PR-08B.2; **không commit** nếu chưa được duyệt.

## 6. Ma trận test sau giải conflict (offline: `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, SQLite trong `.tmp/`)

| Khu vực | Test hiện có | Test mới cần |
|---|---|---|
| Persistence / booking | `test_address_safety_pr06m`, `test_booking_nationwide`, `test_booking_result.cjs`, test PR-03/04 | unverified + `booking_outcome` → không booked; replay → metric 1 |
| Readback | PR-06M readback, `test_addressbridge_booking` | bảng số nhà × tên × cờ |
| Vietmap chọn candidate | `test_robustness_tool`, `test_booking_nationwide`, test `decide` | `decide` trên `places` đã lọc |
| Resolver | PR-06M test 5/6/6b, `test_latency_optimization`, `test_voice_upgrade` | probe tỉnh toàn quốc; catalog cùng tỉnh vs khác tỉnh |
| Budget | `tests/test_address_eval.py` | đếm request worst-case ≤ limit; `TimeoutError` → lỗi rõ ràng |
| Reducer | test `address_progress` của main, retry PR-06 | 3 lượt sai → 1 handoff |
| NLU / AddressBridge | `test_model_understanding`, `test_addressbridge_booking` | — |
| Toàn bộ | full pytest + Node `tests/*.cjs` | so với nền: feature 855 pass |

## 7. GO/NO-GO

- **Giải conflict tự động (mục 1–4a):** GO sau khi duyệt.
- **`vietmap_v4.py`:** GO có điều kiện (xác nhận A).
- **`driver_address` readback, `map_resolver`, reducer, test 6b:** NO-GO cho tới khi có trả lời Q1–Q6.
- **Merge/push/staging:** NO-GO.
