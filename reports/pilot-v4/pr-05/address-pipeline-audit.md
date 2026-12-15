# PR-05 — Audit pipeline địa chỉ

Thời điểm: 16/10/2026 02:33 (UTC+7). HEAD `a013779` + PR-01..04 chưa commit (giữ nguyên). Chỉ đọc code; không sửa thuật toán production.

## Sơ đồ (code thật)

```mermaid
flowchart LR
  A[Audio] --> STT[Azure STT\nlivekit_agent / TranscriptSegments]
  STT --> VC[VoiceController\nendpoint, lời đệm]
  VC --> NLU[NLU: rules / fast_extract / mock / provider\nsrc/services/nlu]
  NLU --> EXT[turn_extracted_slots\npickup/destination/stopovers]
  EXT --> MS[map_service_node\n+ stt_aliases khi STT_ALIAS_ENABLED]
  MS --> RU[map_resolver.resolve_address_update]
  RU --> CL[clean_address_detail\nsimplify_search_address]
  CL --> CAT[geo_cache.lookup_address\ncatalog RAM]
  CL --> VM[vietmap_client.resolve_address\nmock fixtures / V4 autocomplete + place]
  CAT -->|unverified| VM
  VM --> PICK[chọn candidates 0\n+ in_service_area]
  PICK --> DRV[result_to_driver_address\naddress_name, formatted]
  DRV --> RED[state_reducer\nconfirm/deny, readiness]
  RED --> POL[action_policy / response planner\nđọc lại, hỏi chọn]
  POL --> PER[persistence: bookings.slots_json]
  AB[AddressBridge Hà Nội\nsrc/addressbridge] -.không nối vào Agent.-> RU
```

## Các điểm đã xác minh

| # | Tầng | Hành vi | Bằng chứng code | Tác động |
|---|---|---|---|---|
| 1 | STT | Azure STT; alias ngữ âm `stt_aliases.variants` chỉ chạy khi `STT_ALIAS_ENABLED` (mặc định **False**) và `input_source=='voice'` | `map_service.py`, `config.py:38` | Lỗi nhận dạng âm thanh không đo được offline; không có audio có nhãn |
| 2 | Trích xuất / chuẩn hóa truy vấn | `simplify_search_address` **xóa số nhà ở đầu** và nhánh ngách trước khi gọi catalog/provider | `driver_address.py:11-18` (regex dòng 16) | Tái hiện offline: 3/3 ca số nhà/ngách mất số trong truy vấn → `retrieval_miss` (trùng lỗi A01 audit 11/10) |
| 3 | Truy xuất catalog | `geo_cache.lookup_address(raw)` → `query` → bỏ hậu tố tỉnh; lấy `local_candidates[0]`; mục chưa verified/`catalog_entry` thì tra lại provider bằng `formatted` | `map_resolver.py:resolve_address_update` | Catalog seed chỉ có **2** địa điểm (`data/seed_data/places.json`, snapshot cũng 2); recall phụ thuộc gần như hoàn toàn vào provider |
| 4 | Truy xuất provider | Mock: tra từ khóa trong 18 fixture. Live V4: autocomplete theo text, lọc tỉnh miền Bắc, gộp trùng | `maps/client.py`, `vietmap_v4.py:resolve` | Mock không đại diện chất lượng thật |
| 5 | Xếp hạng | V4 lấy **`candidates[0]` theo thứ tự provider**; không có điểm liên quan truy vấn↔ứng viên. Chỉ hỏi lại khi `input_level` là tỉnh/phường | `vietmap_v4.py:150-158` | Đúng/sai phụ thuộc thứ tự Vietmap (A03–A08 audit 11/10) |
| 6 | Chính sách xác minh | Nhánh legacy/mock `AMBIGUOUS` + candidates: resolver **tự chọn ứng viên đầu** rồi trả `SUCCESS`, trái docstring "without silently selecting" | `map_resolver.py` (khối "Legacy/mock providers may still return candidate lists") | Tái hiện: "Đại học Thương Mại" (2 cơ sở) → tự chọn Cơ sở 1, không hỏi (`false_confident_match`) |
| 7 | Chính sách xác minh | `SUCCESS` = có tọa độ + trong vùng; không kiểm tra danh tính địa điểm. Mục catalog chưa verified → `confirm_place` | `vietmap_v4.py`, `map_resolver.py` | "SUCCESS" không phải "đúng địa điểm" |
| 8 | Trình bày lời nói | `result_to_driver_address` dựng `address_name/formatted` từ components: "Bệnh viện 108" → "Trần Hưng Đạo, Bạch Đằng, Hà Nội" (mất tên bệnh viện và số "1"); "Ga Hà Nội" → "Lê Duẩn, Văn Miếu"; `requested_name` giữ tên gốc | `driver_address.py:72+` | Khách nghe đọc lại địa chỉ không chứa tên địa điểm đã nói (3/5 ca đánh giá được) |
| 9 | AddressBridge | Chuyển địa chỉ hành chính Hà Nội cũ → tập đơn vị mới, `house_level_verified=false`, **chưa nối Agent** | `docs/ADDRESSBRIDGE.md`, `src/addressbridge/` | Không phải POI resolver; không dùng để kết luận chất lượng tìm địa điểm |
| 10 | Commit | Booking lưu `slots_json` sau xác nhận cuối; xác nhận của khách không chứng minh địa điểm tồn tại (A02 audit 11/10) | `persistence.py`, `sqlite_manager.py` | Lỗi chọn sai vẫn có thể được lưu nếu khách đồng ý |

## Phân biệt nguyên nhân (theo yêu cầu)

1. **STT transcription error**: chưa đo được, cần cặp audio↔transcript↔nhãn (BLOCKED).
2. **Query extraction error**: đo bằng stage `graph` (so `address_phrase` với cụm NLU trích) và cờ `query_dropped_house_number` (chuẩn hóa làm mất số nhà).
3. **Provider retrieval failure**: `retrieval_miss` (ứng viên đúng không có trong mọi kết quả).
4. **Candidate ranking failure**: `ranking_error`/`wrong_candidate_proposed` (đúng có nhưng không đứng đầu).
5. **Verification policy failure**: `false_confident_match`, `unnecessary_clarification`, `wrong_rejection`.
6. **Speech presentation failure**: `readback_name_match=false` (đúng địa điểm, đọc lại sai/mất tên).
7. **AddressBridge ≠ POI resolver**: ca `admin_*` chấm theo `admin_units`, loại khỏi metric POI.
