# Bàn giao engine hiểu hội thoại bằng model

Ngày 16/10/2026, giờ Việt Nam UTC+7. **Đã triển khai `model_v2`, chưa bật mặc định hoặc triển khai VPS.** Gate phát hành chưa đạt do 15 ca live không đạt ngữ cảnh địa chỉ và chưa nghiệm thu audio một/bốn phiên.

| Kiểm tra | Kết quả | Ý nghĩa |
|---|---|---|
| Toàn suite cuối | 691 PASS, 0 FAIL | Giữ hành vi cũ và thêm 34 test model boundary/SDK/voice/state |
| 1.000 ca tích hợp với proposal fixture | 998 PASS, 1 FAIL, 1 BLOCKED | Cả 1.000 prelude đạt; không phải chứng nhận model hiểu đúng |
| 50 ca fixture cho sáu nguyên nhân | 50 PASS | Kiểm tra luồng/state với proposal đã khai báo |
| 50 ca live, Cerebras/Vietmap | 35 PASS, 15 FAIL | 15 ca không đạt prelude địa chỉ; không có lỗi schema NLU/safety được ghi nhận trong mẫu này |
| Replay nhiều lượt và hỏi kèm đổi xe | 2 PASS, 0 HTTP request | Cassette đúng request, không gọi mạng bù |

Live dùng 152 HTTP attempt: 107 Cerebras, 45 Vietmap. Lần đầu bị sandbox chặn kết nối có thêm 5 ConnectError, giữ riêng; tổng 157 attempt, dưới hạn mức 1.000. Năm mươi ca là dữ liệu tổng hợp, không gửi dữ liệu trong `parrotgo_data_user` hoặc tạo đơn production. 15 ca FAIL không được tính là đã phủ trạng thái đích.

Hai ca tích hợp còn lại là `flow_10_cancel_pending` và `fault_06_cancel_pending`: kịch bản cố đi tới commit khi vẫn đang chờ quyết định hủy. Giữ nguyên corpus/oracle, FAIL/BLOCKED và guard; không tự bỏ trạng thái chờ hủy để làm test xanh.

Thay đổi chính: mọi lượt khách hợp lệ trong engine mới đi nguyên câu tới model; không fast path/phân loại bằng regex trước model hoặc đổi intent/role sau model. Kết quả có schema/source/reference kiểm tra được; reducer, delivery, revision, phạm vi dịch vụ và SQLite commit vẫn do code kiểm soát. Resume kèm nội dung dùng lại proposal một lần. Mock mode phải có fixture rõ ràng, không dùng parser legacy làm dự phòng.

- [Hướng dẫn engine, cách chạy và rollback](../../docs/MODEL_UNDERSTANDING.md).
- [Báo cáo thay đổi](../../docs/changes/2026-10-16-1135-trien-khai-hieu-hoi-thoai-bang-model.md).
- [JUnit toàn suite](../../reports/model-understanding-delivery-full.xml).
- [Tổng hợp máy đọc và đối chiếu 139 ca cũ](../../reports/model-understanding-delivery-summary.json).
- [1.000 ca tích hợp cuối](../../reports/robustness/model-v2-integration-1000-final/index.html).
- [50 ca live](../../reports/robustness/model-v2-live-six-causes-v2/index.html).
- [Nhóm lỗi live](../../reports/robustness/model-v2-live-six-causes-v2/failures.md).
- [Replay nhiều lượt](../../reports/robustness/20261016-113800-066e9f14/index.html) và [replay hỏi kèm đổi xe](../../reports/robustness/20261016-113800-8c25a9f4/index.html).

`NLU_ENGINE=legacy` vẫn là mặc định. `NLU_ENGINE=model_v2` chỉ áp dụng phiên mới trong process đã nhận cấu hình; không đổi `.env` vận hành hoặc provider/model. Không khẳng định toàn bộ 139 lỗi lịch sử đã hết từ kết quả fixture hoặc mẫu 50 ca live.
