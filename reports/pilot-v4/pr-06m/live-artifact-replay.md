# PR-06M — Replay artifact live (offline)

Nguồn:
- run `exploratory-live-02-development` (approval `PARROTGO-VIETMAP-DEV-20261016-03`; dataset `fc991bf4…fe33b`);
- fixture `tests/fixtures/vietmap_live_replay_pr06l.json`, dựng lại từ `results.jsonl` (tên, địa chỉ hiển thị, phường, ref_id, tọa độ; không có key).

Không gọi API mới. Truy vấn mà run live **không ghi** sẽ trả danh sách rỗng; lời gọi Place không có trong bản ghi trả một **điểm SYNTHETIC**. Cả hai được đánh dấu ở cột "Ghi chú". Cấu hình replay: cờ xác minh bật, catalog snapshot giống run live. Dữ liệu chi tiết: `live-artifact-replay.json`.

> Exploratory, nhãn AI-assisted: **không** phải độ chính xác thực tế.

| Ca | Trước (live) | Sau (replay) | Request trước → sau | Ghi chú |
|---|---|---|---|---|
| cli-regional_word | `distinguish` giữa "12 Phố…", "Phố…", "5 Phố…" (lựa chọn sai nghĩa) | `unverified_detail` (reason **alley**): chỉ gợi ý "Phố Tôn Đức Thắng", không còn số nhà mặt phố | 1 → 2 | Place cho "Phố Tôn Đức Thắng" không có trong bản ghi → điểm synthetic; quyết định không phụ thuộc tọa độ |
| cli-generic_chain | `distinguish` giữa Bà Triệu + Pedro + Mango | `distinguish` giữa **Vincom Center Bà Triệu** và **Vincom Mega Mall Royal City** (catalog) | 1 → **0** | Không gọi provider |
| cli-ambiguous_city | `out_of_area` sai (Nguyễn **Huệ** → Huế), 0 request | Không còn từ chối ngoài vùng; gọi Autocomplete "đường Nguyễn Huệ" → replay rỗng → `not_found` (hỏi lại) | 0 → 1 | **Không có response live** cho truy vấn này; hành vi thật (distinguish theo tỉnh) chỉ có bằng chứng ở test synthetic |
| cli-building_floor | `SUCCESS` Lotte Mart (coordinate ✔, entity ✘) | `unverified_detail` (reason **entity**): "chưa xác minh được tầng 30 tòa Lotte Center", gợi ý Lotte Mart; không `formatted` | 2 → 1 | Không gọi Place |
| cli-fake | `SUCCESS` + đọc lại "số 999999 … Phường Khương Đình" (**xác nhận sai**) | `not_found`, verification `rejected` (`street_conflict`/`accent_conflict` trên candidate "Không Tôn Tại Đường Nguyễn Xiển") | 3 → 2 | Truy vấn 1 không có candidate ghi được; replay rỗng giống live |
| cli-conflict | `out_of_area`, 0 request | Tra riêng "sân bay Nội Bài" → replay rỗng → vẫn `out_of_area` | 0 → 1 | **Không có response live**. Test synthetic: Vietmap trả Nội Bài ở Hà Nội → `confirm_place` + `city_conflict` |

## Đo trước/sau (6 ca)

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Xác nhận sai (SUCCESS sai thực thể hoặc địa chỉ giả) | **2** (fake, Lotte) | **0** |
| Lựa chọn phân biệt sai nghĩa (số nhà thay hẻm/ngách, cửa hàng thay chi nhánh) | 2 | 0 |
| Từ chối ngoài vùng sai (Huế) | 1 | 0 |
| Chuyển sang hỏi lại / chưa xác minh | 4 (2 trong số đó là từ chối) | 6 (2 `unverified_detail`, 1 `distinguish`, 2 `not_found`, 1 `out_of_area`) |
| Còn thiếu bằng chứng live | — | ambiguous_city, conflict (không có response); regional_word (Place synthetic) |
| Tổng request (replay) | 7 | 6 |

Không có ca nào hoàn tất đầy đủ và đúng (resolve đúng thực thể) trong 6 ca này. Chỉ có ca Lotte kỳ vọng CONFIRM, và ca đó nay là "chưa xác minh". Điều này đúng với dữ liệu hiện có (provider chỉ trả Lotte Mart), nhưng làm UX kém hơn.
