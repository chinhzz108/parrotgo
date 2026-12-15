# PR-06M: Address verification safety

Thời điểm: 16/10/2026 11:19 (UTC+7). Tên file: `2026-10-16-1119-pr06m-address-safety.md`.

## Yêu cầu và mục tiêu

Ngăn ParrotGo xác nhận hoặc tạo booking từ địa chỉ mà chi tiết thiết yếu (số nhà, ngõ/ngách, thực thể) chưa được xác minh. Sửa các lỗi chứng minh trong run live `exploratory-live-02-development`: cli-fake, Lotte Center/Lotte Mart, ngõ/ngách, Vincom, Nguyễn Huệ/Huế, Nội Bài/TP.HCM. Không đổi provider, không refactor LangGraph, không gọi live, không commit.

## Hành vi trước và sau

**Trước (cờ bật):**
- Fallback bỏ số nhà vẫn có thể cho ra `SUCCESS`, đọc lại số nhà của khách trên pin khác.
- Cửa hàng bên trong được coi là tòa nhà.
- Số hẻm/ngách bị coi là số nhà mặt phố.
- Catalog lấy chi nhánh đầu.
- "Nguyễn Huệ" bị coi là Huế.
- Tỉnh mâu thuẫn bị từ chối ngay.
- Khách nói "đúng" là đủ để booking.

**Sau (cờ bật):**
- Mọi kết quả được kiểm theo lời khách nguyên văn bằng trường của provider. Chưa xác minh → `unverified_detail` (hỏi mốc / tổng đài viên). Mâu thuẫn → `not_found`.
- Thực thể con, cặp ngõ/ngách, xung đột dấu, xung đột tên đường đều được kiểm.
- Catalog nhiều chi nhánh → hỏi phân biệt.
- Huế-trong-tên-đường không còn là tỉnh.
- Tỉnh mâu thuẫn với địa danh có trong vùng → hỏi xác nhận.
- Guard booking ở `address_ready` và `persistence_node`.

**Cờ tắt:** resolver giữ hành vi cũ.

## File/module đã thay đổi

- `src/services/address_verification.py`: `alleys`, `street_name`, `accent_conflicts`, `is_child_entity`, `city_is_street_word`, `verify_result`; `assess` có thêm `alley_verified` và các lý do loại.
- `src/services/map_resolver.py`: guard thành phố, thăm dò tỉnh mâu thuẫn, catalog `distinguish`, verdict `none` → `not_found`, ghi nhận thực thể con, guard cuối và provenance.
- `src/services/templates.py`: template `unverified_detail`.
- `src/core/validators.py`: `address_unverified`, `addresses_verified`; `address_ready` dùng guard.
- `src/core/nodes/persistence.py`: không `booked` khi địa chỉ chưa xác minh → `operator_required`.
- `docs/REPO_GUIDE.md`: thêm dòng điểm sửa code PR-06M.
- Test: `tests/test_address_safety_pr06m.py` (24), `tests/fixtures/vietmap_live_replay_pr06l.json`; `tests/test_poi_catalog.py` ghim cờ tắt cho test hành vi cũ (assertion giữ nguyên).
- `reports/pilot-v4/pr-06m/`: `address-safety-fixes.md`, `live-artifact-replay.md` / `.json`, log đỏ/xanh, pytest.

## Quyết định kỹ thuật và lý do

- Sửa ở service và policy; reducer không đổi. Dùng trường có sẵn `resolution_provenance` để lưu verification, không đổi schema.
- Guard booking tôn trọng bản ghi verification kể cả khi cờ tắt sau đó (fail-safe).
- Không nới ngưỡng fuzzy; chỉ thêm điều kiện loại.
- Thăm dò tỉnh mâu thuẫn chỉ áp dụng với địa danh có loại POI, để không tốn request cho mọi địa chỉ ngoài vùng.

## Kiểm thử

- Đỏ trước: 15 failed / 9 passed.
- Xanh sau: 24 passed.
- Regression địa chỉ/eval/gate/auth: 121 passed.
- Toàn suite `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06m-full2`: **840 passed, 0 failed, 0 skipped**.
- Replay offline 6 ca: xác nhận sai 2 → 0, lựa chọn sai nghĩa 2 → 0, từ chối ngoài vùng sai 1 → 0. Hai ca chưa có response live.
- Không gọi mạng.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

- Cờ tắt: resolver không đổi.
- Cờ bật: hỏi lại hoặc handoff nhiều hơn khi provider không xác minh được số nhà, ngõ hay thực thể.
- Persistence có thêm nhánh `operator_required`.
- Không đổi API, DB schema, seed, `.env`, provider, checkpoint/fencing.

## Hạn chế còn lại và cách hoàn tác

- Production mặc định cờ tắt, nên chưa được bảo vệ.
- Các luật dựa trên heuristic chuỗi.
- ambiguous_city và conflict chưa có bằng chứng live.
- Tần suất hỏi lại trên dữ liệu thật chưa đo.

Hoàn tác:
1. Tắt cờ.
2. Hoặc khôi phục 5 file `src/` và `tests/test_poi_catalog.py` từ bản sao lưu `pr06m-before/` trong scratchpad của phiên; xóa test và fixture PR-06M.

Không dùng `git checkout`.
