# PR-06M — Address verification safety: các lỗi đã sửa

Không gọi Vietmap live. Không đổi provider, key, API, schema DB, migration, CSV ground truth, LangGraph reducer, checkpoint hay operator fencing (PR-04). Mọi hành vi mới của resolver chỉ chạy khi **`ADDRESS_VERIFICATION_ENABLED=true`**; mặc định production vẫn là `false` (xem "Rủi ro còn lại").

## Root cause từng lỗi

### 1. cli-fake: NOT_FOUND → fallback → SUCCESS (truy vết từ artifact live và code)

1. `resolve_address_update`: `search_queries(raw, simplified)` cho 2 truy vấn: nguyên văn (client gửi đi dạng "999999 đường Không Tồn Tại XYZ, Hà Nội") và **bản rút gọn bỏ số nhà** "đường Không Tồn Tại XYZ, Hà Nội".
2. Truy vấn 1: không có candidate tương thích, trả `NOT_FOUND`, nên chuyển sang truy vấn 2.
3. Truy vấn 2: `vietmap_v4.resolve` gọi `decide(query=bản rút gọn)`. Truy vấn rút gọn không còn số nhà, nên **không còn gì để kiểm số nhà** (D).
4. `assess` khớp tên: sau khi bỏ dấu, "Tồn" và "Tôn" đều thành `ton`, "đường" là từ chung → 3/4 token khớp ≥ 0,5. Mâu thuẫn tên đường (Nguyễn Xiển ≠ Không Tồn Tại XYZ) không được kiểm (G).
5. Place → `SUCCESS`. `result_to_driver_address` thấy truy vấn đã bị rút gọn nên lấy **tên khách** ("số 999999 đường Không Tồn Tại XYZ") ghép với phường của pin provider (A, 3.1).
6. Lỗi phụ (đã sửa): `house_number_verified` được tính lại từ chuỗi **vừa ghép bằng lời khách**, nên số nhà "tự xác minh" chính nó.

### 2. cli-building_floor: Lotte Center → Lotte Mart

Candidate duy nhất "Lotte Mart Hà Nội Center Phố Liễu Giai" có đủ token "lotte" và "center", nên được chọn. Không có khái niệm thực thể cha/con (F). Evaluator chỉ chấm theo tọa độ (cách 28 m).

### 3. cli-regional_word: hẻm 5 / ngách 12 → "5 Phố…", "12 Phố…"

`parse_address` chỉ lấy một cấp ngách/hẻm. `assess` không có khái niệm cặp (cấp, số). Các số nhà mặt phố 5 và 12 đi qua kiểm tra tên và được đưa làm lựa chọn phân biệt (E).

### 4. cli-generic_chain: "Vincom" → truy vấn chi nhánh Bà Triệu → cửa hàng bên trong

- Catalog trả 2 chi nhánh. Resolver lấy `local_candidates[0]` (Bà Triệu) rồi tra Vietmap cho chi nhánh đó. Kết quả có "Pedro…", "Mango…", là cửa hàng bên trong chi nhánh (3.3, F).
- Trong nhánh AMBIGUOUS, `decide` trả `none` nhưng kết quả AMBIGUOUS ban đầu vẫn được giữ nguyên.

### 5. cli-ambiguous_city: "đường Nguyễn Huệ" → ngoài vùng, 0 request

`_explicit_city` (`maps/normalization.py`) khớp hậu tố một từ "hue" → **Thừa Thiên Huế**. `explicit_province` có guard cho trường hợp này, còn `_explicit_city` thì không. Vì vậy ca bị từ chối ngoài vùng trước khi gọi provider (3.3).

### 6. cli-conflict: "sân bay Nội Bài, TP.HCM" → ngoài vùng

Tỉnh khách nói nằm ngoài vùng, nên resolver từ chối ngay, không kiểm địa danh có nằm trong vùng hay không (3.3).

## Sửa

| Bất biến | Thay đổi |
|---|---|
| A, B, D, I | `address_verification.verify_result(raw, result)`: kiểm **trường của provider** (name, formatted, hs_num, components) đối chiếu **lời khách nguyên văn**, trước khi ghép lời đọc lại. Kết quả: `verified` / `unverified` (số nhà, ngõ/ngách, thực thể chưa xác minh) / `rejected` (số nhà, tên đường mâu thuẫn; số ngõ bị đọc thành số nhà). Lưu trong `resolution_provenance` (trường có sẵn) |
| A, C, H | `map_resolver`: `unverified` → `AMBIGUOUS` / `unverified_detail`: không `formatted`, không `address_name`, chỉ giữ gợi ý tên provider để hỏi. `rejected` → `not_found`. Bỏ cách "tự xác minh" số nhà từ chuỗi đã ghép |
| B, I, J | `validators.address_ready` → `address_unverified`: bản ghi verification gần nhất khác `verified` thì **không bao giờ** sẵn sàng booking, kể cả khi `status=confirmed` (khách đã nói "đúng"). Áp dụng qua `check_is_ready_to_book` (reducer `confirm_booking`, `DashboardBooking.commit`) |
| J (phòng thủ) | `persistence_node`: nếu `booking_pending` mà có địa chỉ chưa xác minh → **không** `booked`; ghi `operator_required` với lời thoại rõ "chưa xác minh được… chuyển tổng đài viên", không trả `booking_id` |
| E | `alleys()` lấy mọi cặp (ngõ/ngách/hẻm/kiệt, số). Candidate phải chứa đủ các cặp mới được coi là xác minh. Số nhà của candidate trùng số ngõ/ngách mà khách không nói số nhà → `alley_as_house_number` (loại) |
| F | `is_child_entity`: tên khác đứng trước tên yêu cầu (Pedro/Mango/Nhà thuốc…), hoặc từ chen giữa không thuộc danh sách từ mô tả (Lotte **Mart** … Center) → thực thể con, không tương đương. Nếu chỉ tìm thấy thực thể con → `unverified_detail` (reason `entity`) |
| G | `accent_conflicts`: hai cách viết **cùng có dấu** nhưng khác dấu (so tập dấu, không phụ thuộc vị trí: hoà = hòa) → loại. Khách gõ không dấu vẫn khớp. `street_conflict`: "đường/phố X" của khách ≠ đường của candidate → loại |
| 3.2 | Không suy đoán category; chỉ dùng từ khóa có sẵn trong tên như trước |
| 3.3 | (a) Tên đường kết thúc bằng tên tỉnh một từ (Huế) không còn bị coi là tỉnh khách nói. (b) Tỉnh ngoài vùng + địa danh có loại POI → tra **riêng địa danh**; chỉ khi Vietmap trả kết quả trong vùng mới hỏi lại (`confirm_place`, ghi `city_conflict`), còn lại vẫn ngoài vùng. (c) Catalog có nhiều chi nhánh → `distinguish` giữa các chi nhánh, không lấy phần tử đầu. (d) Nhánh AMBIGUOUS mà `decide` trả `none` → `not_found` |
| Hỏi lại / handoff | `unverified_detail` được tính vào bộ đếm vòng sẵn có. Sau `ADDRESS_MAX_CLARIFY_ROUNDS` (3) → đề nghị hỗ trợ → `human_handoff` (luồng có sẵn, reducer không đổi) |

Template mới `unverified_detail` (`templates.py`) chỉ nêu tên provider đã trả và chi tiết khách nói, ghi rõ là **chưa xác minh**. Ví dụ: "Dạ em mới thấy Phố Tôn Đức Thắng trên bản đồ, em chưa xác minh được hem 5 ngach 12. Mình cho em một mốc gần đó, hoặc em chuyển tổng đài viên hỗ trợ mình nhé?"; ca Lotte: "…em chưa xác minh được tầng 30 tòa Lotte Center…". Ở bản này, cấp ngõ/ngách hiển thị dạng không dấu.

## File thay đổi

| File | Dòng (+/−) |
|---|---|
| `src/services/address_verification.py` | +141 / −1 |
| `src/services/map_resolver.py` | +66 / −10 |
| `src/services/templates.py` | +14 |
| `src/core/validators.py` | +19 |
| `src/core/nodes/persistence.py` | +15 / −2 |
| `tests/test_address_safety_pr06m.py` | mới, 24 test |
| `tests/fixtures/vietmap_live_replay_pr06l.json` | mới, chỉ dữ liệu provider từ artifact |
| `tests/test_poi_catalog.py::test_catalog_roundtrip_and_first_branch` | ghim cờ tắt; **assertion giữ nguyên** (theo tiền lệ PR-06) |

## Test đỏ trước, xanh sau

- **Trước sửa:** `tests/test_address_safety_pr06m.py`: **15 failed / 9 passed** (`red-before-fix.log`). 9 test pass là test hồi quy cần giữ xanh: ngoài vùng thật, số nhà mâu thuẫn, ngõ không đủ, khách gõ không dấu, không bịa category, handoff, cờ tắt.
- **Sau sửa:** **24 passed** (`green-after-fix.log`).
- Trước khi triển khai, 2 kỳ vọng test được điều chỉnh:
  - test 18: guard tôn trọng bản ghi verification cả khi tắt cờ (fail-safe);
  - test 6: `stated` theo `explicit_province`.
- Trong lúc làm, 2 fixture được sửa (không đổi assertion):
  - key replay phải là văn bản client thực sự gửi (bỏ "số");
  - phường trùng tên đường khiến resolver hỏi `need_place`.
- Regression địa chỉ, eval, gate, auth: 121 passed.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06m-full2`: **840 passed, 0 failed, 0 skipped** (`pytest-full.log`).
- Lần chạy đầu: 1 failed ở test catalog nêu trên, đã xử lý như trong bảng.

## Guard bảo vệ booking commit

1. Resolver không trả `SUCCESS` khi chi tiết thiết yếu chưa được xác minh. Slot ở `needs_clarification`, không có `requires_confirmation`, nên không thể "xác nhận" qua `confirm_slots`.
2. `address_ready` / `check_is_ready_to_book` từ chối mọi slot có bản ghi verification gần nhất khác `verified`, kể cả `status=confirmed`. Đây là điều kiện bắt buộc cho reducer `confirm_booking` → `booking_pending` và cho `DashboardBooking.commit`.
3. `persistence_node`: `booking_pending` + địa chỉ chưa xác minh → `operator_required`, không `booked`, không `booking_id`.

**Đường đã kiểm:**
- reducer (`confirm_booking`);
- dashboard (`DashboardBooking.commit` dùng `check_is_ready_to_book`);
- persistence (chuyển `booking_pending` thành `booked`).

**Chưa thấy đường nào khác** đặt `booked` mà không qua 3 điểm trên. Riêng đường CRM alias (địa chỉ đã lưu của khách) vẫn được tin cậy như trước và không đi qua `verify_result`.

## Những trường hợp sẽ hỏi lại nhiều hơn

- Khách nói số nhà mà Vietmap chỉ trả tên đường hoặc khu vực, không có `hs_num` hay số trong tên: trước đây đọc lại "số nhà + phường" để xác nhận, nay hỏi mốc hoặc đề nghị tổng đài viên. **Đây có thể là tình huống phổ biến** với dữ liệu thật; tần suất chưa đo.
- Khách nói ngõ/ngách mà provider không trả đúng cặp.
- Khách nói tòa nhà mà provider chỉ trả cửa hàng bên trong.
- Chuỗi có nhiều chi nhánh trong catalog.

## Rủi ro còn lại

- **Production mặc định `ADDRESS_VERIFICATION_ENABLED=false`**, nên các sửa đổi resolver **không** có hiệu lực ở production cho đến khi bật cờ; hành vi A02 cũ vẫn còn khi cờ tắt. Guard booking chỉ chặn được slot có bản ghi verification (tạo khi cờ bật).
- Các luật dựa trên heuristic chuỗi (danh sách từ mô tả, tên đường, tên tỉnh một từ) có thể sai với tên lạ. Đuôi thêm sau tên (chi nhánh) được cho phép, nên "Hồ Gươm Plaza" cho "Hồ Gươm" chưa bị coi là thực thể khác.
- Đề xuất 3.3(b) tốn thêm tối đa 2 request (Autocomplete + Place), chỉ với địa danh có loại POI và tỉnh ngoài vùng.
- Hành vi với dữ liệu live cho ambiguous_city và conflict **chưa có bằng chứng**: lần run live không gọi provider cho 2 ca này.
- Lời nhắc `unverified_detail` hiển thị cấp ngõ/ngách không dấu ("hem 5 ngach 12").
- Evaluator chưa có `entity_match` và chưa tách `out_of_area` khỏi hỏi lại (đề xuất 2–3 của review PR-06L; ngoài phạm vi).

## Rollback

1. Đặt `ADDRESS_VERIFICATION_ENABLED=false` để tắt mọi thay đổi resolver. Lưu ý guard booking vẫn tôn trọng các bản ghi đã tạo.
2. Hoàn tác code: khôi phục 5 file `src/` và `tests/test_poi_catalog.py` từ bản sao lưu trước PR-06M (scratchpad của phiên, thư mục `pr06m-before/`); xóa `tests/test_address_safety_pr06m.py` và fixture.

Không dùng `git checkout`: các file còn chứa thay đổi PR-01..06K chưa commit.

## GO/NO-GO cho PR-06N

**GO** cho PR-06N ở mức offline: có thể cải tiến evaluator (`entity_match`, tách `out_of_area`) và chuẩn bị một run exploratory mới để đo hành vi sau sửa.

**NO-GO** cho:
- bật `ADDRESS_VERIFICATION_ENABLED` ở production;
- mọi tuyên bố về độ chính xác thực tế.

Cả hai cần dữ liệu có nhãn người duyệt và đo tần suất hỏi lại hoặc handoff trên dữ liệu thật.
