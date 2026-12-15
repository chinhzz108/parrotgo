# PR-06: Độ tin cậy giải địa chỉ

Thời điểm: 16/10/2026 02:48 (UTC+7). Tên file: `2026-10-16-0248-pr06-address-reliability.md`.

## Yêu cầu và mục tiêu

Pilot V4.1, PR-06 (nền PR-01..05, 651 pass). Sửa các lỗi địa chỉ PR-05 đã tái hiện: mất số nhà/ngách, chọn ứng viên đầu không kiểm tra, AMBIGUOUS bị đổi thành SUCCESS, đọc lại mất tên địa điểm. Không đổi provider, STT/TTS, LiveKit, SQLite, NLU; không gọi API trả phí.

## Hành vi trước và sau

Trước: truy vấn provider luôn là bản rút gọn bỏ số nhà; V4 và nhánh legacy chọn ứng viên đầu; "Bệnh viện 108" đọc lại thành tên đường; địa chỉ không xác minh được lặp câu hỏi mãi, không mời hỗ trợ.

Sau (cờ `ADDRESS_VERIFICATION_ENABLED=true`):
- Truy vấn cụ thể trước, rút gọn chỉ khi `NOT_FOUND`.
- Ứng viên mâu thuẫn loại POI, số nhà hoặc tên bị loại. Trùng tên ngang nhau → một câu hỏi phân biệt. Không ứng viên phù hợp → `not_found`.
- Đọc lại giữ tên địa điểm của provider. Cổng chưa xác minh chỉ nằm trong ghi chú tài xế.
- Sau 3 vòng không xác minh được → đề nghị hỗ trợ có sẵn → handoff nếu khách chọn.
- Cờ `false` khôi phục hành vi cũ.

## File/module đã thay đổi

- `src/services/address_verification.py` (mới): parse, thứ tự truy vấn, đánh giá/quyết định ứng viên.
- `src/services/vietmap_v4.py`, `src/services/map_resolver.py`: dùng quyết định thay cho `candidates[0]`; truy vấn cụ thể trước; ghi chú cổng; `resolution_provenance`.
- `src/services/driver_address.py`: tên địa điểm của provider khi thiếu `name`; không đọc lại tên chỉ có số.
- `src/services/templates.py`: kind `distinguish` dùng template phân biệt có sẵn.
- `src/core/nodes/state_reducer.py`: đếm vòng làm rõ địa chỉ thất bại → `awaiting_support_choice`.
- `src/config.py`, `.env.example`: `ADDRESS_VERIFICATION_ENABLED`, `ADDRESS_NAME_MATCH_MIN`, `ADDRESS_AMBIGUITY_MARGIN`, `ADDRESS_MAX_CLARIFY_ROUNDS`.
- Test: `tests/test_address_reliability.py` (mới, 23); `tests/test_candidate_filter.py`, `tests/test_address_eval.py`: hai test của hành vi cũ chạy với cờ tắt (giữ nguyên assertion), thêm test cờ bật.
- `docs/REPO_GUIDE.md`; `reports/pilot-v4/pr-06/` (sửa lỗi, đánh giá trước/sau, manual actions, log đỏ/cờ tắt, eval runs, pytest log/JUnit).

## Quyết định kỹ thuật và lý do

- Sửa ở service/ranking/presentation; reducer chỉ thêm bộ đếm vòng (trường `slot_retry_counts` có sẵn nhưng chưa từng tăng), không đổi schema.
- Bằng chứng: tên (chỉ phần địa điểm, đuôi hành chính là bằng chứng phụ), loại POI theo từ khóa đầu/cuối tên, số nhà, khu vực. Thứ tự provider chỉ phân định khi bằng nhau. Điểm không phải xác suất.
- Ngưỡng là giá trị khởi tạo, cấu hình được, không tinh chỉnh trên holdout (holdout chỉ chạy ở gate cuối).
- Dùng lại template `clarify_ab`, luồng `confirm_slots` và `support_choice` hiện có thay vì viết lời thoại mới.
- Feature flag vì thay đổi ảnh hưởng rộng tới lựa chọn địa chỉ live.

## Kiểm thử

- Đỏ trước sửa: `tests/test_address_reliability.py` 15 failed / 5 passed trên code cũ (log `red-before-fix.log`). Sau sửa: 23 passed. Với cờ tắt: 16 failed / 6 passed (`flag-off.log`), xác nhận test đo đúng hành vi mới.
- Lỗi phát hiện nhờ eval trong lúc làm: "12 Cầu Giấy" đọc lại thành "12, Quan Hoa" (tên khách bị cắt trùng tên quận); đã sửa, thêm test.
- Đánh giá: development synthetic recall@1 5/9 → 8/9, FCMR 1/4 → 0/6, mất tên POI 2/4 → 0/6, mất số nhà 3 → 0, hỏi lại không cần thiết 0 → 0; holdout không giảm. 75 ca chưa nhãn: 0 lỗi cấu trúc. Chi tiết: `reports/pilot-v4/pr-06/before-after-evaluation.md`.
- Hồi quy PR-01..06 + địa chỉ/voice/hội thoại: 190 passed. Toàn suite `.venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=.tmp/pr06-full`: **675 passed, 0 failed, 0 skipped**. Node 5/5. SHA `data/` không đổi; không gọi provider live.
- Chưa chạy: Vietmap live (BLOCKED chờ phê duyệt chi phí), dữ liệu nhãn thật, nghe thử trên staging.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi API, schema DB, state schema, seed hay provider. Biến cấu hình mới có mặc định; `.env` không cần sửa. `resolution_provenance` (trường có sẵn) có thêm mục. Hành vi thay đổi khi cờ bật: có thể hỏi phân biệt nhiều hơn với địa điểm trùng tên, `not_found` thay vì đề xuất địa điểm không khớp, lời đọc lại dùng tên địa điểm.

## Hạn chế còn lại và cách hoàn tác

- Mọi kết quả là synthetic/mock; chưa có bằng chứng live hay nhãn thật. Không tuyên bố tỷ lệ chính xác thực tế.
- Nhận diện loại POI dựa từ khóa tiếng Việt/Anh phổ biến; tên không có từ khóa không được kiểm tra loại.
- Khớp tên dựa token, có thể từ chối tên viết tắt/khác ngôn ngữ (ví dụ chỉ có tên tiếng Anh mà không có từ chung) → hỏi lại.
- Cổng/lối vào vẫn chưa xác minh được (provider không trả cổng).
- Truy vấn cụ thể có thể thêm tối đa 2 lời gọi provider khi `NOT_FOUND` (chi phí/độ trễ live chưa đo).

Hoàn tác nhanh: đặt `ADDRESS_VERIFICATION_ENABLED=false` (khôi phục lựa chọn theo thứ tự provider, truy vấn rút gọn, tên cũ, không đếm vòng). Hoàn tác code: xóa `src/services/address_verification.py` và `tests/test_address_reliability.py`; gỡ riêng các khối PR-06 trong 6 file `src/`, 2 test đã gắn cờ và 5 dòng cuối `.env.example`. **Không dùng `git checkout` cho cả file**: các file này còn chứa thay đổi PR-01..05 và dòng `PHOENIX_API_ENDPOINT` của người dùng, đều chưa commit.
