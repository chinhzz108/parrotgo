# PR-06 — Các lỗi địa chỉ đã sửa

Thời điểm: 16/10/2026 02:48 (UTC+7). HEAD `a013779` + PR-01..05 chưa commit + file người dùng (giữ nguyên). Mọi thay đổi hành vi nằm sau cờ `ADDRESS_VERIFICATION_ENABLED` (mặc định `true`; `false` = hành vi trước PR-06).

## Audit (vị trí thật trong code)

| Lỗi | Vị trí | Bằng chứng |
|---|---|---|
| Mất số nhà/ngách | `map_resolver.resolve_address_update` gọi `simplify_search_address(raw)` rồi chỉ gửi bản rút gọn tới provider | `driver_address.py:16` xóa số đầu chuỗi |
| Chọn `candidates[0]` | `vietmap_v4.resolve` (`selected = candidates[0]`); nhánh legacy/mock `AMBIGUOUS` trong `map_resolver` lấy phần tử đầu rồi trả `SUCCESS` | đọc code + test đỏ |
| AMBIGUOUS → SUCCESS | Cùng nhánh legacy ở trên | "Đại học Thương Mại" (2 cơ sở) tự chọn Cơ sở 1 |
| Đọc lại mất tên POI | `driver_address.result_to_driver_address`: `name = result.name or components.street` khi provider không có trường `name` | "Bệnh viện 108" → "Trần Hưng Đạo, Bạch Đằng" |
| Không chuyển hỗ trợ khi địa chỉ không xác minh được | `state_reducer`: `slot_retry_counts` chỉ được reset, **không bao giờ tăng**; mỗi lần nói lại địa chỉ là "edit" nên reset bộ đếm lỗi | probe: 4 lần hỏi cùng câu, không offer hỗ trợ |

Lời đọc địa chỉ do `templates.render_template_by_action` (`confirm_slots`/`clarify_address`) dựng từ `slot.formatted`; `response_planner` chỉ chia đoạn, không đổi nội dung.

## Thay đổi

1. **Giữ chi tiết truy vấn** (`address_verification.search_queries`, `map_resolver`): thử theo thứ tự lời khách nguyên văn → bản bỏ cụm cổng/sảnh → bản rút gọn; chỉ chuyển sang truy vấn sau khi `NOT_FOUND`. `slot.raw` giữ lời khách. `resolution_provenance` (trường có sẵn) ghi `search_queries`, `house_number`, `house_number_verified`. Số nhà chỉ "verified" khi provider trả đúng số; khớp tên đường không đủ.
2. **Xác minh ứng viên** (`address_verification.decide`, dùng trong `vietmap_v4.resolve` và nhánh legacy): loại ứng viên mâu thuẫn **loại POI** (bệnh viện ↔ nhà thuốc/tiệm), **số nhà** khác, hoặc **tên** không khớp (`ADDRESS_NAME_MATCH_MIN`). Phần đuôi hành chính và phường/quận là bằng chứng phụ để phân biệt trùng tên. Thứ tự provider chỉ để phân định khi bằng nhau. Điểm là heuristic chồng lấp token, không phải xác suất.
3. **AMBIGUOUS**: không ứng viên tương thích → `NOT_FOUND`/`not_found`. Nhiều ứng viên chênh điểm < `ADDRESS_AMBIGUITY_MARGIN` → `AMBIGUOUS` kind `distinguish`, hỏi một câu bằng template `clarify_ab` có sẵn (chỉ dùng tên/khu vực trong state). Một ứng viên nổi bật → giữ luồng đọc lại xác nhận hiện có. Sau `ADDRESS_MAX_CLARIFY_ROUNDS` (3) vòng không xác minh được → `awaiting_support_choice` có sẵn (khách chọn tổng đài viên → `human_handoff`).
4. **Đọc lại tên địa điểm** (`driver_address`): khi provider không có `name`, dùng đoạn đầu `formatted` **của provider**. Không bao giờ đọc lại một tên chỉ có số; giữ tên provider khi nó đã chứa số nhà của khách. Cổng khách nói nhưng provider không xác minh → ghi chú tài xế "Lối vào khách nói: … (chưa xác minh)", `gate_resolved=False`, không đưa vào địa chỉ xác nhận.
5. **Template** `distinguish` → `_render_address_clarification(..., "ab")` có sẵn.

## File

`src/services/address_verification.py` (mới); `src/services/vietmap_v4.py`, `src/services/map_resolver.py`, `src/services/driver_address.py`, `src/services/templates.py`, `src/core/nodes/state_reducer.py` (đếm vòng làm rõ địa chỉ), `src/config.py` (4 cấu hình); `.env.example`, `docs/REPO_GUIDE.md`; test: `tests/test_address_reliability.py` (mới, 23), `tests/test_candidate_filter.py` và `tests/test_address_eval.py` (2 test hành vi cũ chạy với cờ tắt, giữ nguyên assertion, kèm 1 test mới cho cờ bật).

Không đổi state schema, SessionRunner, LangGraph, persistence, transaction guard, STT/TTS, LiveKit, SQLite, NLU hay provider.
