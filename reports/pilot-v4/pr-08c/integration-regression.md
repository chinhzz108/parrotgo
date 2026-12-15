# PR-08C — Integration regression

Mọi lệnh chạy offline trong sandbox, với `LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false`. Conftest chặn mạng; provider là fake với key placeholder. Log nằm trong `.tmp/pr08c/` của sandbox (untracked).

## 1. Toàn bộ

| Kiểm tra | Lệnh | Kết quả |
|---|---|---|
| pytest đầy đủ, lần 1 (ngay sau khi giải conflict, chưa có `.venv` trong sandbox) | `python -m pytest -q` | 13 failed / 978 passed. 9 lỗi môi trường: wrapper cần `.venv/bin/python`. 4 lỗi ngữ nghĩa (xem §3) |
| pytest đầy đủ, lần cuối | `python -m pytest -q --junitxml=.tmp/pr08c/pytest-full.xml` | **1013 passed, 0 failed, 0 skipped** |
| Node | `node --test` cho từng `tests/*.cjs` | **6/6 pass** (main thêm `test_booking_result.cjs`) |
| `git diff --check` (worktree so với index) | | 0 |
| `git diff --cached --check 37dc65a` (tích hợp so với main) | | **0 vi phạm mới** |
| `git diff --cached --check HEAD` (tích hợp so với feature) | | 17 dòng, **tất cả có sẵn trong main** (`git diff --check a013779 37dc65a` cho đúng 17 dòng đó): `.gitignore` dòng trống cuối file, 5 file `reports/*.xml` của main. Không sửa file của main |

## 2. Nhóm kiểm thử bắt buộc

| Yêu cầu | Test | Kết quả |
|---|---|---|
| Booking idempotency, retry | `test_checkpoint_consistency`, `test_booking_nationwide`, `test_agent_resilience` | 70 passed |
| Operator ACK, assigned vehicle | `test_dashboard_api -k "claim or ack or fence or device"` | 11 passed. **Ghi chú:** codebase chưa có xác nhận phân xe (`dispatch_status='not_integrated'`); đã ánh xạ sang claim/ACK/token/device fencing của operator |
| Địa chỉ chưa xác minh không thành booking confirmed | PR-06M + `test_unverified_address_never_reaches_a_confirmed_booking` (đi qua `persistence_node` → SQLite thật, đếm `bookings`=0) | 8 passed |
| Checkpoint cũ không ghi đè sửa đổi của operator | `test_checkpoint_consistency -k "operator_edit or stale or fence"` | 3 passed |
| SQLite contention, admission | `test_sqlite_concurrency`, `test_admission`, `test_handoff_recovery` | 42 passed |
| Tìm địa chỉ toàn quốc | `test_booking_nationwide`, `test_q1_nationwide_*` | 31 passed |
| Phạm vi pilot riêng | `test_q1_*`, `test_6b_pilot_*` | 8 passed |
| Sai số nhà, nhận dạng POI | PR-06M (Lotte, ngõ/ngách, số nhà), reliability, `test_q2_*` | 22 passed |
| Nhiều chi nhánh | `test_q3_*` (khác tỉnh → `city`; cùng tỉnh → `distinguish`; nêu tỉnh hoặc có chi tiết → chọn, không hỏi) + PR-06M test 4 | 6 passed |
| Ngân sách ≤ 6 request | `test_q4_*`: worst case (cổng + ngõ/ngách + thành phố khác + mọi query đều trượt) ≤ 6 HTTP; hết ngân sách → trạng thái kiểm soát được | 3 passed |
| Không trùng handoff | `test_q5_*`: 2 commit `operator_required` → metric +1; dashboard từ chối request thứ hai; test metric PR-03 | 4 passed |
| Test 6b chuyển đúng ngữ nghĩa | `test_6b_stated_city_alone_is_not_out_of_area`, `test_6b_pilot_scope_keeps_a_located_place_out_of_area` | 2 passed |
| Evaluator, phân loại lỗi provider | `test_address_eval`, `test_provider_failure_scoring`, `test_metric_integrity_pr06n` | 60 passed |
| 2 test chập chờn đã sửa ở PR-07E | cặp test chạy lặp | **20/20** khi máy rảnh; **20/20** dưới 8 tiến trình đốt CPU |

## 3. Bốn lỗi ngữ nghĩa ở lần chạy đầu

| Test | Nguyên nhân | Xử lý |
|---|---|---|
| `test_booking_nationwide::test_exact_street_name_beats_extra_provider_qualifiers` | Bản gộp đầu tiên của tôi để `keep_provider` chặn cả khi `place_name_key` bằng nhau | Sửa **code**: key bằng nhau thì dùng tên khách nói. Test giữ nguyên |
| `test_address_safety_pr06m::test_6b` | Đổi chính sách Q1 | Chuyển theo Q6 (xem báo cáo implementation §3) |
| `test_address_reliability::test_flag_off_keeps_legacy_first_candidate` | Main đổi luồng cũ (tên khớp chính xác thắng) | Giữ ý định, tách 2 khẳng định |
| `test_address_eval::test_resolver_stage_end_to_end_on_mock_providers` | Main không còn làm mất số nhà ở luồng cũ | Khẳng định hành vi mới; thêm test riêng cho bộ phát hiện |

## 4. Kiểm bằng đột biến (bỏ từng quy tắc → test phải fail)

| Đột biến | Kết quả |
|---|---|
| `serviceable_provinces` luôn trả toàn quốc | 4 test Q1 fail |
| Bỏ kiểm mâu thuẫn số nhà/ngõ ở phần đọc lại | `q2_conflicting_house` fail; `q2_conflicting_alley` fail |
| Bỏ hỏi `city` khi chi nhánh khác tỉnh | `q3` fail |
| Bỏ cả 3 chỗ bắt `BudgetExhausted` | `q4` fail. Bỏ riêng một chỗ: lớp còn lại vẫn giữ (có chủ đích) |
| Metric không xét chuyển trạng thái | `q5_repeated` fail |
| Bỏ guard địa chỉ chưa xác minh trong persistence | `unverified` fail |

Mọi file được khôi phục sau mỗi đột biến; 3 chỗ `except BudgetExhausted` đã được kiểm lại.

## 5. Chưa chạy

- Không gọi Vietmap hoặc Phoenix live. Ngân sách 6 request chỉ được chứng minh trên fake provider, chưa có số đo từ provider thật.
- Không chạy evaluator exploratory live hay acceptance thoại.
