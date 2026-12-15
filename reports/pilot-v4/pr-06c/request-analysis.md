# PR-06C — Request usage audit

Nguồn audit: `reports/pilot-v4/pr-06b/request-usage.json` và metrics của run `address-live-20261016-final`. Không gọi Vietmap live trong PR-06C.

## 20 requests đã dùng như thế nào

| Hạng mục | Số lượng |
|---|---:|
| Tổng HTTP request thực tế | 20 |
| Autocomplete/Search | 11 |
| Place Detail | 9 |
| Fallback | 0 được ghi nhận |
| Retry | 0 |
| HTTP error/timeout | 0; 20/20 trả 200 |
| Case hoàn chỉnh | 10 |
| Case bị dừng giữa chừng | 1 |
| Case chưa chạy | 5 |

Mỗi case hoàn chỉnh đã tiêu thụ hai request provider trong run này; request thứ 21 bị chặn trước khi gửi ở Place path của case tiếp theo. Vì vậy evaluation không hoàn tất: development split có 15 case, còn ngân sách chỉ đủ 20 request trong khi preflight mới ước lượng 30 request expected và 45 request conservative.

## Duplicate và bằng chứng

Không phát hiện retry/fallback trong telemetry. Tuy nhiên artifact PR-06B chỉ lưu endpoint, status và latency, không lưu query/ref_id hash; do đó không thể kết luận exact duplicate request từ dữ liệu đã lưu. Runner mới lưu metadata theo case/checkpoint nhưng vẫn không ghi địa chỉ riêng tư hoặc key; duplicate avoidance dựa checkpoint không gọi lại case đã hoàn tất, không biến cache hit thành HTTP request.

## Chi phí/quota

Không suy ra được quota hoặc đơn giá Vietmap từ repo/account environment. Không thực hiện request mới để kiểm tra quota.
