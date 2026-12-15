# Bộ kiểm thử hội thoại văn bản — 16/10/2026

Công cụ chạy SessionRunner, graph và SQLite thật; offline dùng parser/map mock. Không đánh giá STT/TTS hoặc chất lượng âm thanh. Các FAIL được giữ nguyên, chưa sửa hành vi bot.

| Đợt | PASS | FAIL | Chưa chạy |
|---|---:|---:|---:|
| Smoke | 86 | 14 | 0 |
| Regression 1.000 ca, mỗi mode off/shadow/on | 861 | 139 | 0 |
| Stress 100.000 biến thể | 55.119 | 44.868 | 13 BLOCKED |
| 15 ca bổ sung | 13 | 2 | 0 |
| Live giới hạn 50 ca | 34 | 16 | 30 |

13 ca stress BLOCKED vì chưa đi tới điểm inject lỗi persistence; không tính PASS. 41.085 prelude stress không đạt trạng thái đích, được báo riêng.

Live dùng 103 HTTP attempt, gồm 55 Cerebras và 48 Vietmap; không có booking production. Các ca cùng lỗi không tương đương số nguyên nhân độc lập.

- [Hướng dẫn chạy và viết oracle](../../docs/TEXT_ROBUSTNESS.md).
- [Regression HTML](../../reports/robustness/regression-current-v11/index.html) và [nhóm lỗi](../../reports/robustness/regression-current-v11/failures.md).
- [100.000 biến thể, seed 20261016](../../reports/robustness/stress-complete-reviewed-v11/index.html) và [summary máy đọc](../../reports/robustness/stress-complete-reviewed-v11/summary.json).
- [Live chấm lại từ state đã ghi](../../reports/robustness/live-reviewed-v11/index.html).

1.000 ca gốc là 100 đặc tả hành vi × 10 prelude khác nhau; không phải 1.000 transcript đã được người đánh giá độc lập. Prelude không đạt vẫn FAIL, không được tính là đã phủ trạng thái mục tiêu. Stress xác minh toàn bộ ID/hash; journal và SQLite gốc được giữ. Chấm lại trace là chấm lại assertion, không phải chạy bot thêm lần nữa.

## Ví dụ tái hiện dễ đọc

- [correction_09_fresh](correction_09_fresh.html): expected:state.booking_slots.vehicle_type.value:eq
- [confirmation_10_fresh](confirmation_10_fresh.html): expected:state.booking_slots.pickup:unchanged
- [qa_08_fresh](qa_08_fresh.html): expected:state.booking_slots.pickup_time:unchanged
- [long_noise_then_recovery](long_noise_then_recovery.html): expected:state.booking_slots.pickup.raw:unchanged
- [cancel_phrase_yeucau](cancel_phrase_yeucau.html): expected:state.booking_status:in, expected:state.primary_intent:eq

## AddressBridge

Local .env và VPS Web/worker đã bật on. Image VPS `parrotgo:addressbridge-20261016-v3`; Web healthy, worker running, trang call HTTP 200. Timer autodeploy disabled/inactive đến khi release chính thức chứa tích hợp tương thích. Chưa nghiệm thu audio. Xem [trạng thái và hoàn tác](../../docs/ADDRESSBRIDGE.md).
