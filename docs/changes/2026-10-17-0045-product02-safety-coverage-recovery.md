# PRODUCT-02 Safety Coverage Recovery

## Yêu cầu và mục tiêu

Khôi phục coverage AUTH-01, CONV-01, BE-02 và PR-09 từ snapshot INT-02 vào candidate PRODUCT-01, giữ nguyên assertion và không mở rộng feature scope.

## Hành vi trước và sau

- Trước: PRODUCT-01 thiếu 14 test file safety và các implementation tương ứng; collection là 1237 test.
- Sau: restored safety families chạy được; full Python 3.12 đạt 1503 test.
- Guest identity/contact, cancellation gate, held updates, stale-turn fencing, voice echo/barge-in và robustness oracle được khôi phục.
- Câu hỏi danh mục xe giữ fast path cấu hình, không rơi xuống RAG.
- Playback-start event giữ lại active segment text theo contract test hiện có.

## File/module đã thay đổi

Port các safety source cần thiết từ INT-02: cancel gate, persistence/session init, guest/auth routes, address dialogue/input/verification, customer auth, NLU mock/rules, reply polarity, vehicle advice, voice metrics và robustness corpus. Khôi phục 14 test files AUTH/CONV/BE-02/PR-09. Không sửa worktree khác.

## Quyết định kỹ thuật và lý do

Đây là selected source recovery từ commit `781b2639c1d42923ba1a85c9ea3ad9ea84d22b8f`, không phải merge. Conflict được giải quyết thủ công: giữ guest contact implementation, playback subtitle fencing của PRODUCT-01, và bổ sung safety behavior INT-02 nơi test chứng minh bị thiếu.

## Kiểm thử

- Restored safety family: `266 passed`.
- Python 3.12 full suite: `1503 passed`.
- Node: `9 passed`.
- Robustness smoke: `100 PASS`, `0 safety failures`.
- Robustness regression: `999 PASS, 1 FAIL`; failure là `correction_06_cancel_pending`, oracle issue đã biết, không làm mới baseline.
- Secret scan: `0 finding(s)`.
- Change-report validation: đạt.
- `git diff --check`: đạt.
- Python 3.11: BLOCKED; cached image `be01-py311-git:tmp` có Python 3.11.17 và pip check đạt nhưng thiếu pytest.
- Provider calls: `0`; toàn bộ kiểm thử mock/synthetic text.

### correction_06_cancel_pending

Trace: `Tôi muốn hủy yêu cầu đặt xe.` tạo `booking_status=cancel_pending` và câu hỏi xác nhận hủy; tiếp theo khách nói `Đổi giờ đón sang ngay bây giờ.`. Candidate giữ `booking_slots.pickup_time.value=null`, không tạo booking, và giữ dữ liệu thay đổi trong cơ chế cancel hold. Failure duy nhất là oracle cũ yêu cầu `pickup_time.value == "now"`. Đây là **A. outdated test oracle**, không phải regression: ghi trực tiếp vào committed slot trong `cancel_pending` sẽ vi phạm PR-09D. Không thay đổi implementation hoặc làm mới baseline.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Guest calls dùng identity per-call và contact capture trước booking; cancellation pending giữ dữ liệu chưa commit; voice event ordering và barge-in giữ stale-turn guard. Không thay đổi credential hoặc database production.

## Hạn chế còn lại và cách hoàn tác

Chưa có full Python 3.11 evidence và chưa có audio/provider E2E. Regression còn oracle `correction_06` đã biết. Có thể loại bỏ các staged source/test paths của PRODUCT-02 trước commit; không reset toàn bộ candidate.
