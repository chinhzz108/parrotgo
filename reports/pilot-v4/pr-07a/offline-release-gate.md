# PR-07A — Offline release gate

> Replay chạy trên response Vietmap **đã lưu** và fixture synthetic. **Không** phải bằng chứng chất lượng thực tế. Không gọi API live.

## 1. Replay: resolver PR-06M (cờ bật) + evaluator PR-06N

Script: `.tmp/pr07a/replay_eval.py` (chạy offline). Kết quả: `offline-replay.json`.

**Nguồn:**
- **Vietmap thật đã lưu:** `tests/fixtures/vietmap_live_replay_pr06l.json`, lấy từ run `exploratory-live-02-development`; smoke run có cùng response cho `cli-building_floor`.
- **Synthetic:** lời gọi mà run live **không ghi** được trả danh sách rỗng hoặc một điểm Place SYNTHETIC; được đánh dấu ở cột "Bằng chứng".

| Run / ca | Trước (chấm lại bằng PR-06N) | Sau (resolver mới) | Decision | Nếu khách nói "đúng" thì booking được? | Request | Bằng chứng |
|---|---|---|---|---|---:|---|
| live-02 / regional_word | clarification_with_invalid_options | **correct_clarification** (lựa chọn: chỉ "Phố Tôn Đức Thắng"; `unverified_detail` alley) | CLARIFY | **Không** | 2 | thật + 1 Place SYNTHETIC |
| live-02 / generic_chain | clarification_with_invalid_options | **correct_clarification** (Bà Triệu / Royal City) | CLARIFY | **Không** | 0 | catalog thật |
| live-02 / ambiguous_city | wrong_rejection | correct_clarification ⚠ | NOT_FOUND | **Không** | 1 | Autocomplete **không có** bản ghi (rỗng) |
| live-02 / building_floor | false_confident_match | retrieval_miss ⚠ | CLARIFY (`unverified_detail` entity) | **Không** | 1 | thật |
| live-02 / fake | false_confident_match | **correct_rejection** | NOT_FOUND | **Không** | 2 | thật (truy vấn 1 không có bản ghi; live cũng không có candidate) |
| live-02 / conflict | wrong_rejection | wrong_rejection | OUT_OF_AREA | **Không** | 1 | thăm dò "sân bay Nội Bài" **không có** bản ghi (rỗng) |
| smoke / building_floor | false_confident_match | retrieval_miss ⚠ | CLARIFY | **Không** | 1 | thật |

### Đánh giá theo tiêu chí

| Tiêu chí | Kết quả |
|---|---|
| Correct decision | 4/6 dev: regional, generic, fake, (ambiguous ⚠). conflict sai do thiếu dữ liệu live; building không resolve được vì provider chỉ trả Lotte Mart |
| Entity match | Không còn xác nhận sai thực thể (Lotte Mart bị từ chối) |
| House number | cli-fake không còn được xác nhận; không ca nào đọc lại số nhà chưa xác minh |
| Alley/lane | regional_word: không còn đưa số nhà mặt phố làm lựa chọn |
| Clarification content | Vincom: lựa chọn là chi nhánh thật. Lotte/hẻm: câu hỏi nói rõ "chưa xác minh" |
| Provider errors | 0 trong replay. Run 401 cũ được chấm lại: 4 PROVIDER_AUTH_ERROR ngoài accuracy |
| Insufficient evidence | 0 ca |
| Handoff | Không ca nào tới handoff trong 1 lượt. Luồng 3 vòng → tổng đài viên có test (PR-06M test 17, PR-06 handoff test) |
| Booking safety | **7/7 không thể booking** dù khách đồng ý (`address_ready` trên bản copy `confirmed`) |

### ⚠ Điểm hở của evaluator (chưa sửa; đề xuất cho PR tiếp)

- **`NOT_FOUND` với nhãn CLARIFY** đang được tính `correct_clarification`. Câu "em chưa tìm được…" là hỏi lại chung chung, không phân biệt khu vực (ambiguous_city).
- **Ca Lotte bị chấm `retrieval_miss`** dù provider *có* trả Lotte Mart: ứng viên bị loại trước khi spy ghi nhận, nên `retrieved` rỗng. Lỗi thật là provider không trả Lotte Center.
- **cli-conflict và cli-ambiguous_city sau sửa chưa có bằng chứng live.**

## 2. Release gates

| Gate | Kết quả |
|---|---|
| Toàn suite offline, lần 1 | **855 passed, 0 failed, 0 skipped** (`pytest-full-1.log`) |
| Toàn suite offline, lần 2 | **855 passed, 0 failed, 0 skipped** (`pytest-full-2.log`) |
| PR-01..04 (`test_env_isolation`, `test_sqlite_concurrency`, `test_handoff_recovery`, `test_checkpoint_consistency`) | 53 passed |
| Địa chỉ / eval / booking / auth / wrapper (12 file) | 240 passed |
| Node (`node --test tests/*.cjs`, Node v22.19.0) | 5/5 pass, 0 fail, 0 skip |
| `git diff --check` | đạt |
| skip/xfail trong test | **0** |
| Cờ BẬT | toàn suite (conftest ép `ADDRESS_VERIFICATION_ENABLED=true`) |
| Cờ TẮT | **Không chạy được toàn suite ở chế độ tắt** vì conftest ép giá trị. Các test ghim cờ tắt: `test_candidate_filter` (1), `test_poi_catalog` (1), `test_address_safety_pr06m::test_18`, `test_address_eval` (mặc định production), `test_address_reliability` (cờ tắt) — đều pass |
| Booking không xác nhận địa chỉ chưa xác minh | `address_ready`/`check_is_ready_to_book` + `persistence_node` (PR-06M test 15–16) + replay 7/7 |
| Test voice chập chờn (`test_voice_controller::test_interim_holds_endpoint_and_duplicate_final_is_ignored`) | **Không tái hiện**: 30/30 chạy riêng, 10/10 dưới tải CPU và subprocess. Trong ngày đã fail 3 lần trong toàn suite (`call_args is None`), nên vẫn coi là chập chờn |

### Kiểm assertion

Các test có sẵn bị sửa trong pilot (xác minh bằng diff):
- `tests/test_candidate_filter.py` (PR-06), `tests/test_poi_catalog.py` (PR-06M): **chỉ ghim cờ tắt**, không đổi dòng assertion.
- `tests/test_address_eval.py`: PR-06B–06N mở rộng; PR-06N thêm `name_tokens` vào 4 fixture và đổi **1 assertion theo hướng chặt hơn** (cổng sai không còn `correct_resolution`). Ghi trong `reports/pilot-v4/pr-06n/regression-results.md`.
- `tests/test_vietmap_auth.py` (PR-06K): kiểm "không tạo metrics" đổi thành so SHA trước/sau, vì thư mục run thật đã có metrics.
- Test do chính pilot viết được chỉnh fixture trong lúc phát triển; chi tiết ghi trong từng change report.

Không có assertion nào bị xóa, nới lỏng hay skip.

## 3. Vấn đề cần giải quyết trước staging

1. Chọn và thực hiện kế hoạch commit; kiểm tra từng commit bằng worktree (`commit-plan.md`).
2. Quyết định với JUnit XML có tên máy, đường dẫn home, file nhãn AI-assisted, stash.
3. Sửa 2 điểm hở evaluator ở trên trước run exploratory tiếp theo.
4. Chạy một run live exploratory mới (approval mới) để đo hành vi PR-06M. Hiện conflict và ambiguous_city chưa có bằng chứng.
5. Nhãn do người duyệt độc lập. Đo tần suất hỏi lại và handoff tăng do PR-06M.
6. Quyết định có bật `ADDRESS_VERIFICATION_ENABLED` ở staging hay không (production mặc định tắt và chưa được bảo vệ).
7. Theo dõi test voice chập chờn; nên sửa test để chờ theo điều kiện thay vì `sleep` (cần duyệt vì là phần voice).
8. Cấu hình staging (LiveKit, Azure, Vietmap) tách khỏi production; chưa kiểm trong pilot.
