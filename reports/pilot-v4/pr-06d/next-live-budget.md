# PR-06D — Ngân sách cho đợt Vietmap live tiếp theo (preflight, không gọi mạng)

Lệnh dùng (không có key và không bật cờ live trong môi trường; `--dry-run --plan-live` chỉ ghi `preflight.json`):

```sh
PARROTGO_DISABLE_DOTENV=1 LLM_MODE=mock MAP_MODE=mock RAG_ENABLED=false ADDRESS_VERIFICATION_ENABLED=true \
.venv/bin/python -m eval.address.evaluate --cases eval/address/cases.example.jsonl \
  --out .tmp/pr06d-preflight-true --split development --dry-run --plan-live
```

## Mô hình request (theo code, không đoán)

- **Expected:** 1 Autocomplete + 1 Place mỗi vai trò, mỗi ca.
- **Conservative maximum:** mỗi truy vấn fallback khác nhau tốn thêm 1 Autocomplete, cộng 1 Place.
  - Khi `ADDRESS_VERIFICATION_ENABLED=true`, resolver thử lần lượt: lời khách → bỏ cụm cổng → bản rút gọn. Chỉ chuyển sang truy vấn sau khi kết quả trước là `NOT_FOUND`.
  - Estimator đếm số truy vấn khác nhau của từng ca bằng chính hàm của resolver, nên tối đa là 1–3 Autocomplete + 1 Place.
  - Khi cờ tắt, conservative là 2 request mỗi ca.
- **Retry:** client Vietmap V4 không có vòng retry HTTP, nên allowance là 0. Timeout vẫn tính là request đã gửi. Budget đặt ngay trước `httpx.get`, nên request có thể phát sinh do fallback vẫn bị chặn cứng ở trần.
- **Stage `graph`:** có thể resolve cả điểm đón và điểm đến, nên con số nhân 2.
- **Cache:** TTL cache trong process chỉ có thể làm **giảm** số request. Cache không ghi lỗi hoặc kết quả rỗng, và key gồm hash API key cùng tham số, nên không dùng lẫn kết quả của provider hay config khác. Không có cache dùng chung giữa các run.

## Ước tính (stage resolver, synthetic hiện có)

| Phạm vi | Số ca | Expected | Conservative (cờ tắt) | Conservative (cờ bật) | Graph, cờ bật |
|---|---:|---:|---:|---:|---:|
| Phần còn lại của dev (dở + 4 chưa chạy)* | 5 | 10 | 10 | 11 | 22 |
| 5 ca dev đầu | 5 | 10 | 10 | 13 | 26 |
| 10 ca dev đầu | 10 | 20 | 20 | 24 | 48 |
| Toàn bộ dev | 15 | 30 | 30 | **35** | 70 |
| 30 câu audit đầu (tỷ lệ đại diện cho tập có nhãn) | 30 | 60 | 60 | 74 | 148 |
| 75 câu audit | 75 | 150 | 150 | 170 | 340 |

\* Chỉ dùng được khi cấu hình giống run cũ (cờ tắt) **và** có checkpoint hợp lệ. Run cũ không có checkpoint, nên **không resume được**. Nếu muốn đo logic PR-06 (cờ bật), đằng nào cũng phải chạy lại cả 15 ca.

Số liệu bảng là số HTTP request, không phải tiền. Repo không chứa đơn giá hay quota Vietmap, nên chưa quy đổi được chi phí.

## Bảo vệ đã kiểm chứng offline

| Yêu cầu | Kết quả |
|---|---|
| Artifact 20 request cũ còn nguyên | SHA-256 khớp 9/9 file trước và sau PR-06D |
| Resume không gọi lại ca đã xong | Test hiện có, đạt |
| Resume từ checkpoint khác dataset/cấu hình/provider | **Mới:** fingerprint (SHA dataset, stage, split, map_mode, cờ, ngưỡng). Không khớp thì từ chối |
| Dry-run ghi đè checkpoint thật | **Đã sửa:** trước đây `--dry-run` ghi đè `checkpoint.json`. Nay ghi `preflight.json`, checkpoint chỉ được tạo nếu chưa có |
| Ca dở | **Mới:** request đã tốn được gắn vào ca (`evaluation_status=partial`, `provider_requests`). Ca vẫn ngoài mẫu số |
| Ngân sách cũ không tự tái sử dụng | Budget tạo mới mỗi lần chạy từ `--max-requests` bắt buộc. Không có mặc định 20 |
| Mỗi đợt live cần approval mới | **Mới:** `--live` bắt buộc có `--approval-ref`, được ghi vào `.tmp/address-eval-approvals.jsonl`. Dùng lại cùng ref thì bị từ chối |

## Đề xuất cho đợt tiếp theo (cần anh/chị duyệt; chưa chạy)

- **Phương án A (khuyến nghị sau khi có nhãn):** 30 ca có nhãn thật, stage resolver, cờ bật. Trần **80 request** (conservative 74 cộng ~8% dự phòng). Expected khoảng 60.
- **Phương án B (chỉ để đo logic PR-06 trên synthetic):** 15 ca dev, cờ bật. Trần **36 request**. Expected 30, conservative 35.

Câu xác nhận mẫu: "Phê duyệt Vietmap live, approval-ref `<mã>`, tối đa N request, dataset X, cờ bật/tắt".
