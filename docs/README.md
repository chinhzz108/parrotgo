# ParrotGo — Bộ tài liệu kỹ thuật

Các tài liệu này mô tả hiện trạng code trong repository, không thay thế test hoặc bằng chứng triển khai runtime.

| Tài liệu | Nội dung |
|---|---|
| [PRODUCT_FEATURES.md](PRODUCT_FEATURES.md) | Mục tiêu, phạm vi, bề mặt sử dụng và tính năng |
| [TECHNICAL_SPEC.md](TECHNICAL_SPEC.md) | Công nghệ, cấu hình, API, state, dữ liệu và kiểm thử |
| [ARCHITECTURE_REFERENCE.md](ARCHITECTURE_REFERENCE.md) | Sơ đồ thành phần, graph, Web, voice, RAG và dashboard |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Mô tả kiến trúc hiện trạng đầy đủ |
| [REPO_GUIDE.md](REPO_GUIDE.md) | Bản đồ module, lệnh chạy và tra cứu test |

## Nguyên tắc đọc

- Phân biệt `mock`, `live`, `demo` và production.
- Không suy ra provider/audio/LiveKit thật từ UI tĩnh hoặc test text.
- Không xem đề xuất trong tài liệu chuyên đề là tính năng đã bật nếu cấu hình mặc định đang tắt.
- Tham khảo `docs/changes/` để biết thay đổi theo thời điểm; số test lịch sử không đại diện cho code hiện tại nếu chưa chạy lại.
