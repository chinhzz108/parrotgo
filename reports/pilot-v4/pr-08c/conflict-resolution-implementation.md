# PR-08C — Giải 6 conflict theo chính sách đã phê duyệt (Q1–Q6)

Chỉ làm trong sandbox `/tmp/parrotgo08a-sandbox.CqgiHF/repo`, nhánh `integration-pr08a` = `c83a540` + `a789023` (PR-07E), đang merge `37dc65a`.

- Không commit, push, rebase hay deploy. Thay đổi chỉ được **stage** trong sandbox để tính tree SHA.
- Repo gốc (`c83a540`), remote, stash và `.env` giữ nguyên.
- Không gọi Phoenix hay Vietmap.

## 0. Tiền kiểm

| Mục | Kết quả |
|---|---|
| Sandbox | có; `MERGE_HEAD=37dc65a`; 6 file unmerged đúng như PR-08A/08B/08B.1 |
| Backup `~/parrotgo-backups/pr08b-20261016` | 4 file. SHA-256 ghi lúc bắt đầu và kiểm lại cuối phiên: không đổi. Backup gốc `/tmp/parrotgo08a-backup.l9BeDD` vẫn còn |
| Báo cáo đã đọc | PR-08A (`integration-conflicts`, `-plan`, `-regression`), PR-08B (`conflict-resolution`, `integration-regression`, `remaining-risks`), PR-08B.1 `semantic-decision-matrix.md` |
| Bản sao 6 file còn marker conflict | scratchpad của phiên, `pr08c/pre/` (ngoài repo) |
| Môi trường sandbox | `.venv` là symlink tới venv của repo gốc, để wrapper `run_exploratory_live.sh` tìm thấy Python. File này untracked và không stage |

## 1. Cách giải từng conflict

Không file nào chọn nguyên ours/theirs.

| # | File | Cách giải | Giữ từ main | Giữ từ feature |
|---|---|---|---|---|
| 1 | `.gitattributes` | Nối hai khối | LF cho tài nguyên AddressBridge | `-whitespace` cho đúng 4 CSV bằng chứng |
| 2 | `src/core/nodes/persistence.py` | `out = {**result trừ booking_id, booking_id, booking_status, is_terminal, persistence_error}`, rồi áp guard PR-06M | chuyển tiếp `booking_outcome` và mọi trường do `persist_turn` trả về | địa chỉ chưa xác minh → `operator_required`, `booking_id=None`, không terminal |
| 3 | `src/db/sqlite_manager.py` | `return {**outcome, "booking_id": ...}`; metric chạy sau commit | cấp `booking_id`/`booking_outcome` trong transaction; `payload_hash` tính trong transaction; nhánh replay | metric `handoff_intent_persisted`, **chỉ khi chuyển sang** `operator_required` (Q5). Đọc thêm cột `booking_status` sẵn có trong cùng SELECT; không đổi schema |
| 4a | `src/services/driver_address.py` (helper) | Giữ cả hai | `has_place_reference` | `_provider_place_name` |
| 4b | `driver_address.py` (đọc lại địa chỉ) | Q2 (xem dưới) | `place_name_key`, khớp anchor tên đường | đọc lại số trần bị chặn; giữ tên provider khi số nhà đã khớp |
| 5 | `src/services/vietmap_v4.py` | Bộ lọc của main → `decide()` của feature trên `places` | lọc tỉnh VN, lọc city, `need_place`, ưu tiên `exact`, nhiều tỉnh → `city` | `decide` → `none`→NOT_FOUND, `distinguish`→AMBIGUOUS, `house_number_verified`; nhánh `selected_candidate` |
| 6 | `src/services/map_resolver.py` | Khung main + guard PR-06M; probe xung đột thành phố tổng quát hóa | `query = raw` + `address_city`, `original_input`, fallback rút gọn, AMBIGUOUS `city` khi catalog khác tỉnh, bỏ qua `city`/`need_place`/`need_ward` | guard đường Huế, `search_queries`, `child_rejections`, provenance bị loại, `decide` cho AMBIGUOUS, `verify_result`, ghi chú cổng, `city_conflict` |

### Q2: quy tắc đọc lại địa chỉ (`result_to_driver_address`)

Áp dụng khi chi tiết đã bị bỏ để tìm kiếm và cờ `ADDRESS_VERIFICATION_ENABLED` bật. Chỉ thay tên provider bằng tên khách nói khi **đủ cả 4 điều kiện**:

1. `place_name_key` bằng nhau, **hoặc** anchor tên đường khớp mà `keep_provider` không áp dụng;
2. **không** mâu thuẫn số nhà hoặc ngõ/ngách giữa câu khách nói và tên provider;
3. tên khách có chữ (không phải số trần);
4. nếu chỉ khớp theo anchor (không bằng key): tên provider không chứa sẵn số nhà của khách.

Nếu không đủ, giữ tên của provider, `requires_confirmation=True` (hỏi lại).

Tầng trên, `verify_result`, vẫn chặn `house_number_conflict`/`alley`/`entity` trước khi đọc lại, nên mâu thuẫn số nhà hoặc POI sẽ thành `unverified_detail` hoặc `not_found`, không bao giờ được xác nhận. Khi cờ tắt, hành vi giống hệt main.

## 2. Thay đổi ngoài 6 file, cần cho Q1/Q4/Q5

| File | Thay đổi | Lý do |
|---|---|---|
| `src/config.py`, `.env.example` | Thêm `SERVICE_AREA_PROVINCES` (mặc định rỗng = toàn quốc) | Q1: phạm vi nhận booking là cấu hình pilot, tách khỏi phạm vi tìm kiếm |
| `src/services/service_area.py` | `serviceable_provinces()` (tên sai bị bỏ qua, fail closed); `service_province_names()`, `service_label()`; `in_service_area` dùng phạm vi pilot; `coverage_answer` dùng phạm vi pilot | Q1 |
| `src/services/qa_dispatcher.py`, `src/services/templates.py` (`out_of_area`), `src/web/routes/sessions.py` (2 chỗ), `src/web/routes/livekit.py`, `src/livekit_agent.py` | Văn bản phạm vi lấy từ `service_label()`. Cấu hình rỗng cho kết quả giống hệt main | Không để bot hứa "toàn quốc" khi pilot chỉ nhận một số tỉnh |
| `src/services/vietmap_v4.py`, `map_resolver.py` | Kết quả `out_of_area` sau khi đã định vị có `location_resolved=True`, `service_area_allowed=False` | Q1: tìm thấy địa điểm khác với địa điểm được phục vụ |
| `src/services/map_budget.py` | `BudgetExhausted(TimeoutError)` | Q4: tách lỗi hết ngân sách khỏi timeout thật; caller cũ bắt `TimeoutError` vẫn chạy |
| `src/services/map_resolver.py` | Mọi lần thử (query cụ thể, fallback, probe) dùng chung ngân sách. Hết ngân sách → `API_ERROR` + `clarification_kind=request_budget_exhausted`, giữ `raw`, không ném exception. Có ranh giới trong vòng tìm, ở probe và ở `resolve_address_update` | Q4 |

## 3. Test được cập nhật vì main đổi tiền đề (không nới assertion)

| Test | Trước | Sau | Lý do |
|---|---|---|---|
| `test_address_safety_pr06m::test_6b_*` | "Vincom Thủ Đức, TP.HCM" → `out_of_area` khi chưa tìm | (a) `test_6b_stated_city_alone_is_not_out_of_area`: tìm kiếm có chạy; không trả `out_of_area`; không cho phép booking. (b) `test_6b_pilot_scope_keeps_a_located_place_out_of_area`: pilot 7 tỉnh, địa điểm ở HCM đã định vị → `out_of_area`, `service_area_allowed=False` | Q6: đổi đúng theo chính sách phạm vi; giữ test riêng cho phạm vi pilot |
| `test_address_reliability::test_flag_off_keeps_legacy_first_candidate` | cờ tắt, "Bệnh viện Bạch Mai" → chọn `pharmacy` (ứng viên đầu) | cờ tắt, "Bạch Mai" (không khớp chính xác) → `pharmacy`; thêm khẳng định: "Bệnh viện Bạch Mai" → `hospital` | Main (`37dc65a`) cho tên khớp chính xác thắng cả trên luồng cũ. Ý định "cờ tắt = không xác minh" vẫn được kiểm |
| `test_address_eval::test_resolver_stage_end_to_end_on_mock_providers` | r2: `retrieval_miss` + cờ `query_dropped_house_number` | r2: số nhà có trong query provider, không gắn cờ, không phải `retrieval_miss`. Thêm `test_detector_flags_a_query_that_dropped_the_house_number` (kiểm trực tiếp bộ phát hiện) | Main tìm bằng `raw` nên luồng cũ không còn làm mất số nhà; bộ phát hiện vẫn có test dương và test âm |

Test mới: `tests/test_pr08c_integration.py`, gồm 20 test cho Q1–Q5 và guard booking. Kiểm bằng đột biến: bỏ từng quy tắc thì test tương ứng fail (chi tiết ở `integration-regression.md`).

## 4. Tree

- Tree tích hợp (index đã stage, chưa commit): `ed95b51905a712d867542012b02c54aeceb38e20`.
- Báo cáo PR-08A/08B/08C trong sandbox **không** nằm trong tree này (untracked).
