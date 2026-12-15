# PR-06D — Đối soát case của đợt Vietmap live (run `address-live-20261016-final`)

Nguồn gốc: `.tmp/address-live-20261016-final/{metrics.json,results.jsonl}`, `eval/address/cases.example.jsonl` (SHA-256 `59b54efa…e721b`, trùng SHA trong `metrics.json`), `reports/pilot-v4/pr-06b/request-usage.json`. Không gọi mạng. SHA-256 của 9 artifact cũ được ghi trước khi sửa và kiểm tra lại sau khi sửa: **khớp cả 9**.

## Số case

| Hạng mục | Số | Case |
|---|---:|---|
| Dataset `cases.example.jsonl` | 18 | 15 development + 3 holdout, không trùng `case_id` |
| Development (phạm vi run) | 15 | |
| Hoàn tất (`results.jsonl`) | 10 | syn-house-001, syn-house-002, syn-alley-001, syn-poi-001, syn-poi-002, syn-gate-001, syn-landmark-001, syn-landmark-002, syn-station-001, syn-chain-001 |
| Dở dang | 1 | **syn-uni-001** (expected `clarify`): Autocomplete đã gửi (request #20); Place bị chặn trước khi gửi. Không có record |
| Chưa bắt đầu | **4** | syn-province-001, syn-admin-old-001, syn-out-001, syn-fake-001 |
| Tổng | **15** | 10 + 1 + 4 |

**Giải thích 15 so với 16:** PR-06C ghi "1 partial + 5 chưa chạy". Con số 5 là `15 − 10` nên đã tính lại ca dở. Theo dữ liệu gốc, ca dở `syn-uni-001` nằm trong 5 ca chưa có kết quả, nên thực tế chỉ có **4 ca chưa bắt đầu**. Không có `case_id` trùng và không có ca nào bị chạy hai lần.

## Request theo từng case

`request_events` không ghi `case_id`; runner chạy tuần tự nên thứ tự event được ghép với thứ tự case. Đây là suy luận từ thứ tự, không phải nhãn có sẵn trong artifact.

| # event | Endpoint | Case |
|---|---|---|
| 1 | autocomplete | syn-house-001: 1 request, kết quả `AMBIGUOUS` (truy vấn chỉ có cấp hành chính), không gọi Place |
| 2–19 | 9 × (autocomplete + place) | 9 ca tiếp theo: mỗi ca 2 request |
| 20 | autocomplete | syn-uni-001 (dở) |
| (21) | place: `RequestBudgetExceeded` | bị chặn, không gửi |

Tổng cộng 11 Autocomplete và 9 Place, khớp `request-usage.json`. **Chỉnh lại PR-06C:** câu "mỗi case hoàn chỉnh tiêu thụ hai request" không đúng. 10 ca hoàn tất dùng 19 request, ca dở dùng 1.

## Trạng thái response đã lưu

- Đủ 20/20 event `status_code=200` cùng latency. Không lưu body response, `ref_id` hay hash truy vấn, nên không xác minh được request trùng (giữ kết luận của PR-06C).
- `results.jsonl` lưu ứng viên đã chuẩn hóa (`retrieved`, `selected`) và `provider_queries` cho 10 ca.
- Ca dở không có record. Request #20 không được gắn vào ca nào trong artifact.

## Cấu hình của run (ảnh hưởng tới cách đọc kết quả)

Mỗi ca chỉ có 1 truy vấn provider, và có 3 ca `query_dropped_house_number`. Điều đó khớp với hành vi **cờ `ADDRESS_VERIFICATION_ENABLED=false`**: mặc định là `false` từ PR-06B, và evaluator đặt `PARROTGO_DISABLE_DOTENV=1`. `metrics.json` không ghi giá trị cờ, nên đây là suy luận, không phải bằng chứng trực tiếp. Hệ quả: kết quả 3/9 và FCMR 6/9 là của **logic cũ**, không đo logic xác minh PR-06.

## Checkpoint có đủ để resume an toàn không

**Không.** Thư mục run không có `checkpoint.json`, vì run diễn ra trước cơ chế checkpoint của PR-06C. Artifact cũng thiếu fingerprint cấu hình (giá trị cờ). Nếu dùng `--resume` trên thư mục đó, cả 15 ca sẽ chạy lại. PR-06D **không** dựng checkpoint giả từ `results.jsonl`, vì không xác minh được cấu hình. Đợt tiếp theo phải chạy mới trong thư mục mới; 10 kết quả cũ chỉ giữ làm bằng chứng lịch sử của logic cờ tắt.

Không sửa số liệu nào trong báo cáo PR-06B/06C; phần chỉnh lại nằm trong báo cáo này.
